"""Build the same Visual 28 frontend from a digest-verified private checkpoint.
The output is a downloadable HTML candidate, never a public deployment.
"""
import argparse, html, json, os, re
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock, checkpoint, acquire
from validation.visual28_continuity_v1 import need, sha
from tools import visual28_live_build_v1 as builder

def archive_status(out, date, label):
    """Replace only the redundant runtime status and obsolete hard-coded note.
    The existing per-series date panel remains the authority for quote freshness.
    """
    rail = b'<div class="railfoot">Anteprima privata</div>'
    need(out.count(rail)==1, 'archive status anchor')
    title = html.escape(label+' · Aggiornamento tramite GitHub Actions; non in tempo reale.', quote=True)
    visible = html.escape('Archivio '+date)
    status = ('<div class="railfoot" id="visual28-live-status" role="status" title="'+title+'">'+visible+'</div>').encode('utf-8')
    out = out.replace(rail, status, 1)
    anchor = re.compile(rb"(?m)^const r02Section=section;\r?\nsection=function\(id\)\{const html=r02Section\(id\);[^\r\n]*\};")
    matches = list(anchor.finditer(out))
    need(len(matches)==1 and b'Coerenza e aggiornamento' in matches[0].group() and b'6 dicembre' in matches[0].group(), 'old freshness note anchor')
    replacement = """const r02Section=section;
section=function(id){const html=r02Section(id);if(!['desk','rates','forex','banks'].includes(id))return html;return html+panel('Archivio verificato · """+date+"""','<p>La data indica l’archivio pubblicato, non la data delle singole quotazioni. Le date del breve, del lungo e del pricing sono riportate nel controllo aggiornamento G8. Le scadenze non allineate non costituiscono un confronto attuale; i riferimenti forward e le probabilità indicative mantengono le proprie date e fonti.</p><p><a href="#rates">Tassi e pricing · date per valuta</a> · <a href="https://home.treasury.gov/">US Treasury</a> · <a href="https://www.bankofcanada.ca/rates/interest-rates/canadian-bonds/">Bank of Canada</a> · <a href="https://www.rbnz.govt.nz/en/statistics/series/exchange-and-interest-rates/wholesale-interest-rates">RBNZ B2</a></p>');};"""
    m = matches[0]
    return out[:m.start()] + replacement.encode('utf-8') + out[m.end():]

def create(raw_zip, lock):
    raw, receipt = checkpoint(raw_zip, lock['zip_sha256'], lock['html_sha256'])
    stamp = re.fullmatch(r'visual28-checkpoint-(\d{4})(\d{2})(\d{2})(?:-\d+)?', lock['release_tag'])
    need(stamp is not None, 'checkpoint date')
    date = '/'.join(reversed(stamp.groups()))
    count = format(receipt['observations_after'], ',').replace(',', '.')
    label = 'Archivio GitHub verificato '+date+' · '+count+' osservazioni'
    root = Path(__file__).parent
    config = json.loads((root/'visual28_live_contracts_v1.json').read_text())
    core = (root/'visual28_live_bridge_core.js').read_bytes()
    # Canonical checkpoints are published by the existing authenticated Actions
    # chain, not by an anonymous browser against the legacy upstream repository.
    # Retain registry checks and bridge definitions; do not invoke the pilot.
    out = builder.build(raw, config, core, boot="", approved=lock['html_sha256'])
    out = archive_status(out, date, label)
    from tools.visual28_rates_desk_v1 import integrate
    out, rates_report = integrate(out, raw)
    from tools.visual28_pricing_panel_v1 import integrate_pricing
    out, pricing_report = integrate_pricing(out, raw)
    from tools.visual28_bank_desk_v1 import integrate_banks
    out = integrate_banks(out,raw)
    from tools.visual28_dark_desk_v1 import integrate_dark_desk
    out = integrate_dark_desk(out)
    from tools.visual28_control_room_narrative_v1 import integrate_control_room
    out = integrate_control_room(out)
    from tools.visual28_macro_narrative_v1 import integrate_macro_narrative
    out = integrate_macro_narrative(out)
    from tools.visual28_bank_narrative_v1 import integrate_bank_narrative
    out = integrate_bank_narrative(out)
    from tools.visual28_rates_narrative_v1 import integrate_rates_narrative
    out = integrate_rates_narrative(out)
    from tools.visual28_fx_narrative_v1 import integrate_fx_narrative
    out = integrate_fx_narrative(out)
    from tools.visual28_liquidity_narrative_v1 import integrate_liquidity_narrative
    out = integrate_liquidity_narrative(out)
    from tools.visual28_cross_narrative_v1 import integrate_cross_narrative
    out = integrate_cross_narrative(out)
    from tools.visual28_cot_narrative_v1 import integrate_cot_narrative
    out = integrate_cot_narrative(out)
    from tools.visual28_calendar_narrative_v1 import integrate_calendar_narrative
    out = integrate_calendar_narrative(out)
    from tools.visual28_calendar_consensus_v1 import integrate_calendar_consensus
    out = integrate_calendar_consensus(out)
    from tools.visual28_research_narrative_v1 import integrate_research_narrative
    out = integrate_research_narrative(out)
    from tools.visual28_editorial_v1 import integrate_editorial
    credit_state=receipt.get('chf_credit_context_v1') or {}
    out, editorial_report = integrate_editorial(out, credit_context=credit_state.get('context'), checkpoint_date='-'.join(stamp.groups()))
    from tools.visual28_forex_home_v1 import integrate_forex_home
    out = integrate_forex_home(out)
    from tools.visual28_control_home_v1 import integrate_control_home
    out = integrate_control_home(out)
    from tools.visual28_explorer_visibility_v1 import integrate_explorer_visibility
    out = integrate_explorer_visibility(out)
    from tools.visual28_public_presentation_v1 import integrate_public_presentation
    out = integrate_public_presentation(out)
    return out, {'editorial':editorial_report,'status':'PRIVATE_DOWNLOADABLE_VIEW','publication':False,'checkpoint':lock['release_tag'],'observations':receipt['observations_after'],'browser_contracts':len(config),'browser_refresh':False,'delivery':'VERIFIED_CHECKPOINT','rates_desk':rates_report,'pricing_desk':pricing_report,'sha256':sha(out)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lock',type=Path,required=True);p.add_argument('--zip',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();need(not a.output.exists() and not any((x/'.git').exists() for x in a.output.resolve().parents),'new output outside Git worktree')
    lock=load_lock(a.lock)
    raw=a.zip.read_bytes() if a.zip else acquire(lock['run'],lock['artifact'],lock['zip_sha256'],os.environ.get('GH_TOKEN',''),lock['release_tag'],lock['asset_name'])
    out,report=create(raw,lock)
    with a.output.open('xb') as f:f.write(out)
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()

