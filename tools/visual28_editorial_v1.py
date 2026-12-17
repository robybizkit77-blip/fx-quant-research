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

def validate_edition(edition):
    if edition['schema'] != 1 or edition['status'] != 'owner_approved_pilot':
        raise ValueError('Editorial edition schema/status')
    datetime.date.fromisoformat(edition['as_of'])
    if not re.fullmatch(r'[0-9a-f]{64}', edition['snapshot_sha256']):
        raise ValueError('Editorial snapshot hash')
    for section, required in [('control', {'title','lead','macro','policy','fx','watch'}), ('USD', {'title','macro','policy','fx','watch'})]:
        row = edition['scope'][section]
        if set(row) != required or len(row['watch']) != 3:
            raise ValueError('Editorial sections')
        strings = [v for k,v in row.items() if k != 'watch'] + [s for item in row['watch'] for s in item]
        if any(not isinstance(s,str) or not s.strip() or re.search(r'\d|velocità normalizzata|diffusione del ciclo|punteggio|score|z-score',s,re.I) for s in strings):
            raise ValueError('Unapproved machine language or numeric prose')
        if any(not isinstance(item,list) or len(item)!=2 for item in row['watch']):
            raise ValueError('Editorial watch format')
    if set(edition['scope']) != {'control','USD'}:
        raise ValueError('Unexpected edition scope')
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
 Object.entries(D.macro).filter(([k])=>!c||k===c).map(([k,rows])=>[k,rows.map(r=>[
  r.label,r.dates?.length,r.values?.length,r.dates?.at(-1),r.values?.at(-1)
 ])])
);
const fxqEditorialInitialV1={control:fxqEditorialSignatureV1(),USD:fxqEditorialSignatureV1('USD')};
function fxqEditorialStampV1(key){
 const e=fxqEditorialEditionV1, current=fxqEditorialSignatureV1(key==='USD'?'USD':null);
 const changed=!e.archive_match||current!==fxqEditorialInitialV1[key];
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
 if(c!=='USD')return q;
 const r=fxqEditorialEditionV1.scope.USD;
 return {...q,title:r.title,macro:r.macro,bank:r.policy,watch:r.watch.map(w=>w[0]+': '+w[1]).join(' '),kind:'archived',note:fxqEditorialStampV1('USD')};
};
const fxqEditorialPriorCountryV1=mv02Country;
mv02Country=function(c,m){
 const q=fxqEditorialPriorCountryV1(c,m);
 if(c!=='USD')return q;
 const r=fxqEditorialEditionV1.scope.USD;
 return {...q,title:r.title,macro:r.macro,bank:r.policy,fx:r.fx,watch:r.watch.map(([name,why])=>({name,why,i:D.macro.USD.findIndex(s=>s.label===name)}))};
};
const fxqEditorialPriorMacroV1=macroDesk;
macroDesk=function(c){
 const html=fxqEditorialPriorMacroV1(c);
 if(c!=='USD')return html;
 const t=document.createElement('template');t.innerHTML=html;
 const hero=t.content.querySelector('.mv-hero');
 if(!hero)throw new Error('Editorial Macro hero');
 const note=hero.querySelector('.mv-note');
 if(note)note.textContent=fxqEditorialStampV1('USD');
 else {const p=document.createElement('p');p.className='mv-note';p.textContent=fxqEditorialStampV1('USD');hero.appendChild(p);}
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
// Prior integrations render before this extension. Render again using the
// existing navigation and mount logic; no new intervals or requests.
render();
"""

def integrate_editorial(out, root=ROOT):
    edition = validate_edition(json.loads((root/'visual28_editorial_edition_v1.json').read_text(encoding='utf-8')))
    initial = snapshot_hash(out)
    info = dict(edition, archive_match=initial == edition['snapshot_sha256'])
    if out.count(ANCHOR)!=1 or MARKER in out or out.count(b'</head>')!=1:
        raise ValueError('Canonical editorial anchors')
    # Serialize as script-safe JSON; text is applied via textContent or existing esc.
    payload = (MARKER.decode()+json.dumps(info,ensure_ascii=False).replace('<','\\u003c')+';\n'+JS).encode('utf-8')
    css=(root/'visual28_editorial_typography_v1.css').read_bytes()
    if b'</style' in css.lower() or b'</script' in payload.lower():
        raise ValueError('Unsafe editorial payload')
    result=out.replace(ANCHOR,b'\n'+payload+b'\n'+ANCHOR,1).replace(b'</head>',b'<style>'+css+b'</style></head>',1)
    if snapshot_hash(result)!=initial:
        raise ValueError('Editorial layer altered data')
    return result, {'as_of':edition['as_of'],'archive_match':info['archive_match'],'scope':sorted(edition['scope']),'automation':'edition_consumption_only'}
