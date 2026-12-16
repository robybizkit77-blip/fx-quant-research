"""Read-only editor for the existing Control Room renderer. No model or CSS edits."""

HELPER = r'''
// Control Room narrative v1: interpret only eligible evidence, without changing models.
function crNarrativeRisk(risk,later){
 if(!risk.ok||!risk.first||!risk.last)return 'Azioni, volatilità e credito non sono disponibili su date comuni sufficientemente recenti. Sospendo il giudizio sul regime di rischio.';
 const [eq,vol,credit]=[1,2,3].map(i=>Math.sign(risk.last[i]-risk.first[i]));
 const adverse=eq<0&&vol>0&&credit>0, favorable=eq>0&&vol<0&&credit<0;
 let base=adverse?'Azioni in calo, volatilità e spread del credito in aumento: le tre evidenze indicano un deterioramento concorde del rischio sulle date comuni.':favorable?'Azioni in recupero, volatilità e spread del credito in calo: le tre evidenze indicano condizioni di rischio più favorevoli sulle date comuni.':'Azioni, volatilità e credito non danno una conferma univoca sulle date comuni: il regime di rischio resta misto.';
 if(later.stress)base+=' Nella seduta successiva azioni e volatilità segnalano pressione; la conferma del credito va verificata sulla stessa seduta.';
 return base+' I prezzi non identificano i flussi effettivi degli operatori.';
}
function crNarrativeMacro(pos,neg,models){
 const explain=(q,sign)=>{if(!q)return '';const areas=(models[q.c]?.areas||[]).filter(a=>a.area!=='Inflazione'&&Number.isFinite(a.score)&&sign*a.score>0).sort((a,b)=>sign*(b.score-a.score));return names[q.c]+(areas.length?': '+areas.slice(0,2).map(a=>a.area.toLowerCase()).join(' e ')+(sign>0?' sostengono il quadro':' mostrano fragilità'):' non dispone di contributi settoriali sufficienti');};
 const p=explain(pos[0],1),n=explain(neg.at(-1),-1);
 if(!p&&!n)return 'La copertura disponibile non permette di individuare un vantaggio ciclico netto; non estrapolo una direzione globale.';
 return (p?'La diffusione dei dati è più favorevole in '+p+'. ':'')+(n?'La lettura meno favorevole riguarda '+n+'. ':'')+' La diffusione descrive il complesso dei segnali, non il livello del PIL né una previsione di crescita.';
}
function crNarrativePolicy(book,pos,neg){
 const a=Object.values(book).filter(q=>q.bank?.want==='Pressione a mantenere restrizione'&&q.bank?.can==='Ulteriore stretta: margine limitato');
 const b=Object.values(book).filter(q=>q.bank?.want==='Pressione verso accomodamento');
 if(a.length)return 'Il conflitto più importante riguarda '+a.map(q=>q.c).join(', ')+': la dinamica dei prezzi mantiene pressione restrittiva, mentre lavoro o attività e condizioni finanziarie limitano la capacità di assorbire altra stretta. '+(b.length?'Per '+b.map(q=>q.c).join(', ')+' il mandato indica invece pressioni verso accomodamento. ':'')+' È una lettura WANT/CAN, non una previsione di decisione. Per il cambio conta il repricing relativo: va verificato su strumenti e date comparabili.';
 if(b.length)return 'Il mandato indica pressioni verso accomodamento per '+b.map(q=>q.c).join(', ')+'. La capacità ciclica e la decisione effettiva restano distinte; il cambio dipende da quanto il mercato ha già incorporato nelle curve.';
 return 'Il mandato sui prezzi e la capacità ciclica non identificano un conflitto monetario netto con la copertura disponibile. Non deduco decisioni o repricing senza strumenti e date comparabili.';
}
function crNarrativePair(book,asof){
 const qs=Object.keys(D.fx.pairs).map(k=>fxCurrentPairEvidence(k,book)).filter(q=>q.w.first&&q.w.last&&!q.w.stale&&ratesDateAge(q.w.last[0],asof)>=0&&ratesDateAge(q.w.last[0],asof)<=7&&Number.isFinite(q.gap)&&Math.abs(q.gap)>=15&&Number.isFinite(q.price)&&Number.isFinite(q.change));
 const opposed=qs.filter(q=>q.side*q.price<-.05&&q.side*q.change<-.5).sort((a,b)=>Math.abs(b.gap)-Math.abs(a.gap));
 const aligned=qs.filter(q=>q.match==='aligned'&&q.side*q.price>0&&q.side*q.change>0).sort((a,b)=>Math.abs(b.gap)-Math.abs(a.gap));
 const q=opposed.find(q=>q.pair==='GBPUSD')||opposed[0]||aligned.find(q=>q.pair==='AUDUSD')||aligned[0];
 if(!q)return {read:'Non emerge una divergenza o coerenza macro–tassi–cambio con copertura sufficiente; non forzo una tesi valutaria.',watch:'Confrontare i differenziali 2Y e i cambi su date comuni prima di formulare una tesi.'};
 const other=q.fav===q.a?q.b:q.a,pair=q.a+'/'+q.b,window=day(q.w.first[0])+'–'+day(q.w.last[0]);
 const conflict=opposed.includes(q);
 return {read:pair+' ('+window+'): la diffusione ciclica favorisce '+q.fav+' rispetto a '+other+', ma '+(conflict?'il cambio e il differenziale governativo a due anni si muovono in senso contrario. Il vantaggio economico non si traduce ancora in conferma di mercato.':'il cambio e il differenziale governativo a due anni confermano la direzione relativa. La coerenza non dimostra causalità né un vantaggio operativo.')+' Il governativo 2Y non misura direttamente il repricing OIS.',watch:conflict?'Su '+pair+' cercherei stabilizzazione del differenziale a favore di '+q.fav+' e conferma del cambio; la persistenza della divergenza indebolisce la tesi.':'Su '+pair+' monitorerei la persistenza del differenziale a favore di '+q.fav+' e la conferma del cambio; una divergenza ridurrebbe la convinzione.'};
}
'''

def _once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Control Room text selector changed: '+old[:100])
    return s.replace(old,new,1)

def _declaration(s, name, new):
    start=' const '+name+'='
    if s.count(start)!=1:
        raise ValueError('Control Room declaration changed: '+name)
    i=s.index(start); j=s.index('\n',i)
    return s[:i]+new+s[j:]

def integrate_control_room(out):
    s=out.decode('utf-8')
    # Scope replacements to precisely the two existing renderer functions.
    start=s.index('function cr05Evolution(asof,review,risk,later,book){')
    end=s.index('\nfunction ',s.index('function portfolio(){',start)+len('function portfolio(){'))
    block=s[start:end]
    pivot=block.index('function portfolio(){')
    evolution, portfolio=block[:pivot],block[pivot:]
    evolution=_declaration(evolution,'riskText',' const riskText=crNarrativeRisk(risk,later);')
    evolution=_declaration(evolution,'implication'," const implication='Il movimento delle valute va letto insieme al differenziale governativo a due anni sulle stesse date; la forza relativa non prova un repricing monetario. Il COT è settimanale e non misura i flussi della seduta.';")
    evolution=_declaration(evolution,'next',' const next=crNarrativePair(book,asof).watch;')
    portfolio=_declaration(portfolio,'riskRead',' const riskRead=crNarrativeRisk(risk,later);')
    portfolio=_declaration(portfolio,'headline'," const headline=fxFresh?fx.rows[0].c+' guida i cambi: macro, tassi e prezzo vanno confrontati':'Il quadro globale richiede una nuova verifica di mercato';")
    portfolio=_declaration(portfolio,'macroText',' const macroText=crNarrativeMacro(pos,neg,models);')
    portfolio=_declaration(portfolio,'policyText',' const policyText=crNarrativePolicy(book,pos,neg);')
    portfolio=_declaration(portfolio,'marketText',' const marketText=crNarrativePair(book,asof).read;')
    portfolio=_declaration(portfolio,'watch'," const watch=[['Ciclo globale','Verificare se le aree più forti mantengono lo slancio e se le aree più deboli si stabilizzano; distinguere la diffusione dal livello del PIL.','macro'],['Tassi e FX',crNarrativePair(book,asof).watch,'rates'],['Rischio e posizionamento',risk.ok?'Un allargamento degli spread HY insieme a volatilità in aumento e azioni in calo rafforzerebbe la lettura di stress; se i dati divergono, mantengo prudenza.':'Attendere un nuovo confronto su date comuni prima di giudicare il rischio.','cross']];")
    # Keep the existing HTML structure unchanged; replace only the second ranking paragraph.
    old="esc(review?'La forza di dollaro e canadese, insieme alla fragilità delle valute oceaniche, mette in evidenza un mercato selettivo. Non basta scegliere l’economia che migliora: occorre capire se i tassi e il prezzo ne confermano la storia. Il recupero del rischio della settimana richiede una nuova verifica dopo venerdì.':fxRead)"
    portfolio=_once(portfolio,old,'esc(marketText)')
    # The archived reviewed edition is not presented as current human research.
    # The later-evidence text contained an unconditional favourable-regime assumption.
    portfolio=_once(portfolio,'esc(later.text.trim())',"esc(later.text.trim().replace('il quadro favorevole precedente richiede conferma','serve la conferma del credito'))")
    s=s[:start]+HELPER+evolution+portfolio+s[end:]
    return s.encode('utf-8')
