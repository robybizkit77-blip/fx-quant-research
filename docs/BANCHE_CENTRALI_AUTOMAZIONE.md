# Banche centrali — automazione GitHub (formalizzata 31/12/2026)

## Catena verificata
Acquisizione pomeridiana → checkpoint verificato → `visual28_checkpoint_view.py`
integra in ordine pricing panel, bank desk, bank narrative → validatori →
Pages con gate. Sito aggiornato da solo 30–31/12/2026. Nessuna pubblicazione
manuale per questa formalizzazione, nessun restyling.

## Contratto
- Fatti deterministici: decisione, voto, tasso ufficiale, prossima riunione
  da fonti ufficiali, ciascuno con data; data decisione ≠ data prossima riunione.
- Prossima riunione sempre futura rispetto all'as-of; se trascorsa o assente,
  la sezione dichiara di verificare calendario ufficiale, non interpreta pricing.
- WANT/CAN è giudizio qualitativo editoriale: non probabilità, non segnale.
- Pricing riunioni: una sola fonte di verità condivisa con Tassi & pricing
  (`fxqArchivedPricingDeskV1`); strumenti/date non omogenei dichiarati
  (OIS, futures, proxy separati), mai probabilità pulite non confrontabili,
  mai stimato/withheld presentato come ufficiale.
- Pricing storico (>5 giorni o anteriore all'ultima decisione) dichiarato
  storico, non confronto attuale.

## Controllo
`tools/cb_section/check_cb_section.py` → `CB_SECTION=OK|BLOCCATO:<motivo>`
con date decisioni/prossime riunioni per banca da snapshot opzionale.
Workflow pronto: `tools/cb_section/cb-section-check.workflow.yml`
(da collocare in `.github/workflows/cb-section-check.yml` via browser:
connessione senza permesso workflows).

## Resta
Snapshot fatti/date separato dal monolite con parallelo; de-duplica visiva
pricing riunioni Banche/Tassi dopo anteprima e sì di Roberto; pubblicazione
per sezione (oggi checkpoint tutto-o-niente).
