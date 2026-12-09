"""Connect the existing bank hero to the existing qualitative model.
Never change rules, infer missing data or compute meeting probabilities.
Preserve the previous editorial text, charts, and canonical snapshot.
"""
from validation.visual28_continuity_v1 import PAT,need
ANCHOR=b'</script><style>.fx29-historical-side'
JS="""

function fxqMacroDeskV1(html){
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('#macro-editorial.mv03-editorial');
 if(!hero)throw new Error('Missing canonical Macro G8 editorial panel');
 const c=state.ccy,m=macroPilotEvaluate(c),b=bankMacroEvaluate(c,m.asOf),q=mv02Country(c,m),r=coh10Country(c,m,b);
 const title=hero.querySelector('.mv02-title'),stamp=hero.querySelector('.mv03-date'),copy=hero.querySelector('.mv02-copy'),watch=hero.querySelector('.mv02-watch');
 if(!title||!stamp||!copy||!watch)throw new Error('Macro desk layout changed');
 const archive=document.createElement('details');archive.className='mv-note';
 const summary=document.createElement('summary');summary.textContent='Lettura precedente · 6 dicembre 2026';archive.append(summary);
 for(const el of [title,stamp,copy,watch]){const p=document.createElement('p');p.textContent=el.textContent;archive.append(p);}
 title.textContent=q.title;
 stamp.textContent='Calcolo automatico al '+day(m.asOf)+' · periodi delle osservazioni indicati nel testo';
 hero.querySelector('.mv03-update')?.remove();
 copy.replaceChildren();
 const add=(label,value)=>{const p=document.createElement('p');if(label){const k=document.createElement('strong');k.textContent=label+' ';p.append(k);}p.append(document.createTextNode(value));copy.append(p);};
 add('',q.macro);
 add('Regime descrittivo:',r.regime+'. '+(r.hold?'Copertura incompleta o in verifica. ':'')+'La direzione riguarda gli indicatori, non il livello del PIL. Non è una classificazione validata fuori campione.');
 add('Banca centrale:',q.bank+' '+r.can);
 add('La mia lettura FX:',q.fx);
 watch.replaceChildren();
 for(const x of q.watch){const a=document.createElement('article'),h=document.createElement('strong'),p=document.createElement('p');h.textContent=x.name;p.textContent=x.why;a.append(h,p);if(Number.isInteger(x.i)&&x.i>=0&&x.i<D.macro[c].length){const bt=document.createElement('button');bt.type='button';bt.dataset.mv02Watch=x.i;bt.textContent='Apri il grafico →';a.append(bt);}watch.append(a);}
 hero.append(archive);
 return t.innerHTML;
}
// Atlas consumes the exact same country assessment as Macro G8.
// coh10Country retains its original captured base function: no recursive call.
atlasRead06=function(c,m){
 const q=mv02Country(c,m),r=coh10Country(c,m);
 return {...r,title:q.title,macro:q.macro,bank:q.bank+' '+r.can,
   watch:q.watch.map(w=>w.name+': '+w.why).join(' '),
   kind:'automatic',note:'Calcolo automatico al '+day(m.asOf)+' · periodi delle osservazioni nel testo'+(r.hold?' · quadro provvisorio':' · regime descrittivo')};
};
function fxqAtlasDeskV1(html){
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('.c3-detail');
 if(!hero)throw new Error('Missing canonical Atlas desk');
 const c=state.ccy,m=macroPilotEvaluate(c),q=coh10Country(c,m);
 const tag=hero.querySelector('.c2-eyebrow');
 if(tag)tag.textContent=c+' / '+(q.hold?'Lettura provvisoria':'Giudizio del desk');
 return t.innerHTML;
}

const fxqLiquidityPreviousV1=creditCall;
function fxqLiquidityObservationV1(c,k){
 const x=D.liq[c]?.[k],p=points(x);
 if(!x||p.length<2)return null;
 const a=p.at(-2),b=p.at(-1),unit=String(x.unit||''),label=String(x.label||'');
 if(!Number.isFinite(a[1])||!Number.isFinite(b[1])||a[0]>=b[0])return null;
 const pointsUnit=k==='conditions'||/YoY/i.test(label)||/^(percent|%)/i.test(unit);
 const stock=/millions?|billions?|100 million|mln/i.test(unit);
 const delta=pointsUnit?b[1]-a[1]:stock&&a[1]>0?100*(b[1]/a[1]-1):null;
 return {key:k,label,unit,from:a[0],to:b[0],delta,deltaUnit:pointsUnit?(k==='conditions'?'punti indice/bilancio':'pp'):'%',value:b[1]};
}
creditCall=function(c){
 const ks=['liquidity','money','credit','conditions'],labels={liquidity:'Moneta o riserve',money:'Aggregato monetario',credit:'Credito',conditions:'Condizioni'};
 const obs=ks.map(k=>fxqLiquidityObservationV1(c,k)).filter(Boolean);
 const lines=obs.map(o=>o.label+' ('+day(o.from)+' – '+day(o.to)+'): '+(Number.isFinite(o.delta)?signed(o.delta,2)+' '+o.deltaUnit:'variazione non calcolata: unità da verificare')+'.');
 const missing=ks.filter(k=>!obs.some(o=>o.key===k)).map(k=>labels[k]);
 const old=document.createElement('template');old.innerHTML=fxqLiquidityPreviousV1(c);
 const hero=old.content.querySelector('.liq-editorial');
 if(!hero)throw new Error('Liquidity desk layout changed');
 const archive=document.createElement('details'),sum=document.createElement('summary');sum.textContent='Lettura precedente';archive.append(sum);
 const h=hero.querySelector('h2'),paras=[...hero.querySelectorAll('p')];
 for(const el of [h,...paras]){const p=document.createElement('p');p.textContent=el.textContent;archive.append(p);}
 h.textContent='Liquidità e credito: lettura delle ultime osservazioni';
 paras[0].textContent=(lines.join(' ')||'Nessuna variazione verificabile.')+(missing.length?' Copertura assente: '+missing.join(', ')+'.':'');
 paras[1].textContent='Cosa monitorare. Verificare persistenza, costo del finanziamento e nuovi prestiti. Variazioni di stock e sondaggi non sono confrontabili direttamente e non implicano da sole maggiore domanda.';
 paras[2].textContent='Calcolo automatico dai periodi indicati · non dati live né ranking G8.';
 hero.append(archive);return old.innerHTML;
};
const fxqPriorBankSectionV1=section;
section=function(id){
 const html=fxqPriorBankSectionV1(id);
 if(id==='macro')return fxqMacroDeskV1(html);
 if(id==='desk')return fxqAtlasDeskV1(html);
 if(id!=='banks')return html;
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('.bv01-hero');
 if(!hero)throw new Error('Missing canonical bank desk');
 const c=state.ccy,b=bankMacroEvaluate(c),p=D.banks[c],m=macroPilotEvaluate(c,b.asOf);
 const target=hero.querySelector('.mv02-title'),stamp=hero.querySelector('.mv03-date'),drivers=[...hero.querySelectorAll('.bv01-drivers article')],decision=hero.querySelector('.bv01-decision');
 if(!target||!stamp||drivers.length!==3||!decision)throw new Error('Bank desk layout changed');
 const archive=document.createElement('details');archive.className='mv-note';
 const summary=document.createElement('summary');summary.textContent='Lettura precedente · 6 dicembre 2026';archive.append(summary);
 for(const el of [target,stamp,...drivers,decision]){
   const p=document.createElement('p');p.textContent=el.textContent;archive.append(p);
 }
 const p0=drivers[0].querySelector('p'),p1=drivers[1].querySelector('p'),p2=drivers[2].querySelector('p');
 if(!p0||!p1||!p2)throw new Error('Bank desk driver text missing');
 target.textContent=b.want==='Non determinabile'?'Mandato da verificare':b.want;
 stamp.textContent='Calcolo automatico al '+day(b.asOf)+' · osservazioni disponibili nell’archivio e nel browser; non nuovo comunicato ufficiale';
 hero.querySelector('.mv03-update')?.remove();
 const missing=Object.entries(b.scores).filter(([,v])=>!Number.isFinite(v)).map(([k])=>k);
 p0.textContent=b.want+'. '+b.wantReason+(b.target?.ok?' Misura del mandato: '+num(b.target.value,2)+'% · periodo '+b.target.period+'.':'');
 p1.textContent=b.can+'. '+b.canReason+(missing.length?' Aree senza copertura sufficiente: '+missing.join(', ')+'.':'');
 p2.textContent=fxqArchivedPricingDeskV1[c]?.narrative||'Pricing non validato.';
 const meeting=/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(p.next_meeting||'');
 const due=!meeting||p.next_meeting<=b.asOf;
 decision.querySelector('strong').textContent='Cosa può cambiare il quadro';
 decision.querySelector('p').textContent=(due?'La riunione registrata è oggi, trascorsa o non disponibile: verificare decisione e calendario ufficiale. ':'La prossima riunione è registrata al '+day(p.next_meeting)+'. ')+
 'Confrontare il prossimo dato sul mandato con attività, lavoro, immobiliare e credito. Il WANT/CAN è una lettura qualitativa della pressione e della tenuta ciclica: non una previsione di decisione né un segnale Forex.';
 const watch=hero.querySelector('.bv01-watch');
 if(watch){const note=document.createElement('p');note.className='note';note.textContent='Indicatori da monitorare selezionati nella lettura editoriale del 6 dicembre; non ancora aggiornati automaticamente.';watch.prepend(note);}
 hero.append(archive);
 return t.innerHTML;
};
""".encode("utf-8")
def integrate_banks(out,raw):
    need(out.count(ANCHOR)==1,"bank final script anchor")
    out=out.replace(ANCHOR,JS+ANCHOR,1)
    need(PAT.search(out).group(1)==PAT.search(raw).group(1),"canonical data unchanged")
    return out
