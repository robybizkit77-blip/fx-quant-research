# Pilota Forex — fixing BCE 28 coppie

Passo 2 del piano dall'audit 22/12/2026: snapshot datato separato
dal monolite Visual 28, incroci G8 deterministici dai fixing BCE
(ufficiali, gratuiti, quotidiani) e narrativa generata fuori dal
monolite, condizionata alla freschezza (confronto giornaliero solo
se il fixing ha al massimo 4 giorni; altrimenti fotografia datata
senza giudizio).

- `build_snapshot.py` — da `ECB_G8_PRICE_HISTORY.json` upstream (o
  righe equivalenti) produce `forex_snapshot.json` (28 coppie con
  orientamenti convenzionali, variazioni 1g/5g, forza relativa e
  classifica) e `forex_preview.html` (anteprima Dark Desk).
- `ecb_fixing_seed_2026-12-21.json` — seed di verifica dai fixing
  BCE ufficiali 14–21/12/2026.
- Test: `validation/test_forex_pilot.py` (incroci, 28 coppie,
  giornata ferma, fixing vecchio senza giudizio, valuta forte).

Parallelo: l'anteprima si confronta col sito pubblicato per 5
giorni feriali prima di qualsiasi collegamento. Nessuna
pubblicazione, nessuna modifica a main senza decisione del
proprietario.
