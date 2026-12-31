# Sezione Forex — catena automatica formalizzata (31/12/2026)

Seconda sezione dello schema unico (progetto 31/12/2026). Nessun
restyling: forma approvata dal proprietario il 29/12/2026.

## Catena attuale (verificata)
1. Acquisizione pomeridiana feriale (`pricing-extended-acquisition-v2`):
   fixing BCE ufficiale G8 entra nel checkpoint verificato.
2. Checkpoint ruota da solo (es. 31/12/2026 run 52986652214,
   lock `validation/visual28_checkpoint_lock_v1.json`); aggiornamenti
   automatici 30 e 31/12 senza spinta manuale.
3. Home Forex (`tools/visual28_forex_home_v1.py`) legge `D.prices`
   (>365 fixing): narrativa breve + «Cosa guardo domani», grafico
   forze vs media delle altre sette (finestre 1a/6m/3m/1m/5g/giorno
   prec./YTD, hover data esatta), classifica temporale pesata
   5g/1m/3m con frecce, 28 coppie per divario con mini-grafici,
   data per blocco. Testa scheda coppia sopra il grafico esistente;
   strutture con livelli tenuti.
4. Validatori browser richiedono home presente, legacy assente,
   28 coppie, finestre inclusa YTD, fixing = ultimo `D.prices`.
   Mai indeboliti per far passare una build.
5. Pages pubblica solo con gate/checkpoint coerenti; un fermo è
   visibile nel run, non silenzioso in pagina.

## Contratto
- Fonte unica: fixing BCE; forza = vs media altre sette (non indici
  TradingView, basket/base diversi: valori diversi non sono errore).
- Giudizio giornaliero solo con fixing fresco (<=4 giorni), altrimenti
  fotografia storica dichiarata. Nessuna causa inventata.
- Grafica/font del sito invariati; vecchia panoramica assente, non
  archiviata sotto. Campione approvato != integrazione approvata:
  verifica sulla pagina viva prima di dire fatto.
- Controllo sezione: `tools/forex_section/check_forex_section.py`
  stampa `FOREX_SECTION=OK|BLOCCATO:<motivo>` (esito leggibile run).
- Workflow pronto `tools/forex_section/forex-section-check.workflow.yml`:
  da collocare in `.github/workflows/` (connessione senza permesso
  workflows); finché non è lì, il controllo gira nei validatori
  esistenti e nel semaforo Muse.

## Resta
- Snapshot Forex separato dal monolite come contratto stabile
  (pilota PR #188 draft, 5/5 in parallelo: promuoverlo o chiuderlo
  con decisione del proprietario).
- Spegnere anteprima privata ponte (superata dalla sezione live).
- Pubblicazione per sezione (oggi checkpoint tutto-o-niente).
