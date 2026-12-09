"""Replace only the main rates desk prose, preserving canonical data and layout.
The original page functions continue to render the approved cards and charts.
Archived editorial scenarios remain available in clearly labelled details.
"""
import json,re
from validation.visual28_continuity_v1 import read,PAT,need
from validation.visual28_pricing_desk_v1 import audit
def integrate_pricing(out,raw):
    result=audit(read(raw))
    r={c:{k:x.get(k) for k in ("kind","instrument","status","nodes","same_date_curve","weekly_comparison_verified","secondary_contract_blocks","narrative")} for c,x in result["countries"].items()}
    payload=json.dumps(r,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()
    patch=b"const fxqArchivedPricingDeskV1="+payload+b";\n"+"""
function fxqMainRatesDeskV1(html,c){
 const t=document.createElement('template');t.innerHTML=html;
 const cards=t.content.querySelectorAll('article.rv10-summary'), hero=cards[0];
 if(!hero)throw new Error('Main rates desk card missing');
 const title=hero.querySelector('h2'), over=hero.querySelector('.over');
 if(!title||!over)throw new Error('Main rates desk header missing');
 const evidence=fxqArchivedPricingDeskV1;
 const curves=fxqArchivedCurveDeskV1;
 const archive=document.createElement('details');
 const summary=document.createElement('summary');summary.textContent='Lettura editoriale precedente (6 dicembre)';archive.append(summary);
 for(const child of [...hero.children]){
   if(child===title||child===over||child.classList.contains('rv03-metrics'))continue;
   archive.append(child);
 }
 const para=text=>{const p=document.createElement('p');p.textContent=text;hero.insertBefore(p,hero.querySelector('.rv03-metrics')||null);};
 const guide=(label,txt)=>{const div=document.createElement('div');div.className='rv10-guide';const strong=document.createElement('strong');strong.textContent=label;const p=document.createElement('p');p.textContent=txt;div.append(strong,p);hero.insertBefore(div,hero.querySelector('.rv03-metrics')||null);};
 over.textContent='Giudizio del desk · '+(c||'G8')+' · dati archiviati';
 if(c){
   const q=evidence[c],g=curves[c],nodes=q?.nodes||{};
   const weekly=q?.weekly_comparison_verified;
   const moves=['3m','6m','12m'].map(k=>nodes[k]?.weekly_change_bp);
   const up=weekly&&moves.every(x=>Number.isFinite(x)&&x>0), down=weekly&&moves.every(x=>Number.isFinite(x)&&x<0);
   title.textContent=up?'Rialzo diffuso delle attese monetarie':down?'Calo diffuso delle attese monetarie':weekly?'Il repricing non è uniforme':'Repricing settimanale da confermare';
   para(q?.narrative||'Dati di pricing non validati.');
   if(g?.status==='OK')para('Governativi: dal '+day(g.from)+' al '+day(g.to)+', 2Y '+deltaText(g.delta_a_bp)+', 10Y '+deltaText(g.delta_b_bp)+'. Pendenza '+deltaText(g.spread_change_bp)+'.');
   guide('Cosa monitorare','Confrontare le date, il differenziale a 2 anni e la reazione del cambio. Il rialzo dei tassi impliciti non è da solo una previsione sulla banca centrale o un segnale LONG.');
   if(cards[1]){const old=cards[1];const details=document.createElement('details');details.className='rv10-more';const sum=document.createElement('summary');sum.textContent='Scenari editoriali archiviati · 6 dicembre';details.append(sum);old.replaceWith(details);details.append(old);}
 }else{
   const valid=Object.entries(evidence).filter(([,q])=>q.weekly_comparison_verified);
   const up=valid.filter(([,q])=>['3m','6m','12m'].every(k=>q.nodes[k].weekly_change_bp>0)).map(([k])=>k);
   const down=valid.filter(([,q])=>['3m','6m','12m'].every(k=>q.nodes[k].weekly_change_bp<0)).map(([k])=>k);
   title.textContent=valid.length?'Il repricing va letto per strumento e per data':'Repricing da verificare';
   para('Nell’archivio, '+valid.length+'/8 economie hanno un confronto settimanale omogeneo sulle tre scadenze. '+(up.length?'Rialzi su tutti i riferimenti: '+up.join(', ')+'. ':'')+(down.length?'Cali su tutti i riferimenti: '+down.join(', ')+'. ':'')+'Le finestre e gli strumenti non sono necessariamente uguali.');
   guide('Cosa aspettarmi e cosa controllare','Confermare il movimento nel breve governativo e nel Forex prima di valutare un vantaggio relativo. Separare OIS, futures e proxy; nessuna probabilità di decisione viene calcolata qui.');
 }
 para('Lettura calcolata dall’archivio verificato, non da una quotazione live. Grafici e altri riquadri possono mostrare osservazioni più recenti; non mescolare le date.');
 hero.append(archive);return t.innerHTML;
}
function rv10Country(c){return fxqMainRatesDeskV1(fxqPreviousRv10Country(c),c);}
function rv10Global(){return fxqMainRatesDeskV1(fxqPreviousRv10Global(),null);}
""".encode("utf-8")
    for a,b in [(b"function rv10Country(c){",b"function fxqPreviousRv10Country(c){"),(b"function rv10Global(){",b"function fxqPreviousRv10Global(){")]:
        need(out.count(a)==1,"main rates function anchor")
        out=out.replace(a,b,1)
    # Insert directly ahead of the actual active main section wrapper.
    anchor=b"section=function(id){if(id!=='rates'||rv02.advanced)return rv10OldSection(id);"
    need(out.count(anchor)==1,"main rates section anchor")
    out=out.replace(anchor,patch+anchor,1)
    need(PAT.search(out).group(1)==PAT.search(raw).group(1),"canonical data unchanged")
    return out,{"main_panel_integrated":True,"countries":len(r),"same_date_curves":result["same_date_curves"],"weekly_comparisons":result["weekly_comparisons"],"publication":False,"fresh_source_acquisition_verified":False}
