# Sezione COT — catena automatica formalizzata (31/12/2026)

Terza sezione dello schema unico (progetto 31/12/2026). Nessun
restyling; report COT FX/Commodities restano prodotti distinti con
standard bloccati propri, apertura «La mia lettura» giudizio.

## Catena attuale (verificata)
1. Fonte CFTC Legacy Futures Only (FX G8, Non-Commercial);
   commodities Disaggregated Managed Money nei report separati.
2. Gate append (`tools/cot_g8_append.py`): ricevuta ufficiale
   verificata (schema, hash, fonte publicreporting.cftc.gov),
   storia preservata e riconciliata riga per riga, nuove date
   sincrone G8, percentile ricalcolato dalla serie Net sulle 104
   osservazioni precedenti (mai copiato dal JSON storico, finestra
   diversa), Net/OI e z-score coerenti, fonte stale >10 giorni
   rifiutata. Nessuna rete, nessuna pubblicazione nel gate.
3. Checkpoint pomeridiano porta la sezione nel sito pubblicato;
   posizioni dichiarate 22/12/2026 al 30/12, rilascio 30/12 con
   posizioni 28/12, fotografia 30/12 pubblicata 4/1/2027.
4. Narrativa (`tools/visual28_cot_narrative_v1.py`) solo da
   archivio riconciliato: se date/variazioni non tornano, dichiara
   «non riconciliato» e non interpreta.
5. Validatori COT e date (`validation/visual28_cot_v1.py`,
   `visual28_cot_dates_browser_v1.py`) mai indeboliti.

## Contratto
- **Data posizioni ≠ data rilascio**: mercoledì posizioni lunedì,
  venerdì posizioni mercoledì, 21:30 CET; ogni edizione dichiara
  intervallo dal rilascio precedente (5g mer→lun, 2g lun→mer).
- Percentile/z-score sempre ricalcolati da Net su 104 precedenti;
  Net/OI oltre ±30% evidenza crowding, non segnale.
- Commento analista senza numeri in prosa nei report; numeri in
  tabelle/grafici. Estremo di posizionamento ≠ timing inversione.
- Controllo sezione: `tools/cot_section/check_cot_section.py`
  stampa `COT_SECTION=OK|BLOCCATO:<motivo>` con checkpoint e,
  se passate, date posizioni/rilascio distinte e coerenti.
- Workflow pronto `tools/cot_section/cot-section-check.workflow.yml`
  (mer/ven sera dopo rilascio CFTC): da collocare in
  `.github/workflows/` via browser, connessione senza permesso
  workflows; finché non è lì non è attivo.

## Resta
- Rigenerazione sezione a ogni rilascio interamente in Actions
  con parallelo su 2 rilasci (mercoledì/venerdì) prima di
  dichiarare la sezione autonoma; oggi acquisizione/checkpoint
  automatici, controllo formale appena aggiunto.
- Apertura «La mia lettura» resta giudizio (come desk), non
  template: parole da motore vietate.
- Pubblicazione per sezione (oggi checkpoint tutto-o-niente).
