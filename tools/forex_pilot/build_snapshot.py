"""Pilota Forex: snapshot fixing BCE 28 coppie + narrativa.

Primo pezzo del pilota in parallelo (passo 2): snapshot datato e
separato dal monolite Visual 28, costruito dalle righe fixing BCE
(formato ECB_G8_PRICE_HISTORY upstream: righe con Date e tassi per
1 EUR), incroci G8 calcolati in modo deterministico e narrativa
generata fuori dal monolite, condizionata alla freschezza.

Regole di narrativa (dalle regole esistenti del sito):
- confronto giornaliero solo se il fixing ha al massimo 4 giorni;
- se il fixing e' piu' vecchio, la narrativa dichiara la data e
  non finge un movimento di oggi;
- i numeri stanno in tabella, la prosa dice il giudizio;
- nessuna causa inventata: descrive chi si e' mosso, non perche'.

Uso:
    python3 build_snapshot.py --history ECB_G8_PRICE_HISTORY.json
        [--as-of YYYY-MM-DD] [--out-dir .]

Scrive forex_snapshot.json e forex_preview.html nella out-dir.
Non pubblica nulla: anteprima da confrontare col sito in parallelo.
"""

import argparse
import html
import json
import sys
from datetime import date
from pathlib import Path

CURRENCIES = ["EUR", "USD", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]
# Orientamenti convenzionali delle 28 coppie G8.
PAIRS = [("EUR", "USD"), ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"),
         ("EUR", "CAD"), ("EUR", "AUD"), ("EUR", "NZD"), ("GBP", "USD"),
         ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"), ("AUD", "USD"),
         ("NZD", "USD"), ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "CAD"),
         ("GBP", "AUD"), ("GBP", "NZD"), ("CHF", "JPY"), ("CAD", "JPY"),
         ("AUD", "JPY"), ("NZD", "JPY"), ("AUD", "CHF"), ("NZD", "CHF"),
         ("CAD", "CHF"), ("AUD", "CAD"), ("NZD", "CAD"), ("AUD", "NZD")]
NAMES = {"EUR": "euro", "USD": "dollaro", "GBP": "sterlina",
         "JPY": "yen", "CHF": "franco svizzero", "CAD": "dollaro canadese",
         "AUD": "dollaro australiano", "NZD": "dollaro neozelandese"}


def load_rows(history):
    rows = history["rows"] if isinstance(history, dict) else history
    cleaned = []
    for row in rows:
        if all(c in row for c in CURRENCIES) and row.get("Date"):
            cleaned.append(row)
    cleaned.sort(key=lambda r: r["Date"])
    return cleaned


def cross(row, base, quote):
    """Unita' di quote per 1 base, dai fixing per 1 EUR."""
    return row[quote] / row[base]


def pct(new, old):
    return (new / old - 1.0) * 100.0


def build_snapshot(rows, as_of):
    if len(rows) < 6:
        raise ValueError("Servono almeno 6 fixing per 1g e 5g.")
    latest, prev, week = rows[-1], rows[-2], rows[-6]
    pairs = []
    for base, quote in PAIRS:
        rate = cross(latest, base, quote)
        pairs.append({
            "pair": f"{base}/{quote}",
            "rate": rate,
            "change_1d_pct": pct(rate, cross(prev, base, quote)),
            "change_5d_pct": pct(rate, cross(week, base, quote)),
        })
    # Forza relativa: variazione media vs le altre 7 valute (1g e 5g).
    strength = {}
    for ccy in CURRENCIES:
        moves_1d, moves_5d = [], []
        for other in CURRENCIES:
            if other == ccy:
                continue
            moves_1d.append(pct(cross(latest, ccy, other),
                                cross(prev, ccy, other)))
            moves_5d.append(pct(cross(latest, ccy, other),
                                cross(week, ccy, other)))
        strength[ccy] = {
            "avg_1d_pct": sum(moves_1d) / len(moves_1d),
            "avg_5d_pct": sum(moves_5d) / len(moves_5d),
        }
    ranking = sorted(CURRENCIES,
                     key=lambda c: strength[c]["avg_1d_pct"], reverse=True)
    fixing_date = date.fromisoformat(latest["Date"])
    return {
        "schema": "FXQ_FOREX_PILOT_SNAPSHOT_V1",
        "source": "ECB reference rates (fixing), incroci calcolati",
        "fixing_date": latest["Date"],
        "previous_fixing_date": prev["Date"],
        "week_ago_fixing_date": week["Date"],
        "as_of": as_of.isoformat(),
        "fixing_age_days": (as_of - fixing_date).days,
        "pairs": pairs,
        "strength": strength,
        "ranking_1d": ranking,
    }


def narrative(snapshot):
    age = snapshot["fixing_age_days"]
    fixing = snapshot["fixing_date"]
    if age > 4:
        return [
            f"Il fixing piu' recente e' del {fixing}, troppo vecchio "
            "per leggere un movimento di oggi: la tabella resta una "
            "fotografia datata, senza giudizio giornaliero.",
        ]
    ranking = snapshot["ranking_1d"]
    strength = snapshot["strength"]
    strongest, weakest = ranking[0], ranking[-1]
    lines = []
    if abs(strength[strongest]["avg_1d_pct"]) < 0.05 and \
            abs(strength[weakest]["avg_1d_pct"]) < 0.05:
        lines.append(
            f"Fixing del {fixing}: giornata quasi ferma sul G8, "
            "nessuna valuta si stacca dalle altre in modo leggibile.")
    else:
        lines.append(
            f"Fixing del {fixing}: la valuta piu' forte della giornata "
            f"e' {NAMES[strongest]} ({strongest}), la piu' debole "
            f"{NAMES[weakest]} ({weakest}). Il movimento va letto "
            "contro tutte le altre valute, non solo contro il dollaro: "
            "e' la differenza tra una storia di coppia e una storia "
            "di valuta.")
    week_ranking = sorted(
        CURRENCIES, key=lambda c: strength[c]["avg_5d_pct"], reverse=True)
    lines.append(
        f"Sulla settimana il quadro e' guidato da {NAMES[week_ranking[0]]} "
        f"({week_ranking[0]}) in testa e {NAMES[week_ranking[-1]]} "
        f"({week_ranking[-1]}) in coda: se la classifica giornaliera "
        "conferma quella settimanale, il movimento ha continuita'; "
        "se la contraddice, puo' essere solo una pausa.")
    lines.append(
        "Questo e' il dato di fixing, non una spiegazione: la causa "
        "va cercata in tassi, dati e posizionamento prima di "
        "trasformarlo in una tesi.")
    return lines


def render_html(snapshot):
    lines = narrative(snapshot)
    rows = "\n".join(
        "<tr><td>{pair}</td><td>{rate:.4f}</td>"
        "<td class=\"{cls1}\">{c1:+.2f}%</td>"
        "<td class=\"{cls5}\">{c5:+.2f}%</td></tr>".format(
            pair=p["pair"], rate=p["rate"],
            c1=p["change_1d_pct"], c5=p["change_5d_pct"],
            cls1="pos" if p["change_1d_pct"] > 0 else
                 "neg" if p["change_1d_pct"] < 0 else "flat",
            cls5="pos" if p["change_5d_pct"] > 0 else
                 "neg" if p["change_5d_pct"] < 0 else "flat")
        for p in snapshot["pairs"])
    ranking = " · ".join(snapshot["ranking_1d"])
    paragraphs = "\n".join(f"<p>{html.escape(line)}</p>" for line in lines)
    return f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pilota Forex — fixing BCE {snapshot['fixing_date']}</title>
<style>
body{{background:#0d1117;color:#e6edf3;font-family:system-ui,sans-serif;
margin:0;padding:20px;line-height:1.55}}
main{{max-width:860px;margin:0 auto}}
h1{{font-size:1.4rem}} .meta{{color:#8b949e;font-size:.9rem}}
.card{{background:#161b22;border:1px solid #30363d;border-radius:12px;
padding:16px 20px;margin:16px 0}}
table{{width:100%;border-collapse:collapse;font-size:.95rem}}
th,td{{text-align:right;padding:6px 8px;border-bottom:1px solid #21262d}}
th:first-child,td:first-child{{text-align:left}}
.pos{{color:#3fb950}} .neg{{color:#f85149}} .flat{{color:#8b949e}}
.scroll{{overflow-x:auto}}
</style></head><body><main>
<h1>Pilota Forex — 28 coppie da fixing BCE</h1>
<p class="meta">Fixing {snapshot['fixing_date']} · confronto
{snapshot['previous_fixing_date']} e settimana
{snapshot['week_ago_fixing_date']} · fonte: ECB reference rates,
incroci calcolati · anteprima in parallelo, non pubblicata sul sito</p>
<div class="card"><p><strong>Forza relativa giornaliera:</strong>
{ranking}</p>{paragraphs}</div>
<div class="card scroll"><table>
<tr><th>Coppia</th><th>Fixing</th><th>1 giorno</th><th>5 giorni</th></tr>
{rows}
</table></div>
</main></body></html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", required=True)
    parser.add_argument("--as-of", default=None)
    parser.add_argument("--out-dir", default=".")
    args = parser.parse_args(argv)
    history = json.loads(Path(args.history).read_text(encoding="utf-8"))
    rows = load_rows(history)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    snapshot = build_snapshot(rows, as_of)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "forex_snapshot.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (out / "forex_preview.html").write_text(
        render_html(snapshot), encoding="utf-8")
    print(f"Snapshot fixing {snapshot['fixing_date']}, "
          f"{len(snapshot['pairs'])} coppie, "
          f"classifica 1g: {' > '.join(snapshot['ranking_1d'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
