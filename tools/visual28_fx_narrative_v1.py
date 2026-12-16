"""Editorial only: preserve the full-G8 gate, historic archive, and model outputs."""
JS=r"""
function fxqPairReadV1(q,x,full,bilateral){
 const v=Number.isFinite, a=q.a,b=q.b, name=a+'/'+b, fmt=n=>signed(n,2)+'%', fav=s=>s>0?a:b;
 const macro=!v(q.gap)?'Copertura macro insufficiente per confrontare le due economie.':!q.side?'La diffusione del ciclo non distingue le due economie.':'La diffusione del ciclo favorisce '+q.fav+' relativamente a '+(q.fav===a?b:a)+'. '+(v(q.A.speed)&&v(q.B.speed)?(q.side*(q.A.speed-q.B.speed)>0?'La velocità del ciclo accompagna il vantaggio.':q.side*(q.A.speed-q.B.speed)<0?'La velocità del ciclo lo contraddice.':'La velocità non distingue le economie.'):'La velocità relativa non è valutabile.')+' '+(v(q.A.accel)&&v(q.B.accel)?(q.side*(q.A.accel-q.B.accel)>0?'Anche l’accelerazione relativa è favorevole.':q.side*(q.A.accel-q.B.accel)<0?'L’accelerazione relativa è sfavorevole.':'L’accelerazione relativa è neutrale.'):'');
 const policy=a+': '+q.A.bank.want+'; '+b+': '+q.B.bank.want+'. Il mandato è un giudizio economico, non il repricing.';
 let market=x.validMarket?fx11MarketCopy(q,x):'Tassi e cambio: manca un confronto corrente su date comuni.';
 if(x.validMarket&&v(q.age)&&q.age>0)market+=' Il confronto termina '+q.age+' giorni prima dell’ultimo fixing: non descrive le sedute successive.';
 if(!x.validMarket&&bilateral?.two?.status==='AVAILABLE'&&v(bilateral.two.change)){
  market+=' Separatamente, dal '+day(bilateral.two.start)+' al '+day(bilateral.two.end)+', il 2Y bilaterale varia di '+signed(bilateral.two.change,1)+' pb ('+a+' meno '+b+'). Non è una conferma del fixing.';
 }else if(!x.validMarket&&bilateral?.two?.end)market+=' Ultima seduta comune dei 2Y: '+day(bilateral.two.end)+'; dato non utilizzabile come conferma corrente.';
 const m=q.m||{}, p5=m.week,p20=m.month;
 const price=x.fxOK&&m.last&&[p5,p20].every(v)?name+' al fixing del '+day(m.last[0])+': '+fmt(p5)+' su 5 e '+fmt(p20)+' su 20 intervalli. '+(Math.sign(p5)===Math.sign(p20)&&p5!==0?'Entrambi gli orizzonti favoriscono '+fav(p5)+'.':p5===0&&p20===0?'I due orizzonti sono stabili.':'I due orizzonti non danno una direzione uniforme.'):'Fixing: storico insufficiente o arretrato per la lettura 5/20.';
 const cot=x.cotOK&&a!=='USD'&&b!=='USD'?('COT · '+day(q.A.cot.date)+': '+fx11COT(q,x)):'COT: non uso i contratti come confronto diretto della coppia'+(a==='USD'||b==='USD'?' (indice USD e futures valutari non equivalenti)':' su rilevazioni non allineate o arretrate')+'.';
 const forward=x.forwardOK?fx11Forward(q,x):'Forward 1Y1Y: '+(x.forwardDate?'ultimo riferimento '+day(x.forwardDate)+' non corrente.':'dati omogenei non disponibili.');
 const hold=!full?.ok;
 const thesis=hold?'La lettura è descrittiva; il confronto completo G8 resta sospeso. Non attribuisco un LONG o SHORT corrente.':
 'La direzione del modello G8 resta distinta dal solo confronto macro e dal timing. '+(full.z?.stable&&full.z?.aligned&&!full.z?.wrong?'Il confronto integrato è coerente, ma non determina una probabilità di successo.':'Le conferme del modello integrato non sono complete.');
 const watch=hold?'Prima di rivalutare la tesi occorrono copertura G8 valida e tassi e prezzo coerenti sulle stesse sedute. Un cambio di direzione del ciclo o una divergenza persistente tra spread e fixing richiedono un riesame.':
 !full.z?.d?'Prima di formulare uno scenario direzionale serve un vantaggio relativo netto.':
 'Per confermare l’orientamento del modello, verificare che la forza relativa di '+fav(full.z.d)+' persista, i tassi brevi e il cambio concordino e gli eventi non alterino il quadro. Una perdita del vantaggio ciclico o una divergenza persistente tra tassi e prezzo invalida la conferma, non implica automaticamente il segnale opposto.';
 return {macro,policy,market,price,cot,forward,thesis,watch};
}
function fxqPairOverviewReadV1(qs,ready){
 const total=qs.length,n=qs.filter(z=>z.x.validMarket).length,p=qs.filter(z=>z.x.fxOK).length;
 return (ready?'Il modello G8 è disponibile.':'Il modello G8 è sospeso: l’ultima classifica resta nell’archivio, non è un ranking corrente.')+' Letture disponibili: '+p+'/'+total+' coppie con fixing recente; '+n+'/'+total+' con confronto 2Y e cambio su date comuni utilizzabili. La validità del prezzo non implica la validità del ranking né una tesi operativa. Apri la coppia per distinguere ciclo, tassi, fixing, posizionamento e cosa può cambiare il quadro.';
}
const fxqPriorPairOverviewV1=fv01Overview,fxqPriorPairDetailV1=fv01Detail;
fv01Overview=function(b,qs){
 const html=fxqPriorPairOverviewV1(b,qs),ready=fv12Review().ok,t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector(ready?'.fv01-hero':'.fv17-hold'),p=hero?.querySelector(':scope > p');
 if(!p)throw new Error('Forex overview narrative anchor missing');
 p.textContent=fxqPairOverviewReadV1(qs,ready);
 return t.innerHTML;
};
fv01Detail=function(q,x){
 const html=fxqPriorPairDetailV1(q,x),r=fv12Review(),v=fv13Review(),ready=r.ok&&v.ok,z=ready?v.rows.find(z=>z.p===q.pair):null;
 const read=fxqPairReadV1(q,x,{ok:ready&&!!z,z},fx26Bilateral(q.pair));
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector(ready?'#fx-current-judgment':'.fv17-hold');
 const p=hero?.querySelector(':scope > p');
 if(!p)throw new Error('Forex detail narrative anchor missing');
 p.textContent=[read.thesis,read.macro,read.policy].join(' ');
 const paragraph=(after,value)=>{const el=document.createElement('p');el.textContent=value;after.after(el);return el;};
 const market=paragraph(p,[read.market,read.price].join(' '));
 const positioning=paragraph(market,[read.cot,read.forward].join(' '));
 if(ready){
  const w=hero.querySelector(':scope > .mv02-reading:not(.fx26-bilateral) p');if(w)w.textContent=read.watch+' '+w.textContent;
 }else{
  const stamp=hero.querySelector(':scope > p.mv02-unit');
  if(!stamp)throw new Error('Historical date label missing');
  paragraph(positioning,read.watch);
 }
 return t.innerHTML;
};
"""
def integrate_fx_narrative(out):
    s=out.decode('utf-8')
    anchor="</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"
    if s.count(anchor)!=1 or 'fxqPriorPairOverviewV1' in s or 'const fx30PrevOverview=fv01Overview' not in s:raise ValueError('Canonical FX narrative anchor changed')
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')
