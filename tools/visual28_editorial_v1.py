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
    if any(not re.fullmatch(r'[0-9a-f]{64}', edition[k]) for k in ('snapshot_sha256','pricing_archive_sha256')):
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
 const changed=!e.archive_match||current!==fxqEditorialInitialV1[key]||(bank&&!e.pricing_archive_match);
 const date=e.as_of.split('-').reverse().join('/');
 return 'Analisi del '+date+' · '+(changed?'Dati successivamente aggiornati o archivio differente: lettura storica, in attesa di revisione del desk.':'Edizione del desk basata sull’archivio verificato; non è un’analisi live.');
}
function fxqEditorialTextV1(node,selector,value){
 const target=node.querySelector(selector);if(!target)throw new Error('Editorial anchor: '+selector);
 target.textContent=value;
}
const fxqEditorialPriorAtlasV1=atlasRead06;
atlasRead06=function(c,m){
 const q=fxqEditorialPriorAtlasV1(c,m);
 if(!Object.hasOwn(fxqEditorialEditionV1.scope,c))return q;
 const r=fxqEditorialEditionV1.scope[c];
 return {...q,title:r.title,macro:r.macro,bank:r.policy,watch:r.watch.map(w=>w[1]+': '+w[2]).join(' '),kind:'archived',note:fxqEditorialStampV1(c)};
};
const fxqEditorialPriorCountryV1=mv02Country;
mv02Country=function(c,m){
 const q=fxqEditorialPriorCountryV1(c,m);
 if(!Object.hasOwn(fxqEditorialEditionV1.scope,c))return q;
 const r=fxqEditorialEditionV1.scope[c];
 return {...q,title:r.title,macro:r.macro,bank:r.policy,fx:r.fx,watch:r.watch.map(([label,name,why])=>({name,why,i:D.macro[c].filter(s=>s.label===label).length===1?D.macro[c].findIndex(s=>s.label===label):-1}))};
};
const fxqEditorialPriorMacroV1=macroDesk;
macroDesk=function(c){
 const html=fxqEditorialPriorMacroV1(c);
 if(!Object.hasOwn(fxqEditorialEditionV1.scope,c))return html;
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('.mv-hero');
 if(!hero)throw new Error('Editorial Macro hero');
 const p=document.createElement('p');p.className='mv-note fxq-edition-stamp';p.textContent=fxqEditorialStampV1(c);hero.appendChild(p);
 return t.innerHTML;
};
const fxqEditorialPriorPortfolioV1=portfolio;
portfolio=function(){
 const t=document.createElement('template');t.innerHTML=fxqEditorialPriorPortfolioV1();
 const e=fxqEditorialEditionV1.scope.control,open=t.content.querySelector('.c2-open');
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
 fxqEditorialTextV1(open,'.c2-meta',fxqEditorialStampV1('control'));
 fxqEditorialTextV1(t.content,'.c2-edition small','Analisi del '+fxqEditorialEditionV1.as_of.split('-').reverse().join('/'));
 return t.innerHTML;
};
// Preserve model outputs in quantitative panels; only replace the editorial
// texts and dates in the existing bank hero, without changing its layout.
const fxqEditorialPriorBankReadV1=fxqBankNarrativeV1;
fxqBankNarrativeV1=function(c,b,m,p,archive){
 const e=fxqEditorialEditionV1.banks[c];return e?{want:e.want,can:e.can,price:e.price,watch:e.watch}:fxqEditorialPriorBankReadV1(c,b,m,p,archive);
};
const fxqEditorialPriorSectionV1=section;
section=function(id){
 const html=fxqEditorialPriorSectionV1(id);
 if(id!=='banks')return html;
 const c=state.ccy,e=fxqEditorialEditionV1.banks[c],t=document.createElement('template');t.innerHTML=html;
 if(!e)return html;
 const hero=t.content.querySelector('.bv01-hero');
 if(!hero)throw new Error('Editorial bank hero');
 fxqEditorialTextV1(hero,'.mv02-title',e.title);
 fxqEditorialTextV1(hero,'.mv03-date',fxqEditorialStampV1(c,true));
 const watch=hero.querySelector('.bv01-watch');
 if(!watch)throw new Error('Editorial bank watch');
 const grid=watch.querySelector('.mv02-watch');
 if(!grid)throw new Error('Editorial bank watch grid');
 const items=fxqEditorialEditionV1.scope[c].watch;
 grid.replaceChildren(...items.map(([label,name,why])=>{
  const card=document.createElement('article'),title=document.createElement('strong'),p=document.createElement('p');
  title.textContent=name;p.textContent=why;card.append(title,p);return card;
 }));
 watch.querySelector(':scope > p.note')?.remove();
 return t.innerHTML;
};
// Prior integrations render before this extension. Render again using the
// existing navigation and mount logic; no new intervals or requests.
render();
"""

def integrate_editorial(out, root=ROOT):
    edition = validate_edition(json.loads((root/'visual28_editorial_edition_v1.json').read_text(encoding='utf-8')))
    if out.count(ANCHOR)!=1 or MARKER in out or out.count(b'</head>')!=1:
        raise ValueError('Canonical editorial anchors')
    initial = snapshot_hash(out)
    if initial == edition['snapshot_sha256']:
        snapshot = json.loads(SNAP.search(out)[1])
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
    info = dict(edition, archive_match=initial == edition['snapshot_sha256'],pricing_archive_match=pricing_hash==edition['pricing_archive_sha256'])
    # Serialize as script-safe JSON; text is applied via textContent or existing esc.
    payload = (MARKER.decode()+json.dumps(info,ensure_ascii=False).replace('<','\\u003c')+';\n'+JS).encode('utf-8')
    css=(root/'visual28_editorial_typography_v1.css').read_bytes()
    if b'</style' in css.lower() or b'</script' in payload.lower():
        raise ValueError('Unsafe editorial payload')
    result=out.replace(ANCHOR,b'\n'+payload+b'\n'+ANCHOR,1).replace(b'</head>',b'<style>'+css+b'</style></head>',1)
    if snapshot_hash(result)!=initial:
        raise ValueError('Editorial layer altered data')
    return result, {'as_of':edition['as_of'],'archive_match':info['archive_match'],'pricing_archive_match':info['pricing_archive_match'],'scope':sorted(edition['scope']),'banks':sorted(edition['banks']),'automation':'edition_consumption_only'}
