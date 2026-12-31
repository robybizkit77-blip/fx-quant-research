"""Contratto sezione Banche centrali: controllo deterministico, sola lettura.

Formalizzato 31/12/2026. Verifica moduli bank/pricing presenti, lock
checkpoint, date decisione/prossima riunione coerenti, pricing riunioni
non omogeneo dichiarato, nessuna probabilita' pulita da strumenti
non confrontabili.

Esito: CB_SECTION=OK|BLOCCATO:<motivo> + righe per banca.
Snapshot opzionale: {"banks":{"USD":{"last_decision":"2026-12-10",
 "next_meeting":"2027-01-27","pricing":{"kind":"FUTURES","as_of":"2026-12-30",
 "homogeneous":false,"declared_nonhomogeneous":true}}}}
"""
import argparse, json, sys
from datetime import date
from pathlib import Path

MODULES=("tools/visual28_bank_desk_v1.py","tools/visual28_bank_narrative_v1.py",
         "tools/visual28_pricing_panel_v1.py")

def check(root: Path, as_of: date, banks=None):
    problems, lines = [], []
    for rel in MODULES:
        if not (root/rel).exists(): problems.append(f"modulo assente {rel}")
    lock_path=root/"validation/visual28_checkpoint_lock_v1.json"; lock={}
    if not lock_path.exists(): problems.append("lock checkpoint assente")
    else:
        lock=json.loads(lock_path.read_text(encoding="utf-8"))
        for k in ("run","release_tag","html_sha256"):
            if not lock.get(k): problems.append(f"lock senza {k}")
    for ccy,b in sorted((banks or {}).items()):
        last=b.get("last_decision"); nxt=b.get("next_meeting")
        if last and date.fromisoformat(last)>as_of:
            problems.append(f"{ccy} decisione futura {last}")
        if not nxt: problems.append(f"{ccy} prossima riunione assente")
        elif date.fromisoformat(nxt)<=as_of:
            problems.append(f"{ccy} prossima riunione non futura {nxt}")
        elif last and date.fromisoformat(nxt)<=date.fromisoformat(last):
            problems.append(f"{ccy} prossima riunione prima decisione")
        p=b.get("pricing") or {}
        if p:
            if not p.get("kind") or not p.get("as_of"):
                problems.append(f"{ccy} pricing senza strumento/data")
            if p.get("homogeneous") is False and not p.get("declared_nonhomogeneous"):
                problems.append(f"{ccy} pricing non omogeneo non dichiarato")
            if p.get("probability") is not None and p.get("homogeneous") is not True:
                problems.append(f"{ccy} probabilita pulita da pricing non omogeneo")
            if p.get("status") in ("ESTIMATED","WITHHELD") and p.get("presented_as")=="OFFICIAL":
                problems.append(f"{ccy} pricing {p['status']} presentato ufficiale")
        lines.append(f"{ccy} decisione={last} prossima={nxt} pricing={p.get('kind')}@{p.get('as_of')}")
    return problems, lines, lock

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",default=".")
    ap.add_argument("--as-of",default=date.today().isoformat()); ap.add_argument("--snapshot")
    a=ap.parse_args(); banks=None
    if a.snapshot: banks=json.loads(Path(a.snapshot).read_text()).get("banks")
    problems,lines,lock=check(Path(a.root),date.fromisoformat(a.as_of),banks)
    for l in lines: print(l)
    if problems:
        print("CB_SECTION=BLOCCATO:"+"; ".join(problems)); return 1
    print(f"CB_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0
if __name__=="__main__": sys.exit(main())
