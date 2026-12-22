"""Semaforo di freschezza per famiglia (passo 1, prototipo).

Giudica ogni famiglia rispetto alla sua cadenza dichiarata nel
contratto, non rispetto alla data di oggi: una serie mensile
all'ultimo rilascio e' in cadenza, una quotidiana ferma da giorni
e' in ritardo vero. Stati: green (in cadenza), yellow (ritardo
tollerato), red (ritardo vero), blocked_rights (withheld per
diritti), broken_matching (feed presente, abbinamento a zero).

Uso:
    python3 check_freshness.py [contratto.json] [--as-of YYYY-MM-DD]

Senza argomenti usa freshness_contract.json accanto a questo file
e la data as_of dichiarata nel contratto. Output: tabella markdown
su stdout e riepilogo conteggi. Exit code 0 sempre: e' un report,
non un gate; il gate si decide dopo il parallelo.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

LABELS = {
    "green": "VERDE in cadenza",
    "yellow": "GIALLO ritardo tollerato",
    "red": "ROSSO ritardo vero",
    "blocked_rights": "BLOCCATO diritti",
    "broken_matching": "ROTTO matching",
}


def evaluate(family, as_of):
    override = family.get("status_override")
    if override:
        return override, None
    last = date.fromisoformat(family["last_observation"])
    age = (as_of - last).days
    if age <= family["green_max_age_days"]:
        return "green", age
    if age <= family["yellow_max_age_days"]:
        return "yellow", age
    return "red", age


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", nargs="?", default=None)
    parser.add_argument("--as-of", default=None)
    args = parser.parse_args(argv)

    path = Path(args.contract) if args.contract else (
        Path(__file__).with_name("freshness_contract.json"))
    contract = json.loads(path.read_text(encoding="utf-8"))
    as_of = date.fromisoformat(args.as_of or contract["as_of"])

    rows = []
    counts = {}
    for family in contract["families"]:
        status, age = evaluate(family, as_of)
        counts[status] = counts.get(status, 0) + 1
        rows.append((family, status, age))

    print(f"# Semaforo di freschezza — {as_of.isoformat()}")
    print()
    print("| Famiglia | Cadenza | Ultima osservazione | Eta' (giorni) | Stato |")
    print("|---|---|---|---|---|")
    for family, status, age in rows:
        last = family.get("last_observation") or "—"
        age_text = "—" if age is None else str(age)
        print(f"| {family['label']} | {family['cadence']} | {last} "
              f"| {age_text} | {LABELS[status]} |")
    print()
    summary = ", ".join(
        f"{LABELS[s]}: {counts[s]}" for s in LABELS if s in counts)
    print(f"Riepilogo: {summary}.")
    attention = [f["label"] for f, s, _ in rows
                 if s in ("red", "blocked_rights", "broken_matching")]
    if attention:
        print("Richiedono una decisione: " + "; ".join(attention) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
