"""Presentation-only terminology and period labels. No changes to series."""
def integrate_public_presentation(out):
    s=out.decode('utf-8')
    def patch(a,b):
        nonlocal s
        if s.count(a)!=1:
            raise ValueError('Public presentation anchor missing: '+a[:120])
        s=s.replace(a,b,1)
    patch("const esc=s=>String(s??'—').replace",r"""const fxqPublicTextV1=s=>String(s??'—')
.replace(/Motore FX Quant \(fonte primaria non esposta\)/gi,'Fonte primaria non documentata')
.replace(/\s*[·;]\s*motore FX Quant\b/gi,'')
.replace(/\bdal motore(?: FX Quant| MACRO_SERIES\.json)?\b/gi,'dall’archivio dati')
.replace(/\bdel motore(?: FX Quant)?\b/gi,'dell’archivio dati')
.replace(/\bcon il motore\b/gi,'con l’archivio dati')
.replace(/\bnel motore\b/gi,'nell’archivio dati')
.replace(/\bmotore FX Quant\b/gi,'archivio FX Quant');
const fxqPublicPeriodV1=(v,f)=>{
 const m=/^(\d{4})-(\d{2})(?:-\d{2})?$/.exec(v??'');
 if(!m)return day(v);
 const frequency=String(f??'').toLowerCase();
 if(/quarter|trimestr/.test(frequency))return 'T'+(Math.floor((Number(m[2])-1)/3)+1)+' '+m[1];
 if(/month|mensil/.test(frequency))return m[2]+'/'+m[1];
 return day(v);
};
const esc=s=>fxqPublicTextV1(s).replace""")
    patch("Ultimo prezzo dell’analisi: '+day(fx29Archive.p1)+' · confronto rendimenti G8: '+day(fx29Archive.rd)",
          "Classifica storica del '+day(fx29Archive.asOf)+' · fixing '+day(fx29Archive.p1)+' · rendimenti comuni G8 '+day(fx29Archive.rd)")
    patch("esc(day(s.last_date||book.raw.at(-1)?.[0]))","esc(fxqPublicPeriodV1(s.last_date||book.raw.at(-1)?.[0],s.frequency||e.freq))")
    patch("esc(day(last?.[0]))+(gap?","esc(fxqPublicPeriodV1(last?.[0],s.frequency||e.freq))+(gap?")
    # Fixed UI labels only; preserve the distinction between an experimental model and verified data.
    for old,new in (
        ('Evidenze del motore macro','Evidenze macro'),
        ('Il motore indica un vantaggio strutturale.','Il modello indica un vantaggio strutturale.'),
        ('Stesso motore di Macro G8 e Banche Centrali.','Stesso modello di Macro G8 e Banche Centrali.'),
        ('Dati e tesi del motore','Dati e ipotesi del modello'),
        ('Motore macro · pilota di ricerca v2','Modello macro · ricerca sperimentale'),
        ('Motore macro · punteggi e robustezza','Metodologia macro · punteggi e robustezza'),
        ('serie percentili storica pubblicata dal motore.','serie storica dei percentili.'),
        (r"x.source.replace(/;?\s*motore FX Quant/gi,'').trim()", 'fxqPublicTextV1(x.source)'),
        (r"r.source.replace(/;?\s*motore FX Quant/gi,'').trim()", 'fxqPublicTextV1(r.source)'),
    ):
        # Some labels may already have been replaced by an earlier canonical module.
        if old in s:
            patch(old,new)

    # Agenda windows use Rome's civil date, rather than the end of the data feed.
    patch("function calendarDesk(){",r"""function fxqCalendarWindowV1(today,h,coverage){
 const first=today.slice(0,7)+'-01',y=Number(today.slice(0,4)),m=Number(today.slice(5,7));
 const boundary=n=>new Date(Date.UTC(y,m+n,1)).toISOString().slice(0,10);
 const next=boundary(0),monthEnd=calendarEnd(next,-1),nextEnd=calendarEnd(boundary(1),-1);
 if(h==='next')return {start:next,end:nextEnd};
 if(h==='1')return {start:today,end:calendarEnd(today,1)};
 if(h==='7')return {start:today,end:calendarEnd(today,6)};
 if(h==='all')return {start:today,end:coverage.end};
 return {start:today,end:monthEnd};
}
function calendarDesk(){""")
    patch("end=h==='1'?calendarEnd(today,1):h==='7'?calendarEnd(today,7):calendarCoverage.end;",
          "window=fxqCalendarWindowV1(today,h,calendarCoverage),end=window.end;")
    patch("calendarFuture().filter(r=>r[0]<=end&&(key==='ALL'||r[2]===key))",
          "calendarFuture().filter(r=>r[0]>=window.start&&r[0]<=end&&(key==='ALL'||r[2]===key))")
    patch("[['30','Intero mese'],['7','Prossimi 7 giorni'],['1','Oggi e domani']]",
          "[['30','Resto del mese'],['next','Mese successivo'],['7','Prossimi 7 giorni'],['1','Oggi e domani'],['all','Tutta l’agenda disponibile']]")
    patch("rows.length+' eventi · '+priorities.length+' prioritari",
          "rows.length+' eventi mostrati · '+priorities.length+' prioritari")
    patch("heading('calendar','Calendario macro G8 · '+day(calendarCoverage.start)+' – '+day(calendarCoverage.end)+' · Orari di Roma')",
          "heading('calendar','Calendario macro G8 · '+(window.end>=window.start?day(window.start)+' – '+day(window.end):'finestra scaduta')+' · Orari di Roma')")
    patch("src('Verificato '+day(calendarCoverage.verified)+'. '+calendarCoverage.quality+' Il trattino indica un valore non verificato; le date ufficiali possono cambiare. L’orario usuale non equivale a conferma specifica della pubblicazione.')",
          "src('Ultima verifica '+day(calendarCoverage.verified)+' · Agenda selettiva, copertura non integrale fino al '+day(calendarCoverage.end)+'. Il trattino indica un valore non verificato.')+'<details class=\"panel\"><summary>Copertura e fonti del calendario</summary>'+src(calendarCoverage.quality+' Le date ufficiali possono cambiare. L’orario usuale non equivale a conferma specifica della pubblicazione.')+'</details>'")
    # Keep D.banks untouched. Use effective dates only for displayed official decisions.
    patch("const esc=s=>fxqPublicTextV1(s).replace",r"""function fxqPolicyDisplayV1(p,asOf=calendarToday()){
 const decision=p.policy_meeting_date||p.last_date;
 const base=String(p.rate_text??(Number.isFinite(p.rate)?num(p.rate,2)+'%':'—')).split(' · ')[0];
 const effective=p.policy_effective_date,announced=p.policy_announced_rate;
 const known=/^\d{4}-\d{2}-\d{2}$/.test(effective??'')&&Number.isFinite(announced)&&decision&&decision<=asOf;
 const target=p.policy_effective_rate_text||num(announced,2)+'%';
 return {value:known&&effective<=asOf?target:base,
         decision:decision?'Decisione '+day(decision):'Data decisione non disponibile',
         effect:known?(effective<=asOf?'Efficacia dal '+day(effective):'Annunciato '+target+' dal '+day(effective)):'',
         archive:true};
}
function fxqPolicyTextV1(p,asOf=calendarToday()){const q=fxqPolicyDisplayV1(p,asOf);return [q.value,q.effect].filter(Boolean).join(' · ');}
const esc=s=>fxqPublicTextV1(s).replace""")
    patch("esc(rv03Pct(b.rate,2))+'</b></td><td><b>'",
          "esc(fxqPolicyDisplayV1(b).value)+'</b><small>'+esc(fxqPolicyDisplayV1(b).decision)+'</small>'+(fxqPolicyDisplayV1(b).effect?'<small>'+esc(fxqPolicyDisplayV1(b).effect)+'</small>':'')+'</td><td><b>'")
    patch("rv03Metric('Tasso ufficiale',rv03Pct(b.rate,2),b.bank)",
          "rv03Metric('Tasso ufficiale registrato',fxqPolicyTextV1(b),fxqPolicyDisplayV1(b).decision)")
    if s.count("esc(p.rate_text)")!=2:
        raise ValueError('Bank policy display anchors changed')
    s=s.replace("esc(p.rate_text)","esc(fxqPolicyTextV1(p))")
    patch("policy.last_date+' · '+policy.rate_text","day(policy.last_date)+' · '+fxqPolicyTextV1(policy)")
    patch("Date governative nella prima colonna; tasso ufficiale in vigore nello snapshot.",
          "Date governative nella prima colonna; tassi ufficiali secondo le ultime decisioni registrate, non quotazioni in tempo reale.")
    # Expose the common-date limitation, without constructing a synthetic G8 comparison.
    patch("function rv10Table(){return",r"""function fxqGovDateStatusV1(){
 const dates=currencies.map(c=>({c,d:rv03Gov(c).last?.[0]})),latest=dates.map(q=>q.d).filter(Boolean).sort().at(-1);
 const aligned=dates.filter(q=>q.d===latest&&latest).length;
 const others=dates.filter(q=>q.d!==latest||!latest).map(q=>q.c+' '+(q.d?day(q.d):'n.d.')).join(', ');
 return latest?'Rendimenti governativi 2Y/10Y: '+aligned+'/'+currencies.length+' valute al '+day(latest)+(others?'. Date diverse: '+others+'. Il quadro non è una seduta comune G8.':'. Seduta comune G8.'):'Data comune governativa non disponibile.';
}
function rv10Table(){return""")
    patch("Livelli in %, variazioni settimanali in punti base. Seleziona una valuta per leggere le curve e il giudizio.</p>",
          "Livelli in %, variazioni settimanali in punti base. Seleziona una valuta per leggere le curve e il giudizio.</p><p class=\"rv03-sub\">'+esc(fxqGovDateStatusV1())+'</p>")
    patch("esc(rv03Date(g.last?.[0]))+'</small></td><td><b>'+esc(fxqPolicyDisplayV1(b).value)",
          "esc(rv03Date(g.last?.[0]))+'</small>'+(g.prev?'<small>Confronto dal '+esc(day(g.prev[0]))+'</small>':'')+'</td><td><b>'+esc(fxqPolicyDisplayV1(b).value)")

    # Public source labels do not need internal catalogue/engine identifiers.
    patch("book.spec.sourceIdentity||s.source_series_id||s.engine_series_id||'Identificativo da verificare',view.unit,book.raw.length+' osservazioni',",
          "view.unit,")
    patch("book.spec.sourceIdentity||s.source_series_id||s.engine_series_id,book.raw.length+' osservazioni',",
          "v.unit,")
    patch("+' · ID: '+(book.spec.sourceIdentity||s.source_series_id||s.engine_series_id||'da verificare')",
          "")
    patch("esc(fxqPublicTextV1(r.source))+' · '+esc(r.sid)+' · ultimo periodo disponibile ",
          "esc(fxqPublicTextV1(r.source))+' · ultimo periodo disponibile ")
    patch("Quotazioni della pipeline · movimenti e copertura G8","Quotazioni · movimenti e copertura G8")
    patch("WANT/CAN del pilota:","WANT/CAN:")
    patch("EVIDENZE QUANTITATIVE · PILOTA","EVIDENZE QUANTITATIVE")
    patch("['WANT del pilota',","['WANT',")
    patch("['CAN del pilota',","['CAN',")
    patch(' · <a href="https://github.com/robybizkit77-blip/global-macro-fx-quant">Repository dati</a>','')
    # The computation and its original diagnostic renderers stay in GitHub.
    # Do not publish administrative panels in the customer-facing section markup.
    anchor="// Prior integrations render before this extension. Render again using the"
    patch(anchor,r"""const fxqPublicInternalTitlesV1=[
 'Robustezza del modello e copertura residua',
 'Confronto ricalibrazione · candidati di ricerca',
 'Audit copertura storica e archivio vintage',
 'Validazione storica · V301',
 'Validazione storica · V297',
 'Validazione storica esplorativa G8',
 'Audit integrato Giappone',
 'Metodologia macro · punteggi e robustezza',
 'Modello macro · ricerca sperimentale',
 'Modello precedente · diagnostica e riferimenti',
 'Audit qualità dati · credito G8',
 'Stabilità della classifica macro',
 'Sincronizzazione · fonti e controlli',
 'Copertura quantitativa · fonti alternative in verifica',
 'Dati e ipotesi del modello',
 'Stato sincronizzazione · ricerca'
];
const fxqPublicInternalLabelV1=t=>fxqPublicInternalTitlesV1.some(q=>String(t??'').trim().startsWith(q));
function fxqPublicCustomerSectionV1(html){
 const t=document.createElement('template');t.innerHTML=html;
 for(const d of t.content.querySelectorAll('details')){
  if(fxqPublicInternalLabelV1(d.querySelector(':scope > summary')?.textContent))d.remove();
 }
 for(const h of t.content.querySelectorAll('h2,h3')){
  if(fxqPublicInternalLabelV1(h.textContent)){
   const panel=h.closest('section.panel,article.panel,article.mv02-card');
   if(panel&&panel.querySelector(':scope > h2,:scope > h3')===h)panel.remove();
  }
  if(/^Archivio verificato · \d{2}\/\d{2}\/\d{4}$/.test(h.textContent.trim())){
   const panel=h.closest('section.panel');
   if(panel&&panel.querySelector(':scope > h2')===h){
    const details=document.createElement('details');details.className=panel.className;
    const summary=document.createElement('summary');summary.textContent=h.textContent;
    const note=document.createElement('p');note.className='source';note.textContent='Data dell’archivio, non delle singole quotazioni.';
    details.append(summary);
    for(const child of [...panel.children])if(child!==h)details.append(child);
    panel.replaceWith(details,note);
   }
  }
  if(h.textContent.trim()==='Affidabilità della tesi Forex'){
   const panel=h.closest('section.panel');
   if(panel){
    for(const table of panel.querySelectorAll('table'))(table.closest('.table-wrap')||table).remove();
    const p=panel.querySelector('p.note');
    if(p)p.textContent=p.textContent.replace('Le tesi importate non si aggiornano automaticamente con i dati macro del frontend.','La tesi storica richiede una nuova verifica sui dati correnti.');
   }
  }
 }
 return t.innerHTML;
}
const fxqPublicPriorSectionV1=section;
section=function(id){return fxqPublicCustomerSectionV1(fxqPublicPriorSectionV1(id));};
"""+anchor)

    # Show each observed rate on its own date and the precise comparison interval.
    patch("function rv03Gov(c){",r"""function fxqRateMetricNoteV1(date,reference,delta){
 if(!date)return 'Data non disponibile';
 return day(date)+(reference&&Number.isFinite(delta)?' · dal '+day(reference)+': '+rv03Bp(delta):' · confronto non disponibile');
}
function rv03Gov(c){""")
    patch("rv03Metric('2 anni',rv03Pct(g.last?.[1],2),'Δ sett. '+rv03Bp(g.w2),rv03Col(g.w2))",
          "rv03Metric('2 anni',rv03Pct(g.last?.[1],2),fxqRateMetricNoteV1(g.last?.[0],g.prev?.[0],g.w2),rv03Col(g.w2))")
    patch("rv03Metric('10 anni',rv03Pct(g.last?.[2],2),'Δ sett. '+rv03Bp(g.w10),rv03Col(g.w10))",
          "rv03Metric('10 anni',rv03Pct(g.last?.[2],2),fxqRateMetricNoteV1(g.last?.[0],g.prev?.[0],g.w10),rv03Col(g.w10))")
    patch("rv03Metric('Attese 6 mesi',rv03Pct(p?.rate,3),'Δ sett. '+rv03Bp(p?.delta),rv03Col(p?.delta))",
          "rv03Metric('Attese 6 mesi',rv03Pct(p?.rate,3),fxqRateMetricNoteV1(p?.as_of,p?.reference,p?.delta),rv03Col(p?.delta))")
    patch("⌕ Cerca un indicatore · Research Explorer →","Cerca un indicatore")

    # A concise user-facing archive date, not the pipeline inventory in the tooltip.
    import re
    pattern=r'(?<=title=")Archivio GitHub verificato (\d{2}/\d{2}/\d{4}) · [\d.]+ osservazioni · Aggiornamento tramite GitHub Actions; non in tempo reale\.'
    s,n=re.subn(pattern,r'Archivio verificato \1 · Dati non in tempo reale.',s)
    if n!=1:
        raise ValueError('Public archive tooltip anchor changed')
    # Atomic first paint: do not run the legacy intermediate desk renderer.
    # All integrations and styles are installed before the sole startup render.
    patch("\nrender();\n\n// Visual Rates 06:", "\n// Startup render deferred until all desk integrations are installed.\n\n// Visual Rates 06:")
    patch("// existing navigation and mount logic; no new intervals or requests.\nrender();",
          "// existing navigation and mount logic; no new intervals or requests.\nconst fxqStartupReadyV1=true;")
    patch('<html lang="it">','<html lang="it" data-fxq-boot="loading">')
    patch('<title>FX Quant Research</title>',r"""<title>FX Quant Research</title>
<style id="fxq-startup-style">
html[data-fxq-boot="loading"] #rail,html[data-fxq-boot="loading"] body>main{visibility:hidden;pointer-events:none}
#fxq-startup-status{position:fixed;inset:0;z-index:2147483647;display:grid;place-content:center;background:#0a1019;color:#a1afc0;font:15px/1.5 "Segoe UI",system-ui,sans-serif;text-align:center;padding:24px}
#fxq-startup-status strong{color:#e8eef5;font-size:18px}
#fxq-startup-status a{color:#80d1c4}
</style>""")
    patch('<body>','<body><div id="fxq-startup-status" role="status"><strong>FX Quant Research</strong><span>Caricamento…</span><noscript>Attiva JavaScript per aprire il sito.</noscript></div>')
    patch('</body></html>',r"""<script id="fxq-startup-final">
(function(){
 const status=document.getElementById('fxq-startup-status');
 try{
  if(typeof fxqStartupReadyV1==='undefined'||!fxqStartupReadyV1)throw new Error('Desk initialization incomplete');
  render();
  if(!document.querySelector('#page h1')||!document.querySelector('#nav a'))throw new Error('Desk initialization incomplete');
  document.documentElement.dataset.fxqBoot='ready';
  status.remove();
 }catch(error){
  console.error(error);
  status.innerHTML='<strong>FX Quant Research</strong><span>Impossibile caricare il sito.</span><a href="">Riprova</a>';
 }
})();
</script>
</body></html>""")
    return s.encode('utf-8')
