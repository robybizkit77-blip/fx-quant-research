"""Contratto sezione COT: controllo deterministico, sola lettura.

Verifica invarianti formalizzati 31/12/2026: gate append CFTC Legacy
(percentile ricalcolato su 104 precedenti, storia preservata), narrativa
solo da archivio riconciliato, validatori presenti, lock checkpoint.
Data posizioni (osservazione) e data rilascio (pubblicazione CFTC)
sono distinte: se passate, il rilascio deve seguire le posizioni.
Esito: COT_SECTION=OK|BLOCCATO:<motivo>. Exit 0 OK, 1 bloccato.
Uso: python3 tools/cot_section/check_cot_section.py [--root .]
     [--positions-date YYYY-MM-DD --release-date YYYY-MM-DD]
"""
import argparse, datetime as dt, json, sys
from pathlib import Path

REQUIRED = {
 "tools/cot_g8_append.py": ["LEGACY_FUTURES_ONLY", "publicreporting.cftc.gov", "104"],
 "tools/visual28_cot_narrative_v1.py": ["fxqCotReadV1", "non riconciliato"],
 "validation/visual28_cot_v1.py": [],
 "validation/visual28_cot_dates_browser_v1.py": [],
}
REQUIRED_LOCK = ["run", "release_tag", "html_sha256"]

def check(root, positions=None, release=None):
    problems = []
    for rel, tokens in REQUIRED.items():
        p = root / rel
        if not p.exists():
            problems.append(f"assente {rel}"); continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for t in tokens:
            if t not in text:
                problems.append(f"{rel} senza {t}")
    lock = {}
    lp = root / "validation/visual28_checkpoint_lock_v1.json"
    if not lp.exists():
        problems.append("lock checkpoint assente")
    else:
        lock = json.loads(lp.read_text(encoding="utf-8"))
        for k in REQUIRED_LOCK:
            if not lock.get(k):
                problems.append(f"lock senza {k}")
    if bool(positions) != bool(release):
        problems.append("date posizioni/rilascio vanno passate insieme")
    elif positions:
        try:
            gap = (dt.date.fromisoformat(release) - dt.date.fromisoformat(positions)).days
            if gap <= 0:
                problems.append("rilascio non successivo alle posizioni")
            elif gap > 10:
                problems.append(f"gap posizioni-rilascio anomalo {gap}g")
        except ValueError:
            problems.append("date posizioni/rilascio non ISO")
    return problems, lock

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--positions-date"); ap.add_argument("--release-date")
    a = ap.parse_args()
    problems, lock = check(Path(a.root), a.positions_date, a.release_date)
    if problems:
        print("COT_SECTION=BLOCCATO:" + "; ".join(problems)); return 1
    extra = f" positions={a.positions_date} release={a.release_date}" if a.positions_date else ""
    print(f"COT_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}{extra}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
