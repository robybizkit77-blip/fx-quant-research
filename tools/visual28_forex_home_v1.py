"""Forex home approved by the owner 2026-12-29 («così ci siamo»).

Replaces the Forex overview (owner decision 2026-12-29 evening:
same Visual Forex 28 skin, legacy overview removed): brief narrative with
"cosa guardo domani", currency-strength lines over selectable windows,
temporal-strength ranking, 28 pairs ordered by strength gap.
Data: D.prices (ECB reference fixings already in the checkpoint, >365 rows).
No new source, no invented cause, daily judgment only on fresh fixing.
"""
CSS = """
<style id="fxq-forex-home-css">
/* Same Visual Forex 28 skin: site font, panel, controls and colours only. */
#fxq-forex-home{font-family:var(--ui-font)}
#fxq-forex-home .panel{padding:22px 24px;margin-bottom:18px}
#fxq-forex-home .panel>.over{margin-bottom:8px}
#fxq-forex-home h2{margin:4px 0 10px}
#fxq-forex-home h3{margin:4px 0 6px}
#fxq-forex-home .panel>p{max-width:78ch}
#fxq-forex-home .fh-watch{border-left:2px solid #88aef0;padding:10px 14px;background:#172941;margin-top:14px;max-width:none}
#fxq-forex-home .controls{margin:14px 0}
#fxq-forex-home svg.fh-chart{width:100%;height:auto;display:block;touch-action:pan-y}
#fxq-forex-home .fh-chartwrap{position:relative}
#fxq-forex-home .fh-tip{position:absolute;pointer-events:none;background:#0d1724;border:1px solid #344960;border-radius:5px;padding:8px 10px;font-size:12px;line-height:1.5;display:none;z-index:3;white-space:nowrap}
#fxq-forex-home .fh-row{display:grid;grid-template-columns:28px 110px 28px 1fr 1fr 1fr;gap:12px;align-items:center;padding:9px 4px;border-bottom:1px solid var(--line)}
#fxq-forex-home .fh-row:last-of-type{border-bottom:0}
#fxq-forex-home .fh-pos{color:var(--muted);text-align:right;font-variant-numeric:tabular-nums}
#fxq-forex-home .fh-cur{font-weight:600}
#fxq-forex-home .fh-arrow{text-align:center}
#fxq-forex-home .fh-val{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
#fxq-forex-home .fh-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;margin-top:14px}
#fxq-forex-home .fh-pair{display:flex;gap:10px;align-items:center;justify-content:space-between;background:#0d1724;border:1px solid #344960;border-radius:5px;padding:12px 14px;color:var(--ink);font:inherit;text-align:left;width:100%;cursor:pointer}
#fxq-forex-home .fh-pair:hover{border-color:#85a9d2}
#fxq-forex-home .fh-pair b{font-variant-numeric:tabular-nums}
@media(max-width:640px){#fxq-forex-home .panel{padding:16px}#fxq-forex-home .fh-row{grid-template-columns:22px 84px 22px 1fr 1fr 1fr;gap:6px;font-size:13px}}
</style>
"""
JS = r"""
/* Forex home approvata dal proprietario 29/12/2026: narrativa breve, forze
   valutarie a linee, classifica temporale, coppie per divario di forza.
   Dati: D.prices, fixing BCE gia' nello snapshot. Nessuna causa inventata. */
const FXQ_HOME_CURR=['EUR','USD','GBP','JPY','CHF','CAD','AUD','NZD'];
const FXQ_HOME_COLORS={EUR:'#38bdf8',USD:'#facc15',GBP:'#a78bfa',JPY:'#ef4444',CHF:'#a1afc0',CAD:'#f97316',AUD:'#22c55e',NZD:'#2dd4bf'};
const FXQ_HOME_PAIRS=['EUR/USD','EUR/GBP','EUR/JPY','EUR/CHF','EUR/CAD','EUR/AUD','EUR/NZD','GBP/USD','USD/JPY','USD/CHF','USD/CAD','AUD/USD','NZD/USD','GBP/JPY','GBP/CHF','GBP/CAD','GBP/AUD','GBP/NZD','CHF/JPY','CAD/JPY','AUD/JPY','NZD/JPY','AUD/CHF','NZD/CHF','CAD/CHF','AUD/CAD','NZD/CAD','AUD/NZD'];
function fxqHomeSeriesV1(){
 const rows=[...D.prices].sort((a,b)=>a.Date<b.Date?-1:1);
 const series={};FXQ_HOME_CURR.forEach(c=>series[c]=[]);
 for(const r of rows){
  const lv={};FXQ_HOME_CURR.forEach(c=>lv[c]=-Math.log(r[c]));
  for(const c of FXQ_HOME_CURR){
   const others=FXQ_HOME_CURR.filter(o=>o!==c);
   series[c].push((lv[c]-others.reduce((a,o)=>a+lv[o],0)/7)*100);
  }
 }
 return {rows,series,dates:rows.map(r=>r.Date)};
}
function fxqHomeScoreV1(series,c,end){
 const s=series[c];
 return (s[end]-s[end-5])*.5+(s[end]-s[end-22])*.3+(s[end]-s[end-66])*.2;
}
function fxqHomeChartV1(data,n){
 const W=920,H=420,P=44,dates=data.dates.slice(-n),out={};let mn=1e9,mx=-1e9;
 for(const c of FXQ_HOME_CURR){const s=data.series[c].slice(-n),base=s[0];out[c]=s.map(v=>v-base);out[c].forEach(v=>{mn=Math.min(mn,v);mx=Math.max(mx,v);});}
 const y=v=>H-P-(v-mn)/((mx-mn)||1)*(H-2*P),x=i=>P+i*(W-2*P-76)/Math.max(1,n-1);
 fxqHomeChartData[n]={dates:dates,vals:out,W:W,H:H,P:P};
 let svg='<svg class="fh-chart" data-fh-svg="'+n+'" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Forza valutaria, finestra '+n+' fixing">';
 // Date ticks along the time axis: about six, denser labels on short windows.
 const tickN=Math.min(7,n),tickFmt=d=>n>132?d.slice(5,7)+'/'+d.slice(2,4):d.slice(8,10)+'/'+d.slice(5,7);
 for(let t=0;t<tickN;t++){
  const i=Math.round(t*(n-1)/Math.max(1,tickN-1)),tx=x(i);
  svg+='<line x1="'+tx+'" y1="'+P+'" x2="'+tx+'" y2="'+(H-P)+'" stroke="#1b2a3d"/>';
  svg+='<text x="'+tx+'" y="'+(H-24)+'" fill="#a1afc0" font-size="12" text-anchor="middle">'+tickFmt(dates[i])+'</text>';
 }
 svg+='<text x="'+P+'" y="'+(H-6)+'" fill="#a1afc0" font-size="12">'+day(dates[0])+'</text>';
 svg+='<text x="'+(W-P-76)+'" y="'+(H-6)+'" fill="#a1afc0" font-size="12" text-anchor="end">'+day(dates.at(-1))+'</text>';
 // Horizontal gridlines with value labels on the left.
 for(let g=0;g<=4;g++){
  const v=mn+(mx-mn)*g/4,gy=y(v);
  svg+='<line x1="'+P+'" y1="'+gy+'" x2="'+(W-P-76)+'" y2="'+gy+'" stroke="'+(Math.abs(v)<(mx-mn)/40?'#334960':'#1b2a3d')+'"/>';
  svg+='<text x="'+(P-6)+'" y="'+(gy+4)+'" fill="#a1afc0" font-size="12" text-anchor="end">'+(v>=0?'+':'')+v.toFixed(1)+'%</text>';
 }
 for(const c of FXQ_HOME_CURR){
  const pts=out[c].map((v,i)=>x(i).toFixed(1)+','+y(v).toFixed(1)).join(' ');
  svg+='<g data-fh-line="'+c+'"><polyline points="'+pts+'" fill="none" stroke="'+FXQ_HOME_COLORS[c]+'" stroke-width="2.2"/>';
  svg+='<text x="'+(x(n-1)+8)+'" y="'+(y(out[c][n-1])+4)+'" fill="'+FXQ_HOME_COLORS[c]+'" font-size="13">'+c+' '+(out[c][n-1]>=0?'+':'')+out[c][n-1].toFixed(1)+'%</text></g>';
 }
 svg+='<line data-fh-cross x1="0" y1="'+P+'" x2="0" y2="'+(H-P)+'" stroke="#a1afc0" stroke-dasharray="4 4" style="display:none"/>';
 svg+='<rect data-fh-hit="'+n+'" x="'+P+'" y="'+P+'" width="'+(W-2*P-76)+'" height="'+(H-2*P)+'" fill="transparent" style="cursor:crosshair"/>';
 return '<div class="fh-chartwrap">'+svg+'</svg><div class="fh-tip" data-fh-tip></div></div>';
}
const fxqHomeChartData={};
function fxqHomeHoverV1(ev){
 const hit=ev.target.closest('[data-fh-hit]');if(!hit)return;
 const n=Number(hit.dataset.fhHit),d=fxqHomeChartData[n];if(!d)return;
 const svg=hit.ownerSVGElement,wrap=svg.parentElement,tip=wrap.querySelector('[data-fh-tip]'),cross=svg.querySelector('[data-fh-cross]');
 const r=svg.getBoundingClientRect(),pt=ev.touches?ev.touches[0]:ev;
 const vx=(pt.clientX-r.left)/r.width*d.W;
 const i=Math.max(0,Math.min(n-1,Math.round((vx-d.P)/((d.W-2*d.P-76)/Math.max(1,n-1)))));
 const cx=d.P+i*(d.W-2*d.P-76)/Math.max(1,n-1);
 cross.setAttribute('x1',cx);cross.setAttribute('x2',cx);cross.style.display='block';
 const rows=FXQ_HOME_CURR.map(c=>[c,d.vals[c][i]]).sort((a,b)=>b[1]-a[1])
  .map(([c,v])=>'<span style="color:'+FXQ_HOME_COLORS[c]+'">●</span> '+c+' <b>'+(v>=0?'+':'')+v.toFixed(2)+'%</b>').join('<br>');
 tip.innerHTML='<b>'+day(d.dates[i])+'</b><br>'+rows;
 tip.style.display='block';
 const px=cx/d.W*r.width;
 tip.style.left=(px>r.width*0.62?px-tip.offsetWidth-14:px+14)+'px';
 tip.style.top='10px';
}
function fxqHomeHoverOffV1(ev){
 const wrap=ev.target.closest('.fh-chartwrap');if(!wrap)return;
 const tip=wrap.querySelector('[data-fh-tip]'),cross=wrap.querySelector('[data-fh-cross]');
 if(tip)tip.style.display='none';if(cross)cross.style.display='none';
}
function fxqHomeWinV1(btn,n){
 const home=btn.closest('#fxq-forex-home');
 home.querySelectorAll('[data-fh-win]').forEach(b=>b.setAttribute('aria-pressed',b===btn?'true':'false'));
 home.querySelectorAll('[data-fh-chart]').forEach(g=>g.style.display=Number(g.dataset.fhChart)===n?'block':'none');
}
function fxqHomeFocusV1(btn,c){
 const home=btn.closest('#fxq-forex-home'),off=btn.getAttribute('aria-pressed')==='true';
 home.querySelectorAll('[data-fh-focus]').forEach(b=>b.setAttribute('aria-pressed','false'));
 if(!off)btn.setAttribute('aria-pressed','true');
 home.querySelectorAll('[data-fh-line]').forEach(g=>g.style.opacity=(!off&&g.dataset.fhLine!==c)?'0.15':'1');
}
function fxqHomeOpenPairV1(pair){
 state.pair=pair.replace('/','');fv01UI.view='pair';navigateSection('forex');
}
function fxqForexHomeV1(){
 const data=fxqHomeSeriesV1(),end=data.rows.length-1,last=data.rows[end],prev=data.rows[end-1];
 const asOf=calendarToday(),age=(Date.parse(asOf)-Date.parse(last.Date))/86400000;
 const fresh=age>=0&&age<=4;
 const w=cr04FxWindows(asOf),daily=w?.daily,weekly=w?.weekly;
 const score={},prevScore={};
 FXQ_HOME_CURR.forEach(c=>{score[c]=fxqHomeScoreV1(data.series,c,end);prevScore[c]=fxqHomeScoreV1(data.series,c,end-5);});
 const order=[...FXQ_HOME_CURR].sort((a,b)=>score[b]-score[a]);
 const prevOrder=[...FXQ_HOME_CURR].sort((a,b)=>prevScore[b]-prevScore[a]);
 let title,body,watch;
 if(fresh&&daily){
  const top=daily.rows[0].c,second=daily.rows[1].c,bottom=daily.rows.at(-1).c;
  title=top+' e '+second+' spingono, '+bottom+' resta indietro';
  body='Oggi la spinta è venuta da '+top+' e '+second+', mentre '+bottom+' ha chiuso in coda nel confronto relativo G8. '+(weekly?'Il quadro a cinque giorni ('+day(weekly.first)+' – '+day(weekly.last)+') ha in testa '+weekly.rows[0].c+' e in coda '+weekly.rows.at(-1).c+': '+(weekly.rows[0].c===top?'la stessa direzione della seduta, non solo rumore di un giorno.':'una leadership diversa dalla seduta, da leggere con cautela.'):'');
  watch='Cosa guardo domani: se '+top+' resta in testa anche nella forza temporale, la tendenza è vera; se la classifica si ribalta senza dati nuovi, era posizionamento.';
 }else{
  title='Forza valutaria al fixing del '+day(last.Date);
  body='Ultimo fixing BCE disponibile '+day(last.Date)+': oltre la finestra di freschezza, quindi nessun giudizio giornaliero. Grafico e classifica restano una fotografia storica dichiarata.';
  watch='Cosa guardo domani: il nuovo fixing BCE; solo con dati freschi torna la lettura del giorno.';
 }
 const ytd=D.prices.filter(r=>r.Date>=last.Date.slice(0,4)+'-01-01').length;
 const windows=[['1 anno',260],['YTD',ytd],['6 mesi',132],['3 mesi',66],['1 mese',22],['5 giorni',6],['Giorno prec.',2]];
 const tabs=windows.map(([label,n])=>'<button type="button" data-fh-win="'+n+'" aria-pressed="'+(n===66?'true':'false')+'" onclick="fxqHomeWinV1(this,'+n+')">'+label+'</button>').join('');
 const charts=windows.map(([label,n])=>'<div data-fh-chart="'+n+'" style="display:'+(n===66?'block':'none')+'">'+fxqHomeChartV1(data,Math.min(n,data.rows.length))+'</div>').join('');
 const legend=FXQ_HOME_CURR.map(c=>'<button type="button" aria-pressed="false" data-fh-focus="'+c+'" style="color:'+FXQ_HOME_COLORS[c]+'" onclick="fxqHomeFocusV1(this,\''+c+'\')">● '+c+'</button>').join('');
 const fmt=v=>signed(v,2)+'%';
 const tone=v=>v>0.005?'#22c55e':v<-0.005?'#ef4444':'#a1afc0';
 const rank=order.map((c,i)=>{
  const s=data.series[c],dpos=prevOrder.indexOf(c)-order.indexOf(c);
  const arrow=dpos>0?'▲':dpos<0?'▼':'■',acol=dpos>0?'#22c55e':dpos<0?'#ef4444':'#a1afc0';
  return '<div class="fh-row" data-fh-rank="'+c+'"><span class="fh-pos">'+(i+1)+'</span><span class="fh-cur">'+flag(c)+' '+c+'</span><span class="fh-arrow" style="color:'+acol+'" title="posizione vs settimana scorsa">'+arrow+'</span>'
   +'<span class="fh-val" style="color:'+tone(s[end]-s[end-5])+'">'+fmt(s[end]-s[end-5])+' 5g</span>'
   +'<span class="fh-val" style="color:'+tone(s[end]-s[end-22])+'">'+fmt(s[end]-s[end-22])+' 1m</span>'
   +'<span class="fh-val" style="color:'+tone(s[end]-s[end-66])+'">'+fmt(s[end]-s[end-66])+' 3m</span></div>';
 }).join('');
 const pairRate=(r,pair)=>{const [a,b]=pair.split('/');return r[b]/r[a];};
 const pairs=[...FXQ_HOME_PAIRS].sort((p,q)=>{
  const gap=x=>Math.abs(score[x.split('/')[0]]-score[x.split('/')[1]]);
  return gap(q)-gap(p);
 }).map(pair=>{
  const [a,b]=pair.split('/'),rate=pairRate(last,pair),chg=(rate/pairRate(prev,pair)-1)*100;
  const vals=data.rows.slice(-14).map(r=>pairRate(r,pair)),mn=Math.min(...vals),mx=Math.max(...vals),rng=(mx-mn)||1;
  const pts=vals.map((v,i)=>(i*86/13).toFixed(1)+','+(26-(v-mn)/rng*22).toFixed(1)).join(' ');
  const scol=vals.at(-1)>=vals[0]?'#22c55e':'#ef4444';
  return '<button type="button" class="fh-pair" data-fh-pair="'+pair+'" onclick="fxqHomeOpenPairV1(\''+pair+'\')"><span>'+flag(a)+' '+pair+' '+flag(b)+'<br><b>'+rate.toFixed(4)+'</b> <span style="color:'+tone(chg)+'">'+fmt(chg)+'</span></span>'
   +'<svg width="86" height="28" viewBox="0 0 86 28" aria-hidden="true"><polyline points="'+pts+'" fill="none" stroke="'+scol+'" stroke-width="1.8"/></svg></button>';
 }).join('');
 return '<section id="fxq-forex-home" data-fixing="'+last.Date+'" onmousemove="fxqHomeHoverV1(event)" ontouchmove="fxqHomeHoverV1(event)" onmouseleave="fxqHomeHoverOffV1(event)" ontouchend="fxqHomeHoverOffV1(event)">'
  +'<article class="panel"><p class="over">Fixing BCE '+day(last.Date)+' · fotografia di fine giornata, non live</p>'
  +'<h2>'+esc(title)+'</h2><p>'+esc(body)+'</p><p class="fh-watch"><b>'+esc(watch.split(':')[0])+':</b>'+esc(watch.slice(watch.indexOf(':')+1))+'</p></article>'
  +'<article class="panel"><p class="over">Forza relativa da fixing BCE · fino al '+day(last.Date)+' · '+data.rows.length+' sedute in archivio</p>'
  +'<h3>Forza valutaria nel tempo</h3><div class="controls">'+tabs+'</div>'+charts+'<div class="controls">'+legend+'</div>'
  +'<p class="muted">Ogni linea è la forza di una valuta contro la media delle altre sette, ribasata a zero a inizio finestra, col valore finale a destra. Passa il mouse o il dito sul grafico per vedere data esatta e valori di quel giorno. Tocca una valuta in legenda per evidenziarla, ritoccala per tornare a tutte.</p></article>'
  +'<article class="panel"><p class="over">Finestre 5 giorni · 1 mese · 3 mesi al '+day(last.Date)+' · freccia = posizione vs settimana scorsa</p>'
  +'<h3>Classifica forza temporale — chi prendere in considerazione</h3>'+rank
  +'<p class="muted">Ordine pesato su 5 giorni (50%), 1 mese (30%) e 3 mesi (20%). Le prime sono le candidate long contro le ultime, da confermare su tassi e COT prima di qualsiasi idea operativa.</p></article>'
  +'<article class="panel"><p class="over">Fixing '+day(last.Date)+' · mini-grafico ultimi 14 fixing · ordinate per divario di forza temporale</p>'
  +'<h3>Entra in una coppia</h3><div class="fh-grid">'+pairs+'</div>'
  +'<p class="muted">Le coppie col divario di forza più grande stanno in alto; selezionandone una si apre la scheda di dettaglio esistente.</p></article>'
  +'</section>';
}

function fxqPairHeaderV1(pair){
 const parts=pair.includes('/')?pair.split('/'):[pair.slice(0,3),pair.slice(3)],a=parts[0],b=parts[1],pairLabel=a+'/'+b,rows=D.prices,last=rows[rows.length-1],prev=rows[rows.length-2];
 const val=r=>r[b]/r[a],v=val(last),chg=(v/val(prev)-1)*100,prec=pair.endsWith('JPY')?2:4;
 const ch=n=>(v/val(rows[rows.length-1-n])-1)*100;
 const data=fxqHomeSeriesV1(),end=data.rows.length-1,score={};FXQ_HOME_CURR.forEach(c=>score[c]=fxqHomeScoreV1(data.series,c,end));const order=[...FXQ_HOME_CURR].sort((x,y)=>score[y]-score[x]),pos={};order.forEach((c,i)=>pos[c]=i+1);
 const strong=pos[a]<pos[b]?a:b,weak=strong===a?b:a;
 const narrative='Nella forza temporale '+strong+' sta davanti a '+weak+' ('+pos[strong]+'ª contro '+pos[weak]+'ª): la coppia si muove soprattutto perché una gamba spinge più dell\u2019altra. Finché le posizioni restano così, i movimenti contrari vanno letti come pause finché la classifica non cambia.';
 const watch='Se '+weak+' risale di almeno due posizioni o '+strong+' perde la testa della classifica, la spinta si indebolisce; se le posizioni restano, la pressione sulla coppia continua.';
 const kpi=(label,val2)=>'<div style="background:#0d1724;border:1px solid #344960;border-radius:5px;padding:12px 14px"><span class="muted">'+label+'</span><br><b style="font-size:20px;color:'+(val2>=0?'#22c55e':'#ef4444')+'">'+signed(val2,2)+'%</b></div>';
 return '<section id="fxq-forex-home"><div class="panel"><p class="over">Analisi per coppia · fixing BCE '+day(last.Date)+'</p><h2>'+flag(a)+' '+pairLabel+' · '+v.toFixed(prec)+' <span style="color:'+(chg>=0?'#22c55e':'#ef4444')+'">'+signed(chg,2)+'% oggi</span></h2><p>'+narrative+'</p><div class="fh-watch"><b>Cosa guardo domani:</b> '+watch+'</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin-top:14px">'+kpi('5 giorni',ch(5))+kpi('1 mese',ch(22))+kpi('3 mesi',ch(66))+'<div style="background:#0d1724;border:1px solid #344960;border-radius:5px;padding:12px 14px"><span class="muted">Forza temporale</span><br><b style="font-size:20px">'+a+' '+pos[a]+'ª · '+b+' '+pos[b]+'ª</b></div></div></div></section>';
}
const fxqDetailOrigV1=fv01Detail;
fv01Detail=function(q,x){return fxqPairHeaderV1(q.pair)+fxqDetailOrigV1(q,x);};

fv01Overview=function(b,qs){
 return fxqForexHomeV1();
};
"""
def integrate_forex_home(out):
    s = out.decode('utf-8')
    anchor = "</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"
    if s.count(anchor) != 1 or 'fxqForexHomeV1' in s or s.count('</head>') != 1:
        raise ValueError('Canonical Forex home anchor changed')
    s = s.replace('</head>', CSS + '</head>', 1)
    return s.replace(anchor, JS + '\n' + anchor, 1).encode('utf-8')
