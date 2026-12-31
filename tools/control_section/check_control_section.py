"""Contratto Control Room/desk: controllo deterministico, sola lettura.
Generata dalle sezioni, non riscritta; edizione desk Muse feriale,
voce analista, niente modello a pagamento (Roberto 31/12/2026).
Esito CONTROL_SECTION=OK|BLOCCATO:<motivo>.
Snapshot opzionale:
{"edition":{"as_of":"2026-12-31","archive_as_of":"2026-12-31",
  "declared_stale":false,"title":"...","hashes":{"snapshot":"h","pricing":"h",
  "curve":"h","cot":"h","calendar":"h"}},
 "proofs":[{"section":"forex","as_of":"2026-12-31","text":"..."}],
 "sections":[{"name":"forex","as_of":"2026-12-31","semaphore":"verde"}],
 "duplicates":[]}
"""
import argparse, json, sys
from datetime import date
from pathlib import Path
MODULES=("tools/visual28_editorial_edition_v1.json",)
HASHES=("snapshot","pricing","curve","cot","calendar")
def check(root,as_of,snapshot=None):
    problems,lines=[],[]
    for rel in MODULES:
        if not (root/rel).exists(): problems.append(f"modulo assente {rel}")
    lock={}
    lp=root/"validation/visual28_checkpoint_lock_v1.json"
    if not lp.exists(): problems.append("lock checkpoint assente")
    else:
        lock=json.loads(lp.read_text())
        for k in ("run","release_tag","html_sha256"):
            if not lock.get(k): problems.append(f"lock senza {k}")
    snap=snapshot or {}
    # edizione reale dal repo se snapshot non fornito
    ed=snap.get("edition")
    if ed is None and (root/MODULES[0]).exists():
        raw=json.loads((root/MODULES[0]).read_text())
        ed={"as_of":raw.get("as_of"),"archive_as_of":raw.get("as_of"),
            "declared_stale":False,
            "title":(raw.get("scope",{}).get("control",{}) or {}).get("title"),
            "hashes":{k:raw.get(f"{k}_sha256") or raw.get("snapshot_sha256") for k in HASHES}}
    if ed:
        if not ed.get("title"): problems.append("titolo edizione assente")
        d=ed.get("as_of"); arch=ed.get("archive_as_of")
        if not d: problems.append("edizione senza data")
        else:
            age=(as_of-date.fromisoformat(d)).days
            if age<0: problems.append(f"edizione data futura {d}")
            if arch and d<arch and not ed.get("declared_stale"):
                problems.append(f"edizione vecchia {d} vs archivio {arch} non dichiarata storica")
            if age>4 and not ed.get("declared_stale"):
                problems.append(f"edizione {d} vecchia {age}g non dichiarata")
        for k in HASHES:
            if not (ed.get("hashes") or {}).get(k): problems.append(f"edizione senza hash {k}")
        lines.append(f"edizione as_of={d} archivio={arch} titolo={ed.get('title')}")
    for p in snap.get("proofs") or []:
        if not p.get("section"): problems.append("prova senza sezione origine")
        if not p.get("as_of"): problems.append(f"prova {p.get('section','?')} senza data")
        lines.append(f"prova sezione={p.get('section')} as_of={p.get('as_of')}")
    for s in snap.get("sections") or []:
        if not s.get("as_of"): problems.append(f"sezione {s.get('name','?')} senza data indice")
        if s.get("semaphore") not in ("verde","giallo","rosso","bloccato"):
            problems.append(f"sezione {s.get('name','?')} semaforo non dichiarato")
        lines.append(f"indice sezione={s.get('name')} as_of={s.get('as_of')} semaforo={s.get('semaphore')}")
    for dup in snap.get("duplicates") or []:
        problems.append(f"duplicazione Control Room/sezione: {dup}")
    return problems,lines,lock
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",default=".")
    ap.add_argument("--as-of",default=date.today().isoformat()); ap.add_argument("--snapshot")
    a=ap.parse_args(); snap=json.loads(Path(a.snapshot).read_text()) if a.snapshot else None
    problems,lines,lock=check(Path(a.root),date.fromisoformat(a.as_of),snap)
    for l in lines: print(l)
    if problems:
        print("CONTROL_SECTION=BLOCCATO:"+"; ".join(problems)); return 1
    print(f"CONTROL_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0
if __name__=="__main__": sys.exit(main())
