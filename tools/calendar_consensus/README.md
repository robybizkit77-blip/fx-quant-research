# Matcher consensi calendario

Backlog audit 22/12/2026, punto 4: i consensi calendario sono a
zero per matching rotto, non per assenza del feed.

Diagnosi: i titoli ufficiali sono lunghi ("GDP (Third Estimate),
Industries, Corporate Profits..."), il feed ForexFactory usa nomi
brevi ("Final GDP q/q"); un confronto per titolo esatto fallisce
sempre. In piu' un rilascio ufficiale contiene spesso piu' metriche
del feed (Personal Income and Outlays = Core PCE + reddito + spesa).

`match_consensus.py` abbina per valuta, data, ora compatibile e
alias per tipo di evento, restituisce le metriche candidate con
forecast/previous e punteggio, scarta i forecast vuoti (mai zero
inventato) e dichiara la fonte secondaria. Test sui casi reali
BEA/ForexFactory del 23/12/2026 in
`validation/test_match_consensus.py`.

Limite dichiarato: il feed copre la settimana corrente, il
calendario ufficiale arriva a settimane avanti; gli eventi fuori
finestra feed restano senza consenso finche' il feed non li copre.
Integrazione nel layer operativo solo dopo revisione: nessuna
promozione del consenso secondario a ufficiale.
