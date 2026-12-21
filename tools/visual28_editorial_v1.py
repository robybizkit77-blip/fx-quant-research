"""Owner-approved editorial edition layer. No acquisition or model changes.

The edition is written independently of the numeric engine. A new archive
does not silently refresh the editorial date or trigger a template fallback.
"""
import datetime
import hashlib
import json
from pathlib import Path
import re

SNAP = re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>', re.S)
ANCHOR = b"</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"
MARKER = b'const fxqEditorialEditionV1='
ROOT = Path(__file__).parent
COUNTRIES = ('USD','EUR','GBP','JPY','CHF','CAD','AUD','NZD')

def validate_edition(edition):
    if edition['schema'] != 1 or edition['status'] not in {'owner_approved_pilot','desk_draft'}:
        raise ValueError('Editorial edition schema/status')
    datetime.date.fromisoformat(edition['as_of'])
    if any(not re.fullmatch(r'[0-9a-f]{64}', edition[k]) for k in ('snapshot_sha256','pricing_archive_sha256','curve_archive_sha256','cot_archive_sha256','calendar_archive_sha256','calendar_coverage_sha256')):
        raise ValueError('Editorial snapshot hash')
    for section in ('control', *COUNTRIES):
        required = {'title','macro','policy','fx','watch'} | ({'lead'} if section == 'control' else set())
        row = edition['scope'][section]
        if set(row) != required or len(row['watch']) != 3:
            raise ValueError('Editorial sections')
        if any(not isinstance(item,list) or len(item)!=(2 if section=='control' else 3) or any(not isinstance(v,str) or not v.strip() for v in item) for item in row['watch']):
            raise ValueError('Editorial watch format')
        strings = [v for k,v in row.items() if k != 'watch'] + [v for item in row['watch'] for v in (item if section=='control' else item[1:])]
        if any(not isinstance(s,str) or not s.strip() or re.search(r'\d|velocità normalizzata|diffusione del ciclo|punteggio|score|z-score',s,re.I) for s in strings):
            raise ValueError('Unapproved machine language or numeric prose')
    if set(edition['scope']) != {'control', *COUNTRIES}:
        raise ValueError('Unexpected edition scope')
    if set(edition['banks']) != set(COUNTRIES):
        raise ValueError('Editorial bank coverage')
    for row in edition['banks'].values():
        if set(row) != {'title','want','can','price','watch'} or any(not isinstance(v,str) or not v.strip() or re.search(r'\d|velocità normalizzata|diffusione del ciclo|punteggio|score|z-score',v,re.I) for v in row.values()):
            raise ValueError('Editorial bank narrative')
    if set(edition['rates']) != {'global', *COUNTRIES}:
        raise ValueError('Editorial rates coverage')
    def prose(values):
        return all(isinstance(v,str) and v.strip() and not re.search(r'\d|velocità normalizzata|diffusione del ciclo|punteggio|score|z-score',v,re.I) for v in values)
    for c,row in edition['rates'].items():
        fields={'title','curve','pricing','watch'}
        if set(row) != fields | ({'window'} if c!='global' else set()) or not prose([row[k] for k in fields]):
            raise ValueError('Editorial rates narrative: '+c)
        if c!='global':
            if len(row['window'])!=2:raise ValueError('Rate window')
            for d in row['window']:datetime.date.fromisoformat(d)
    fx=edition['forex']
    if not prose([fx['overview']]) or len(fx['pairs'])!=28:
        raise ValueError('Editorial pair coverage')
    for pair,row in fx['pairs'].items():
        if len(pair)!=6 or pair[:3] not in COUNTRIES or pair[3:] not in COUNTRIES or pair[:3]==pair[3:]:
            raise ValueError('Editorial pair identity')
        fields={'macro','market','price','watch'}
        if set(row)!=fields|{'window','fixing'} or not prose([row[k] for k in fields]):
            raise ValueError('Editorial pair narrative: '+pair)
        if len(row['window'])!=2:raise ValueError('Pair window')
        for d in [*row['window'],row['fixing']]:datetime.date.fromisoformat(d)
    if len({frozenset((p[:3],p[3:])) for p in fx['pairs']})!=28:
        raise ValueError('Duplicate or missing unordered pair')
    if set(edition['cot'])!=set(COUNTRIES) or any(set(v)!={'title','body','watch'} or not prose(v.values()) for v in edition['cot'].values()):
        raise ValueError('Editorial COT coverage')
    datetime.date.fromisoformat(edition['cot_date'])
    if set(edition['liquidity'])!={'risk', *COUNTRIES}:
        raise ValueError('Editorial liquidity coverage')
    for c,row in edition['liquidity'].items():
        fields={'body','watch'} if c=='risk' else {'system','economy','watch_system','watch_economy'}
        if set(row)!=fields or not prose(row.values()):raise ValueError('Editorial liquidity narrative')
    if set(edition['cross'])!={'title','body','watch','pace','equity','vol','credit','fx'} or not prose(edition['cross'].values()):
        raise ValueError('Editorial cross narrative')
    if set(edition['calendar'])!={'events','empty','watch'} or not prose([edition['calendar']['empty'],edition['calendar']['watch'],*edition['calendar']['events'].values()]):
        raise ValueError('Editorial calendar narrative')
    for key in edition['calendar']['events']:
        d,c,event=key.split('|',2)
        datetime.date.fromisoformat(d)
        if c not in COUNTRIES or not event:raise ValueError('Editorial calendar identity')
    if set(edition['research'])!={'title','body','watch'} or not prose(edition['research'].values()):
        raise ValueError('Editorial research narrative')
    return edition

def snapshot_hash(blob):
    matches = SNAP.findall(blob)
    if len(matches) != 1:
        raise ValueError('Editorial snapshot anchor')
    return hashlib.sha256(matches[0]).hexdigest()

JS = r"""
// The current bridge appends observations; it preserves revisions for review.
// Track latest periods, lengths and values rather than recalculating any scores.
const fxqEditorialSignatureV1=(c=null)=>JSON.stringify(
 Object.entries(D.macro).filter(([k])=>!c||k===c||k==='USD').map(([k,rows])=>[k,rows.map(r=>[
  r.label,r.dates?.length,r.values?.length,r.dates?.at(-1),r.values?.at(-1)
 ])])
);
const fxqEditorialInitialV1=Object.fromEntries(Object.keys(fxqEditorialEditionV1.scope).map(k=>[k,fxqEditorialSignatureV1(k==='control'?null:k)]));
function fxqEditorialStampV1(key,bank=false){
 const e=fxqEditorialEditionV1, current=fxqEditorialSignatureV1(key==='control'?null:key);
 const changed=!e.archive_match||current!==fxqEditorialInitialV1[key]||(bank&&(!e.pricing_archive_match||!e.curve_archive_match));
 const date=e.as_of.split('-').reverse().join('/');
 return 'Analisi del '+date+' · '+(changed?'Dati successivamente aggiornati o archivio differente: lettura storica, in attesa di revisione del desk.':'Edizione del desk basata sull’archivio verificato; non è un’analisi live.');
}
function fxqCurrentMacroV1(c){
 const e=fxqEditorialEditionV1;
 if(e.archive_match||fxqEditorialSignatureV1(c)!==fxqEditorialInitialV1[c])return null;
 return e.current_macro?.countries?.[c]||null;
}
function fxqMacroEditionRowV1(c){return fxqCurrentMacroV1(c)||fxqEditorialEditionV1.scope[c];}
function fxqMacroStampV1(c){
 const r=fxqCurrentMacroV1(c);
 if(!r)return fxqEditorialStampV1(c);
 const e=fxqEditorialEditionV1.current_macro;
 const periods=Object.entries(r.evidence).filter(([,v])=>v).map(([k,v])=>({growth:'PIL',inflation:'Prezzi',labour:'Lavoro',demand:'Spesa',industry:'Industria/PMI'}[k]+' '+v.period));
 return 'Lettura condizionata ai dati dell’archivio '+e.as_of.split('-').reverse().join('/')+' · '+(periods.length?periods.join(' · '):'Copertura recente insufficiente')+'. Non è un’edizione firmata dal desk.';
}
function fxqEditorialTextV1(node,selector,value){
 const target=node.querySelector(selector);if(!target)throw new Error('Editorial anchor: '+selector);
 target.textContent=value;
}
const fxqEditorialPriorAtlasV1=atlasRead06;
atlasRead06=function(c,m){
 const q=fxqEditorialPriorAtlasV1(c,m);
 if(!Object.hasOwn(fxqEditorialEditionV1.scope,c))return q;
 const r=fxqMacroEditionRowV1(c);
 return {...q,title:r.title,macro:r.macro,bank:r.policy,watch:r.watch.map(w=>w[1]+': '+w[2]).join(' '),kind:'archived',note:fxqMacroStampV1(c)};
};
const fxqEditorialPriorCountryV1=mv02Country;
mv02Country=function(c,m){
 const q=fxqEditorialPriorCountryV1(c,m);
 if(!Object.hasOwn(fxqEditorialEditionV1.scope,c))return q;
 const r=fxqMacroEditionRowV1(c);
 return {...q,title:r.title,macro:r.macro,bank:r.policy,fx:r.fx,watch:r.watch.map(([label,name,why])=>({name,why,i:D.macro[c].filter(s=>s.label===label).length===1?D.macro[c].findIndex(s=>s.label===label):-1}))};
};
const fxqEditorialPriorMacroV1=macroDesk;
macroDesk=function(c){
 const html=fxqEditorialPriorMacroV1(c);
 if(!Object.hasOwn(fxqEditorialEditionV1.scope,c))return html;
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('.mv-hero');
 if(!hero)throw new Error('Editorial Macro hero');
 // Final section wrapper dates the existing stamp after all older renderers.
 return t.innerHTML;
};
// Keep the signed desk edition on its original evidence. On a new verified
// checkpoint, synthesize only the available national macro observations.
function fxqCurrentControlV1(){
 const e=fxqEditorialEditionV1,m=e.current_macro;
 if(e.archive_match&&e.pricing_archive_match&&e.curve_archive_match&&e.cot_archive_match)return null;
 if(!m?.countries||fxqEditorialSignatureV1(null)!==fxqEditorialInitialV1.control)return null;
 const rows=Object.entries(m.countries);
 const tol=0.05; // Same wording tolerance as the national macro engine.
 const collect=(family,rule)=>rows.filter(([,r])=>r.evidence?.[family]&&rule(r.evidence[family])).map(([c])=>c);
 const clause=(label,ccys)=>ccys.length?label+ccys.join(', ')+'. ':'';
 const growth=collect('growth',v=>v.latest>tol), contraction=collect('growth',v=>v.latest< -tol);
 const stable=collect('growth',v=>Math.abs(v.latest)<=tol);
 const slowing=collect('growth',v=>v.latest>tol&&v.change< -tol);
 const speeding=collect('growth',v=>v.latest>tol&&v.change>tol);
 const inflationUp=collect('inflation',v=>v.change>tol), inflationDown=collect('inflation',v=>v.change< -tol);
 const inflationFlat=collect('inflation',v=>Math.abs(v.change)<=tol);
 const coverage=family=>collect(family,()=>true).length;
 const spendingUp=collect('demand',v=>v.latest>tol),spendingDown=collect('demand',v=>v.latest< -tol);
 const industryUp=collect('industry',v=>v.mode!=='pmi'&&v.latest>tol),industryDown=collect('industry',v=>v.mode!=='pmi'&&v.latest< -tol);
 const surveys=collect('industry',v=>v.mode==='pmi');
 const sectors=(clause('Spesa reale in crescita nei rispettivi periodi: ',spendingUp)+clause('Spesa reale in contrazione: ',spendingDown)+clause('Attività industriale in crescita: ',industryUp)+clause('Attività industriale in contrazione: ',industryDown)+clause('Indagine manifatturiera, da non confondere con la produzione: ',surveys)).trim();
 const sectorImplication=spendingDown.length&&industryDown.length?' Il quadro mostra debolezza in entrambi i settori, senza dimostrare una contrazione sincronizzata.':spendingUp.length&&industryDown.length?' Il recupero della spesa in alcune economie non è una conferma di ripresa industriale generalizzata.':' Verificare che il movimento del PIL si estenda alla domanda e all’industria.';
 const macro=(clause('PIL reale in crescita: ',growth)+clause('In contrazione: ',contraction)+clause('Quasi fermo: ',stable)+clause('Crescita in decelerazione: ',slowing)+clause('Crescita in accelerazione: ',speeding)).trim();
 const prices=(clause('Inflazione annua in accelerazione: ',inflationUp)+clause('In rallentamento: ',inflationDown)+clause('Quasi invariata: ',inflationFlat)).trim();
 return {
  title:growth.length&&contraction.length?'Ciclo globale divergente: distinguere i paesi':'Il quadro globale va ricostruito dai dati più recenti',
  lead:'Lettura condizionata delle economie G8: le rilevazioni possono riferirsi a periodi e misure differenti. Non è un confronto quantitativo di forza relativa.',
  macro:(macro||'Non è disponibile un confronto recente e verificabile del PIL.')+' Copertura PIL: '+coverage('growth')+'/8. '+(sectors||'I dati recenti della spesa e dell’industria sono insufficienti.')+sectorImplication,
  policy:(prices||'Non è disponibile un confronto recente e verificabile dei prezzi.')+' Copertura prezzi: '+coverage('inflation')+'/8. L’implicazione monetaria dipende anche da lavoro, salari e distanza dall’obiettivo; non attribuiamo una decisione alle banche centrali.',
  fx:'Il quadro macro non basta per individuare una valuta forte o debole. Serve una verifica di differenziali dei rendimenti, prezzo e posizionamento su date coerenti. La precedente tesi FX non viene riproposta come giudizio corrente.',
  watch:[['Attività reale','Verificare se consumi, produzione e investimenti confermano i segnali del PIL sui rispettivi periodi.'],['Prezzi e lavoro','Confrontare persistenza dei prezzi, salari e disoccupazione prima di aggiornare la tesi monetaria.'],['Conferma di mercato','Confrontare 2Y, 10Y, cambio e COT sulle rispettive date; non assumere un nuovo orientamento operativo.']],
  date:m.as_of
 };
}
function fxqControlStampV1(r){
 const e=fxqEditorialEditionV1;
 if(r)return 'Lettura condizionata ai dati dell’archivio '+r.date.split('-').reverse().join('/')+' · Non è un’edizione firmata dal desk.';
 if(!e.pricing_archive_match||!e.curve_archive_match||!e.cot_archive_match)return 'Analisi del '+e.as_of.split('-').reverse().join('/')+' · Archivio di mercato differente: lettura storica, in attesa di revisione del desk.';
 return fxqEditorialStampV1('control');
}
const fxqEditorialPriorPortfolioV1=portfolio;
portfolio=function(){
 const t=document.createElement('template');t.innerHTML=fxqEditorialPriorPortfolioV1();
 const current=fxqCurrentControlV1(),e=current||fxqEditorialEditionV1.scope.control,open=t.content.querySelector('.c2-open');
 if(!open)throw new Error('Editorial Control Room opening');
 fxqEditorialTextV1(open,'h2',e.title);
 fxqEditorialTextV1(open,'.c2-lead',e.lead);
 const ps=open.querySelectorAll('.c2-article > p'), headings=open.querySelectorAll('.c2-article > h3');
 if(ps.length!==3||headings.length!==3)throw new Error('Editorial paragraphs');
 [e.macro,e.policy,e.fx].forEach((v,i)=>ps[i].textContent=v);
 headings[2].textContent='La mia lettura FX';
 fxqEditorialTextV1(open,'.c2-editorial-side h3','Cosa osservare e perché');
 const side=open.querySelectorAll('.c2-editorial-side > div:not(.c2-eyebrow)');
 if(side.length!==3)throw new Error('Editorial watch sidebar');
 e.watch.forEach(([title,why],i)=>{
  fxqEditorialTextV1(side[i],'b',title);fxqEditorialTextV1(side[i],'p',why);
 });
 fxqEditorialTextV1(open,'.c2-meta',fxqControlStampV1(current));
 fxqEditorialTextV1(t.content,'.c2-edition small',(current?'Archivio del ':'Analisi del ')+(current?.date||fxqEditorialEditionV1.as_of).split('-').reverse().join('/'));
 return t.innerHTML;
};
// Preserve model outputs in quantitative panels; only replace the editorial
// texts and dates in the existing bank hero, without changing its layout.
const fxqEditorialPriorBankReadV1=fxqBankNarrativeV1;
// A new checkpoint activates the existing WANT/CAN model, evaluated at the
// checkpoint date (not the browser clock). Never treat it as a new decision.
function fxqCurrentBankV1(c){
 const e=fxqEditorialEditionV1,m=e.current_macro;
 if(e.archive_match&&e.pricing_archive_match&&e.curve_archive_match)return null;
 if(!m?.countries?.[c]||fxqEditorialSignatureV1(c)!==fxqEditorialInitialV1[c])return null;
 const date=m.as_of,b=bankMacroEvaluate(c,date),macro=macroPilotEvaluate(c,date),p=D.banks[c],archive=fxqArchivedPricingDeskV1[c];
 if(b.asOf!==date||macro.asOf!==date)return null;
 const read=fxqEditorialPriorBankReadV1(c,b,macro,p,archive);
 const ref=archive?.nodes?.['6m']?.as_of;
 return {...read,
   title:b.want==='Non determinabile'?'Mandato da verificare':b.want,
   price:(ref?'Riferimento a sei mesi del '+ref.split('-').reverse().join('/')+'. ':'')+read.price+' Nessuna probabilità della prossima decisione è derivata dal WANT/CAN.',
   date,items:m.countries[c].watch};
}

fxqBankNarrativeV1=function(c,b,m,p,archive){
 const e=fxqEditorialEditionV1.banks[c];return e?{want:e.want,can:e.can,price:e.price,watch:e.watch}:fxqEditorialPriorBankReadV1(c,b,m,p,archive);
};
const fxqEditorialPriorSectionV1=section;
section=function(id){
 const html=fxqEditorialPriorSectionV1(id);
 if(id==='macro'){
  const c=state.ccy,e=fxqMacroEditionRowV1(c),t=document.createElement('template');t.innerHTML=html;
  const hero=t.content.querySelector('#macro-editorial.mv03-editorial');
  if(!hero||!e)throw new Error('Final editorial Macro hero');
  const stamp=hero.querySelector('.mv03-date'),copy=hero.querySelector('.mv02-copy');
  if(!stamp||!copy)throw new Error('Final editorial Macro anchors');
  fxqEditorialTextV1(hero,'.mv02-title',e.title);
  stamp.textContent=fxqMacroStampV1(c);stamp.classList.add('fxq-edition-stamp');
  copy.replaceChildren();
  const credit=c==='CHF'?fxqEditorialEditionV1.chf_credit_context:null;
  const paragraphs=[['',e.macro],...(credit?[['Credito domestico:',credit.narrative]]:[]),['Banca centrale:',e.policy],['La mia lettura FX:',e.fx]];
  for(const [label,value] of paragraphs){
   const p=document.createElement('p');if(label){const k=document.createElement('strong');k.textContent=label+' ';p.append(k);}
   p.append(document.createTextNode(value));copy.append(p);
  }
  // The earlier renderer creates a duplicate of the present text and labels
  // it as an old edition. It is not a real archival record.
  for(const d of hero.querySelectorAll(':scope > details.mv-note'))if(d.querySelector('summary')?.textContent==='Lettura precedente · 6 dicembre 2026')d.remove();
  return t.innerHTML;
 }
 if(id!=='banks')return html;
 const c=state.ccy,e=fxqEditorialEditionV1.banks[c],current=fxqCurrentBankV1(c),t=document.createElement('template');t.innerHTML=html;
 if(!e)return html;
 const hero=t.content.querySelector('.bv01-hero');
 if(!hero)throw new Error('Editorial bank hero');
 fxqEditorialTextV1(hero,'.mv02-title',(current||e).title);
 fxqEditorialTextV1(hero,'.mv03-date',current?'Lettura condizionata ai dati dell’archivio '+current.date.split('-').reverse().join('/')+' · WANT/CAN qualitativo, non comunicato ufficiale né edizione firmata dal desk.':fxqEditorialStampV1(c,true));
 if(current){
  const drivers=[...hero.querySelectorAll('.bv01-drivers article')];
  if(drivers.length!==3)throw new Error('Current bank narrative drivers');
  [current.want,current.can,current.price].forEach((value,i)=>fxqEditorialTextV1(drivers[i],'p',value));
  fxqEditorialTextV1(hero,'.bv01-decision p',current.watch);
 }
 const watch=hero.querySelector('.bv01-watch');
 if(!watch)throw new Error('Editorial bank watch');
 const grid=watch.querySelector('.mv02-watch');
 if(!grid)throw new Error('Editorial bank watch grid');
 const items=current?.items||fxqEditorialEditionV1.scope[c].watch;
 grid.replaceChildren(...items.map(([label,name,why])=>{
  const card=document.createElement('article'),title=document.createElement('strong'),p=document.createElement('p');
  title.textContent=name;p.textContent=why;card.append(title,p);return card;
 }));
 watch.querySelector(':scope > p.note')?.remove();
 for(const d of hero.querySelectorAll(':scope > details.mv-note'))if(d.querySelector('summary')?.textContent==='Lettura precedente · 6 dicembre 2026')d.remove();
 return t.innerHTML;
};
// Rates and pairs use manually authored text; charts, model gates and metrics
// remain in the existing renderer. Date spans are metadata, not claims of live pricing.
const fxqEditorialDateV1=d=>d.split('-').reverse().join('/');
const fxqEditorialWindowV1=w=>w.map(fxqEditorialDateV1).join(' – ');
// Rates use the underlying audited curve/pricing narrative when any of its
// reviewed dependencies change. The checkpoint date is not a market fixing.
function fxqCurrentRatesDateV1(c){
 const e=fxqEditorialEditionV1,key=c||'control';
 if(e.archive_match&&e.pricing_archive_match&&e.curve_archive_match)return null;
 if(!e.current_macro?.as_of||fxqEditorialSignatureV1(c||null)!==fxqEditorialInitialV1[key])return null;
 return e.current_macro.as_of;
}
const fxqEditorialPriorRatesMainV1=fxqMainRatesDeskV1;
fxqMainRatesDeskV1=function(html,c){
 const t=document.createElement('template');t.innerHTML=fxqEditorialPriorRatesMainV1(html,c);
 const r=fxqEditorialEditionV1.rates[c||'global'],hero=t.content.querySelector('article.rv10-summary');
 if(!r||!hero)throw new Error('Editorial rates hero');
 const current=fxqCurrentRatesDateV1(c);
 if(current){
  const paragraphs=[...hero.querySelectorAll(':scope > p')];
  if(paragraphs.length!==(c?5:3))throw new Error('Current rates narrative paragraphs');
  const stamp=paragraphs.at(-1);stamp.classList.add('fxq-edition-stamp');
  stamp.textContent='Lettura condizionata ai dati dell’archivio '+fxqEditorialDateV1(current)+' · Le date delle singole curve e degli strumenti sono distinte. Non è una quotazione live né un’edizione firmata dal desk.';
  return t.innerHTML;
 }
 fxqEditorialTextV1(hero,'h2',r.title);
 const old=[...hero.querySelectorAll(':scope > p')];
 if(old.length<3)throw new Error('Editorial rates paragraphs');
 old[0].textContent=r.curve;old[1].textContent=r.pricing;
 const stamp=old[2];stamp.classList.add('fxq-edition-stamp');
 stamp.textContent=fxqEditorialStampV1(c||'control',true)+(r.window?' · Gov. '+fxqEditorialWindowV1(r.window):'');
 old.slice(3).forEach(p=>p.remove());
 fxqEditorialTextV1(hero,'.rv10-guide p',r.watch);
 return t.innerHTML;
};
const fxqEditorialPriorRatesPairV1=fxqRatesPairReadV1;
fxqRatesPairReadV1=function(pair,rows,stale){
 const current=fxqCurrentRatesDateV1(null);
 if(current)return fxqEditorialPriorRatesPairV1(pair,rows,stale)+' Archivio '+fxqEditorialDateV1(current)+'; le date del confronto sono indicate sopra.';
 const r=fxqEditorialEditionV1.forex.pairs[String(pair).replace('/','')];
 return r?r.market+' '+r.price+' '+fxqEditorialStampV1('control',true)+' · Tassi e cambio: '+fxqEditorialWindowV1(r.window)+'.':fxqEditorialPriorRatesPairV1(pair,rows,stale);
};
function fxqCurrentFXDateV1(){
 const e=fxqEditorialEditionV1;
 if(e.archive_match&&e.pricing_archive_match&&e.curve_archive_match&&e.cot_archive_match)return null;
 if(!e.current_macro?.as_of||fxqEditorialSignatureV1(null)!==fxqEditorialInitialV1.control)return null;
 return e.current_macro.as_of;
}
function fxqFXCurrentStampV1(date){
 return 'Lettura condizionata ai dati dell’archivio '+fxqEditorialDateV1(date)+' · Date dei fixing e dei tassi indicate nel testo; controlli di disponibilità al '+fxqEditorialDateV1(calendarToday())+'. Non è un’edizione firmata dal desk né una quotazione live.';
}
function fxqFXHistoricalStampV1(){
 const e=fxqEditorialEditionV1;
 if(!e.cot_archive_match)return 'Analisi del '+fxqEditorialDateV1(e.as_of)+' · Archivio COT differente: lettura storica, in attesa di revisione del desk.';
 return fxqEditorialStampV1('control',true);
}
const fxqEditorialPriorPairOverviewReadV1=fxqPairOverviewReadV1;
fxqPairOverviewReadV1=function(qs,ready){
 const current=fxqCurrentFXDateV1();
 if(current)return fxqEditorialPriorPairOverviewReadV1(qs,ready)+' '+fxqFXCurrentStampV1(current);
 return fxqEditorialEditionV1.forex.overview+' '+(ready?'':'Non è disponibile una conferma operativa completa. ')+fxqFXHistoricalStampV1();
};
// Reuse the existing 28-row table. When the integrated G8 model is held,
// do not carry the archived LONG/SHORT orientation into the reviewed edition.
// The historical multifactor card and archived pair model remain untouched.
const fxqEditorialPriorOverviewV1=fv01Overview;
fv01Overview=function(b,qs){
 const html=fxqEditorialPriorOverviewV1(b,qs);
 if(fv12Review().ok)return html;
 const t=document.createElement('template');t.innerHTML=html;
 const card=t.content.querySelector('article.fx29-archived:not(.fv21-strength)');
 if(!card)throw new Error('Editorial overview table missing');
 const e=fxqEditorialEditionV1,rows=[...card.querySelectorAll('tbody tr')];
 const current=fxqCurrentFXDateV1(),book=current?fxCurrentCountryBook():null;
 const changed=!e.archive_match||!e.pricing_archive_match||!e.curve_archive_match||!e.cot_archive_match||fxqEditorialSignatureV1(null)!==fxqEditorialInitialV1.control;
 if(rows.length!==28)throw new Error('Editorial overview incomplete');
 card.classList.add('fxq-editorial-pairs');
 fxqEditorialTextV1(card,'.over',current?'Lettura condizionata · '+fxqEditorialDateV1(current):(changed?'Edizione precedente · ':'Edizione del desk · ')+fxqEditorialDateV1(e.as_of));
 fxqEditorialTextV1(card,'h2','Le 28 coppie — analisi del desk');
 fxqEditorialTextV1(card,':scope > p',(current?fxqFXCurrentStampV1(current):fxqFXHistoricalStampV1())+' Il modello multifattoriale G8 non è completo: nessun orientamento operativo corrente. Le finestre dei tassi variano per coppia; apri il dettaglio per la tesi macro e i grafici.');
 const headers=card.querySelectorAll('thead th');
 headers[1].textContent='Date di riferimento';headers[3].textContent='Cosa monitorare';
 const seen=new Set();
 for(const row of rows){
  const pair=row.querySelector('[data-fv01-pair]')?.dataset.fv01Pair,r=e.forex.pairs[pair];
  if(!r||seen.has(pair))throw new Error('Editorial overview pair identity');
  seen.add(pair);
  const orient=row.querySelector('.fx28-orient'),label=document.createElement('strong'),date=document.createElement('small');
  let read=r;
  if(current){
   const q=fxCurrentPairEvidence(pair,book),x=fx11Assess(q,calendarToday());
   read=fxqEditorialPriorPairReadV1(q,x,{ok:false},fx26Bilateral(pair));
   label.textContent=x.validMarket&&q.w?.last?.[0]?'Tassi: '+fxqEditorialDateV1(q.w.last[0]):'Tassi: confronto non validato';
   date.textContent=x.fxOK&&q.m?.last?.[0]?'Fixing: '+fxqEditorialDateV1(q.m.last[0]):'Fixing: confronto non validato';
  }else{
   label.textContent='Tassi: '+fxqEditorialWindowV1(r.window);
   date.textContent='Fixing: '+fxqEditorialDateV1(r.fixing);
  }
  orient.replaceChildren(label,date);
  fxqEditorialTextV1(row,'.fx27-judgment',read.market+' '+read.price);
  const watch=row.querySelector('.fx27-watch'),mobile=watch.querySelector('.fx28-mobile-label');
  if(mobile){mobile.textContent='Cosa monitorare';watch.replaceChildren(mobile,document.createTextNode(read.watch));}
  else watch.textContent=read.watch;
 }
 return t.innerHTML;
};
const fxqEditorialPriorPairReadV1=fxqPairReadV1;
fxqPairReadV1=function(q,x,full,bilateral){
 const r=fxqEditorialEditionV1.forex.pairs[q.a+q.b];
 if(!r||fxqCurrentFXDateV1())return fxqEditorialPriorPairReadV1(q,x,full,bilateral);
 return {thesis:!full?.ok?'Lettura storica, senza conferma operativa corrente.':'Lettura storica della tesi relativa.',macro:r.macro,policy:'',market:r.market,price:r.price,cot:'',forward:'',watch:r.watch};
};
const fxqEditorialPriorPairDetailV1=fv01Detail;
fv01Detail=function(q,x){
 const html=fxqEditorialPriorPairDetailV1(q,x),r=fxqEditorialEditionV1.forex.pairs[q.a+q.b];
 if(!r)return html;
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('#fx-current-judgment,.fv17-hold');
 if(!hero)throw new Error('Editorial pair hero');
 const current=fxqCurrentFXDateV1();
 const oldWatch=hero.querySelector(':scope > .mv02-reading:not(.fx26-bilateral) p');
 if(oldWatch&&!current)oldWatch.textContent=r.watch;
 for(const p of hero.querySelectorAll(':scope > p'))if(!p.textContent.trim())p.remove();
 const stamp=document.createElement('p');stamp.className='mv02-unit fxq-edition-stamp';
 stamp.textContent=current?fxqFXCurrentStampV1(current):fxqFXHistoricalStampV1()+' · Finestra tassi/cambio '+fxqEditorialWindowV1(r.window)+' · Fixing '+fxqEditorialDateV1(r.fixing);
 hero.appendChild(stamp);
 return t.innerHTML;
};
// COT: preserve arithmetic reconciliation and the numeric panels. The
// text describes the authored weekly edition, never an updated position.
const fxqEditorialPriorCotReadV1=fxqCotReadV1;
fxqCotReadV1=function(c,r,h,pair,proxy){
 const verified=fxqEditorialPriorCotReadV1(c,r,h,pair,proxy),e=fxqEditorialEditionV1;
 if(verified.title.startsWith('Posizionamento non riconciliato')||!e.cot[c])return verified;
 const v=e.cot[c],same=e.cot_archive_match&&r.m.date===e.cot_date;
 if(!same)return verified;
 return {title:v.title,parts:[v.body],watch:v.watch};
};
const fxqEditorialPriorCotStoryV1=cotStory;
cotStory=function(){
 const t=document.createElement('template');t.innerHTML=fxqEditorialPriorCotStoryV1();
 const e=fxqEditorialEditionV1,hero=t.content.querySelector('.cot-story');
 if(!hero)throw new Error('Editorial COT hero');
 const c=state.cotCurrency,r=e.cot[c],head=hero.querySelector('h2'),h=cotArchive[c],reading=cotArchiveReading(c);
 const read=fxqCotReadV1(c,reading,h,referencePair[c],D.dxy?.history);
 if(r&&head){
  const valid=!read.title.startsWith('Posizionamento non riconciliato');
  if(!valid){
   head.textContent=read.title;
   const watch=hero.querySelector('.cot-story-metrics + p');
   if(watch)watch.textContent='Cosa monitorare. '+read.watch;
  }else if(cotFreshness(reading.m)==='ultima rilevazione acquisita')head.textContent=read.title;
  const stamp=document.createElement('p');stamp.className='source fxq-edition-stamp';
  const same=e.cot_archive_match&&reading.m.date===e.cot_date;
  const a=h.dates.at(-2),b=h.dates.at(-1),days=(Date.parse(b)-Date.parse(a))/864e5;
  stamp.textContent=valid?'Confronto fra rilevazioni '+fxqEditorialDateV1(a)+' e '+fxqEditorialDateV1(b)+' · '+(days<6||days>8?'Intervallo non settimanale. ':'')+(same?'Edizione del desk: fotografia storica.':'Lettura condizionata delle posizioni aggregate, non un’edizione firmata dal desk.'):'Date o variazioni non riconciliate; interpretazione sospesa.';
  hero.insertBefore(stamp,hero.querySelector('.cot-story-metrics'));
 }
 return t.innerHTML;
};
// The canonical liquidity and risk engines already compute dated evidence.
// Keep the signed edition only while the relevant archive remains identical.
function fxqCurrentLiquidityDateV1(c,area){
 const e=fxqEditorialEditionV1,key=area==='risk'?'control':c;
 if(e.archive_match||!e.current_macro?.as_of||fxqEditorialSignatureV1(key==='control'?null:c)!==fxqEditorialInitialV1[key])return null;
 return e.current_macro.as_of;
}
function fxqCurrentCrossDateV1(){
 const e=fxqEditorialEditionV1;
 if(e.archive_match&&e.curve_archive_match)return null;
 if(!e.current_macro?.as_of||fxqEditorialSignatureV1(null)!==fxqEditorialInitialV1.control)return null;
 return e.current_macro.as_of;
}
function fxqRiskStampV1(date){
 return 'Lettura condizionata ai dati dell’archivio '+fxqEditorialDateV1(date)+' · Periodi delle osservazioni indicati nel testo; non è un’edizione firmata dal desk né una quotazione live.';
}
const fxqEditorialPriorLiqReadV1=fxqLiqReadV1;
fxqLiqReadV1=function(c,area,asOf){
 const current=fxqCurrentLiquidityDateV1(c,area);
 if(current){
  const read=fxqEditorialPriorLiqReadV1(c,area,current),stamp=fxqRiskStampV1(current);
  return {...read,body:read.body+' '+stamp,parts:[...(read.parts||[read.body]),stamp]};
 }
 const e=fxqEditorialEditionV1.liquidity, row=area==='risk'?e.risk:e[c];
 const body=area==='risk'?row.body:row[area],watch=area==='risk'?row.watch:row['watch_'+area];
 return {body,parts:[body,fxqEditorialStampV1(area==='risk'?'control':c)],watch};
};
const fxqEditorialPriorCrossOverviewV1=fxqCrossOverviewV1;
fxqCrossOverviewV1=function(asOf){
 const current=fxqCurrentCrossDateV1();
 if(current){
  const read=fxqEditorialPriorCrossOverviewV1(current);
  return {...read,body:read.body+' '+fxqRiskStampV1(current)};
 }
 const r=fxqEditorialEditionV1.cross;
 return {title:r.title,body:r.body+' '+fxqEditorialStampV1('control'),watch:r.watch,pace:r.pace};
};
function fxqCurrentCrossTabReadV1(keys,date){
 const w=fxqCrossWindowV1(keys,date);
 return (w?'Finestra comune '+day(w.start)+'–'+day(w.end)+'. '+(!w.fresh?'Lettura storica, non corrente. ':''):'Finestra comune non disponibile: nessuna conclusione corrente. ')+fxqCrossPaceV1(w)+' '+fxqRiskStampV1(date);
}
fxqCrossTabV1=function(html,keys,asOf){
 const t=document.createElement('template');t.innerHTML=html;
 const k=keys.includes('IG_OAS')?'credit':keys.includes('VIX')?'vol':'equity';
 const p=t.content.querySelector('.panel > p');
 if(!p)throw new Error('Editorial cross tab paragraph');
 const current=fxqCurrentCrossDateV1();
 p.textContent=current?fxqCurrentCrossTabReadV1(keys,current):fxqEditorialEditionV1.cross[k]+' '+fxqEditorialStampV1('control');
 return t.innerHTML;
};
function fxqCurrentCrossFXReadV1(date){
 const w=fxqCrossWindowV1(['SP500','VIX','HY_OAS'],date);
 if(!w)return 'Rischio e cambio: finestra comune non disponibile. '+fxqRiskStampV1(date);
 const m=new Map(pairSeries('AUDJPY')),a=m.get(w.start),b=m.get(w.end);
 if(!Number.isFinite(a)||a<=0||!Number.isFinite(b)||b<=0)return 'AUD/JPY: fixing non allineati alla finestra del rischio. Nessuna conferma. '+fxqRiskStampV1(date);
 const move=100*(b/a-1),[sp,v,hy]=w.rows.map(r=>r.five),regime=fxqCrossRegimeV1(sp,v,hy);
 const coherent=regime==='stress'&&move<0||regime==='relief'&&move>0;
 return (!w.fresh?'Lettura storica, non corrente. ':'')+'AUD/JPY '+signed(move,2)+'% sulla finestra comune '+day(w.start)+'–'+day(w.end)+'. '+(coherent?'Il cambio è coerente con il quadro del rischio; ciò non dimostra causalità.':'Il cambio non offre una conferma netta del quadro del rischio.')+' '+fxqCrossRatesV1(w)+' '+fxqRiskStampV1(date);
}
const fxqEditorialPriorCaFXV1=caFX;
caFX=function(){
 const t=document.createElement('template');t.innerHTML=fxqEditorialPriorCaFXV1();
 const current=fxqCurrentCrossDateV1();
 fxqEditorialTextV1(t.content,'.panel > p',current?fxqCurrentCrossFXReadV1(current):fxqEditorialEditionV1.cross.fx+' '+fxqEditorialStampV1('control'));
 return t.innerHTML;
};
// A dated calendar is not a current news feed. Keep factual rows, filters,
// time and source status; display only authored context for matching events.
const fxqEditorialCalendarKeyV1=r=>[r[0],r[2],r[3]].join('|');
const fxqEditorialPriorCalendarDriverV1=fxqCalendarDriverV1;
fxqCalendarDriverV1=function(r){
 const e=fxqEditorialEditionV1;
 return (e.archive_match&&e.calendar_archive_match&&e.calendar_coverage_match&&e.calendar.events[fxqEditorialCalendarKeyV1(r)])||fxqEditorialPriorCalendarDriverV1(r);
};
const fxqEditorialPriorCalendarV1=fxqCalendarDeskV1;
fxqCalendarDeskV1=function(priorities,events,today,coverage){
 if(today>coverage.end||today<coverage.start)return fxqEditorialPriorCalendarV1(priorities,events,today,coverage);
 const e=fxqEditorialEditionV1;
 if(!priorities.length)return {title:'Nessun evento prioritario nella selezione',body:e.calendar.empty,watch:e.calendar.watch};
 if(!e.archive_match||!e.calendar_archive_match||!e.calendar_coverage_match)return fxqEditorialPriorCalendarV1(priorities,events,today,coverage);
 const first=priorities[0],same=priorities.filter(r=>r[0]===first[0]);
 const lines=same.map(r=>e.calendar.events[fxqEditorialCalendarKeyV1(r)]).filter(Boolean);
 return {title:'I prossimi catalizzatori nell’agenda archiviata',body:(lines.length?lines.join(' '):'La lettura specifica degli eventi selezionati non è ancora disponibile.')+' Agenda verificata in precedenza, non notizie in diretta. Orari e attese da riconfermare dalle fonti ufficiali.',watch:e.calendar.watch};
};
const fxqEditorialPriorResearchBriefV1=fxqResearchBriefV1;
fxqResearchBriefV1=function(asof,windows,pair,risk,later){
 const current=fxqCurrentFXDateV1();
 if(current){
  const read=fxqEditorialPriorResearchBriefV1(asof,windows,pair,risk,later);
  return {...read,body:read.body+' '+fxqFXCurrentStampV1(current)};
 }
 const r=fxqEditorialEditionV1.research;
 return {title:r.title,body:r.body+' '+fxqEditorialStampV1('control'),watch:r.watch};
};
// Prior integrations render before this extension. Render again using the
// existing navigation and mount logic; no new intervals or requests.
render();
"""

def integrate_editorial(out, root=ROOT, credit_context=None, checkpoint_date=None):
    edition = validate_edition(json.loads((root/'visual28_editorial_edition_v1.json').read_text(encoding='utf-8')))
    if out.count(ANCHOR)!=1 or MARKER in out or out.count(b'</head>')!=1:
        raise ValueError('Canonical editorial anchors')
    initial = snapshot_hash(out)
    if initial == edition['snapshot_sha256']:
        snapshot = json.loads(SNAP.search(out)[1])
        if set(snapshot['fx']['pairs'])!=set(edition['forex']['pairs']):
            raise ValueError('Editorial pairs differ from archive')
        for c in COUNTRIES:
            labels = [r['label'] for r in snapshot['macro'][c]]
            for label, _, _why in edition['scope'][c]['watch']:
                if labels.count(label) != 1:
                    raise ValueError(f'Editorial watch link is not unique: {c} {label}')
    pricing_marker=b'const fxqArchivedPricingDeskV1='
    if out.count(pricing_marker)!=1:
        raise ValueError('Editorial archived pricing anchor')
    pricing_text=out.split(pricing_marker,1)[1].decode('utf-8')
    _,end=json.JSONDecoder().raw_decode(pricing_text)
    pricing_hash=hashlib.sha256(pricing_text[:end].encode('utf-8')).hexdigest()
    curve_marker=b'const fxqArchivedCurveDeskV1='
    if out.count(curve_marker)!=1:raise ValueError('Editorial curve archive anchor')
    curve_text=out.split(curve_marker,1)[1].decode('utf-8')
    _,end=json.JSONDecoder().raw_decode(curve_text)
    curve_hash=hashlib.sha256(curve_text[:end].encode('utf-8')).hexdigest()
    def archived_json_hash(marker):
        if out.count(marker)!=1:raise ValueError('Editorial provenance marker')
        source=out.split(marker,1)[1].decode('utf-8')
        _,end=json.JSONDecoder().raw_decode(source)
        return hashlib.sha256(source[:end].encode('utf-8')).hexdigest()
    cot_hash=archived_json_hash(b'const cotArchive=')
    calendar_hash=archived_json_hash(b'const calendarEvents=')
    coverage_hash=archived_json_hash(b'const calendarCoverage=')
    info = dict(edition, archive_match=initial == edition['snapshot_sha256'],pricing_archive_match=pricing_hash==edition['pricing_archive_sha256'],curve_archive_match=curve_hash==edition['curve_archive_sha256'],cot_archive_match=cot_hash==edition['cot_archive_sha256'],calendar_archive_match=calendar_hash==edition['calendar_archive_sha256'],calendar_coverage_match=coverage_hash==edition['calendar_coverage_sha256'])
    if checkpoint_date is not None:
        from tools.visual28_auto_macro_v1 import generate
        info['current_macro']=generate(json.loads(SNAP.search(out)[1]),checkpoint_date,root=root)
    # Serialize as script-safe JSON; text is applied via textContent or existing esc.
    if credit_context is not None:
        if credit_context.get('currency')!='CHF' or credit_context.get('context_only') is not True or credit_context.get('score_eligible') is not False:
            raise ValueError('CHF credit context contract')
        info['chf_credit_context']={k:credit_context[k] for k in ('narrative','observation_month','official_publication')}
    payload = (MARKER.decode()+json.dumps(info,ensure_ascii=False).replace('<','\\u003c')+';\n'+JS).encode('utf-8')
    css=(root/'visual28_editorial_typography_v1.css').read_bytes()
    if b'</style' in css.lower() or b'</script' in payload.lower():
        raise ValueError('Unsafe editorial payload')
    result=out.replace(ANCHOR,b'\n'+payload+b'\n'+ANCHOR,1).replace(b'</head>',b'<style>'+css+b'</style></head>',1)
    if snapshot_hash(result)!=initial:
        raise ValueError('Editorial layer altered data')
    return result, {'as_of':edition['as_of'],'archive_match':info['archive_match'],'pricing_archive_match':info['pricing_archive_match'],'scope':sorted(edition['scope']),'banks':sorted(edition['banks']),'rates':sorted(edition['rates']),'forex_pairs':len(edition['forex']['pairs']),'curve_archive_match':info['curve_archive_match'],'cot_archive_match':info['cot_archive_match'],'calendar_archive_match':info['calendar_archive_match'],'calendar_coverage_match':info['calendar_coverage_match'],'sections': ['control','macro','atlas','banks','rates','forex','cot','liquidity','cross','calendar','research'],'automation':'conditional_macro_and_calendar' if checkpoint_date is not None else 'edition_consumption_only','automatic_macro_active':checkpoint_date is not None and not info['archive_match']}
