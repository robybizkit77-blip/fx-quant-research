# Control Room / desk — automazione e contratto

Formalizzato 31/12/2026, nona sezione. Visione Roberto 22/12: apertura
tipo titolo di giornale, tema del giorno con dati del giorno prima
dichiarati, poi le sezioni da spulciare; senza sconvolgere grafica/font
Visual Forex 28.

## Catena
Sezioni migrate (prove datate) -> edizione desk -> checkpoint ->
validatori -> Pages con gate. Control Room generata dalle sezioni,
non riscritta a mano: titolo = giudizio, sezioni = prove.

## Contratto
- Titolo giornale, breve descrizione, tre prove datate, cosa è cambiato,
  oggi rischio con consenso, indice sezioni con data e semaforo.
- Edizione desk scritta da Muse ogni giorno feriale (decisione Roberto
  31/12/2026: niente modello a pagamento). Voce analista: giudizio,
  meccanismo, dove può sbagliare, limiti dichiarati; mai parole da
  motore, mai segnali, numeri in parole nella prosa editoriale.
- Edizione con as_of e hash snapshot/pricing/curve/COT/calendario:
  se vecchia rispetto all'archivio va dichiarata storica, mai fresca.
- Ogni prova/blocco con data e sezione di origine; duplicazioni di
  giudizio/dato tra Control Room e sezioni vietate: riferimento datato.
- Niente grafici/classifiche/pannelli in prima pagina; leggibile in
  trenta secondi, numeri nelle sezioni.
- Archivio edizioni per data.

## Controllo
`tools/control_section/check_control_section.py`:
CONTROL_SECTION=OK|BLOCCATO:<motivo>. Blocca edizione vecchia non
dichiarata, hash mancanti, prove senza data/sezione, duplicazioni,
titolo assente. Workflow pronto in
tools/control_section/control-section-check.workflow.yml da collocare
in .github/workflows/ (connessione senza permesso workflows).

## Resta
Prima run pulita; generazione prove/indice semaforo interamente dalle
sezioni migrate con parallelo 5 giorni; pubblicazione per sezione
(oggi checkpoint tutto-o-niente).

## Control Room pulita (31/12/2026, approvata da Roberto)
Prima pagina sostituita, non aggiunta sotto: edizione firmata datata, tre prove
datate, cosa e cambiato, oggi rischio, indice sezioni data/semaforo, limiti in
una riga. Fuori Atlante, duplicazioni, caveat, calendario lungo.
Sequenza costante: la commit dell'edizione innesca ripubblicazione Pages
(workflow edition-republish, da collocare in .github/workflows) oppure
l'edizione precede il giro pomeridiano. Mai edizione committata a sito gia
pubblicato senza dispatch: causa del 31/12.
