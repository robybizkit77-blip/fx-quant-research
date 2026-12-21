"""Editorial reading of existing liquidity, credit, and risk observations."""
JS=r"""
function fxqLiqTrendV1(r,asOf){
 if(!r)return {ok:false,text:'Indicatore non disponibile.'};
 const v=Number.isFinite,p=lrPoints(r.item).filter(([d,x])=>d<=asOf&&v(x)),last=p.at(-1),prev=p.at(-2),prior=p.at(-3);
 if(!last||!prev||new Set(p.map(x=>x[0])).size!==p.length)return {ok:false,text:'Periodi insufficienti o duplicati: nessuna dinamica verificabile.'};
 const f=String(r.item.frequency|| (r.type==='spread'?'daily':'')).toLowerCase(),freq=({d:'daily',w:'weekly',m:'monthly',q:'quarterly',s:'semiannual'})[f]||f;
 const late=ratesDateAge(last[0],asOf),lim={daily:7,weekly:21,monthly:100,quarterly:210,semiannual:400}[freq];
 const d=(x,y)=>r.type==='stock'?(x>0?100*(y/x-1):null):r.type==='spread'?100*(y-x):y-x;
 const delta=d(prev[1],last[1]),old=prior?d(prior[1],prev[1]):null;
 const mo=(x,y)=>12*(+y.slice(0,4)- +x.slice(0,4))+(+y.slice(5,7)- +x.slice(5,7));
 const step=(x,y)=>{const k=ratesDateAge(x,y);return freq==='daily'?k>=1&&k<=4:freq==='weekly'?k>=5&&k<=9:freq==='monthly'?mo(x,y)===1:freq==='quarterly'?mo(x,y)===3:freq==='semiannual'?mo(x,y)===6:false;};
 const latestStep=step(prev[0],last[0]);
 const regular=!!prior&&step(prior[0],prev[0])&&latestStep;
 const stale=!v(late)||!v(lim)||late<0||late>lim;
 if(!v(delta))return {ok:false,text:'Variazione non calcolabile.'};
 const eps=.00001,sg=n=>Math.abs(n)<eps?0:Math.sign(n);
 let pace='';
 if(regular&&v(old)){
  pace=sg(delta)===0?'L’ultima variazione è stabile.':sg(old)===-sg(delta)?'La direzione dell’ultima variazione si è invertita: da confermare nei prossimi periodi.':Math.abs(delta)>Math.abs(old)+eps?'Il movimento è più ampio della variazione precedente.':Math.abs(delta)<Math.abs(old)-eps?'Il movimento è meno ampio della variazione precedente.':'Il movimento ha ampiezza simile alla variazione precedente.';
 }else pace='Cadenza o storico insufficienti per confrontare la velocità.';
 const l=r.item.label,u=r.item.unit||'';
 let meaning='';
 if(/YoY|crescita annua/i.test(l+' '+u)&&r.type==='rate')meaning=last[1]>0?(delta<0?'Il tasso annuo resta positivo ma rallenta: non è una contrazione dello stock.':delta>0?'Il tasso annuo positivo aumenta: non equivale a nuovi finanziamenti erogati.':'La crescita annua resta positiva e invariata.'):(last[1]<0?'Il tasso annuo è negativo: il livello è inferiore a un anno prima.':'Il tasso annuo è nullo.');
 else if(r.type==='stock')meaning='Movimento dello stock, non flusso di nuovi prestiti.';
 else if(r.type==='survey'&&/^(SLOOS|BLS).*standard/i.test(l))meaning=last[1]>0?'Il saldo netto indica irrigidimento degli standard.':last[1]<0?'Il saldo netto indica allentamento degli standard.':'Il saldo netto degli standard è nullo.';
 else if(r.type==='survey')meaning='Il saldo deve essere letto secondo la convenzione della singola survey; non indica direttamente erogazioni.';
 else if(/tasso/i.test(l)&&r.type==='rate')meaning=delta>0?'Il costo osservato dei nuovi prestiti aumenta: possibile freno alla domanda.':delta<0?'Il costo osservato dei nuovi prestiti diminuisce: possibile sollievo per nuovi debitori.':'Il costo osservato dei nuovi prestiti è invariato.';
 const level=(r.type==='rate'||r.type==='spread')&&/percent|%/i.test(u)?'Livello '+num(last[1],2)+'% al '+day(last[0])+'. ':r.type==='survey'?'Saldo o indice '+num(last[1],2)+' al '+day(last[0])+'. ':'';
 return {ok:!stale&&latestStep,delta,last:last[0],previous:prev[0],frequency:freq,text:(stale?'Dato storico o frequenza non verificata: non estrapolare. ':'')+(!latestStep?'Intervallo non confrontabile: non interpretare come variazione periodica. ':'')+level+pace+(meaning?' '+meaning:'')};
}
function fxqLiqRiskV1(risk,asOf){
 const v=Number.isFinite,points=risk.map(r=>lrPoints(r.item).filter(x=>x[0]<=asOf&&v(x[1])));
 if(points.some(p=>new Set(p.map(x=>x[0])).size!==p.length))return 'Spread IG/HY USA: rilevazioni duplicate; confronto sospeso.';
 const maps=points.map(p=>new Map(p)),dates=maps.length===2?[...maps[0].keys()].filter(d=>maps[1].has(d)).sort():[],end=dates.at(-1),start=dates.at(-6),old=dates.at(-11),age=end?ratesDateAge(end,asOf):null;
 if(!start||!v(age)||age<0||age>7)return 'Spread IG/HY USA: finestra comune recente non disponibile; non deduco lo stress attuale.';
 const [ig,hy]=maps.map(m=>100*(m.get(end)-m.get(start))),s=x=>Math.abs(x)<.01?0:Math.sign(x);
 const read=s(ig)>0&&s(hy)>0?'Entrambi i premi si ampliano: il mercato richiede più compensazione per il credito.':s(ig)<0&&s(hy)<0?'Entrambi i premi si restringono: il mercato richiede meno compensazione per il credito.':'Il movimento dei due segmenti non è uniforme.';
 const pace=old?maps.map((m,i)=>{const prev=100*(m.get(start)-m.get(old)),now=i?hy:ig;return (i?'HY':'IG')+': '+(s(now)*s(prev)<0?'direzione invertita':Math.abs(now)>Math.abs(prev)+.01?'movimento più ampio':Math.abs(now)<Math.abs(prev)-.01?'movimento meno ampio':'ampiezza simile');}).join('; ')+'. ':'Confronto con i cinque intervalli precedenti insufficiente. ';
 const ctx=['SP500','VIX'].map(k=>new Map(D.cross[k]?.history||[]));
 let cross='Azioni e VIX non disponibili sulle stesse date: nessuna conferma cross-asset.';
 if(ctx.every(m=>v(m.get(start))&&v(m.get(end))&&m.get(start)>0)){
  const eq=100*(ctx[0].get(end)/ctx[0].get(start)-1),vx=ctx[1].get(end)-ctx[1].get(start);
  cross='Stessa finestra: S&P 500 '+signed(eq,2)+'%, VIX '+signed(vx,2)+' punti. '+(s(ig)>0&&s(hy)>0&&eq<0&&vx>0?'Segnali coerenti con maggiore cautela sul rischio.':s(ig)<0&&s(hy)<0&&eq>0&&vx<0?'Segnali coerenti con minore stress.':'Il quadro cross-asset non è uniforme.')+' Non identifica i flussi degli operatori.';
 }
 return 'Cinque intervalli comuni '+day(start)+'–'+day(end)+': IG OAS '+signed(ig,1)+' pb, HY OAS '+signed(hy,1)+' pb. '+read+' '+pace+cross;
}
function fxqLiqReadV1(c,area,asOf){
 const sys=lrRows(c,'system'),cred=lrRows(c,'economy'),risk=lrRows(c,'risk');
 const primary=sys[0],loan=cred[0],money=sys.find(r=>/^(M[1234]|Broad money)/i.test(r.item.label)&&r!==primary),balance=sys.find(r=>/attivi|APF/i.test(r.item.label)&&r!==primary);
 const costs=cred.find(r=>/^Tasso/i.test(r.item.label)),standard=cred.find(r=>/standard|condizioni credito|disponibilità credito|lending attitude/i.test(r.item.label)),demand=cred.find(r=>/domanda/i.test(r.item.label));
 const fact=r=>r?r.item.label+': '+lrText(r)+' '+fxqLiqTrendV1(r,asOf).text:'';
 const separate='Le date e le misure sono diverse: non basta per concludere che le condizioni finanziarie si siano allentate o irrigidite.';
 if(area==='risk')return {body:'Riferimento di mercato USA, non indicatore locale di tutte le economie. '+risk.map(r=>r.item.label+': '+lrText(r)).join(' ')+' '+fxqLiqRiskV1(risk,asOf),parts:['Riferimento di mercato USA, non indicatore locale di tutte le economie. '+risk.map(r=>r.item.label+': '+lrText(r)).join(' '),fxqLiqRiskV1(risk,asOf)],watch:'Un ampliamento persistente degli spread può rendere più costoso rifinanziarsi; verificare se è accompagnato da maggiore volatilità e debolezza azionaria. Un restringimento coerente può ridurre lo stress, ma non dimostra nuova domanda di credito né flussi effettivi. Nessun segnale FX automatico.'};
 const a=fxqLiqTrendV1(primary,asOf),b=fxqLiqTrendV1(loan,asOf);
 const comparable=a.ok&&b.ok&&a.frequency===b.frequency&&a.last===b.last&&a.previous===b.previous;
 const relationship=comparable?(Math.sign(a.delta)!==Math.sign(b.delta)?'Le variazioni sulla stessa finestra non hanno la stessa direzione: risorse e credito possono divergere.':'Le variazioni sulla stessa finestra hanno lo stesso segno; questo non dimostra trasmissione dalle riserve ai prestiti.'):a.ok&&b.ok?'Riserve e credito hanno frequenze o periodi differenti: non confronto il segno delle variazioni come se fossero simultanee.':'Non c’è copertura temporale sufficiente per giudicare la trasmissione.';
 const system=area==='system'?[primary,money,balance].filter(Boolean).map(fact).join(' '):fact(primary);
 const finance=area==='economy'?[loan,costs,standard,demand].filter(Boolean).map(fact).join(' '):fact(loan);
 return {body:[system,finance,relationship,separate].filter(Boolean).join(' '),parts:[system,finance,relationship+' '+separate].filter(Boolean),
 watch:area==='system'?'Seguire la persistenza delle riserve e la composizione del bilancio, poi controllare moneta, offerta e domanda di credito. Una variazione delle riserve non prova maggiore capacità di prestare o acquisti di rischio.':'Verificare se il costo dei nuovi prestiti, gli standard e la domanda si muovono coerentemente con l’attività reale. La crescita dello stock può persistere anche mentre le nuove condizioni si irrigidiscono; per confermare la trasmissione servono dati successivi comparabili.'};
}
function fxqLiqDeskCallV1(title,read){
 const t=document.createElement('template');t.innerHTML=deskCall(title,read.body,read.watch);
 const p=t.content.querySelector('.desk-call > p');if(!p)throw new Error('Liquidity desk narrative missing');
 const parts=read.parts||[read.body];p.textContent=parts[0];let prev=p;
 for(const body of parts.slice(1)){const n=document.createElement('p');n.textContent=body;prev.after(n);prev=n;}
 return t.innerHTML;
}
"""
def integrate_liquidity_narrative(out):
    s=out.decode('utf-8')
    anchor='function lrDesk(c){'
    start="const body=area==='risk'?'Gli spread USA offrono"
    end=";return heading('liquidity','Dalle risorse del sistema"
    graph="esc(lrInterpret(r,area))"
    hero="deskCall(area==='risk'?'Il premio per il rischio · mercato USA':names[c]+' · lettura della trasmissione',body,watch)"
    if any(s.count(x)!=1 for x in [anchor,start,end,graph,hero]):raise ValueError('Canonical liquidity narrative anchors changed')
    i,j=s.index(start),s.index(end,s.index(start))
    s=s[:i]+"const read=fxqLiqReadV1(c,area,calendarToday()),body=read.body,watch=read.watch"+s[j:]
    s=s.replace(hero,"fxqLiqDeskCallV1(area==='risk'?'Il premio per il rischio · mercato USA':names[c]+' · lettura della trasmissione',read)",1)
    s=s.replace(graph,"esc(lrInterpret(r,area)+' '+fxqLiqTrendV1(r,calendarToday()).text)",1)
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')
