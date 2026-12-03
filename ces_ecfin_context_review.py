"""P0.11t: ECB CES and ECFIN bulletin-to-archive identity review."""
import json,re,sys,time,io,zipfile
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from live_reconcile import load,history,check,digest,BASELINE
from engine_primary_review import fetch,parse_ecb,local,comparison
from ecfin_xlsx_review import read_key,SECTORS,ECFIN_URL
from remaining_sources_live import fetch as archive_fetch
CES={47:('1Y','C1120'),48:('3Y','C1220'),49:('5Y','E2020')}
ECFIN={41:('INDU_002','INDU.EA.TOT.2.BS.M'),42:('INDU_003','INDU.EA.TOT.3.BS.M'),43:('INDU_005','INDU.EA.TOT.5.BS.M'),44:('BUIL_003','BUIL.EA.TOT.3.BS.M')}
def parse_ces(raw,sid,code):
    import csv
    from engine_primary_review import add,date_key
    rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    required={'KEY','FREQ','REF_AREA','CES_BREAKDOWN','CES_CUSTOM','CES_VARIABLE','CES_ANSWER','CES_DENOM','TIME_PERIOD','OBS_VALUE','OBS_STATUS','CONF_STATUS','TITLE','UNIT','UNIT_MULT','DECIMALS'}
    check(rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames) and required<=set(rd.fieldnames),'CES schema mismatch')
    title={'C1120':'Inflation expectations over the next 12 months (% change), Weighted median','C1220':'Inflation expectations 3 years ahead (% change), Weighted median','E2020':'Inflation expectations 5 years ahead (% change), Weighted median'}[code]
    b={};seen=set();flags={}
    for v in rd:
        check(None not in v and v['KEY']==sid and tuple(v[k] for k in ('FREQ','REF_AREA','CES_BREAKDOWN','CES_CUSTOM','CES_VARIABLE','CES_ANSWER','CES_DENOM'))==('M','Z18','ALL','T',code,'NUM_VAR','WM'),'CES key/dimension mismatch')
        check(v['TITLE']==title and (v['UNIT'],v['UNIT_MULT'],v['DECIMALS'])==('PN','0','1'),'CES unit/title mismatch')
        k=date_key(v['TIME_PERIOD'],'monthly',False);add(b,seen,k,v['OBS_VALUE'])
        if v['OBS_STATUS']!='A' or v['CONF_STATUS']!='F':flags[k]=[v['OBS_STATUS'],v['CONF_STATUS']]
    check(b,'empty CES history')
    return b,flags,dict(title=title,unit='PN',unit_mult=0,decimal_places=1,geography='Z18 Euro area 11',confidentiality_field='CONF_STATUS')

def ecb(d,a):
    rows=[];blocked=False
    for i,(h,code) in CES.items():
        x=d['macro']['EUR'][i];sid='CES.M.Z18.ALL.T.'+code+'.NUM_VAR.WM'
        check(('EUR',x['label']) not in a and x['source_series_id']=='EA_ECB_CES_INFL_'+h+'_MEDIAN' and x['unit']=='% a/a' and x['frequency']=='monthly','CES local identity mismatch')
        r=dict(currency='EUR',index=i,label=x['label'],source_series_id=sid,automatic_publication=False,geography='Euro area 11 (survey sample)',release_verification_required=True)
        if blocked:rows.append({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            u='https://data-api.ecb.europa.eu/service/data/CES/'+sid.removeprefix('CES.')+'?'+urlencode({'format':'csvdata'})
            raw,end=fetch(u,'data-api.ecb.europa.eu')
            import csv
            reader=csv.reader(io.StringIO(raw.decode('utf-8-sig')))
            r['source_schema_preview']=[next(reader,[]) for _ in range(3)]
            r['source_sha256']=digest(raw)
            b,flags,meta=parse_ces(raw,sid,code)
            r.update(source_sha256=digest(raw),source_url=end,source_metadata=meta)
            old,_=local(x)
            # Original press releases were transcribed at one decimal, but never silently overwrite.
            r.update(comparison(old,{k:round(v,1) for k,v in b.items()},flags,False))
            r['source_history_unrounded']=[[k,b[k]] for k in sorted(b)]
            r['rounding_decimals']=1
            r['source_definition_and_release_verification_required']=True
        except Exception as e:
            r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        rows.append(r)
        if not blocked:time.sleep(2)
    return rows
def ecfin(d,a):
    from openpyxl import load_workbook
    rows=[]
    for i,(suffix,k) in ECFIN.items():
        x=d['macro']['EUR'][i];p=x['external_sync_route']
        check(('EUR',x['label']) not in a and x['source_series_id']==p['source_series_id']=='ECFIN_EA_'+suffix and x['frequency']=='monthly' and x['unit']=='Saldo %','bulletin identity mismatch')
        rows.append(dict(currency='EUR',index=i,key=k,label=x['label'],automatic_publication=False,composition_review_required=True,original_vintage_is_mixed=True))
    try:raw,url=archive_fetch(ECFIN_URL,{'ec.europa.eu'})
    except Exception as e:return [{**r,'status':'QUARANTINED','error':str(e)} for r in rows]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(sum(i.file_size for i in z.infolist())<=150_000_000 and len(set(z.namelist()))==len(z.namelist()),'archive limit')
        for sector in ('INDU','BUIL'):
            member=SECTORS[sector]+'_total_sa_nace2.xlsx'
            group=[r for r in rows if r['key'].startswith(sector+'.')]
            wraw=z.read(member)
            with zipfile.ZipFile(io.BytesIO(wraw)) as wz:check(sum(i.file_size for i in wz.infolist())<=150_000_000,'workbook limit')
            wb=load_workbook(io.BytesIO(wraw),read_only=True,data_only=True)
            try:
                hits={r['key']:[] for r in group}
                for s in wb:
                    check(s.max_row*s.max_column<=5_000_000,'sheet dimension limit')
                    grid=list(s.values)
                    for i,row in enumerate(grid):
                        for j,v in enumerate(row):
                            if isinstance(v,str) and v in hits:hits[v].append((s.title,grid,(i,j)))
                for r in group:
                    try:
                        check(len(hits[r['key']])==1,'key missing or ambiguous')
                        sh,g,loc=hits[r['key']][0]
                        r.update(read_key(g,loc,d['macro']['EUR'][r['index']]))
                        check(r['vintage_review']['full_local_coverage'],'incomplete local coverage')
                        r.update(source_sha256=digest(raw),source_url=url,sheet=sh)
                        if r['status']!='REVISION_REVIEW':
                            r['numeric_status']=r['status'];r.update(status='COMPOSITION_REVIEW',proposed=[])
                    except Exception as e:r.update(status='QUARANTINED',error=str(e))
            finally:wb.close()
    return rows
def main():
    name=sys.argv[1];check(name in ('ces','ecfin'),'unknown provider');d,a=load()
    rows=ecb(d,a) if name=='ces' else ecfin(d,a)
    check(len(rows)==(3 if name=='ces' else 4) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),rows=rows,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p011t-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','status','error','overlap','numeric_status','source_schema_preview')} for r in rows],ensure_ascii=False))
if __name__=='__main__':main()
