"""Bozza edizione desk semi-automatica (passo 3).

Problema dall'audit 22/12/2026: il giudizio del desk e' un'edizione
editoriale congelata, riscritta a mano a ogni archivio e validata
contro gli hash dello snapshot. Se nessuno la riscrive, il sito
mostra dati nuovi con un giudizio vecchio, o resta fermo.

Questo generatore produce una BOZZA dai soli dati ammessi
(semaforo di freschezza, snapshot Forex pilota, candidati consenso
calendario), con hash degli input per la validazione successiva.
La bozza non si pubblica da sola: Roberto approva o corregge il
giudizio, poi si valida e si pubblica. Mai riscrittura silenziosa
delle sezioni vecchie.

Regole editoriali (standard Roberto):
- giudizio prima, meccanismo in italiano semplice, numeri in
  tabella, conseguenza e test di conferma/invalidazione;
- famiglie rosse/bloccate dichiarate come limite, mai usate come
  prova fresca;
- nessuna causa inventata, nessuna probabilita' inventata;
- Thesis Strength separata da Trade Attractiveness, lasciate da
  compilare all'approvazione umana.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path


def input_hash(payloads):
    digest = hashlib.sha256()
    for payload in payloads:
        digest.update(json.dumps(payload, sort_keys=True,
                                 ensure_ascii=False).encode("utf-8"))
    return digest.hexdigest()


def attention_families(contract):
    labels = []
    for family in contract.get("families", []):
        if family.get("status_override") in ("blocked_rights",
                                             "broken_matching"):
            labels.append(family["label"])
    return labels


def draft(contract, snapshot, calendar_events=None):
    calendar_events = calendar_events or []
    fixing = snapshot.get("fixing_date", "N.V.")
    ranking = snapshot.get("ranking_1d", [])
    attention = attention_families(contract)
    lines = []
    lines.append(f"# Bozza edizione desk — fixing {fixing}")
    lines.append("")
    lines.append("> BOZZA da approvare. Generata dai dati ammessi; "
                 "non pubblicata, non validata contro lo snapshot.")
    lines.append("")
    lines.append("## Il giudizio in una frase")
    lines.append("")
    if len(ranking) >= 2:
        lines.append(
            f"Sul fixing del {fixing} la classifica di forza vede "
            f"{ranking[0]} in testa e {ranking[-1]} in coda: il "
            "desk legge il movimento come storia di valute, non di "
            "singola coppia, e aspetta conferma da tassi e dati "
            "prima di trasformarlo in tesi.")
    else:
        lines.append("Dati Forex insufficienti per un giudizio: "
                     "bozza limitata alla dichiarazione dei limiti.")
    lines.append("")
    lines.append("## Cosa e' cambiato")
    lines.append("")
    lines.append(f"- Classifica giornaliera: "
                 f"{' > '.join(ranking) if ranking else 'N.V.'}")
    lines.append(f"- Fixing usato: {fixing} "
                 f"(eta' {snapshot.get('fixing_age_days', 'N.V.')} giorni)")
    upcoming = [e for e in calendar_events
                if e.get("consensus_candidates")]
    if upcoming:
        lines.append("- Prossimi rilasci con consenso secondario:")
        for event in upcoming[:5]:
            candidates = "; ".join(
                f"{c['feed_title']} atteso {c['forecast']}"
                for c in event["consensus_candidates"])
            lines.append(f"  - {event.get('date')} {event.get('ccy')} "
                         f"{event.get('title')}: {candidates}")
    lines.append("")
    lines.append("## Limiti dichiarati")
    lines.append("")
    if attention:
        for label in attention:
            lines.append(f"- {label}: non usato come prova fresca.")
    else:
        lines.append("- Nessuna famiglia bloccata nel semaforo.")
    lines.append("")
    lines.append("## Test di conferma / invalidazione")
    lines.append("")
    lines.append("- Conferma: la classifica di forza persiste al "
                 "prossimo fixing e i tassi si muovono nella stessa "
                 "direzione.")
    lines.append("- Invalidazione: la classifica si ribalta senza "
                 "un catalizzatore macro, o i rilasci con consenso "
                 "sorprendono in direzione opposta.")
    lines.append("")
    lines.append("## Da compilare all'approvazione")
    lines.append("")
    lines.append("- Thesis Strength: ___ / Trade Attractiveness: ___")
    lines.append("- Giudizio approvato o corretto da Roberto: ___")
    lines.append("")
    digest = input_hash([contract, snapshot, calendar_events])
    lines.append(f"Hash input: `{digest}`")
    return "\n".join(lines) + "\n", digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--calendar", default=None)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    contract = json.loads(Path(args.contract).read_text(encoding="utf-8"))
    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    calendar = []
    if args.calendar:
        calendar = json.loads(
            Path(args.calendar).read_text(encoding="utf-8"))
    text, digest = draft(contract, snapshot, calendar)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"Bozza scritta in {args.out}, hash input {digest[:12]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
