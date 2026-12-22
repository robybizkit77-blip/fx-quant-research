# Semaforo di freschezza — passo 1

Prototipo nato dall'audit del 22/12/2026. Obiettivo: rendere
visibile perché il sito è fermo, famiglia per famiglia, giudicando
ogni serie rispetto alla sua cadenza e non alla data di oggi.

- `freshness_contract.json` — contratto per famiglia: cadenza,
  ultima osservazione, soglie verde/giallo, fonte. Le osservazioni
  seed vengono dall'audit in sola lettura del 22/12/2026 e vanno
  sostituite da letture automatiche dei metadati esistenti
  (upstream `live_data/sections/`, checkpoint, edizione editoriale).
- `check_freshness.py` — report markdown con stato per famiglia e
  lista delle famiglie che richiedono una decisione. Exit code 0:
  è un report, non un gate. Il gate si decide dopo il parallelo.
- `collect_observations.py` — legge le ultime osservazioni dai
  metadati upstream esistenti (`live_data/sections/`: fixing BCE,
  COT, audit tassi per valuta, readiness OIS, consensi) e aggiorna
  il contratto dichiarando le variazioni; famiglie senza lettura
  automatica restano seed e vengono elencate.
- Test: `validation/test_freshness.py`,
  `validation/test_collect_observations.py`.

Stati: verde in cadenza, giallo ritardo tollerato, rosso ritardo
vero, bloccato per diritti (OIS breve withheld), rotto matching
(consensi calendario a zero). Nessuna serie viene promossa o
pubblicata da questo strumento: osserva e dichiara.
