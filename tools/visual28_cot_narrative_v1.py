"""Narrative refinement using only the existing CFTC Legacy archive."""
JS=r"""
function fxqCotReadV1(c,r,h,pair,proxy){
 const m=r.m,v=Number.isFinite,sg=n=>Math.sign(n),d=m.weekly,ld=r.long,sd=r.short;
 const count=h.dates.length,days=(a,b)=>(Date.parse(b)-Date.parse(a))/864e5;
 const valid=count>=2&&h.net.length===count&&h.long.length===count&&h.short.length===count&&h.dates.every((x,i,a)=>/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&(!i||days(a[i-1],x)>0))&&[d,ld,sd,m.net,...h.net.slice(-2),...h.long.slice(-2),...h.short.slice(-2)].every(v)&&m.date===h.dates.at(-1)&&m.net===h.net.at(-1)&&h.net.slice(-2).every((n,i)=>n===h.long[count-2+i]-h.short[count-2+i])&&d===h.net.at(-1)-h.net.at(-2)&&ld===h.long.at(-1)-h.long.at(-2)&&sd===h.short.at(-1)-h.short.at(-2)&&d===ld-sd;
 if(!valid)return {title:'Posizionamento non riconciliato · '+c,parts:['Le date o le variazioni delle posizioni non sono riconciliate: nessuna interpretazione.'],watch:'Verificare l’archivio CFTC prima di formulare un giudizio.'};
 const date0=h.dates.at(-2),date1=m.date,gap=days(date0,date1),regular=gap>=6&&gap<=8;
 const level=m.net>0?'lungo':m.net<0?'corto':'neutro',movement=d>0?'aumenta':d<0?'diminuisce':'non cambia';
 const prior=h.net.at(-2),title=prior<=0&&m.net>0?'Il saldo passa da non positivo a lungo':prior>=0&&m.net<0?'Il saldo passa da non negativo a corto':m.net<0?(d>0?'Il saldo corto si riduce':d<0?'Il saldo corto aumenta':'Il saldo corto resta stabile'):m.net>0?(d>0?'Il saldo lungo aumenta':d<0?'Il saldo lungo si riduce':'Il saldo lungo resta stabile'):'Il saldo torna neutro';
 const first='Il saldo netto degli operatori non-commercial è '+level+' e '+movement+' rispetto alla rilevazione precedente. '+(m.band==='long'?'Si trova nella fascia alta del proprio storico; ciò non implica necessariamente una posizione lunga.':m.band==='short'?'Si trova nella fascia bassa del proprio storico; ciò non implica necessariamente una posizione corta.':'Non è in una fascia estrema del proprio storico.')+' Un estremo non determina il momento di un’inversione.';
 const both=ld>0&&sd>0?'Crescono sia le posizioni lunghe sia quelle corte.':ld<0&&sd<0?'Si riducono sia le posizioni lunghe sia quelle corte.':ld>0&&sd<0?'Crescono le posizioni lunghe e si riducono quelle corte.':ld<0&&sd>0?'Si riducono le posizioni lunghe e crescono quelle corte.':ld===0&&sd===0?'Entrambe le componenti sono stabili.':ld===0?'La componente lunga è stabile; le posizioni corte '+(sd>0?'crescono.':'diminuiscono.'):'La componente corta è stabile; le posizioni lunghe '+(ld>0?'crescono.':'diminuiscono.');
 const dominant=Math.abs(ld)>Math.abs(sd)?(ld>0?'Prevale la crescita dell’esposizione lunga aggregata.':'Prevale la riduzione dell’esposizione lunga aggregata, compatibile con liquidazioni.') :Math.abs(sd)>Math.abs(ld)?(sd<0?'Prevale la riduzione dell’esposizione corta aggregata, compatibile con ricoperture.':'Prevale la crescita dell’esposizione corta aggregata.'):'Le componenti cambiano della stessa ampiezza.';
 const flow=both+' '+dominant+' Non conosciamo i flussi lordi dei singoli operatori.';
 const contiguous=n=>count>n&&h.dates.slice(-n-1).every((x,i,a)=>i===0||days(a[i-1],x)>=6&&days(a[i-1],x)<=8);
 const lastw=contiguous(2)&&days(h.dates.at(-3),date0)===gap?h.net.at(-2)-h.net.at(-3):null;
 const four=contiguous(4)?h.net.at(-1)-h.net.at(-5):null,old=contiguous(8)?h.net.at(-5)-h.net.at(-9):null;
 const pace=(now,prev)=>!v(prev)?null:sg(now)*sg(prev)<0?'la direzione si inverte':now===0?'il saldo si stabilizza':prev===0?'riprende a muoversi':Math.abs(now)>Math.abs(prev)?'il movimento accelera':Math.abs(now)<Math.abs(prev)?'il movimento rallenta':'il ritmo resta simile';
 const cmp=pace(d,lastw),cmp4=pace(four,old);
 const momentum=!regular?'Le ultime rilevazioni non sono distanziate di una settimana: non è corretto interpretare la differenza come variazione settimanale o confrontarne la velocità.':(cmp?'Su intervalli settimanali comparabili '+cmp+'.':'Non ci sono due intervalli della stessa durata per giudicare la velocità.')+(v(four)?' Su quattro settimane il saldo '+(four>0?'aumenta':four<0?'diminuisce':'è stabile')+'.'+(cmp4?' Rispetto alle quattro settimane precedenti '+cmp4+'.':''):' Il confronto a quattro settimane non è omogeneo.');
 const other=pair.startsWith(c)?pair.slice(3):pair.slice(0,3);
 const a=(r.aligned||[]).find(x=>x[0]===date0),b=(r.aligned||[]).find(x=>x[0]===date1);
 const matched=a&&b&&v(a[2])&&v(b[2])&&a[2]>0&&b[2]>0&&v(r.fx)&&Math.abs(r.fx-100*(b[2]/a[2]-1))<.00001;
 const fx=matched?'Nel medesimo intervallo il fixing di '+c+' contro '+other+' '+(Math.abs(r.fx)<.05?'è poco variato.':r.fx>0?'si rafforza.':'si indebolisce.')+(Math.abs(r.fx)<.05||!d?' Il riscontro è limitato.':sg(r.fx)===sg(d)?' Il cambio è coerente con la direzione del saldo, senza dimostrare causalità.':' Cambio e saldo divergono: non forzerei una lettura direzionale.'):'Manca un fixing riconciliato sulle stesse date; il COT non fornisce da solo una conferma del cambio.';
 const extra=c==='USD'?' Il contratto USD riguarda l’indice del dollaro, non una singola coppia.':'';
 const watch=d>0?'Verificare se il miglioramento del saldo persiste'+(sd<0&&Math.abs(sd)>Math.abs(ld)?' e se alla riduzione degli short si aggiunge crescita dei long':'')+'.':d<0?'Verificare se il deterioramento del saldo persiste'+(ld<0&&Math.abs(ld)>Math.abs(sd)?' e se alla riduzione dei long si aggiunge aumento degli short':'')+'.':'Attendere un cambiamento netto distinguibile.';
 return {title:title+' · '+c,parts:[first,flow,momentum,fx+extra],watch:watch+' Il riscontro dei tassi relativi e del cambio deve precedere una tesi operativa. Una divergenza persistente riduce la convinzione; il COT non misura il posizionamento in tempo reale.'};
}
"""
def integrate_cot_narrative(out):
    s=out.decode('utf-8')
    anchor='function cotCurrentNarrative(c,r){'
    end='function cotStory(){'
    original='let [title,body,scenario]=current?cotEditorial[c]:cotCurrentNarrative(c,r);'
    body="<p>'+esc(body)+'</p><div class=\"cot-story-metrics\">"
    if any(s.count(x)!=1 for x in [anchor,end,original,body]) or 'fxqCotReadV1' in s:raise ValueError('Canonical COT editorial anchors changed')
    i,j=s.index(anchor),s.index(end,s.index(anchor))
    s=s[:i]+JS+"""
function cotCurrentNarrative(c,r){const q=fxqCotReadV1(c,r,cotArchive[c],referencePair[c],D.dxy?.history);return [q.title,q.parts.join(' '),q.watch];}
"""+s[j:]
    s=s.replace(original,"const read=fxqCotReadV1(c,r,cotArchive[c],pair,D.dxy?.history);\n let [title,body,scenario]=cotCurrentNarrative(c,r);\n let parts=read.parts.slice();",1)
    s=s.replace("body='Ultima rilevazione '+day(m.date)+'. '+body+' È un quadro storico, non una conferma corrente.';","parts[0]='Ultima rilevazione '+day(m.date)+'. '+parts[0]+' È un quadro storico, non una conferma corrente.';",1)
    s=s.replace(body,"'+parts.map(p=>'<p>'+esc(p)+'</p>').join('')+'<div class=\"cot-story-metrics\">",1)
    # These are distances in observations, not guaranteed distances in weeks.
    labels={"['weeklyOI','Δ 1W/OI']":"['weeklyOI','Δ rilev./OI']","['weekly','Δ 1W']":"['weekly','Δ rilev.']","['monthly','Δ 4W']":"['monthly','Δ 4 rilev.']","['eight','Δ 8W']":"['eight','Δ 8 rilev.']","'Δ Net 1W'":"'Δ Net rilev.'","'Percentile 104W'":"'Percentile 104 rilev.'","'Z-score 104W'":"'Z-score 104 rilev.'","P104 e Z104 usano le 104 settimane precedenti. Δ 1W/OI è la variazione settimanale del saldo divisa per l’open interest corrente.":"P104 e Z104 usano le 104 rilevazioni precedenti. Δ rilev./OI è la differenza del saldo tra le ultime due rilevazioni divisa per l’open interest corrente. Gli intervalli non sono necessariamente settimanali."}
    for old,new in labels.items():
        if s.count(old)!=1:raise ValueError("COT label anchor: "+old)
        s=s.replace(old,new,1)
    return s.encode('utf-8')
