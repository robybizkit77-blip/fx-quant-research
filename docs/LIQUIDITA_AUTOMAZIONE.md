# Liquidità e credito — automazione GitHub (31/12/2026)

Ottava sezione dello schema unico (progetto 31/12/2026): acquisizione →
snapshot datato → rigenerazione → validatori mai indeboliti → pubblicazione
→ semaforo. Desk in voce analista scritto da Muse (decisione Roberto
31/12, niente modello a pagamento); qui solo dati e guardie deterministiche.

## Catena attuale verificata

Acquisizione pomeridiana upstream → checkpoint → modulo
`tools/visual28_liquidity_narrative_v1.py` nel monolite → validatori →
Pages con gate; sito aggiornato da solo 30–31/12/2026. Liquidità nativa
per valuta vecchia (lug–set 2026), proxy stimati dichiarati, M2 presente
come aggregato mensile.

## Contratto

- **Due piani mai mescolati.** Operativa/funding (riserve, RRP/TGA,
  SOFR/EFFR, spread credito): cadenza giornaliera/settimanale, sostiene il
  giudizio normale/tensione/stress solo se datata e in cadenza.
  Contesto (M2, aggregati, nativa mensile): datato, mai segnale fresco,
  mai prova del giudizio.
- **Stimato dichiarato tale**, withheld mai usato per il giudizio e mai
  presentato come ufficiale.
- **Stress senza indicatori operativi datati = bloccato** dal controllo
  `tools/liquidity_section/check_liquidity_section.py`
  (`LIQUIDITY_SECTION=OK|BLOCCATO:<motivo>`).
- Freschezza per cadenza (daily 7g, weekly 14g, monthly 75g con grazia);
  oltre cadenza solo se dichiarato vecchio e fuori dal giudizio fresco.
- Data e fonte in testa a ogni blocco; niente in prima pagina senza
  data/fonte/ruolo.

## Diagnosi fonti funding USD (gratuite, ufficiali) e proposta fetcher

Da costruire in Actions con parallelo 5 giorni prima della promozione,
una serie alla volta, diritti dichiarati in pagina:

| Serie | Fonte ufficiale gratuita | Cadenza | Note |
|---|---|---|---|
| SOFR, EFFR | NY Fed Markets API (`markets.newyorkfed.org`) | Giornaliera | Nessuna chiave; spread SOFR−IORB/EFFR solo se cambia il giudizio |
| ON RRP | NY Fed (operazioni repo) / FRED `RRPONTSYD` | Giornaliera | Liquidità parcheggiata alla Fed |
| TGA | Treasury FiscalData API / FRED `WTREGEN` | Giornaliera/settimanale | Conto del Tesoro: drena/inietta riserve |
| Riserve bancarie, bilancio Fed | H.4.1 Fed / FRED `WRESBAL`, `WALCL` | Settimanale (giovedì) | Cuore della liquidità operativa USD |
| Spread HY/IG OAS | FRED `BAMLH0A0HYM2`, `BAMLC0A0CM` | Giornaliera | Già usati in Cross-Asset: una sola fonte condivisa |
| M2 | Fed H.6 / FRED `M2SL` | Mensile | Solo contesto datato, fuori dal giudizio fresco |

Nativa per valuta (lug–set 2026): chiudere con fonti ufficiali per
banca centrale o dichiarare N.V. una per una; finché vecchia resta
contesto dichiarato, fuori dal giudizio. Nessuna fonte a pagamento
senza decisione di Roberto, costo segnalato prima.

## Resta

- Collocare `liquidity-section-check.yml` in `.github/workflows/`
  (connessione senza permesso workflows) e prima run pulita.
- Fetcher funding USD in Actions con parallelo 5 giorni e promozione
  serie per serie; nativa chiusa o dichiarata.
- Snapshot liquidità separato dal monolite; pubblicazione per sezione
  (oggi checkpoint tutto-o-niente).
