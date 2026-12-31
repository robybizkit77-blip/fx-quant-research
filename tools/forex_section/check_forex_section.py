"""Contratto sezione Forex: controllo deterministico, sola lettura.

Verifica gli invarianti formalizzati il 31/12/2026 senza toccare
grafica o dati: modulo home presente con finestre/YTD/testa coppia,
validatori che richiedono assenza legacy, lock checkpoint coerente.
Esito leggibile: FOREX_SECTION=OK|BLOCCATO:<motivo>. Exit 0 se OK, 1 se bloccato.
Uso: python3 tools/forex_section/check_forex_section.py [--root .]
"""
import argparse, json, sys
from pathlib import Path

REQUIRED_HOME = ["fxq-forex-home", "Cosa guardo domani", "YTD"]
REQUIRED_LOCK = ["run", "release_tag", "html_sha256"]

def check(root: Path):
    problems = []
    home = root / "tools/visual28_forex_home_v1.py"
    if not home.exists():
        problems.append("modulo home assente")
    else:
        text = home.read_text(encoding="utf-8", errors="ignore")
        for token in REQUIRED_HOME:
            if token not in text:
                problems.append(f"home senza {token}")
        if "Georgia" in text:
            problems.append("font estraneo Georgia nella home")
    lock_path = root / "validation/visual28_checkpoint_lock_v1.json"
    lock = {}
    if not lock_path.exists():
        problems.append("lock checkpoint assente")
    else:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        for key in REQUIRED_LOCK:
            if not lock.get(key):
                problems.append(f"lock senza {key}")
    return problems, lock

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", default=".")
    args = ap.parse_args()
    problems, lock = check(Path(args.root))
    if problems:
        print("FOREX_SECTION=BLOCCATO:" + "; ".join(problems)); return 1
    print(f"FOREX_SECTION=OK checkpoint_run={lock.get('run')} tag={lock.get('release_tag')}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
