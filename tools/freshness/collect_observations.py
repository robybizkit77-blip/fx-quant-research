"""Collettore osservazioni per il semaforo di freschezza.

Legge i metadati gia' esistenti nell'upstream
(live_data/sections/*.json) e aggiorna le ultime osservazioni nel
contratto, senza inventare nulla: se un file manca o un campo non
c'e', la famiglia resta com'era e il report lo dichiara.

Uso:
    python3 collect_observations.py --sections-dir <live_data/sections>
        [--contract freshness_contract.json] [--out contratto_aggiornato.json]

Stampa le variazioni rispetto al contratto di partenza. Non scrive
su GitHub, non promuove dati, non pubblica: osserva e dichiara.
"""

import argparse
import copy
import json
import sys
from pathlib import Path

RATES_GROUPS = {
    "rates_2y10y_usd_jpy": ("USD", "JPY"),
    "rates_2y10y_eur_cad": ("EUR", "CAD"),
    "rates_2y10y_gbp": ("GBP",),
    "rates_2y10y_aud": ("AUD",),
    "rates_2y10y_nzd": ("NZD",),
    "rates_2y10y_chf": ("CHF",),
}


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def collect(sections_dir):
    """Restituisce {family_id: aggiornamenti} dai metadati upstream."""
    sections = Path(sections_dir)
    updates = {}

    ecb = load_json(sections / "ECB_G8_PRICE_HISTORY.json")
    if ecb and ecb.get("last_as_of"):
        updates["fx_fixing_ecb_upstream"] = {
            "last_observation": ecb["last_as_of"]}

    cot = load_json(sections / "V250_COT_CHART_DATA.json")
    if cot:
        dates = [d for series in cot.values()
                 if isinstance(series, dict)
                 for d in series.get("dates", [])]
        if dates:
            updates["cot_cftc"] = {"last_observation": max(dates)}

    rates = load_json(sections / "RATES_AUDIT_METADATA.json")
    if rates and isinstance(rates.get("rates"), dict):
        for family_id, currencies in RATES_GROUPS.items():
            observed = [rates["rates"][c]["current_as_of"]
                        for c in currencies
                        if rates["rates"].get(c, {}).get("current_as_of")]
            if observed:
                # La famiglia e' fresca quanto la sua valuta piu' vecchia.
                updates[family_id] = {"last_observation": min(observed)}

    ois = load_json(sections / "OIS_SOURCE_READINESS_VIEW.json")
    if ois is not None:
        blocked = ois.get("blocked_currency_count", 0)
        if blocked:
            updates["ois_short_eur_usd_cad_nzd"] = {
                "status_override": "blocked_rights",
                "last_observation": None}
        else:
            updates["ois_short_eur_usd_cad_nzd"] = {
                "status_override": None,
                "last_observation": ois.get("as_of")}

    consensus = load_json(sections / "MACRO_CONSENSUS_SECONDARY_V1.json")
    if consensus is not None:
        events = consensus.get("events") or []
        if events:
            updates["calendar_consensus"] = {
                "status_override": None,
                "last_observation": (consensus.get("generated_at_utc")
                                     or "")[:10] or None}
        else:
            updates["calendar_consensus"] = {
                "status_override": "broken_matching",
                "last_observation": None}

    return updates


def apply(contract, updates):
    """Applica gli aggiornamenti a una copia del contratto.

    Restituisce (contratto_aggiornato, variazioni) dove variazioni
    elenca in italiano cosa e' cambiato famiglia per famiglia.
    """
    updated = copy.deepcopy(contract)
    changes = []
    by_id = {f["id"]: f for f in updated["families"]}
    for family_id, fields in updates.items():
        family = by_id.get(family_id)
        if family is None:
            continue
        for key, value in fields.items():
            if value is None and key == "status_override":
                if family.pop("status_override", None) is not None:
                    changes.append(f"{family['label']}: blocco rimosso")
                continue
            if family.get(key) != value:
                changes.append(
                    f"{family['label']}: {key} "
                    f"{family.get(key)} -> {value}")
                family[key] = value
    return updated, changes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sections-dir", required=True)
    parser.add_argument("--contract", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    contract_path = Path(args.contract) if args.contract else (
        Path(__file__).with_name("freshness_contract.json"))
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    updates = collect(args.sections_dir)
    updated, changes = apply(contract, updates)

    if changes:
        print("Variazioni dalle osservazioni upstream:")
        for change in changes:
            print(f"- {change}")
    else:
        print("Nessuna variazione: le osservazioni coincidono col contratto.")
    missing = [f["label"] for f in contract["families"]
               if f["id"] not in updates]
    if missing:
        print("Famiglie senza lettura automatica (restano seed): "
              + "; ".join(missing) + ".")
    if args.out:
        Path(args.out).write_text(
            json.dumps(updated, ensure_ascii=False, indent=1),
            encoding="utf-8")
        print(f"Contratto aggiornato scritto in {args.out}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
