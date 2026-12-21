"""Conservative editorial layer for the existing Rates & OIS main desk."""
JS=r"""
function fxqRatesCurveReadV1(g,r){
 const v=Number.isFinite, bp=x=>signed(x,1)+' pb', get=(s,d)=>s?.dates?.includes(d)?s.values[s.dates.indexOf(d)]:null;
 if(!g||g.status!=='OK'||![g.delta_a_bp,g.delta_b_bp,g.spread_bp,g.spread_change_bp].every(v))return {text:'Governativi: confronto 2Y/10Y non verificato.',watch:'Attendere dati della stessa seduta.'};
 const a=g.delta_a_bp,b=g.delta_b_bp,d=g.spread_change_bp, shape=Math.abs(d)<.5?'pendenza quasi invariata':d>0?'irripidimento':'appiattimento';
 const mode=a>0&&b>0?(d>.5?'bear steepening (il lungo sale di più)':d<-.5?'bear flattening (il breve sale di più)':'rialzo quasi parallelo'):a<0&&b<0?(d>.5?'bull steepening (il breve scende di più)':d<-.5?'bull flattening (il lungo scende di più)':'calo quasi parallelo'):'movimento misto o una scadenza stabile';
 const lens=Math.abs(a)>Math.abs(b)+.5?'Il biennale si muove di più: verificare se le aspettative sui tassi ufficiali spiegano il movimento.':Math.abs(b)>Math.abs(a)+.5?'Il decennale si muove di più: non è sufficiente una spiegazione legata alla banca centrale.':'Le due scadenze si muovono di ampiezza simile.';
 const change=s=>{const x=get(s,g.from),y=get(s,g.to);return v(x)&&v(y)?100*(y-x):null;};
 const nom=change(r?.history10),real=change(r?.real),be=change(r?.breakeven),tp=change(r?.term_premium);
 let long='Non abbiamo reale 10Y e breakeven 10Y riconciliati sulle stesse date: nessuna attribuzione del movimento lungo.';
 if([nom,real,be].every(v)&&Math.abs(nom-b)<=.5&&Math.abs(nom-real-be)<=1){
   long='Sulle stesse date: reale 10Y '+bp(real)+', breakeven '+bp(be)+'. '+(Math.abs(real)>Math.abs(be)+.5?'La componente reale si muove di più.':Math.abs(be)>Math.abs(real)+.5?'La compensazione per l’inflazione si muove di più.':'Movimenti di ampiezza simile.')+' Il breakeven include premi di rischio e liquidità, non solo inflazione attesa.';
 }
 if(v(tp))long+=' Stima del term premium: '+bp(tp)+' sulla stessa finestra; non è una terza componente da sommare al reale e al breakeven.';
 return {text:'Governativi: '+day(g.from)+'–'+day(g.to)+' ('+g.intervals+' intervalli comuni): 2Y '+bp(a)+', 10Y '+bp(b)+'. Pendenza 10Y meno 2Y: '+bp(g.spread_bp)+' ('+(g.spread_bp<0?'curva invertita':g.spread_bp>0?'curva positiva':'curva piatta')+'), variazione '+bp(d)+': '+shape+', '+mode+'. '+lens+' '+long,
 watch:'Un’inversione o una variazione della pendenza non dimostra una recessione. Controllare crescita, inflazione, premio a termine e domanda/offerta di duration, senza attribuire il movimento a un driver non misurato.'};
}
function fxqRatesPricingReadV1(q,g){
 const v=Number.isFinite, nodes=q?.nodes||{}, arr=['3m','6m','12m'].map(k=>nodes[k]), moves=arr.map(n=>n?.weekly_change_bp);
 const comparable=!!q?.weekly_comparison_verified&&moves.every(v);
 const direct=comparable&&['OIS','FUTURES'].includes(q.kind);
 const up=comparable&&moves.every(x=>x>0),down=comparable&&moves.every(x=>x<0);
 const title=!comparable?'Repricing monetario da confermare':!direct?'Indicazioni del proxy, non repricing OIS':up?'Tassi impliciti in rialzo':down?'Tassi impliciti in calo':'Repricing non uniforme';
 let link='Non attribuisco il movimento governativo al pricing senza una finestra comune e uno strumento confrontabile.';
 const same=direct&&g?.status==='OK'&&arr.every(n=>n.as_of===g.to&&n.weekly_reference===g.from);
 if(same&&v(g.delta_a_bp)){
  const s=moves[1], y=g.delta_a_bp;
  link=Math.abs(s)<.5||Math.abs(y)<.5?'Pricing a sei mesi e 2Y sulla stessa finestra, ma almeno un movimento è contenuto.':Math.sign(s)===Math.sign(y)?'Pricing a sei mesi e 2Y si muovono nella stessa direzione: riscontro coerente con le attese monetarie, non prova causale.':'Pricing a sei mesi e 2Y divergono: non attribuire il movimento esclusivamente alle attese monetarie.';
 }
 return {title,text:q?.narrative||'Pricing non validato.',link};
}
function fxqRatesForwardReadV1(s){
 const valid=Number.isFinite, last=s?.at(-1);
 if(!last||!valid(last[1]))return 'Forward 1Y1Y: non disponibile su una fonte omogenea.';
 const body='Forward 1Y1Y (tasso implicito del secondo anno): '+num(last[1],3)+'% al '+day(last[0])+'.';
 const changes=[5,20].filter(n=>s.length>n&&valid(s.at(-1-n)[1])).map(n=>n+' intervalli osservati: '+signed(100*(last[1]-s.at(-1-n)[1]),1)+' pb dal '+day(s.at(-1-n)[0]));
 return body+' '+(changes.length?changes.join('; ')+'.':'Confronti a 5 e 20 intervalli non disponibili.')+' Serie Eurex omogenea; non una previsione puntuale del tasso ufficiale.';
}
function fxqRatesGlobalReadV1(evidence,curves){
 const groups={};for(const [c,g] of Object.entries(curves))if(g?.status==='OK'&&[g.delta_a_bp,g.delta_b_bp,g.spread_change_bp].every(Number.isFinite)){
  const k=day(g.from)+'–'+day(g.to);(groups[k]??=[]).push([c,g]);
 }
 const list=Object.entries(groups).sort((a,b)=>b[1].length-a[1].length).map(([k,rs])=>{
  const by=(f,test)=>rs.filter(([,g])=>test(g[f])).map(([c])=>c);
  const describe=(title,f,tol)=>[by(f,v=>v>tol),by(f,v=>v< -tol),by(f,v=>Math.abs(v)<=tol)].map((ccys,i)=>ccys.length?title+' '+['in rialzo','in calo','quasi stabile'][i]+' '+ccys.join(', '):'').filter(Boolean).join('; ');
  const shapes=[by('spread_change_bp',v=>v>.5),by('spread_change_bp',v=>v<-.5),by('spread_change_bp',v=>Math.abs(v)<=.5)].map((ccys,i)=>ccys.length?['irripidimento','appiattimento','pendenza quasi invariata'][i]+': '+ccys.join(', '):'').filter(Boolean).join('; ');
  return k+': '+describe('2Y','delta_a_bp',.5)+'. '+describe('10Y','delta_b_bp',.5)+'. '+shapes+'.';
 });
 const pricingGroups={};
 for(const [c,q] of Object.entries(evidence)){
  const nodes=['3m','6m','12m'].map(k=>q?.nodes?.[k]);
  if(!q?.weekly_comparison_verified||!nodes.every(n=>n&&Number.isFinite(n.weekly_change_bp)&&n.as_of&&n.weekly_reference))continue;
  if(!nodes.every(n=>n.as_of===nodes[0].as_of&&n.weekly_reference===nodes[0].weekly_reference))continue;
  const kind=q.kind==='OIS'?'OIS':q.kind==='FUTURES'?'Futures':'Proxy o riferimenti secondari';
  const key=kind+' · '+day(nodes[0].weekly_reference)+'–'+day(nodes[0].as_of);
  const moves=nodes.map(n=>n.weekly_change_bp);
  (pricingGroups[key]??=[]).push([c,moves.every(v=>v>.5)?'rialzo diffuso':moves.every(v=>v<-.5)?'calo diffuso':moves.every(v=>Math.abs(v)<=.5)?'quasi invariati':'non uniforme']);
 }
 const pricing=Object.entries(pricingGroups).map(([label,rows])=>label+': '+rows.map(([c,d])=>c+' '+d).join(', ')+'.');
 return {title:'Il breve e il lungo vanno letti su date omogenee',text:'Governativi, finestre archiviate: '+(list.length?list.join(' '):'nessuna curva comparabile.')+' Il 2Y è sensibile al repricing monetario; il 10Y incorpora anche crescita, inflazione, premio a termine e domanda di duration. Le variazioni non dimostrano quale driver domini.',pricing:'Pricing sulle tre scadenze: '+(pricing.length?pricing.join(' '):'nessun confronto omogeneo verificato.')+' OIS, futures e proxy non sono intercambiabili; finestre differenti non permettono una graduatoria G8 unica né probabilità di decisione.'};
}
function fxqRatesPairReadV1(pair,rows,stale){
 const a=pair.slice(0,3),b=pair.slice(3),last=rows.at(-1),first=last?rows.filter(p=>Date.parse(p[0])<=Date.parse(last[0])-7*864e5).at(-1):null;
 if(!last||!first||(Date.parse(last[0])-Date.parse(first[0]))/864e5>11)return 'Differenziale '+a+' meno '+b+': confronto settimanale su date comuni non disponibile.';
 const d=last[1]-first[1], fx=100*(last[2]/first[2]-1);
 if(!Number.isFinite(d)||!Number.isFinite(fx)||first[2]<=0||last[2]<=0)return 'Confronto relativo non validato.';
 const facts='Dal '+day(first[0])+' al '+day(last[0])+' (finestra settimanale comune): spread 2Y '+a+' meno '+b+' '+signed(d,1)+' pb; '+a+'/'+b+' '+signed(fx,2)+'%.';
 if(stale)return facts+' Confronto storico, non conferma corrente del cambio.';
 if(Math.abs(d)<.1||Math.abs(fx)<.05)return facts+' Movimento contenuto: conferma direzionale insufficiente.';
 return facts+' '+(Math.sign(d)===Math.sign(fx)?'Il cambio conferma la direzione del differenziale a favore di '+(d>0?a:b)+', senza dimostrarne la causalità.':'Il cambio diverge dal differenziale: verificare rischio globale, flussi e posizionamento senza presumere quale driver domini.')+' Una conferma dei tassi non equivale a un trade.';
}
const fxqPriorRatesPairV1=rv03Pair;
rv03Pair=function(){
 const html=fxqPriorRatesPairV1(),pair=state.spreadPair||'EURUSD',rows=matchedMarket(pair);
 const t=document.createElement('template');t.innerHTML=html;const p=t.content.querySelector('#rv03-relative > p');
 if(!p)throw new Error('Rates FX paragraph missing');
 p.textContent=fxqRatesPairReadV1(pair,rows,!rows.length||pairRatesStale(pair,rows));
 return t.innerHTML;
};
"""
def integrate_rates_narrative(out):
    s=out.decode('utf-8')
    anchor='function fxqMainRatesDeskV1(html,c){'
    start='   const q=evidence[c],g=curves[c],nodes=q?.nodes||{};'
    end="   if(cards[1]){const old=cards[1];"
    glob='   const valid=Object.entries(evidence).filter(([,q])=>q.weekly_comparison_verified);'
    globend="   guide('Cosa aspettarmi e cosa controllare',"
    if any(s.count(x)!=1 for x in [anchor,start,end,glob,globend]):raise ValueError('Canonical rates editorial anchors changed')
    i,j=s.index(start),s.index(end)
    s=s[:i]+"""   const q=evidence[c],g=curves[c],r=D.rates[c];
   const p=fxqRatesPricingReadV1(q,g),curve=fxqRatesCurveReadV1(g,r);
   title.textContent=p.title;
   para(p.text);para(curve.text);para(p.link);para(fxqRatesForwardReadV1(pc09Series(c)));
   guide('Cosa monitorare',curve.watch+' Per il Forex confrontare il 2Y con quello dell’altra valuta e verificare la reazione del cambio sulla stessa finestra.');
"""+s[j:]
    i,j=s.index(glob),s.index(globend)
    s=s[:i]+"""   const read=fxqRatesGlobalReadV1(evidence,curves);
   title.textContent=read.title;
   para(read.text);para(read.pricing);
"""+s[j:]
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')
