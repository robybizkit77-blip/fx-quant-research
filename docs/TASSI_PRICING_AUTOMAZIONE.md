# Sezione Tassi & pricing — catena automatica formalizzata (31/12/2026)

Quarta sezione dello schema unico (progetto 31/12/2026). Nessun
restyling, nessuna fonte a pagamento, validatori mai indeboliti.

## Catena attuale (verificata)
1. Acquisizione pomeridiana feriale upstream (curve ufficiali G8)
   → checkpoint verificato (31/12 run 52986652214) → Pages con gate.
2. Narrativa tassi (`tools/visual28_rates_narrative_v1.py`) dichiara
   finestra storica se tassi >7 giorni dall'archivio; etichette età
   per valuta in `tools/rates_labels/rates_labels.py` (PR #192).
3. Controllo sezione: `tools/rates_section/check_rates_section.py`,
   esito `RATES_SECTION=OK|BLOCCATO:<motivo>`, età per valuta,
   OIS etichettati; workflow feriale pronto da collocare.

## Contratto
- Freschezza per cadenza fonte, data in testa a ogni confronto;
  date diverse nello stesso giudizio solo dichiarate.
- **GBP**: pausa pubblicazione Bank of England, ultimo dato
  17/12/2026, ripresa 4/1/2027 con recupero giorni intermedi:
  etichetta pausa, non rosso tecnico. Dal 18/12 cambio fornitori
  prezzi sottostanti (LSEG/Tullett Prebon), effetto stimato
  0,5–2 pb: dichiarare se il primo dato nuovo salta, non correggere.
  Il 4/1 verificare promozione automatica.
- **OIS breve**: EUR/USD solo stima dichiarata; CAD/CHF/NZD
  withheld per diritti, etichettati, mai presentati come ufficiali.
- Nessun rendimento inventato: N.V. dichiarato dove manca fonte.

## Buchi NZD/CHF: diagnosi e proposta (31/12/2026)
- **NZD fermo 1/12/2026 — fetcher, non fonte.** RBNZ tabella B2
  (Wholesale interest rates) è giornaliera con lag di un giorno
  lavorativo: benchmark governativi 1/2/5/10 anni, chiusura 17:10
  NZFMA, file xlsx gratuito sul sito RBNZ. Pausa natalizia
  25/12/2026–4/1/2027, ripresa 5/1/2027 con dati 29–31/12.
  Proposta: fetcher B2 xlsx in Actions (2Y/10Y), parallelo 5 giorni
  contro serie attuale, poi promozione; cadenza controllo 3 giorni.
- **CHF fermo 30/9/2026 — fonte esiste, licenza da dichiarare.**
  SNB data portal, cube `rendeiduebd` (spot Confederazione
  1–10/20/30 anni, CSV gratuito senza chiave
  `data.snb.ch/api/cube/rendeiduebd/data/csv/en`); da set 2025
  spot giornalieri anche in supplementary data. Licenza SNB:
  uso non commerciale — dichiarare in pagina, decisione diritti
  di Roberto prima di promuovere a ufficiale.
  Proposta: fetcher cube SNB in parallelo, confronto overlap con
  serie attuale, promozione solo dopo ok diritti; fino ad allora
  buco dichiarato con data in testa.
- Finché non chiusi: NZD/CHF restano «buco dichiarato» nel
  controllo, fuori dal giudizio fresco, mai rosso silenzioso.

## Resta
- Collocare workflow check in `.github/workflows/` (permesso
  workflows assente alla connessione) e prima run pulita.
- Fetcher NZD B2 e CHF SNB con parallelo e decisione Roberto.
- Verifica promozione GBP 4/1/2027 ed effetto fornitori.
- Pubblicazione per sezione (oggi checkpoint tutto-o-niente).
