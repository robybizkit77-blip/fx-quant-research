"""Etichette di eta' e stato per la sezione Tassi & pricing.

Audit 22/12/2026: la sezione tassi mescola vintage diverse
(governativi 17/12, OIS EUR 03/12, confronto 2Y 30/11, CHF in
ritardo) senza che il lettore lo veda in testa. Questo modulo
trasforma i metadati esistenti (RATES_AUDIT_METADATA upstream e
OIS_SOURCE_READINESS_VIEW) in etichette leggibili per valuta:
data, eta', giudizio rispetto alla cadenza, stato OIS dichiarato.

Non inventa rendimenti: etichetta solo date e stato gia' presenti
nei metadati. OIS withheld resta withheld, stimato resta stimato.
"""

from datetime import date

CADENCE_DAYS = {  # soglia verde per valuta (cadenza fonte)
    "USD": 3, "EUR": 3, "GBP": 3, "JPY": 3, "CHF": 3, "CAD": 3,
    "AUD": 9,   # RBA F2 settimanale
    "NZD": 9,   # RBNZ B2
}


def label(currency, current_as_of, as_of, status=""):
    observed = date.fromisoformat(current_as_of)
    age = (as_of - observed).days
    green = CADENCE_DAYS.get(currency, 3)
    if age <= green:
        verdict = "in cadenza"
    elif age <= green + 7:
        verdict = "ritardo tollerato"
    else:
        verdict = "ritardo vero"
    return {"currency": currency, "as_of": current_as_of,
            "age_days": age, "verdict": verdict, "status": status}


def labels_from_audit(audit, as_of):
    rates = audit.get("rates", {})
    return [label(ccy, data["current_as_of"], as_of,
                  data.get("status", ""))
            for ccy, data in sorted(rates.items())
            if data.get("current_as_of")]


def ois_labels(readiness):
    out = []
    for ccy, data in sorted(readiness.get("currencies", {}).items()):
        status = data.get("status", "N.V.")
        if status == "WITHHELD":
            text = "OIS ufficiale non disponibile (diritti/accesso)"
        elif status == "GREEN_ESTIMATED":
            text = "solo stima dichiarata, non pricing ufficiale"
        else:
            text = status
        out.append({"currency": ccy, "ois_status": status,
                    "ois_label": text,
                    "operational_as_of": data.get("operational_as_of")})
    return out


def render_markdown(rate_labels, ois, as_of):
    ois_by_ccy = {item["currency"]: item for item in ois}
    lines = [f"# Tassi & pricing — etichette di eta' al {as_of}",
             "",
             "| Valuta | Tassi 2Y/10Y al | Eta' | Giudizio | OIS breve |",
             "|---|---|---|---|---|"]
    for item in rate_labels:
        ois_item = ois_by_ccy.get(item["currency"], {})
        lines.append(
            f"| {item['currency']} | {item['as_of']} | "
            f"{item['age_days']} giorni | {item['verdict']} | "
            f"{ois_item.get('ois_label', 'N.V.')} |")
    lines.append("")
    lines.append("Regola: un confronto tra valute e' valido solo "
                 "dichiarando le date; OIS withheld o stimato non "
                 "entra nel giudizio come pricing ufficiale.")
    return "\n".join(lines) + "\n"
