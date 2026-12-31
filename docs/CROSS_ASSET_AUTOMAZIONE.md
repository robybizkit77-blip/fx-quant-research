# Cross-Asset — automazione GitHub (formalizzata 31/12/2026)

Sesta sezione dello schema unico (progetto 31/12/2026):
acquisizione → snapshot datato → rigenerazione → validatori →
pubblicazione → semaforo. Nessun restyling, nessuna pubblicazione
manuale in questa formalizzazione.

## Catena verificata

- `tools/cross_asset_append.py`: gate append sola lettura da
  ricevuta verificata (schema/hash/fonte), 7 serie
  (SP500, NASDAQCOM, DJIA, SX5E, VIX Cboe, IG/HY OAS FRED),
  storia preservata, revisioni/conflitti rifiutati, fonte oltre
  età massima rifiutata, nessun proxy sostituito.
- `tools/visual28_cross_narrative_v1.py`: narrativa su finestra
  comune (date presenti in tutte le serie), regime
  stress/relief/mixed dai tre segni S&P/VIX/HY, giudizio sospeso
  e dichiarato storico se la finestra non è fresca, AUD/JPY
  sulla stessa finestra, Treasury solo a date/benchmark
  allineati.
- Checkpoint pomeridiano → validatori → Pages con gate; sito
  aggiornato da solo 30–31/12/2026.

## Incoerenza nota «Credito e FX» — verifica 31/12/2026

Segnalata il 22/12: narrativa di credito stretto e recupero AUD
accanto a numeri con spread in allargamento e AUD negativo
nella stessa finestra. Stato attuale: la narrativa principale
è derivata dai segni su finestra comune (regime dai tre segni,
AUD/JPY coerente o «nessuna conferma netta»), quindi
l'incoerenza non può più nascere lì. Resta un rischio residuo:
le schede aggiungono il ritmo calcolato **dopo** il paragrafo
editoriale precedente, che potrebbe ancora affermare il
contrario dei numeri. Il controllo di sezione blocca claim e
testo incoerenti coi segni; la rimozione del paragrafo legacy
richiede anteprima e sì di Roberto (come per il Forex:
sostituire, non aggiungere sotto).

## Contratto

- **Stessa data di chiusura** per il confronto: finestra comune
  dichiarata (inizio/fine); serie con data diversa solo se
  dichiarata in pagina, mai mescolata in silenzio.
- **Segno e colore**: colore = segno del dato (positivo verde,
  negativo rosso, invariato grigio), anche per gli spread:
  spread in allargamento è verde per segno, non un giudizio.
- **Narrativa coerente coi segni**: «credito stretto» solo con
  spread in calo nella finestra; «recupero AUD» solo con
  AUD/JPY positivo; relief/stress solo con i tre segni
  allineati, altrimenti segnali misti dichiarati.
- Data in testa a ogni blocco, fonte per serie, finestra
  storica dichiarata se non fresca; nessun dato inventato,
  nessuna fonte a pagamento senza decisione di Roberto.

## Controllo

`tools/cross_section/check_cross_section.py` →
`CROSS_SECTION=OK|BLOCCATO:<motivo>`, con righe per serie
(chiusura e variazione finestra). Blocca: moduli/lock assenti,
chiusura futura o senza data, date miste non dichiarate,
colore che non segue il segno, claim/testo credito-AUD-regime
incoerenti coi segni. Test:
`validation/test_cross_section_contract.py`.
Workflow pronto in
`tools/cross_section/cross-section-check.workflow.yml`, da
collocare in `.github/workflows/` (connessione senza permesso
workflows): finché non è lì non è attivo.

## Resta

- Collocare il workflow via browser e prima run pulita.
- Tabella chiusure stessa data come snapshot separato dal
  monolite, con parallelo 5 giorni feriali.
- Paragrafo legacy schede: anteprima sostituzione, decisione
  Roberto.
- Pubblicazione per sezione (oggi checkpoint tutto-o-niente).
