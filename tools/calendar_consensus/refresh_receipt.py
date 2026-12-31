"""Rinfresco ricevuta consensi calendario dal feed settimanale FairEconomy.

Prima sezione automazione GitHub (Roberto, 31/12/2026): gira in
GitHub Actions ogni pomeriggio feriale prima dell'acquisizione,
scarica il feed settimanale, estrae i consensi con il matcher
esistente e aggiorna tools/visual28_calendar_consensus_v1.json con
as-of reale (data di lettura, Europe/Rome). Consenso solo dove il
feed riporta una previsione non vuota e il match supera la soglia;
altrove nessuna voce in ricevuta = N.V. dichiarato in pagina.
Fonte secondaria dichiarata, mai promossa a ufficiale.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.calendar_consensus.match_consensus import match
from tools.visual28_calendar_consensus_v1 import TITLES

FEED_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
SOURCE = "ForexFactory/FairEconomy (fonte secondaria dichiarata)"
ROME = ZoneInfo("Europe/Rome")
ENGLISH_TITLES = sorted({v[0] for v in TITLES.values()})


def download(url=FEED_URL):
    req = Request(url, headers={"User-Agent": "FXQuantResearch calendar consensus refresh/1.0"})
    with urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise ValueError(f"Feed HTTP {response.status}")
        raw = response.read(4000001)
    if not raw or len(raw) > 4000000:
        raise ValueError("Feed size invalid")
    return json.loads(raw)


def build_receipt(feed, today):
    """Ricevuta dai soli eventi feed con forecast e match verificato."""
    if not isinstance(feed, list) or not feed:
        raise ValueError("Feed vuoto o non lista")
    best = {}
    ambiguous = set()
    for event in feed:
        if not (event.get("forecast") or "").strip():
            continue  # nessun consenso nel feed: mai zero inventato
        when = dt.datetime.fromisoformat(event["date"])
        rome_date = when.astimezone(ROME).date().isoformat()
        if rome_date < today:
            continue
        # Titolo inglese del sito che il matcher abbina a questo
        # evento feed con punteggio migliore sopra soglia.
        winner = None
        for title in ENGLISH_TITLES:
            official = {"ccy": event.get("country"),
                        "date": when.date().isoformat(), "title": title}
            for cand in match(official, [event]):
                if winner is None or cand["score"] > winner[1]["score"]:
                    winner = (title, cand)
        if winner is None:
            continue
        title, cand = winner
        key = "|".join((rome_date, event["country"], title))
        hit = {"consensus": cand["forecast"], "previous": cand["previous"],
               "feed_title": cand["feed_title"], "_score": cand["score"]}
        if key in best and best[key]["_score"] == hit["_score"] \
                and best[key]["consensus"] != hit["consensus"]:
            ambiguous.add(key)  # due consensi pari merito: meglio N.V.
        elif key not in best or hit["_score"] > best[key]["_score"]:
            best[key] = hit
    matched = {k: {f: v[f] for f in ("consensus", "previous", "feed_title")}
               for k, v in sorted(best.items()) if k not in ambiguous}
    dates = sorted(e["date"] for e in feed if e.get("date"))
    return {"schema": 1, "as_of": today, "source": SOURCE,
            "feed_window": [dates[0], dates[-1]], "matched": matched}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed-file", help="feed JSON locale (test); default download")
    ap.add_argument("--out", default="tools/visual28_calendar_consensus_v1.json")
    ap.add_argument("--today", help="override data lettura YYYY-MM-DD (test)")
    args = ap.parse_args()
    today = args.today or dt.datetime.now(ROME).date().isoformat()
    feed = json.loads(Path(args.feed_file).read_text()) if args.feed_file else download()
    receipt = build_receipt(feed, today)
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n")
    print(f"as_of={today} matched={len(receipt['matched'])} "
          f"window={receipt['feed_window'][0]}..{receipt['feed_window'][1]}")
    for key, hit in receipt["matched"].items():
        print(key, hit["consensus"], "prev", hit["previous"])


if __name__ == "__main__":
    main()
