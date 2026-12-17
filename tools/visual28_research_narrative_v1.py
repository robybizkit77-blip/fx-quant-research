"""Refine the visible research/briefing page, preserving archived report metadata."""
JS=r"""
function fxqResearchPurposeV1(key,title,original){
 const purpose={
 'Weekly Global Macro':'Punto di partenza: leggere livelli, direzione e perdita o recupero di slancio del ciclo. Confrontare con gli ultimi dati Macro G8 prima di riutilizzare la tesi.',
 'Weekly Bank FX':'Confrontare le tesi valutarie e i driver indicati dalle banche. Il consenso fra analisti non è una probabilità di successo: verificare tassi relativi e prezzo.',
 'Briefing Forex & Commodities':'Ricostruire i catalizzatori e il giudizio della seduta dell’edizione. Per i prossimi eventi consultare il calendario e per la lettura aggiornata la Control Room.',
 'Weekly Central Bank Sentiment':'Distinguere orientamento della banca (WANT) e spazio economico per agire (CAN). Non equivale alla decisione attesa né a una probabilità di rialzo o taglio.',
 'Weekly CB Pricing G8':'Confrontare il percorso dei tassi implicito negli strumenti e i cambiamenti rispetto alle osservazioni precedenti. Distinguere OIS, futures e proxy; controllare date e strumenti.',
 'Global Markets Review':'Verificare se azioni, volatilità e credito restituivano un quadro coerente nell’edizione. La lettura va confrontata con le nuove finestre comuni.',
 'Weekly Multi-Asset Selection':'Punto di partenza per rivedere tesi e rischi su diversi asset. Tenere separati qualità della tesi, timing, asimmetria e condizioni di invalidazione.',
 'Weekly FX Pair Selection':'Analizzare la divergenza relativa fra due economie. Un vantaggio macro non è un trade: servono conferma nel pricing, nel prezzo e rischio sostenibile.',
 'COT FX G8':'Leggere saldo netto, long e short, estremi e variazioni del posizionamento non-commercial. La pubblicazione è settimanale e non mostra i flussi intraday.',
 'COT Commodities':'Edizione pilota: riferimento storico, non aggiornamento corrente. Per confronti nuovi servono categorie omogenee (Money Managers quando applicabile) e dati fisici di domanda e offerta.'
 };
 return purpose[title]??original;
}
function fxqResearchStatusV1(filtered,brief,asof){
 const dates=filtered.map(r=>r[2]).filter(d=>/^\d{4}-\d{2}-\d{2}$/.test(d)&&d<=asof).sort();
 const archive=dates.length?'Edizioni collegate dal '+day(dates[0])+' al '+day(dates.at(-1))+'. ':'Nessuna edizione datata disponibile nella selezione. ';
 const b=brief?.edition_date;
 return archive+(b?'Briefing conservato: '+day(b)+'. ':'')+' Il catalogo è un archivio di ricerca: la data del report non è la data delle quotazioni odierne. I collegamenti puntano alla Library personale e non attestano nuove edizioni.';
}
function fxqResearchBriefV1(asof,windows,pair,risk,later){
 const w=windows?.weekly,rows=w?.rows??[],valid=w&&rows.length===8&&rows.every(q=>Number.isFinite(q.v))&&w.last<=asof&&ratesDateAge(w.last,asof)>=0&&ratesDateAge(w.last,asof)<=4;
 const leaders=valid&&Math.max(...rows.map(q=>Math.abs(q.v)))>=.05;
 const fx=leaders?rows[0].c+' e '+rows[1].c+' guidano il confronto relativo G8; '+rows.at(-2).c+' e '+rows.at(-1).c+' sono in coda, sui fixing comuni '+day(w.first)+'–'+day(w.last)+'.':valid?'I movimenti relativi G8 sono contenuti sui fixing comuni '+day(w.first)+'–'+day(w.last)+'.':'Fixing comuni arretrati o incompleti: non emerge una lettura corrente dei cambi.';
 const riskText=risk?.ok&&risk.last?.[0]<=asof?' '+crNarrativeRisk(risk,later):' Il rischio globale non è verificabile su date comuni aggiornate.';
 const pairText=pair?.read?' '+pair.read:' Non abbiamo una verifica relativa macro–tassi–cambio utilizzabile.';
 return {title:'Briefing di sintesi · '+day(asof),body:fx+pairText+riskText,watch:(pair?.watch??'Attendere nuovi dati e verificare tassi e prezzo su date comuni.')+' I report sotto conservano la tesi dell’edizione, non sono il briefing di oggi. Questa è una sintesi dei dati del sito, non un notiziario live.'};
}
"""
def integrate_research_narrative(out):
    s=out.decode('utf-8')
    anchor='function researchDesk(){'
    old="deskCall('Prima il quadro macro, poi il confronto tra valute','Il Weekly Global Macro aiuta a capire quale economia sta cambiando passo. Il Weekly Bank FX mostra dove le banche concordano e dove le loro tesi divergono.','Darei più peso a una tesi valutaria quando le ragioni macro sono chiare e tassi e cambio iniziano a confermarla. L’accordo fra banche da solo offre una base debole.')"
    count="filtered.length+(filtered.length===1?' report disponibile':' report disponibili')"
    body="esc(body)+'</p><div class=\"controls\"><a class=\"research-open\""
    date="Edizione '+day(date)+'</p>"
    archive="panel('Briefing archiviato',archive)+src('Edizioni collegate a questa anteprima. L’archivio si aggiorna quando viene aggiunto un nuovo report.')"
    for a in [anchor,old,count,body,date,archive]:
        if s.count(a)!=1:raise ValueError('Canonical research anchor changed: '+a[:55])
    s=s.replace(anchor,JS+'\n'+anchor+'\n const asof=calendarToday(),book=fxCurrentCountryBook(),risk=crossFreshness(asof),brief=fxqResearchBriefV1(asof,cr04FxWindows(asof),crNarrativePair(book,asof),risk,crossLaterEvidence(risk));',1)
    s=s.replace(old,"deskCall(brief.title,brief.body,brief.watch)",1)
    s=s.replace(count,"filtered.length+(filtered.length===1?' edizione collegata':' edizioni collegate')",1)
    s=s.replace(body,"esc(fxqResearchPurposeV1(key,title,body))+'</p><div class=\"controls\"><a class=\"research-open\"",1)
    s=s.replace(date,"Edizione archiviata '+day(date)+'</p>",1)
    s=s.replace(archive,"panel('Briefing archiviato · non aggiornato in tempo reale',archive)+src(fxqResearchStatusV1(filtered,b,asof))",1)
    return s.encode('utf-8')
