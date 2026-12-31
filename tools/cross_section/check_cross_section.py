"""Contratto sezione Cross-Asset: controllo deterministico, sola lettura.

Formalizzato 31/12/2026. Verifica moduli append/narrativa presenti,
lock checkpoint, chiusure su finestra comune con date dichiarate,
narrativa coerente coi segni (credito stretto solo con spread in
calo, recupero AUD solo con AUD/JPY positivo, regime relief/stress
solo con i tre segni allineati), colore = segno, non giudizio.

Esito: CROSS_SECTION=OK|BLOCCATO:<motivo> + righe per serie.
Snapshot opzionale:
{"window":{"start":"2026-12-22","end":"2026-12-30","declared":true},
 "rows":{"SP500":{"date":"2026-12-30","five":1.2,"color":"green"},
         "HY_OAS":{"date":"2026-12-30","five":-8.0,"color":"red"},
         "AUDJPY":{"date":"2026-12-30","five":0.6}},
 "claims":["credit_tight","aud_recovery","relief"],
 "narrative":"credito stretto e recupero AUD"}
"""
import argparse, json, sys
from datetime import date
from pathlib import Path

MODULES=("tools/cross_asset_append.py","tools/visual28_cross_narrative_v1.py")
SIGN_COLOR={1:"green",-1:"red",0:"grey"}

def _sign(x):
    return 1 if x>0 else -1 if x<0 else 0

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
    rows=snap.get("rows") or {}
    window=snap.get("window") or {}
    end=window.get("end")
    if rows and not end:
        problems.append("finestra comune non dichiarata")
    for key,row in sorted(rows.items()):
        d=row.get("date"); five=row.get("five")
        if not d: problems.append(f"{key} senza data chiusura")
        elif date.fromisoformat(d)>as_of: problems.append(f"{key} chiusura futura {d}")
        elif end and d!=end and not row.get("declared_mixed_date"):
            problems.append(f"{key} data {d} diversa da fine finestra {end} non dichiarata")
        if five is None: problems.append(f"{key} senza variazione finestra")
        elif row.get("color") and row["color"]!=SIGN_COLOR[_sign(five)]:
            problems.append(f"{key} colore {row['color']} non segue segno {five}")
        lines.append(f"{key} chiusura={d} finestra={five}")
    def five(key):
        r=rows.get(key) or {}; return r.get("five")
    claims=set(snap.get("claims") or [])
    text=(snap.get("narrative") or "").lower()
    if "credit_tight" in claims or "credito stretto" in text or "spread in calo" in text:
        hy=five("HY_OAS")
        if hy is None or hy>=0:
            problems.append(f"narrativa credito stretto con HY finestra {hy}")
    if "credit_widening" in claims or "spread in allargamento" in text:
        hy=five("HY_OAS")
        if hy is None or hy<=0:
            problems.append(f"narrativa spread in allargamento con HY finestra {hy}")
    if "aud_recovery" in claims or "recupero aud" in text or "aud in recupero" in text:
        aud=five("AUDJPY")
        if aud is None or aud<=0:
            problems.append(f"narrativa recupero AUD con AUD/JPY finestra {aud}")
    if "aud_weakness" in claims or "aud debole" in text:
        aud=five("AUDJPY")
        if aud is None or aud>=0:
            problems.append(f"narrativa AUD debole con AUD/JPY finestra {aud}")
    sp,vix,hy=five("SP500"),five("VIX"),five("HY_OAS")
    if "relief" in claims and not (sp is not None and vix is not None and hy is not None
                                   and sp>0 and vix<0 and hy<0):
        problems.append(f"regime relief senza tre segni allineati sp={sp} vix={vix} hy={hy}")
    if "stress" in claims and not (sp is not None and vix is not None and hy is not None
                                   and sp<0 and vix>0 and hy>0):
        problems.append(f"regime stress senza tre segni allineati sp={sp} vix={vix} hy={hy}")
    return problems, lines, lock

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",default=".")
    ap.add_argument("--as-of",default=date.today().isoformat()); ap.add_argument("--snapshot")
    a=ap.parse_args(); snap=None
    if a.snapshot: snap=json.loads(Path(a.snapshot).read_text())
    problems,lines,lock=check(Path(a.root),date.fromisoformat(a.as_of),snap)
    for l in lines: print(l)
    if problems:
        print("CROSS_SECTION=BLOCCATO:"+"; ".join(problems)); return 1
    print(f"CROSS_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0
if __name__=="__main__": sys.exit(main())
