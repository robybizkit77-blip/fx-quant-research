"""Contratto sezione Liquidita e credito: controllo deterministico, sola lettura.

Formalizzato 31/12/2026. Due piani mai mescolati:
- OPERATIVA (funding): riserve, RRP/TGA, SOFR/EFFR, spread credito.
  Cadenza giornaliera/settimanale, puo sostenere il giudizio
  normale/tensione/stress solo se datata e in cadenza.
- CONTESTO (aggregati): M2 e liquidita nativa mensile lug-set 2026.
  Contesto datato, MAI segnale fresco ne prova del giudizio.
Proxy stimati dichiarati tali, mai ufficiali. Stress senza indicatori
operativi datati = bloccato.

Esito: LIQUIDITY_SECTION=OK|BLOCCATO:<motivo> + righe per indicatore.
Snapshot opzionale:
{"judgment":"normale|tensione|stress|null",
 "indicators":[{"name":"sofr","plane":"operativa","cadence":"daily",
   "as_of":"2026-12-30","quality":"ufficiale|stimato|withheld",
   "declared":true,"used_for_judgment":true},
  {"name":"m2_usd","plane":"contesto","cadence":"monthly",
   "as_of":"2026-11-30","quality":"ufficiale","declared":true,
   "used_for_judgment":false}]}
"""
import argparse, json, sys
from datetime import date
from pathlib import Path

MODULES=("tools/visual28_liquidity_narrative_v1.py",)
CADENCES={"daily":7,"weekly":14,"monthly":75}  # giorni max (cadenza+grazia)

def check(root: Path, as_of: date, snapshot=None):
    problems, lines = [], []
    for rel in MODULES:
        if not (root/rel).exists(): problems.append(f"modulo assente {rel}")
    lock_path=root/"validation/visual28_checkpoint_lock_v1.json"; lock={}
    if not lock_path.exists(): problems.append("lock checkpoint assente")
    else:
        lock=json.loads(lock_path.read_text(encoding="utf-8"))
        for k in ("run","release_tag","html_sha256"):
            if not lock.get(k): problems.append(f"lock senza {k}")
    snap=snapshot or {}
    judgment=snap.get("judgment")
    operative_fresh=0
    for ind in snap.get("indicators") or []:
        name=ind.get("name","?"); plane=ind.get("plane"); cad=ind.get("cadence")
        quality=ind.get("quality"); used=bool(ind.get("used_for_judgment"))
        if plane not in ("operativa","contesto"):
            problems.append(f"{name} piano non dichiarato {plane}")
        if cad not in CADENCES:
            problems.append(f"{name} cadenza non dichiarata {cad}")
        if quality not in ("ufficiale","stimato","withheld"):
            problems.append(f"{name} qualita non dichiarata {quality}")
        if quality in ("stimato","withheld") and not ind.get("declared"):
            problems.append(f"{name} {quality} non dichiarato")
        if quality=="withheld" and used:
            problems.append(f"{name} withheld usato per il giudizio")
        d=ind.get("as_of"); age=None
        if not d:
            problems.append(f"{name} senza data")
        else:
            age=(as_of-date.fromisoformat(d)).days
            if age<0: problems.append(f"{name} data futura {d}")
            elif cad in CADENCES and age>CADENCES[cad] and not ind.get("declared_stale"):
                problems.append(f"{name} oltre cadenza {cad}: {d} ({age}g) non dichiarato")
        if plane=="contesto" and used:
            problems.append(f"{name} contesto usato come segnale fresco per il giudizio")
        if plane=="operativa" and used and age is not None and cad in CADENCES and age<=CADENCES[cad]:
            operative_fresh+=1
        lines.append(f"{name} piano={plane} cad={cad} as_of={d} qualita={quality} giudizio={used}")
    if judgment in ("tensione","stress") and operative_fresh==0:
        problems.append(f"giudizio {judgment} senza indicatori operativi datati in cadenza")
    if judgment and judgment not in ("normale","tensione","stress"):
        problems.append(f"giudizio non ammesso {judgment}")
    return problems, lines, lock

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",default=".")
    ap.add_argument("--as-of",default=date.today().isoformat()); ap.add_argument("--snapshot")
    a=ap.parse_args(); snap=None
    if a.snapshot: snap=json.loads(Path(a.snapshot).read_text())
    problems,lines,lock=check(Path(a.root),date.fromisoformat(a.as_of),snap)
    for l in lines: print(l)
    if problems:
        print("LIQUIDITY_SECTION=BLOCCATO:"+"; ".join(problems)); return 1
    print(f"LIQUIDITY_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0
if __name__=="__main__": sys.exit(main())
