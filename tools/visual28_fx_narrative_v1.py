"""Forex editorial and independent observed-price comparison; preserve the full-G8 gate and archive."""
JS=r"""


/* Official FSO seasonally-adjusted series reconciled in full 20 Dec 2026.
   Restrict to reviewed current-vintage observations, never to historical PIT scores. */
const fxqCHFSeasonalV1={
 CH_PRODUCTION_history_value:{label:'Produzione industriale',unit:'Index 2021=100',frequency:'monthly',count:85,last:'2026-09',fp:'bc978971',source:'https://dam-api.bfs.admin.ch/hub/api/dam/assets/37030901/master',sha:'a63762cd86076a163e1d3289cf57488b051846609c48ce2ef81ecba15b740a22'},
 CH_RETAIL_REAL_history_value:{label:'Retail reale',unit:'Index 2021=100',frequency:'monthly',count:85,last:'2026-10',fp:'bf5436a4',source:'https://dam-api.bfs.admin.ch/hub/api/dam/assets/37063394/master',sha:'08425778b628ae6e4365398aab759734a871b7396b4308dd327bd2439ce51f08'},
 CH_EMPLOYMENT_history_value:{label:'Occupazione',unit:'Posti di lavoro',frequency:'quarterly',count:43,last:'2026Q3',fp:'8d011bce',source:'https://disseminate.stats.swiss/rest/data/CH1.BESTA,DF_BESTA_EMPL1,1.0.0/B-S...Q?dimensionAtObservation=AllDimensions&startPeriod=2016-Q1',sha:'a8eb8ee01346db7cbfd30715121339fce08517c084ec8111bd72f53e22d2f61a'}
};
const fxqPriorCHFRuleV1=macroPilotRule;
macroPilotRule=function(c,area,family,r,asOf){
 const cert=c==='CHF'&&r.mode==='p'&&Object.hasOwn(fxqCHFSeasonalV1,r.id)?fxqCHFSeasonalV1[r.id]:null;
 if(!cert||asOf<'2026-12-20'||r.label!==cert.label||r.frequency!==cert.frequency)return fxqPriorCHFRuleV1(c,area,family,r,asOf);
 const rows=D.macro.CHF.filter(s=>s.label===cert.label),s=rows[0];
 if(rows.length!==1||s.source_series_id!==r.id||s.engine_series_id!==r.id||s.unit!==cert.unit||s.frequency!==cert.frequency||
 s.dates.length!==s.values.length||s.observation_count!==s.dates.length||s.dates.length<cert.count||s.dates[cert.count-1]!==cert.last||
 s.dates.at(-1)!==s.last_date||s.values.at(-1)!==s.last_value||!s.values.every(Number.isFinite)||
 fx31Fingerprint({dates:s.dates.slice(0,cert.count),values:s.values.slice(0,cert.count)})!==cert.fp)return fxqPriorCHFRuleV1(c,area,family,r,asOf);
 const rec=s.staging_update_receipt;
 // Further jobs observations are allowed only after the existing official SDMX verifier has appended them.
 if(cert.frequency==='quarterly'){
  const ev=rec?.events;
  if(rec?.status!=='FSO_JOBS_SDMX_VINTAGE_VERIFIED'||rec.definition!=='Total jobs, seasonally adjusted, NOGA B-S (5-96), all sexes'||
   !Array.isArray(ev)||!ev.length||!ev.every(e=>e.source_url===cert.source&&/^[a-f0-9]{64}$/.test(e.source_sha256)&&e.as_of<=asOf)||
   JSON.stringify(ev.slice(1).flatMap(e=>e.added))!==JSON.stringify(s.dates.slice(cert.count).map(d=>d.replace(/Q/,'-Q'))))
    return fxqPriorCHFRuleV1(c,area,family,r,asOf);
 }else if(s.dates.length!==cert.count||
   (r.id==='CH_RETAIL_REAL_history_value'&&(rec?.status!=='FSO_RESIDUAL_VERIFIED'||rec.source_url!==cert.source||rec.source_sha256!==cert.sha||rec.observed_as_of>asOf)))
   return fxqPriorCHFRuleV1(c,area,family,r,asOf);
 const hold=m18SeasonalityHold.CHF[r.id];
 try{
  if(hold!==undefined)m18SeasonalityHold.CHF[r.id]=null;
  return {...fxqPriorCHFRuleV1(c,area,family,{...r,unit:cert.unit},asOf),sourceReview:'FSO reviewed current vintage 2026-12-20; not first-release PIT'};
 }finally{if(hold!==undefined)m18SeasonalityHold.CHF[r.id]=hold;}
};

function fxqCreditReviewAvailableV1(asOf){
 const p=D.fxResearchInputs?.reviewedCredit;
 const iso=s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s));
 if(!p||p.schema!=='FXQ_REVIEWED_CREDIT_DIAGNOSTIC_V1'||p.status!=='PARTIAL_DIAGNOSTIC_ONLY'||!iso(asOf)||!iso(p.reviewed_as_of))return null;
 const age=(Date.parse(asOf)-Date.parse(p.reviewed_as_of))/86400000;
 return age>=0&&age<=4?p:null;
}
const fxqPriorCreditV1=fx31CreditMacro;
fx31CreditMacro=function(c,asOf){
 const p=fxqCreditReviewAvailableV1(asOf);
 if(!p)return fxqPriorCreditV1(c,asOf);
 const orig=D.fxResearchInputs[c],s=p[c],keys=c==='EUR'?['eur_hh','eur_nfc']:['cad_data','cad_data'];
 if(!['EUR','CAD'].includes(c)||!Array.isArray(s)||!Array.isArray(orig)||s.length!==2||orig.length!==2)return null;
 const month=d=>Number(d.slice(0,4))*12+Number(d.slice(5,7));
 if(!s.every((x,i)=>x.source_series_id===orig[i].source_series_id&&x.label===orig[i].label&&x.unit===orig[i].unit&&x.frequency==='monthly'
 &&x.archive_sha256===p.source_sha256?.[keys[i]]&&/^[a-f0-9]{64}$/.test(x.archive_sha256)
 &&x.dates.length===x.values.length&&x.observation_count===x.dates.length&&x.dates.length>=orig[i].dates.length
 &&orig[i].dates.every((d,j)=>d===x.dates[j])&&x.dates.at(-1)===x.last_date&&x.last_date<=asOf.slice(0,7)&&x.values.at(-1)===x.last_value
 &&x.dates.every((d,j)=>/^\d{4}-(0[1-9]|1[0-2])$/.test(d)&&(!j||month(d)===month(x.dates[j-1])+1))
 &&x.values.every(Number.isFinite)&&fx31Fingerprint(x)===x.fingerprint))return null;
 const selected=c==='EUR'?s:[s[1]],old=macroPilotConfig[c].Credito.Volume,roles=macroPilotContextRoles[c];
 if(selected.some(x=>D.macro[c].some(y=>y.label===x.label)||Object.hasOwn(roles,x.label)))return null;
 try{
  D.macro[c].push(...selected);macroPilotConfig[c].Credito.Volume=selected.map(x=>({label:x.label,frequency:x.frequency,unit:x.unit,id:x.source_series_id,mode:c==='EUR'?'d':'p',sign:1}));
  for(const r of macroPilotConfig[c].Credito.Volume)roles[r.label]={...r,area:'Credito',family:'Volume',reason:'Ricerca parziale: fonte riconfermata '+p.reviewed_as_of+', non PIT'};
  return macroPilotEvaluate(c,asOf);
 }finally{D.macro[c].splice(-selected.length);macroPilotConfig[c].Credito.Volume=old;for(const x of selected)delete roles[x.label];}
};
const fxqPriorSubsetPanelV1=fx30Panel;
fx30Panel=function(r,pair=null){
 const html=fxqPriorSubsetPanelV1(r,pair),old='EUR e CAD: credito alternativo riconfermato dalle fonti ufficiali l’8 dicembre, solo per questo confronto; ottobre BCE provvisorio.';
 const p=fxqCreditReviewAvailableV1(r.asOf),cs=['EUR','CAD'].filter(c=>r.universe.includes(c));
 if(p&&cs.length){
  const copy=cs.join(' e ')+': credito alternativo riconfermato dalle fonti ufficiali il '+day(p.reviewed_as_of)+', solo per questo confronto. '+cs.map(c=>c+' al '+day(p[c][1].last_date)+(c==='EUR'&&p.EUR.some(x=>x.flags?.at(-1)==='P')?' (dato provvisorio)':'')).join(' · ')+'.';
  return html.replace(old,esc(copy));
 }
 if(!cs.length)return html.replace(old,'Credito alternativo EUR e CAD non ammesso per questo confronto.');
 return html;
};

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
 const holdWatch=[
  v(q.gap)&&q.side&&q.fav?'Verificare se il vantaggio ciclico di '+q.fav+' rispetto a '+(q.fav===a?b:a)+' persiste nelle prossime rilevazioni.':'Riconfermare la copertura e la direzione macro di '+a+' e '+b+'.',
  x.validMarket?'Controllare se il differenziale '+a+' meno '+b+' e il fixing restano coerenti su date comuni.':'Attendere un nuovo confronto 2Y e fixing su date comuni.',
  x.fxOK&&[p5,p20].every(v)&&Math.sign(p5)!==Math.sign(p20)?'I due orizzonti di prezzo divergono: verificare quale movimento persiste.':'',
  'Il modello integrato G8 resta sospeso: nessun orientamento operativo corrente.'
 ].filter(Boolean).join(' ');
 const watch=hold?holdWatch:
 !full.z?.d?'Prima di formulare uno scenario direzionale serve un vantaggio relativo netto.':
 'Per confermare l’orientamento del modello, verificare che la forza relativa di '+fav(full.z.d)+' persista, i tassi brevi e il cambio concordino e gli eventi non alterino il quadro. Una perdita del vantaggio ciclico o una divergenza persistente tra tassi e prezzo invalida la conferma, non implica automaticamente il segnale opposto.';
 return {macro,policy,market,price,cot,forward,thesis,watch};
}
function fxqPairOverviewReadV1(qs,ready){
 const total=qs.length,n=qs.filter(z=>z.x.validMarket).length,p=qs.filter(z=>z.x.fxOK).length;
 return (ready?'Il modello G8 è disponibile.':'Il modello G8 è sospeso: l’ultima classifica resta nell’archivio, non è un ranking corrente.')+' Letture disponibili: '+p+'/'+total+' coppie con fixing recente; '+n+'/'+total+' con confronto 2Y e cambio su date comuni utilizzabili. La validità del prezzo non implica la validità del ranking né una tesi operativa. Apri la coppia per distinguere ciclo, tassi, fixing, posizionamento e cosa può cambiare il quadro.';
}

function fxqPriceStrengthV1(asOf=calendarToday()){
 const w=cr04FxWindows(asOf), d=w?.daily, weekly=w?.weekly;
 const el=document.createElement('section');el.id='fx-price-strength-v1';
 const h=document.createElement('h3');h.textContent='Forza relativa di prezzo · ultimo fixing';el.append(h);
 const p=document.createElement('p');el.append(p);
 if(!d){p.textContent='Confronto corrente non disponibile: mancano fixing G8 comuni e recenti. Nessun dato storico presentato come attuale.';return el;}
 const date=document.createElement('p');date.className='mv02-unit';date.textContent='Fixing BCE comuni: '+day(d.first)+' – '+day(d.last)+' · ultima seduta disponibile, non in tempo reale.';el.append(date);
 const leaders=d.rows.filter(x=>x.v>0).slice(0,2).map(x=>x.c).join(' e '), lag=d.rows.filter(x=>x.v<0).slice(-2).reverse().map(x=>x.c).join(' e ');
 const flat=Math.max(...d.rows.map(q=>Math.abs(q.v)))<.05;
 p.textContent=flat?'I cambi mostrano movimenti relativi contenuti nell’ultima seduta.':(leaders&&lag?leaders+' guidano il confronto relativo; '+lag+' sono in coda.':'I cambi non mostrano un vantaggio relativo netto.');
 const scale=Math.max(.1,...d.rows.map(x=>Math.abs(x.v)));
 const chart=document.createElement('div');chart.className='fv21-rank';chart.setAttribute('role','group');chart.setAttribute('aria-label','Forza di prezzo G8 · rendimento logaritmico medio');
 chart.innerHTML=d.rows.map((x,i)=>{
  const width=50*Math.abs(x.v)/scale,left=x.v<0?50-width:50,tone=x.v>0?'#22c55e':x.v<0?'#ef4444':'#60a5fa';
  return '<div class="fv21-rankrow" data-price-currency="'+esc(x.c)+'" data-price-return="'+x.v+'"><span class="fv21-rankname"><small>'+String(i+1).padStart(2,'0')+'</small> '+flag(x.c)+' <strong>'+esc(x.c)+'</strong></span><div class="fv21-track" aria-hidden="true"><div class="fv21-fill" style="position:absolute;left:'+left+'%;width:'+width+'%;background:'+tone+'"></div><i></i></div><strong class="fv21-pct" style="color:'+tone+'">'+signed(x.v,2)+'%</strong></div>';
 }).join('');
 el.append(chart);
 const method=document.createElement('p');method.className='mv02-unit';method.textContent='Rendimento logaritmico medio dei sette cambi bilaterali, a pesi uguali. Zero al centro; barre su scala relativa alla seduta.';el.append(method);
 if(weekly){
  const q=document.createElement('p');const top=weekly.rows[0],bottom=weekly.rows.at(-1),small=Math.max(...weekly.rows.map(x=>Math.abs(x.v)))<.05;
  q.textContent='Su cinque intervalli comuni ('+day(weekly.first)+' – '+day(weekly.last)+'), '+(small?'il profilo resta contenuto.':top.c+' è la valuta più forte e '+bottom.c+' la più debole nel solo prezzo.')+' '+(small||flat?'':top.c===d.rows[0].c?'La valuta in testa coincide sui due orizzonti.':'La leadership della seduta differisce da quella settimanale.');el.append(q);
 }
 const note=document.createElement('p');note.className='mv02-unit';note.textContent='Questa è una misura del solo cambio; non usa macro, tassi o COT e non sostituisce il punteggio multifattoriale sottostante. Una variazione di prezzo non dimostra un cambiamento dei fondamentali.';el.append(note);
 el.dataset.fixing=d.last;return el;
}

function fxqFoldLegacyV1(el,label){
 if(!el)return;
 const d=document.createElement('details');d.className='mv02-card fxq-history-fold';
 const summary=document.createElement('summary');summary.textContent=label;d.append(summary);el.before(d);d.append(el);
}
const fxqPriorPairOverviewV1=fv01Overview,fxqPriorPairDetailV1=fv01Detail;
fv01Overview=function(b,qs){
 const html=fxqPriorPairOverviewV1(b,qs),ready=fv12Review().ok,t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector(ready?'.fv01-hero':'.fv17-hold'),p=hero?.querySelector(':scope > p');
 if(!p)throw new Error('Forex overview narrative anchor missing');
 p.textContent=fxqPairOverviewReadV1(qs,ready);
 const strength=t.content.querySelector('.fv21-strength');
 if(!strength)throw new Error('Forex strength anchor missing');
 // Preserve the approved archive and chart; clarify that the archived score cannot be current.
 if(!ready){
  const title=strength.querySelector('h2'),description=strength.querySelector(':scope > p');
  if(!title||!description)throw new Error('Forex archival label anchor missing');
  title.textContent=title.textContent.replace('Forza relativa al ','Classifica multifattoriale storica · ');
  // SNB official release calendar: https://data.snb.ch/de/topics/ziredev (checked 2026-12-20).
  const original=description.textContent;
  const chf=D.macro?.CHF?.find(s=>s.label==='Confed Spot 2Y');
  const sourceDate=chf?.last_date;
  const asOf=calendarToday();
  if(sourceDate==='2026-11-30'&&asOf>='2026-12-20'&&asOf<'2027-01-04'){
   description.textContent=original+' Classifica storica, non utilizzabile come giudizio corrente. Il biennale svizzero è fermo al '+day(sourceDate)+': la pubblicazione SNB del pacchetto di tassi è mensile. Prossima uscita prevista '+day('2027-01-04')+'. Il confronto di solo prezzo nella scheda separata è separato e aggiornato al fixing indicato.';
  }else{
   description.textContent=original+' Classifica storica, non utilizzabile come giudizio corrente. Il confronto di solo prezzo nella scheda separata è separato e aggiornato al fixing indicato; il modello integrato richiede tutte le valute sulla stessa finestra.';
  }
 }
 // Reuse the approved card and chart styles, preserving the original model and its archive.
 const price=fxqPriceStrengthV1();
 if(!ready){
  const card=document.createElement('article');card.className='mv02-card';card.append(price);strength.before(card);
  fxqFoldLegacyV1(strength,'Classifica multifattoriale storica · '+day(fx29Archive.asOf));
  fxqFoldLegacyV1(t.content.querySelector('article.fx30-subset'),'Confronto parziale · ricerca archiviata');
 }else strength.prepend(price);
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
  fxqFoldLegacyV1(t.content.querySelector('article.fx29-archived'),'Tesi precedente · '+day(fx29Archive.asOf));
  fxqFoldLegacyV1(t.content.querySelector('article.fx30-subset'),'Confronto parziale · ricerca archiviata');
 }
 return t.innerHTML;
};
"""
def integrate_fx_narrative(out):
    s=out.decode('utf-8')
    anchor="</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"
    if s.count(anchor)!=1 or 'fxqPriorPairOverviewV1' in s or 'const fx30PrevOverview=fv01Overview' not in s:raise ValueError('Canonical FX narrative anchor changed')
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')

