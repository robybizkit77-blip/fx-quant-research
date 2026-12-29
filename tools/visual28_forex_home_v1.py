"""Forex home approved by the owner 2026-12-29 («così ci siamo»).

Prepends the approved screen to the existing Forex overview, which stays
below as desk detail/archive (declared, not hidden): brief narrative with
"cosa guardo domani", currency-strength lines over selectable windows,
temporal-strength ranking, 28 pairs ordered by strength gap.
Data: D.prices (ECB reference fixings already in the checkpoint, >365 rows).
No new source, no invented cause, daily judgment only on fresh fixing.
"""
CSS = """
<style id="fxq-forex-home-css">
#fxq-forex-home .fh-card{background:#111c30;border:1px solid #1e293b;border-radius:14px;padding:18px;margin-bottom:16px}
#fxq-forex-home h2{font-family:Georgia,serif;font-size:25px;line-height:1.3;margin:6px 0}
#fxq-forex-home p{line-height:1.6}
#fxq-forex-home .fh-meta{color:#94a3b8;font-size:13px}
#fxq-forex-home .fh-watch{border-left:3px solid #38bdf8;padding:8px 12px;background:#0b1220;border-radius:0 8px 8px 0}
#fxq-forex-home .fh-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
#fxq-forex-home button{background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:999px;padding:7px 15px;cursor:pointer;font-size:14px}
#fxq-forex-home button.on{background:#0369a1;color:#fff}
#fxq-forex-home svg.fh-chart{width:100%;height:auto;background:#0b1220;border:1px solid #1e293b;border-radius:10px}
#fxq-forex-home .fh-legend{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
#fxq-forex-home .fh-legend button{padding:4px 10px;font-size:13px}
#fxq-forex-home .fh-row{display:flex;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid #1e293b}
#fxq-forex-home .fh-pos{color:#64748b;width:18px}
#fxq-forex-home .fh-cur{font-weight:600;width:86px}
#fxq-forex-home .fh-val{margin-left:auto;font-variant-numeric:tabular-nums;min-width:86px;text-align:right}
#fxq-forex-home .fh-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}
#fxq-forex-home .fh-pair{display:flex;gap:8px;align-items:center;justify-content:space-between;background:#0b1220;border:1px solid #1e293b;border-radius:10px;padding:11px;color:#e2e8f0;font-size:14px;text-align:left;width:100%}
</style>
"""
JS = r"""
/* Forex home approvata dal proprietario 29/12/2026: narrativa breve, forze
   valutarie a linee, classifica temporale, coppie per divario di forza.
   Dati: D.prices, fixing BCE gia' nello snapshot. Nessuna causa inventata. */
const FXQ_HOME_CURR=['EUR','USD','GBP','JPY','CHF','CAD','AUD','NZD'];
const FXQ_HOME_COLORS={EUR:'#38bdf8',USD:'#facc15',GBP:'#a78bfa',JPY:'#fb7185',CHF:'#94a3b8',CAD:'#f97316',AUD:'#34d399',NZD:'#2dd4bf'};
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
 let svg='<svg class="fh-chart" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Forza valutaria, finestra '+n+' fixing">';
 svg+='<line x1="'+P+'" y1="'+y(0)+'" x2="'+(W-P-76)+'" y2="'+y(0)+'" stroke="#334155"/>';
 svg+='<text x="6" y="'+(y(mx)+4)+'" fill="#94a3b8" font-size="12">'+mx.toFixed(1)+'%</text>';
 svg+='<text x="6" y="'+(y(mn)+4)+'" fill="#94a3b8" font-size="12">'+mn.toFixed(1)+'%</text>';
 svg+='<text x="'+P+'" y="'+(H-12)+'" fill="#94a3b8" font-size="12">'+day(dates[0])+'</text>';
 svg+='<text x="'+(W-P-76-70)+'" y="'+(H-12)+'" fill="#94a3b8" font-size="12">'+day(dates.at(-1))+'</text>';
 for(const c of FXQ_HOME_CURR){
  const pts=out[c].map((v,i)=>x(i).toFixed(1)+','+y(v).toFixed(1)).join(' ');
  svg+='<g data-fh-line="'+c+'"><polyline points="'+pts+'" fill="none" stroke="'+FXQ_HOME_COLORS[c]+'" stroke-width="2.2"/>';
  svg+='<text x="'+(x(n-1)+8)+'" y="'+(y(out[c][n-1])+4)+'" fill="'+FXQ_HOME_COLORS[c]+'" font-size="13">'+c+' '+(out[c][n-1]>=0?'+':'')+out[c][n-1].toFixed(1)+'%</text></g>';
 }
 return svg+'</svg>';
}
function fxqHomeWinV1(btn,n){
 const home=btn.closest('#fxq-forex-home');
 home.querySelectorAll('[data-fh-win]').forEach(b=>b.classList.toggle('on',b===btn));
 home.querySelectorAll('[data-fh-chart]').forEach(g=>g.style.display=Number(g.dataset.fhChart)===n?'block':'none');
}
function fxqHomeFocusV1(btn,c){
 const home=btn.closest('#fxq-forex-home'),off=btn.classList.contains('on');
 home.querySelectorAll('[data-fh-focus]').forEach(b=>b.classList.remove('on'));
 if(!off)btn.classList.add('on');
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
 const windows=[['1 anno',260],['6 mesi',132],['3 mesi',66],['1 mese',22],['5 giorni',6],['Giorno prec.',2]];
 const tabs=windows.map(([label,n])=>'<button type="button" data-fh-win="'+n+'" class="'+(n===66?'on':'')+'" onclick="fxqHomeWinV1(this,'+n+')">'+label+'</button>').join('');
 const charts=windows.map(([label,n])=>'<div data-fh-chart="'+n+'" style="display:'+(n===66?'block':'none')+'">'+fxqHomeChartV1(data,Math.min(n,data.rows.length))+'</div>').join('');
 const legend=FXQ_HOME_CURR.map(c=>'<button type="button" data-fh-focus="'+c+'" style="color:'+FXQ_HOME_COLORS[c]+'" onclick="fxqHomeFocusV1(this,\''+c+'\')">● '+c+'</button>').join('');
 const fmt=v=>signed(v,2)+'%';
 const tone=v=>v>0.005?'#34d399':v<-0.005?'#fb7185':'#94a3b8';
 const rank=order.map((c,i)=>{
  const s=data.series[c],dpos=prevOrder.indexOf(c)-order.indexOf(c);
  const arrow=dpos>0?'▲':dpos<0?'▼':'■',acol=dpos>0?'#34d399':dpos<0?'#fb7185':'#94a3b8';
  return '<div class="fh-row" data-fh-rank="'+c+'"><span class="fh-pos">'+(i+1)+'</span><span class="fh-cur">'+flag(c)+' '+c+'</span><span style="color:'+acol+'" title="posizione vs settimana scorsa">'+arrow+'</span>'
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
  const scol=vals.at(-1)>=vals[0]?'#34d399':'#fb7185';
  return '<button type="button" class="fh-pair" data-fh-pair="'+pair+'" onclick="fxqHomeOpenPairV1(\''+pair+'\')"><span>'+flag(a)+' '+pair+' '+flag(b)+'<br><b>'+rate.toFixed(4)+'</b> <span style="color:'+tone(chg)+'">'+fmt(chg)+'</span></span>'
   +'<svg width="86" height="28" viewBox="0 0 86 28" aria-hidden="true"><polyline points="'+pts+'" fill="none" stroke="'+scol+'" stroke-width="1.8"/></svg></button>';
 }).join('');
 return '<section id="fxq-forex-home" data-fixing="'+last.Date+'">'
  +'<article class="fh-card"><p class="fh-meta">Fixing BCE '+day(last.Date)+' · fotografia di fine giornata, non live</p>'
  +'<h2>'+esc(title)+'</h2><p>'+esc(body)+'</p><p class="fh-watch"><b>'+esc(watch.split(':')[0])+':</b>'+esc(watch.slice(watch.indexOf(':')+1))+'</p></article>'
  +'<article class="fh-card"><p class="fh-meta">Forza relativa da fixing BCE · fino al '+day(last.Date)+' · '+data.rows.length+' sedute in archivio</p>'
  +'<h3>Forza valutaria nel tempo</h3><div class="fh-tabs">'+tabs+'</div>'+charts+'<div class="fh-legend">'+legend+'</div>'
  +'<p class="fh-meta">Ogni linea è la forza di una valuta contro la media delle altre sette, ribasata a zero a inizio finestra, col valore finale a destra. Tocca una valuta in legenda per evidenziarla, ritoccala per tornare a tutte.</p></article>'
  +'<article class="fh-card"><p class="fh-meta">Finestre 5 giorni · 1 mese · 3 mesi al '+day(last.Date)+' · freccia = posizione vs settimana scorsa</p>'
  +'<h3>Classifica forza temporale — chi prendere in considerazione</h3>'+rank
  +'<p class="fh-meta">Ordine pesato su 5 giorni (50%), 1 mese (30%) e 3 mesi (20%). Le prime sono le candidate long contro le ultime, da confermare su tassi e COT prima di qualsiasi idea operativa.</p></article>'
  +'<article class="fh-card"><p class="fh-meta">Fixing '+day(last.Date)+' · mini-grafico ultimi 14 fixing · ordinate per divario di forza temporale</p>'
  +'<h3>Entra in una coppia</h3><div class="fh-grid">'+pairs+'</div>'
  +'<p class="fh-meta">Le coppie col divario di forza più grande stanno in alto; selezionandone una si apre la scheda di dettaglio esistente.</p></article>'
  +'</section>';
}
const fxqPriorOverviewHomeV1=fv01Overview;
fv01Overview=function(b,qs){
 return fxqForexHomeV1()
  +'<article class="mv02-card"><p class="mv02-unit">Dettaglio desk e archivio · sotto, dichiarati: avvisi, confronto archiviato, classifica storica e tabella completa delle 28 coppie restano disponibili senza rubare la prima schermata.</p></article>'
  +fxqPriorOverviewHomeV1(b,qs);
};
"""
def integrate_forex_home(out):
    s = out.decode('utf-8')
    anchor = "</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"
    if s.count(anchor) != 1 or 'fxqForexHomeV1' in s or s.count('</head>') != 1:
        raise ValueError('Canonical Forex home anchor changed')
    s = s.replace('</head>', CSS + '</head>', 1)
    return s.replace(anchor, JS + '\n' + anchor, 1).encode('utf-8')
