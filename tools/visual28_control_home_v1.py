"""Control Room pulita approvata da Roberto il 31/12/2026.

Sostituisce la prima pagina legacy (Atlante, duplicazioni, caveat) con il
contratto costante: edizione desk firmata e datata, tre prove datate, cosa
e' cambiato, oggi rischio, indice sezioni con data/semaforo, limiti in una
riga. Stile del sito invariato (font/pannelli Visual Forex 28). Se la data
edizione non coincide con l'archivio, l'edizione e' dichiarata storica in
testa: mai lettura condizionata generica spacciata per giudizio.
"""

CSS = r"""
<style>
#fxq-control-home{font-family:var(--ui-font)}
#fxq-control-home.panel{padding:22px 24px}
#fxq-control-home h1,#fxq-control-home h2{font-family:var(--ui-font)}
#fxq-control-home .ch-grid,.ch-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.ch-proof b{display:block;margin:4px 0}
#fxq-control-home table{width:100%;border-collapse:collapse}
#fxq-control-home td{padding:9px 6px;border-top:1px solid var(--line)}
#fxq-control-home td:last-child{text-align:right;color:var(--muted)}
.ch-dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:#22c55e;margin-right:8px}
.ch-amber{background:#f59e0b}
@media(max-width:700px){#fxq-control-home .ch-grid,.ch-grid{grid-template-columns:1fr}#fxq-control-home.panel{padding:16px}}
</style>
"""
JS = r"""
function fxqControlHomeV1(){
 const e=fxqEditorialEditionV1,c=e.scope.control;
 const rows=[...D.prices].sort((a,b)=>a.Date<b.Date?-1:1),last=rows.at(-1);
 const signed=e.as_of===last.Date;
 const stamp=signed?('Edizione del desk · '+day(e.as_of)+' · fixing BCE '+day(last.Date))
   :('Edizione storica del '+day(e.as_of)+' · archivio '+day(last.Date)+' · in attesa di nuova edizione del desk');
 const data=fxqHomeSeriesV1(),end=data.rows.length-1;
 const order=[...FXQ_HOME_CURR].sort((a,b)=>fxqHomeScoreV1(data.series,b,end)-fxqHomeScoreV1(data.series,a,end));
 const upcoming=(typeof calendarEvents!=='undefined'?calendarEvents:[])
   .filter(r=>r[0]>=last.Date).slice(0,3)
   .map(r=>day(r[0])+' '+(r[2]||'')+' '+(r[3]||r[1]||'')).join(' · ');
 const proof=(sec,date,title,text)=>'<div class="ch-proof"><span class="over">'+esc(sec)+' · '+esc(date)+'</span><b>'+esc(title)+'</b><span class="muted">'+esc(text)+'</span></div>';
 const idx=(name,amber,note)=>'<tr><td><span class="ch-dot'+(amber?' ch-amber':'')+'"></span>'+esc(name)+'</td><td>'+esc(note)+'</td></tr>';
 return '<section id="fxq-control-home" class="panel c2-open" data-edition="'+e.as_of+'" data-archive="'+last.Date+'">'
  +'<h1>Briefing del desk</h1><p class="over">'+esc(stamp)+'</p><h2>'+esc(c.title)+'</h2>'
  +'<p class="c2-lead">'+esc(c.lead)+'</p><p>'+esc(c.macro)+'</p><p>'+esc(c.policy)+'</p>'
  +'<p><b>Cosa guardo adesso:</b> '+esc(c.watch.map(w=>w[0]).join(' · '))+'</p>'
  +'<p class="c2-meta muted">'+esc(stamp)+' · Nessun segnale operativo.</p></section>'
  +'<section class="panel"><h3>Tre prove</h3><div class="ch-grid">'
  +proof('Forex',day(last.Date),'Forza temporale','In testa '+order[0]+', in coda '+order.at(-1)+' (5g/1m/3m da fixing BCE).')
  +proof('Calendario',day(last.Date),'Prossimi appuntamenti',upcoming||'Nessun appuntamento in finestra; consensi dichiarati in Calendario o N.V.')
  +proof('COT','cadenza settimanale','Posizionamento','Fotografia CFTC in sezione COT, data posizioni dichiarata; crowding non e un segnale.')
  +'</div></section>'
  +'<section class="panel"><h3>Cosa e cambiato da ieri</h3><p>'+esc(c.fx)+'</p></section>'
  +'<section class="panel"><h3>Oggi rischio</h3><p class="muted">'+esc(upcoming||'Nessun appuntamento imminente in finestra.')+' Consensi dichiarati in Calendario dove esistono, N.V. altrove.</p></section>'
  +'<section class="panel"><h3>Sezioni</h3><table>'
  +idx('Forex',false,'fixing '+day(last.Date))
  +idx('Calendario',false,'consensi dichiarati o N.V.')
  +idx('COT',false,'posizioni datate in sezione')
  +idx('Tassi & pricing',true,'date per valuta, OIS etichettati')
  +idx('Banche centrali',true,'pricing non omogeneo dichiarato')
  +idx('Cross-Asset',false,'finestra dichiarata in sezione')
  +idx('Macro G8',true,'cadenza mensile dichiarata')
  +idx('Liquidita',true,'contesto datato dichiarato')
  +'</table></section>'
  +'<p class="muted">Limiti in una riga: dati vecchi, stimati e trattenuti sono dichiarati nelle sezioni con la loro data; dove non c e dato ufficiale e fresco, N.V. dichiarato. Nessun segnale operativo.</p>';
}
const fxqControlLegacyV1=portfolio;
portfolio=function(){return fxqControlHomeV1();};
// Boot contract (run 53011602227): startup-final calls render(), which
// runs the desk section chain; its Atlas wrapper requires the legacy
// '.c3-detail' block and throws 'Missing canonical Atlas desk' on the
// clean home, so boot stays in loading state and the archive stamp
// never becomes visible. The Atlas detail is exactly what the clean
// home removes: pass the clean home through untouched, keep the legacy
// requirement for every other desk html.
const fxqControlPriorAtlasV1=typeof fxqAtlasDeskV1==='function'?fxqAtlasDeskV1:null;
if(fxqControlPriorAtlasV1){
 fxqAtlasDeskV1=function(html){
  return html.includes('id="fxq-control-home"')?html:fxqControlPriorAtlasV1(html);
 };
}
"""


def integrate_control_home(out):
    # Inject inside the main script at the same canonical anchor used by the
    # editorial and Forex-home layers: day/esc/D/portfolio live in that
    # script scope, so a separate script before </body> cannot rely on them
    # (render threw, boot stayed loading, archive stamp unreadable).
    s = out.decode('utf-8')
    anchor = "</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"
    if s.count(anchor) != 1 or 'fxqControlHomeV1' in s or s.count('</head>') != 1:
        raise ValueError('Canonical Control home anchor changed')
    s = s.replace('</head>', CSS + '</head>', 1)
    return s.replace(anchor, JS + '\n' + anchor, 1).encode('utf-8')
