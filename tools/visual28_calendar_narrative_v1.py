"""Editorial-only calendar interpretation; never changes event records or pricing."""
from tools.visual28_calendar_review_v1 import apply_review
from tools.visual28_calendar_feed_v1 import apply_feed

JS=r"""
function fxqCalendarDriverV1(r){
 const e=r[3],cat=r[10],c=r[2];
 if(/PCE/i.test(e))return 'Per gli Stati Uniti il test è doppio: separare prezzi core e spesa reale. Prezzi persistenti con consumi in frenata renderebbero più difficile la scelta della Fed.';
 if(/PIL|GDP|conti nazionali/i.test(e))return 'Distinguere consumi e investimenti dalle scorte e dal commercio. Un dato sostenuto dalle scorte non conferma necessariamente una domanda privata robusta.';
 if(/verbali|minutes|summary of opinions|monetary policy assessment/i.test(e))return 'Cercare un cambiamento nelle condizioni richieste per la prossima decisione. Un verbale può descrivere una riunione passata senza modificare le attese odierne.';
 if(/permessi edilizi|building consents|new home sales/i.test(e))return 'Il settore abitativo è sensibile al credito: distinguere intenzioni di costruzione, attività reale e prezzi. Una singola pubblicazione non basta per dichiarare una svolta.';
 if(/indicatori occupazionali|employment indicators|unemployment|payroll|employment change/i.test(e))return 'Il numero degli occupati va letto insieme a ore, salari e partecipazione, quando disponibili. Un aumento della disoccupazione può dipendere anche da più persone in cerca di lavoro.';
 if(/prezzi alla produzione|PPI|prezzi materie prime/i.test(e))return 'La trasmissione dai costi delle imprese ai prezzi finali dipende da margini, domanda e composizione. Non trattare automaticamente il PPI come un segnale equivalente al CPI.';
 if(/CPI|indici selezionati dei prezzi|costi della vita/i.test(e))return 'Separare beni, servizi e componenti volatili. Conta soprattutto se la pressione interna persiste e se cambia il percorso monetario, non soltanto il dato complessivo.';
 if(/vendite al dettaglio|retail sales|electronic card/i.test(e))return 'Distinguere la spesa nominale dai volumi reali e dalle revisioni. Un aumento dei pagamenti può riflettere prezzi più elevati anziché maggiore domanda.';
 if(/bilancia commerciale|trade balance|current account/i.test(e))return 'Separare esportazioni e importazioni, quantità e prezzi. Il miglioramento del saldo dovuto al calo delle importazioni può segnalare debolezza domestica, non maggiore competitività.';
 if(/riserve|reserves|monetary base|money stock/i.test(e))return 'Distinguere movimenti del bilancio, cambi di valutazione e liquidità effettiva. Un aumento delle riserve non dimostra da solo che il credito all’economia stia accelerando.';
 if(/finanze pubbliche|public sector net borrowing/i.test(e))return 'Distinguere indebitamento, entrate e spese. Una maggiore offerta di debito può agire sui rendimenti lunghi anche senza modificare le attese della banca centrale.';
 if(cat==='decisione')return 'Conta la distanza tra decisione, guidance e percorso già incorporato nei tassi; un tasso invariato può comunque cambiare il pricing.';
 if(cat==='comunicazione')return 'Confrontare il messaggio con quello noto al momento della riunione: i verbali non sono necessariamente nuova informazione.';
 if(cat==='inflazione'){
  if(/finale/i.test(e))return 'Contano le revisioni rispetto alla stima flash e la composizione, non una seconda lettura dello stesso dato.';
  if(/PCE/i.test(e))return 'Separare deflatore core, spesa reale e redditi: pressione sui prezzi e domanda possono divergere.';
  return 'Distinguere headline, core, servizi e persistenza: un rialzo dovuto a componenti volatili non basta a cambiare la tesi monetaria.';
 }
 if(cat==='lavoro')return 'Valutare insieme occupazione, disoccupazione, ore e salari quando disponibili; la composizione può cambiare il significato della sorpresa.';
 if(cat==='crescita')return 'Distinguere domanda interna, scorte, commercio e revisioni, quando disponibili: una crescita più forte non è sempre più inflazionistica.';
 if(cat==='consumi')return 'Separare spesa nominale, volumi e revisioni, ove disponibili: misurare la tenuta effettiva della domanda.';
 if(cat==='survey')return 'Guardare ordini, attività, occupazione e prezzi quando disponibili; una survey anticipa il ciclo ma non misura direttamente la produzione.';
 if(cat==='credito')return 'Distinguere domanda di finanziamento e condizioni di offerta; non equiparare più credito a maggiore crescita.';
 return 'Verificare composizione e revisioni prima di interpretare la reazione dei mercati.';
}
function fxqCalendarContextV1(r){
 const cat=r[10],c=r[2];
 if(['decisione','comunicazione'].includes(cat))return 'Percorso più restrittivo del pricing: possibile rialzo dei tassi brevi; più accomodante: possibile calo.';
 if(cat==='inflazione')return 'Pressioni persistenti sopra le attese: possibile repricing restrittivo; minori pressioni: possibile repricing accomodante.';
 if(cat==='lavoro'||cat==='crescita'||cat==='consumi'||cat==='survey')return 'Domanda o lavoro più solidi del previsto possono ridurre le attese di taglio; una delusione può aumentarle, salvo shock sui prezzi.';
 return 'La direzione dipende dalle implicazioni per domanda, inflazione e politica monetaria.';
}
function fxqCalendarDeskV1(priorities,events,today,coverage){
 if(today>coverage.end)return {title:'Calendario scaduto',body:'La finestra archiviata è terminata: nessuna agenda corrente certificabile.',watch:'Aggiornare le date dalle fonti ufficiali prima di utilizzare il calendario.'};
 if(today<coverage.start)return {title:'Copertura non ancora iniziata',body:'La selezione parte dal '+day(coverage.start)+': gli eventi prima di quella data non sono coperti.',watch:'Verificare le fonti per il periodo mancante.'};
 if(!priorities.length)return {title:'Nessun evento prioritario registrato',body:'La selezione non contiene catalizzatori prioritari futuri. Non equivale ad assenza di rischio evento.',watch:'Controllare la copertura e le fonti ufficiali.'};
 const first=priorities[0],same=priorities.filter(r=>r[0]===first[0]),whole=events.filter(r=>r[0]===first[0]&&r[6]),cc=[...new Set(whole.map(r=>r[2]))];
 const focus=same.map(r=>r[2]+' · '+r[3]).join('; ');
 const themes=[...new Set(same.map(fxqCalendarDriverV1))].join(' ');
 const sameTime=events.some(r=>r[0]===first[0]&&/^\d\d:\d\d$/.test(r[1])&&events.some(q=>q!==r&&q[0]===r[0]&&q[1]===r[1]&&q[2]!==r[2]));
 const unknown=whole.some(r=>!/^\d\d:\d\d$/.test(r[1])||/orari[oa].*(indicativo|usuale|non verificato|riconfermare|da definire)/i.test(r[12]||''));
 const missing=same.some(r=>r[7]==null||r[7]==='');
 const body='La prossima giornata da osservare è '+day(first[0])+'. '+focus+'. '+themes+' '+(missing?'Non disponiamo di un consenso verificato per tutte le pubblicazioni: la lettura è condizionata al dato effettivo e alla risposta del mercato.':'Confrontare il dato con il consenso riportato, distinto dal pricing dei tassi.')+(unknown?' Uno o più orari richiedono riconferma.':'');
 const joint=cc.length>1?' Nella stessa giornata sono registrati catalizzatori per '+cc.join(', ')+': confrontare i due lati delle coppie, non attribuire tutto a una valuta.':'';
 const watch=[...new Set(same.map(fxqCalendarContextV1))].join(' ')+' Verificare tassi a 2 anni e differenziali, poi il cambio e la persistenza della reazione.'+joint+(sameTime?' Pubblicazioni contemporanee: il movimento non è attribuibile con certezza a un solo dato.':'')+' Il 10Y può riflettere anche crescita, inflazione e premio a termine. Il calendario anticipa i catalizzatori, non il loro esito.';
 return {title:same.length>1?'Catalizzatori della prossima giornata':'Il prossimo test · '+first[3],body,watch};
}
"""
def integrate_calendar_narrative(out):
    out=apply_feed(apply_review(out))
    s=out.decode('utf-8')
    anchor='function calendarDesk(){'
    intro="const first=priorities[0];const intro=first?deskCall('Il prossimo test · '+first[3],calendarRead(first),'Confronta le sorprese relative fra economie e la reazione dei tassi brevi: una sorpresa non implica automaticamente un trade.'):'<p class=\"note\">Nessun evento prioritario futuro disponibile per questa selezione.</p>';"
    cell="+'<br><small>'+esc(status)+'</small>',esc(period)"
    if any(s.count(x)!=1 for x in (anchor,intro,cell)) or 'function fxqCalendarDeskV1' in s:raise ValueError('Canonical calendar anchors changed')
    s=s.replace(anchor,JS+'\n'+anchor,1)
    s=s.replace(intro,"const q=fxqCalendarDeskV1(priorities,calendarFuture(),today,calendarCoverage);const intro=deskCall(q.title,q.body,q.watch);",1)
    s=s.replace(cell,"+'<br><small>'+esc(status)+'</small>'+(high?'<br><small>'+esc(fxqCalendarDriverV1(r))+'</small>':''),esc(period)",1)
    return s.encode('utf-8')
