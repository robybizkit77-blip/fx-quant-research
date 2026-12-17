"""Build the same Visual 28 frontend from a digest-verified private checkpoint.
The output is a downloadable HTML candidate, never a public deployment.
"""
import argparse, json, os, re
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock, checkpoint, acquire
from validation.visual28_continuity_v1 import need, sha
from tools import visual28_live_build_v1 as builder

def create(raw_zip, lock):
    raw, receipt = checkpoint(raw_zip, lock['zip_sha256'], lock['html_sha256'])
    stamp = re.fullmatch(r'visual28-checkpoint-(\d{4})(\d{2})(\d{2})(?:-\d+)?', lock['release_tag'])
    need(stamp is not None, 'checkpoint date')
    date = '/'.join(reversed(stamp.groups()))
    count = format(receipt['observations_after'], ',').replace(',', '.')
    label = 'Archivio GitHub verificato '+date+' · '+count+' osservazioni'
    builder.APPROVED = lock['html_sha256']
    builder.BOOT = builder.BOOT.replace("status.textContent='Verifica collegamento GitHub: serie macro'", "status.textContent="+json.dumps(label+'. Verifica collegamento macro',ensure_ascii=False))
    builder.BOOT = builder.BOOT.replace("'Copertura parziale: '+total+'/1.240. Altri dati e giudizi archiviati. '",json.dumps(label+'. Live parziale: ',ensure_ascii=False)+"+total+'/1.240; altri dati e giudizi archiviati. '")
    builder.BOOT = builder.BOOT.replace("'. Storico preservato.'",json.dumps('. '+label+' preservate.',ensure_ascii=False))
    root = Path(__file__).parent
    config = json.loads((root/'visual28_live_contracts_v1.json').read_text())
    core = (root/'visual28_live_bridge_core.js').read_bytes()
    out = builder.build(raw, config, core)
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
    from tools.visual28_research_narrative_v1 import integrate_research_narrative
    out = integrate_research_narrative(out)
    from tools.visual28_editorial_v1 import integrate_editorial
    out, editorial_report = integrate_editorial(out)
    return out, {'editorial':editorial_report,'status':'PRIVATE_DOWNLOADABLE_VIEW','publication':False,'checkpoint':lock['release_tag'],'observations':receipt['observations_after'],'browser_contracts':len(config),'rates_desk':rates_report,'pricing_desk':pricing_report,'sha256':sha(out)}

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
