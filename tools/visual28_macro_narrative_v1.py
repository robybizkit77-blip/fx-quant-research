"""Conservative editorial extension of the shared Macro G8 / Atlas assessment."""

JS = r'''
// Macro country narrative v1: read the existing eligible evidence, never score or rescale it.
function fxqCountryArea(a){
 if(!a||!Number.isFinite(a.score))return {state:'non valutabile con la copertura disponibile',row:null};
 const sign=Math.sign(a.score),eligible=(a.rows||[]).filter(r=>r.included&&r.ok&&r.date&&Number.isFinite(r.velocity)&&Number.isFinite(r.polarity)&&Number.isFinite(r.direction)&&r.direction===sign&&r.direction!==0&&r.pilotRole!=='research_pilot_only');
 eligible.sort((p,q)=>(Math.abs(q.speedRank||0)-Math.abs(p.speedRank||0))||p.label.localeCompare(q.label));
 return {state:sign>0?'segnali in miglioramento':sign<0?'segnali in peggioramento':'segnali in equilibrio',row:eligible[0]||null};
}
function fxqCountryEvidence(r){
 if(!r)return '';
 const raw=r.velocity*r.polarity;
 if(!Number.isFinite(raw)||raw===0)return '';
 const metric=r.mode==='d'?'la media della misura':r.mode==='y'?'la media delle variazioni annue':'la media delle variazioni sul periodo precedente';
 const frequency={monthly:'mesi',quarterly:'trimestri',weekly:'settimane'}[r.frequency];
 const window=frequency&&Number.isInteger(r.window)?' negli ultimi '+r.window+' '+frequency:' nella finestra del modello';
 const value=Number.isFinite(r.level)&&Number.isFinite(r.level-raw)?' da '+mv02Fmt(r.level-raw)+' a '+mv02Fmt(r.level)+(r.unit?' '+r.unit:''):' rispetto alla finestra precedente';
 return r.label+': '+metric+window+(raw>0?' sale':' scende')+value+' (ultimo periodo '+day(r.date)+').';
}
function fxqCountryMacro(c,m,q){
 const areas=['Attività','Lavoro','Immobiliare','Credito','Anticipatori'].map(name=>({name,...fxqCountryArea(m.areas.find(a=>a.area===name))}));
 const states=areas.map(a=>a.name+': '+a.state).join('; ');
 const evidence=areas.filter(a=>a.row).sort((a,b)=>Math.abs(b.row.speedRank||0)-Math.abs(a.row.speedRank||0)).slice(0,3).map(a=>fxqCountryEvidence(a.row)).filter(Boolean);
 const score=m.score,speed=m.metrics?.speed?.value,acc=m.metrics?.accel?.value;
 let pace='La velocità e l’accelerazione non consentono una conclusione aggregata.';
 if(Number.isFinite(speed)&&Number.isFinite(acc)){
  const dir=speed>0?'positiva':speed<0?'negativa':'neutra';
  pace='La velocità normalizzata del ciclo è '+dir+(speed>0&&acc>0?' e si intensifica.':speed<0&&acc<0?' e si intensifica.':speed>0&&acc<0?' ma perde slancio.':speed<0&&acc>0?' ma la pressione negativa si attenua.':'.');
 }
 const real=areas.filter(a=>['Attività','Lavoro'].includes(a.name)),financial=areas.filter(a=>['Immobiliare','Credito'].includes(a.name));
 const neg=a=>a.state==='segnali in peggioramento',pos=a=>a.state==='segnali in miglioramento';
 let implication=real.some(neg)&&financial.some(neg)?'La fragilità dell’economia reale si accompagna a quella finanziaria: se persiste, può frenare consumi e investimenti.':real.some(pos)&&financial.some(pos)?'Il miglioramento reale trova qualche sostegno nelle condizioni finanziarie; va verificato se si estende alle altre componenti.':real.some(pos)&&financial.some(neg)?'Il miglioramento reale incontra fragilità finanziarie: il credito e l’immobiliare possono limitarne la trasmissione alla domanda.':real.some(neg)&&financial.some(pos)?'Le condizioni finanziarie offrono alcuni segnali favorevoli ma l’economia reale resta fragile; non è ancora una ripresa diffusa.':'Le componenti non offrono un riscontro sufficiente per attribuire una direzione uniforme alla domanda.';
 if(!Number.isFinite(score))implication+=' La copertura ciclica complessiva è incompleta: non assegno un regime direzionale.';
 const turn=areas.filter(a=>a.row&&Number.isFinite(a.row.turn)&&a.row.turn!==0).map(a=>a.row.label);
 return [q.macro,states+'.',...evidence,pace,implication,turn.length?'Possibile punto di svolta in '+turn.slice(0,2).join(' e ')+': inversione del segnale statistico, non svolta economica confermata.':''].filter(Boolean).join(' ');
}
function fxqCountryPolicy(c,m,q){
 const b=bankMacroEvaluate(c,m.asOf),t=b.target;
 if(!t?.ok)return q.bank+' Il mandato non è valutabile con la misura disponibile; nessuna decisione dedotta.';
 const pace=Number.isFinite(b.speed)&&Number.isFinite(b.accel)?(b.speed>0?'Le pressioni normalizzate sui prezzi aumentano':b.speed<0?'Le pressioni normalizzate sui prezzi si attenuano':'Le pressioni normalizzate sono stabili')+(b.accel>0?', con accelerazione positiva.':b.accel<0?', con accelerazione negativa.':'.'):'';
 return q.bank+' '+pace+' WANT: '+b.want+'. CAN: '+b.can+'. Questi giudizi non sono una previsione né una probabilità di decisione.';
}
function fxqCountryFX(c,m,q){
 const fx=cr02FX(),row=fx?.rows.find(r=>r.c===c),age=fx?.last?ratesDateAge(fx.last,m.asOf):NaN;
 let price=row&&Number.isFinite(row.v)&&Number.isFinite(age)&&age>=0&&age<=4?'Sulle date comuni '+day(fx.first)+'–'+day(fx.last)+', '+c+' '+(row.v>0?'mostra forza':row.v<0?'mostra debolezza':'è stabile')+' relativa nel paniere G8. ':'Il confronto valutario G8 è datato o incompleto. ';
 const other=c==='USD'?'EUR':'USD',pair=Object.keys(D.fx.pairs).find(k=>k===c+other||k===other+c);
 if(!pair)return price+q.fx;
 const w=forexMarketWindow(pair),lag=w.last?ratesDateAge(w.last[0],m.asOf):NaN;
 if(!w.first||!w.last||w.stale||!Number.isFinite(lag)||lag<0||lag>7)return price+'Il confronto 2Y/cambio con '+other+' non è aggiornato su date omogenee: il sostegno dei tassi resta da verificare.';
 const side=pair.startsWith(c)?1:-1,delta=side*(w.last[1]-w.first[1]),move=side*100*Math.log(w.last[2]/w.first[2]);
 if(!Number.isFinite(delta)||!Number.isFinite(move))return price+q.fx;
 const f=v=>v>0?'favorevole':v<0?'sfavorevole':'stabile';
 return price+'Contro '+other+' ('+day(w.first[0])+'–'+day(w.last[0])+'), il differenziale governativo 2Y è '+f(delta)+' e il cambio è '+f(move)+' per '+c+'. '+(Math.abs(delta)<.5||Math.abs(move)<.05?'Il movimento è contenuto; non dà una conferma robusta.':Math.sign(delta)===Math.sign(move)?'Il movimento è coerente con i rendimenti relativi, non ne dimostra la causalità.':'La divergenza riduce la convinzione nella lettura dei tassi.')+' È un confronto bilaterale, non una misura del repricing OIS né un segnale operativo.';
}
function fxqCountryWatch(c,m,q){
 const candidates=m.areas.filter(a=>a.area!=='Inflazione'&&Number.isFinite(a.score)).map(a=>({a,row:fxqCountryArea(a).row})).filter(x=>x.row);
 candidates.sort((a,b)=>(Number(b.a.score<0)-Number(a.a.score<0))||(Math.abs(b.row.speedRank||0)-Math.abs(a.row.speedRank||0)));
 const why={Attività:'Una stabilizzazione della domanda ridurrebbe il rischio di rallentamento; un’ulteriore flessione lo rafforzerebbe.',Lavoro:'Un recupero del lavoro può sostenere redditi e consumi; un peggioramento renderebbe la domanda più vulnerabile.',Immobiliare:'Una stabilizzazione è un possibile segnale di trasmissione dei tassi; verificare se arriva anche al credito.',Credito:'Un miglioramento del credito può facilitare spesa e investimenti; non equivale automaticamente a domanda più forte.',Anticipatori:'Verificare se il segnale prospettico si trasferisce ai dati effettivi di produzione e domanda.'};
 const selected=candidates.slice(0,2).map(({a,row})=>({i:D.macro[c].findIndex(s=>s.label===row.label),name:a.area+' · '+row.label,why:fxqCountryEvidence(row)+' '+why[a.area]})).filter(x=>x.i>=0);
 const result=[...selected];for(const w of q.watch.slice(0,2)){if(result.length>=2)break;if(!result.some(x=>x.i===w.i))result.push(w);}
 return [...result,q.watch[2]].filter(Boolean);
}
const fxqPriorMv02CountryV1=mv02Country;
mv02Country=function(c,m){
 const q=fxqPriorMv02CountryV1(c,m);
 return {...q,macro:fxqCountryMacro(c,m,q),bank:fxqCountryPolicy(c,m,q),fx:fxqCountryFX(c,m,q),watch:fxqCountryWatch(c,m,q)};
};
'''

def integrate_macro_narrative(out):
    s=out.decode('utf-8');anchor='const mv02DeskPrev=macroDesk;'
    if s.count(anchor)!=1:
        raise ValueError('Canonical Macro G8 / Atlas narrative anchor changed')
    if 'fxqPriorMv02CountryV1' in s:
        raise ValueError('Macro narrative already integrated')
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')
