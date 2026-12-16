"""Refine existing cross-asset editorials without modifying data or charts."""
JS=r"""
function fxqCrossWindowV1(keys,asOf){
 const valid=Number.isFinite,series=keys.map(k=>D.cross[k]),hist=series.map(x=>x?.history||[]);
 if(hist.some(a=>new Set(a.map(x=>x[0])).size!==a.length))return null;
 const maps=hist.map(a=>new Map(a.filter(([d,v])=>/^\d{4}-\d{2}-\d{2}$/.test(d)&&d<=asOf&&valid(v)&&v>0)));
 const dates=[...maps[0].keys()].filter(d=>maps.every(m=>m.has(d))).sort(),end=dates.at(-1),start=dates.at(-6),old=dates.at(-11),month=dates.at(-21),prev=dates.at(-2);
 if(!start||!end)return null;
 const delta=(k,a,b)=>k==='VIX'?b-a:k.endsWith('_OAS')?(b-a)*100:100*(b/a-1);
 const age=ratesDateAge(end,asOf),fresh=valid(age)&&age>=0&&series.every(x=>{const a=ratesDateAge(x.date,asOf);return valid(a)&&a>=0&&a<=x.max_source_age_days&&age<=x.max_source_age_days;});
 return {start,end,old,month,prev,fresh,rows:keys.map((k,i)=>{const m=maps[i],d=x=>x?delta(k,m.get(x),m.get(end)):null;return {k,level:m.get(end),five:d(start),previous:old?delta(k,m.get(old),m.get(start)):null,month:d(month),last:d(prev)};})};
}
function fxqCrossRegimeV1(sp,vix,hy){
 if(![sp,vix,hy].every(Number.isFinite))return 'missing';
 return sp<0&&vix>0&&hy>0?'stress':sp>0&&vix<0&&hy<0?'relief':'mixed';
}
function fxqCrossPaceV1(w){
 if(!w)return 'Finestra comune non disponibile.';
 const unit=k=>k==='VIX'?' punti':k.endsWith('_OAS')?' pb':'%',v=Number.isFinite;
 const labels={SP500:'S&P 500',NASDAQCOM:'Nasdaq Composite',DJIA:'Dow Jones',SX5E:'Euro Stoxx 50',VIX:'VIX',IG_OAS:'IG',HY_OAS:'HY'};
 return w.rows.map(r=>{const s=labels[r.k]||r.k,d=r.five,p=r.previous;return s+' '+signed(d,2)+unit(r.k)+(v(p)?(Math.sign(d)*Math.sign(p)<0?' (direzione invertita)':Math.abs(d)>Math.abs(p)+.01?' (movimento più ampio)':Math.abs(d)<Math.abs(p)-.01?' (movimento meno ampio)':' (ampiezza simile)'):' (finestra precedente insufficiente)');}).join('; ')+'.'+(w.old?' Confronto con i cinque intervalli comuni precedenti dal '+day(w.old)+' al '+day(w.start)+'.':'');
}
function fxqCrossRatesV1(w){
 const r=D.rates.USD,valid=Number.isFinite;
 if(!w||!r)return 'Treasury: confronto comune non disponibile.';
 const change=s=>{const a=s?.dates?.indexOf(w.start),b=s?.dates?.indexOf(w.end);return a>=0&&b>=0&&valid(s.values[a])&&valid(s.values[b])?100*(s.values[b]-s.values[a]):null;};
 const two=change(r.history2),ten=change(r.history10),roll=r.benchmark_roll_date;
 if(!valid(two)||!valid(ten)||(roll&&w.start<roll&&roll<=w.end))return 'Treasury 2Y/10Y: date o benchmark non allineati; nessuna attribuzione ai tassi.';
 return 'Treasury sulla stessa finestra: 2Y '+signed(two,1)+' pb, 10Y '+signed(ten,1)+' pb. '+(Math.abs(two)>Math.abs(ten)+.5?'Il movimento è più ampio sul breve: verificare il repricing monetario.':Math.abs(ten)>Math.abs(two)+.5?'Il movimento è più ampio sul lungo: verificare crescita, inflazione e premio a termine.':'I due movimenti hanno ampiezza simile.')+' Non basta per identificare lo shock dominante.';
}
function fxqCrossOverviewV1(asOf){
 const w=fxqCrossWindowV1(['SP500','VIX','HY_OAS'],asOf);
 if(!w)return {title:'Confronto cross-asset insufficiente',body:'Mancano sei sedute comuni per azioni, VIX e credito.',watch:'Attendiamo dati omogenei.',pace:'Nessuna dinamica verificabile.'};
 const [sp,v,hy]=w.rows,mode=fxqCrossRegimeV1(sp.five,v.five,hy.five),last=fxqCrossRegimeV1(sp.last,v.last,hy.last);
 const fresh=w.fresh;
 const title=!fresh?'Cross-Asset: giudizio corrente sospeso':mode==='stress'?'Pressione sul rischio confermata da azioni, volatilità e credito':mode==='relief'?'Riduzione dello stress confermata dai tre mercati':'Segnali cross-asset non uniformi';
 const body='Finestra comune '+day(w.start)+'–'+day(w.end)+': S&P 500 '+signed(sp.five,2)+'%, VIX '+signed(v.five,2)+' punti, HY '+signed(hy.five,1)+' pb. '+(!fresh?'Lettura storica, non corrente. ':'')+(mode==='stress'?'Azioni in calo, protezione più costosa e maggiore premio sul credito sono coerenti con maggiore cautela.':mode==='relief'?'Azioni in rialzo con volatilità e premio sul credito in calo sono coerenti con minore stress.':'Le misure non si confermano tutte; la sola Borsa non basta per giudicare il rischio.')+' '+(last==='stress'?'L’ultima seduta comune mostra maggiore pressione.':last==='relief'?'L’ultima seduta comune mostra attenuazione della pressione.':'L’ultima seduta comune dà segnali misti.')+' Non prova liquidazioni, coperture o flussi specifici.';
 const later=fresh?crossLaterEvidence(crossFreshness(asOf)):{text:'',stress:false};
 const watch=!fresh?'Attendere aggiornamento su date comuni.':later.stress?'Le osservazioni successive indicano cautela; attendere anche il credito sulle stesse sedute.':mode==='stress'?'Una ripresa azionaria accompagnata da VIX e spread in calo indebolirebbe la lettura difensiva; un nuovo peggioramento la confermerebbe.':mode==='relief'?'Un rialzo di VIX e spread mentre le azioni resistono ridurrebbe la conferma positiva.':'Verificare quale direzione trova conferma in tutti e tre i mercati.';
 return {title,body:body+(later.text||''),watch,pace:fxqCrossPaceV1(w)+' '+fxqCrossRatesV1(w)};
}
const fxqPriorCaEquityV1=caEquity,fxqPriorCaVolV1=caVol,fxqPriorCaCreditV1=caCredit,fxqPriorCaFXV1=caFX;
function fxqCrossTabV1(html,keys,asOf){
 const w=fxqCrossWindowV1(keys,asOf),t=document.createElement('template');t.innerHTML=html;const p=t.content.querySelector('.panel > p');
 if(!p)throw new Error('Cross-asset tab paragraph missing');
 const n=document.createElement('p');n.textContent=(w&&!w.fresh?'Lettura storica: non descrive il quadro corrente. ':'')+fxqCrossPaceV1(w);
 p.after(n);return t.innerHTML;
}
caEquity=function(){return fxqCrossTabV1(fxqPriorCaEquityV1(),['SP500','NASDAQCOM','DJIA','SX5E'],calendarToday());};
caVol=function(){return fxqCrossTabV1(fxqPriorCaVolV1(),['SP500','VIX'],calendarToday());};
caCredit=function(){return fxqCrossTabV1(fxqPriorCaCreditV1(),['IG_OAS','HY_OAS'],calendarToday());};
caFX=function(){
 const t=document.createElement('template');t.innerHTML=fxqPriorCaFXV1();const p=t.content.querySelector('.panel > p'),w=fxqCrossWindowV1(['SP500','VIX','HY_OAS'],calendarToday());
 if(!p)throw new Error('Cross-asset FX paragraph missing');
 if(w){const m=new Map(pairSeries('AUDJPY')),a=m.get(w.start),b=m.get(w.end);if(Number.isFinite(a)&&a>0&&Number.isFinite(b)){
  const move=100*(b/a-1),[sp,v,hy]=w.rows.map(r=>r.five),regime=fxqCrossRegimeV1(sp,v,hy);
  p.textContent+=' '+(!w.fresh?'Nella finestra storica':'Sulle date comuni')+' AUD/JPY '+signed(move,2)+'%: '+(regime==='stress'&&move<0||regime==='relief'&&move>0?'movimento coerente con il quadro del rischio, non prova del driver.':'nessuna conferma netta del quadro del rischio.')+' '+fxqCrossRatesV1(w);
 }}
 return t.innerHTML;
};
"""
def integrate_cross_narrative(out):
    s=out.decode('utf-8')
    anchor="function caDesk(){"
    old="function crossCall(){"
    end="function crossChart(){"
    needle="(check.ok?'':'Lettura storica, non corrente. ')+t"
    if any(s.count(x)!=1 for x in [anchor,old,end,needle]) or 'fxqCrossOverviewV1' in s:raise ValueError('Canonical cross-asset narrative anchors changed')
    i,j=s.index(old),s.index(end,s.index(old))
    s=s[:i]+"""function crossCall(){const q=fxqCrossOverviewV1(calendarToday());return deskCall(q.title,q.body,q.watch);}

"""+s[j:]
    s=s.replace(needle,"fxqCrossOverviewV1(calendarToday()).pace",1)
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')
