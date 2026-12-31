"""Contratto sezione Macro G8 + lente settori: controllo deterministico, sola lettura.

Formalizzato 31/12/2026. Cadenza mensile/trimestrale dichiarata per serie,
data di riferimento distinta da data di pubblicazione, definizioni
comparabili dichiarate prima di confronti tra paesi, paesi non valutabili
(USD/CHF noti) dichiarati tali e mai giudicati, slot lente settori senza
fonte inventariata = N.V. dichiarato, mai riempito a intuito.

Esito: MACRO_SECTION=OK|BLOCCATO:<motivo> + righe per paese/serie.
Snapshot opzionale:
{"countries":{"EUR":{"status":"valutabile","series":[
   {"name":"core_cpi","cadence":"monthly","reference":"2026-11",
    "published":"2026-12-17","definition":"HICP core y/y","comparable":true}]},
  "USD":{"status":"non_valutabile","declared":true}},
 "lens_slots":[{"sector":"immobiliare","country":"USD","role":"leading",
   "source_status":"da_inventariare","value":null}]}
"""
import argparse, json, sys
from datetime import date
from pathlib import Path

MODULES=("tools/visual28_auto_macro_v1.py","tools/visual28_macro_narrative_v1.py",
         "tools/sector_lens/sector_lens.json")
CADENCES={"monthly":75,"quarterly":150}  # giorni max da pubblicazione (cadenza+grazia)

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
    for ccy,info in sorted((snap.get("countries") or {}).items()):
        status=info.get("status")
        if status=="non_valutabile":
            if not info.get("declared"):
                problems.append(f"{ccy} non valutabile non dichiarato")
            if info.get("judgment"):
                problems.append(f"{ccy} non valutabile ma con giudizio")
            lines.append(f"{ccy} non_valutabile dichiarato={bool(info.get('declared'))}")
            continue
        for s in info.get("series") or []:
            name=s.get("name","?"); cad=s.get("cadence")
            if cad not in CADENCES:
                problems.append(f"{ccy}/{name} cadenza non dichiarata {cad}")
            if not s.get("reference"):
                problems.append(f"{ccy}/{name} senza data riferimento")
            pub=s.get("published")
            if not pub:
                problems.append(f"{ccy}/{name} senza data pubblicazione")
            else:
                age=(as_of-date.fromisoformat(pub)).days
                if age<0: problems.append(f"{ccy}/{name} pubblicazione futura {pub}")
                elif cad in CADENCES and age>CADENCES[cad] and not s.get("declared_stale"):
                    problems.append(f"{ccy}/{name} oltre cadenza {cad}: pubblicato {pub} ({age}g) non dichiarato")
            if s.get("compared") and not s.get("comparable"):
                problems.append(f"{ccy}/{name} confrontata tra paesi senza definizione comparabile dichiarata")
            if s.get("compared") and not s.get("definition"):
                problems.append(f"{ccy}/{name} confrontata senza definizione")
            lines.append(f"{ccy}/{name} rif={s.get('reference')} pub={pub} cad={cad}")
    for slot in snap.get("lens_slots") or []:
        label=f"{slot.get('country')}/{slot.get('sector')}/{slot.get('role')}"
        if slot.get("value") is not None and slot.get("source_status")!="inventariata":
            problems.append(f"slot lente {label} con valore ma fonte non inventariata")
        if slot.get("value") is None and slot.get("source_status") not in ("da_inventariare","nv_dichiarato"):
            problems.append(f"slot lente {label} vuoto senza stato fonte dichiarato")
        lines.append(f"lente {label} fonte={slot.get('source_status')}")
    return problems, lines, lock

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",default=".")
    ap.add_argument("--as-of",default=date.today().isoformat()); ap.add_argument("--snapshot")
    a=ap.parse_args(); snap=None
    if a.snapshot: snap=json.loads(Path(a.snapshot).read_text())
    problems,lines,lock=check(Path(a.root),date.fromisoformat(a.as_of),snap)
    for l in lines: print(l)
    if problems:
        print("MACRO_SECTION=BLOCCATO:"+"; ".join(problems)); return 1
    print(f"MACRO_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0
if __name__=="__main__": sys.exit(main())
