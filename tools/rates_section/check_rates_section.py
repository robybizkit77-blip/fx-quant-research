"""Contratto sezione Tassi & pricing: controllo deterministico, sola lettura.

Formalizzato 31/12/2026. Verifica: moduli etichette/narrativa presenti,
eta' per valuta rispetto a cadenza fonte, pausa BoE etichettata (non
rosso) fino a ripresa, buchi NZD/CHF dichiarati finche' non chiusi,
OIS withheld/stimato mai presentato come ufficiale.
Esito: RATES_SECTION=OK|BLOCCATO:<motivo> + righe eta' per valuta.
Uso: python3 tools/rates_section/check_rates_section.py [--root .]
     [--as-of YYYY-MM-DD] [--snapshot rates.json]
Snapshot opzionale: {"rates":{"USD":"2026-12-30",...},
                     "ois":{"CAD":"WITHHELD",...}}
"""
import argparse, json, sys
from datetime import date
from pathlib import Path

CADENCE_DAYS = {"USD":3,"EUR":3,"GBP":3,"JPY":3,"CHF":3,"CAD":3,
                "AUD":9,"NZD":3}  # RBNZ B2 giornaliera (lag 1g)
GRACE_DAYS = 7
GBP_PAUSE_UNTIL = date(2027,1,4)   # ripresa BoE, arretrato recuperato
DECLARED_HOLES = {"NZD","CHF"}     # finche' fetcher non chiusi
OIS_WITHHELD = {"CAD","CHF","NZD"}
OIS_ESTIMATED = {"EUR","USD"}

def check(root: Path, as_of: date, rates=None, ois=None):
    problems, lines = [], []
    for rel in ("tools/rates_labels/rates_labels.py",
                "tools/visual28_rates_narrative_v1.py"):
        if not (root/rel).exists():
            problems.append(f"modulo assente {rel}")
    lock_path = root/"validation/visual28_checkpoint_lock_v1.json"
    lock = {}
    if not lock_path.exists():
        problems.append("lock checkpoint assente")
    else:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        for k in ("run","release_tag","html_sha256"):
            if not lock.get(k): problems.append(f"lock senza {k}")
    for ccy, obs in sorted((rates or {}).items()):
        age = (as_of - date.fromisoformat(obs)).days
        green = CADENCE_DAYS.get(ccy,3)
        if ccy=="GBP" and as_of<=GBP_PAUSE_UNTIL and age>green:
            verdict="pausa pubblicazione BoE, ripresa 4/1/2027"
        elif age<=green: verdict="in cadenza"
        elif age<=green+GRACE_DAYS: verdict="ritardo tollerato"
        elif ccy in DECLARED_HOLES: verdict="buco dichiarato da chiudere"
        else: verdict="ritardo vero"; problems.append(f"{ccy} ritardo vero {age}g")
        lines.append(f"{ccy} as_of={obs} eta={age}g {verdict}")
    for ccy, status in sorted((ois or {}).items()):
        if ccy in OIS_WITHHELD and status!="WITHHELD":
            problems.append(f"OIS {ccy} withheld presentato come {status}")
        if ccy in OIS_ESTIMATED and status not in ("GREEN_ESTIMATED","ESTIMATED"):
            problems.append(f"OIS {ccy} stimato presentato come {status}")
        lines.append(f"OIS {ccy} {status}")
    return problems, lines, lock

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",default=".")
    ap.add_argument("--as-of",default=date.today().isoformat())
    ap.add_argument("--snapshot")
    a=ap.parse_args()
    rates=ois=None
    if a.snapshot:
        s=json.loads(Path(a.snapshot).read_text()); rates,ois=s.get("rates"),s.get("ois")
    problems,lines,lock=check(Path(a.root),date.fromisoformat(a.as_of),rates,ois)
    for l in lines: print(l)
    if problems:
        print("RATES_SECTION=BLOCCATO:"+"; ".join(problems)); return 1
    print(f"RATES_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0
if __name__=="__main__": sys.exit(main())
