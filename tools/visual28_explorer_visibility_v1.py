"""Keep the shared indicator catalogue on demand outside Macro G8.
Patch the original mount handlers, not the section content or chart data.
"""

# All replacements are pinned to the original archive's native explorer.
PATCHES = (
    (b"quick.querySelector('button').onclick=()=>{mount.scrollIntoView({block:'start'});mount.querySelector('#rx-search')?.focus({preventScroll:true})};",
     b"const trigger=quick.querySelector('button');trigger.setAttribute('aria-controls','rx-panel');trigger.setAttribute('aria-expanded','false');trigger.onclick=()=>fxqShowResearchExplorerV1(mount,true);"),
    (b"document.querySelector('.rx-panel')?.scrollIntoView({block:'start'})",
     b"fxqShowResearchExplorerV1(document.querySelector('.rx-panel'),false)"),
    (b"const jump=$('#m08-jump');if(jump)jump.onclick=()=>{mount.scrollIntoView({block:'start'});inp.focus({preventScroll:true})};refresh(true);",
     b"const jump=$('#m08-jump');if(jump)jump.onclick=()=>{fxqShowResearchExplorerV1(mount,true)};refresh(true);if(route!=='macro'){const close=document.createElement('button');close.type='button';close.id='rx-close';close.textContent='Chiudi ricerca';close.onclick=()=>{mount.hidden=true;const trigger=$('#rx-jump');if(trigger){trigger.setAttribute('aria-expanded','false');trigger.focus({preventScroll:true});trigger.scrollIntoView({block:'center'})}};mount.querySelector('.rx-header').append(close);mount.hidden=true;}"),
)
HELPER = b"""function fxqShowResearchExplorerV1(mount,focusSearch){
 if(!mount)return;
 mount.hidden=false;
 const trigger=document.getElementById('rx-jump');if(trigger)trigger.setAttribute('aria-expanded','true');
 mount.scrollIntoView({block:'start'});
 if(focusSearch)mount.querySelector('#rx-search')?.focus({preventScroll:true});
}
"""
CSS = b'<style id="fxq-explorer-visibility-v1">#rx-panel[hidden]{display:none!important}</style>'

def integrate_explorer_visibility(out):
    anchor = b'function rxMount(route){'
    if out.count(anchor) != 1 or out.count(b'</head>') != 1 or HELPER in out:
        raise ValueError('Canonical explorer visibility anchors')
    for before, after in PATCHES:
        if out.count(before) != 1:
            raise ValueError('Canonical explorer native handler changed')
        out = out.replace(before, after, 1)
    return out.replace(anchor, HELPER + anchor, 1).replace(b'</head>', CSS+b'</head>', 1)
