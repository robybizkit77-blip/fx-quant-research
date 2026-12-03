"""P0.11y: exact Stats NZ retail replay; SECO and SNB native schema diagnostics."""
import csv,io,json,math,re,sys,zipfile
from pathlib import Path
from live_reconcile import load,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison,date_key
SPECS={'seco':('CHF',19,'ks_i63_index_q:index:csa','scheduler.swissdatas.ch'),'statsnz':('NZD',1,'RTTQ.SF91KS','www.stats.govt.nz'),'snb':('CHF',6,'BSTA@SNB.MONA_B.BIL.AKT.HYP{B,I,T,T,A40}','data.snb.ch')}
def summarize(v,depth=0):
    if depth>7:return type(v).__name__
    if isinstance(v,dict):
        return {k:summarize(t,depth+1) for k,t in list(v.items())[:12]}
    if isinstance(v,list):return {'length':len(v),'sample':[summarize(t,depth+1) for t in v[:2]]}
    return v
def locate(v,path=()):
    if isinstance(v,dict):
        for k,t in v.items():
            p=path+(k,)
            if 'ks_i63_index_q' in k and isinstance(t,(list,dict)):
                yield {'path':p,'sample':summarize(t)}
            if len(p)<8:yield from locate(t,p)
    elif isinstance(v,list) and v and isinstance(v[0],dict):
        for j,t in enumerate(v):
            if j>10000:break
            if any(z=='ks_i63_index_q' for z in t.values() if isinstance(z,str)):
                yield {'path':path+(j,),'sample':summarize(t)}
                break
def main():
    name=sys.argv[1];c,i,sid,host=SPECS[name];d,a=load();x=d['macro'][c][i]
    p=json.loads(Path('p011v_engine_residual_routes.json').read_text());m=[r for r in p['rows'] if r['currency']==c and r['engine_id']==x['engine_series_id'] and r['primary_id']==sid]
    check(len(m)==1 and (c,x['label']) not in a,'identity mismatch');m=m[0]
    row=dict(currency=c,index=i,id=sid,label=x['label'],automatic_publication=False,release_verification_required=True)
    try:
        raw,end=fetch(m['source_url'],host);sha=digest(raw);row.update(source_sha256=sha,acquisition_url=end)
        if name=='statsnz':
            check(x['unit']=='NZD million, deflated Sep 2010 quarter prices, SA' and x['frequency']=='quarterly','local metadata mismatch')
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                check(sum(t.file_size for t in z.infolist())<=180_000_000 and len(set(z.namelist()))==len(z.namelist()),'archive expansion')
                files=[t for t in z.namelist() if t.lower().endswith('.csv')];check(len(files)==1,'ambiguous archive')
                with z.open(files[0]) as f:
                    rd=csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
                    check(rd.fieldnames and {'Series_reference','Period','Data_value','Suppressed','STATUS','UNITS','Magnitude','Subject','Group','Series_title_1','Series_title_2','Series_title_3','Series_title_4','Series_title_5'}<=set(rd.fieldnames),'Stats NZ schema')
                    records=[r for r in rd if r['Series_reference']==sid]
            check(records,'exact series absent')
            cols=['UNITS','Magnitude','Subject','Group']+['Series_title_'+str(j) for j in range(1,6)]
            meta={k:sorted({r[k] for r in records}) for k in cols}
            row['native_metadata']=meta
            check(all(len(v)==1 for v in meta.values()),'mixed metadata')
            check(meta['UNITS']==['Dollars'] and meta['Magnitude']==['6'] and meta['Subject']==['Retail Trade (ANZSIC06) - RTT'],'unit mismatch')
            # Exact source ID plus native descriptors, no inference from numeric matches.
            check(meta['Series_title_2']==['Sales (operating income)'] and meta['Series_title_3']==['Deflated, at September 2010 quarter prices'] and meta['Series_title_4']==['Seasonally adjusted'] and meta['Series_title_1']==['All industries total'],'definition review: '+str(meta))
            b={};flags={};seen=set()
            for r in records:
                t=r['Period'];q=re.fullmatch(r'(\d{4})\.(03|06|09|12)',t);check(q,'quarter format')
                k=date_key(q[1]+'Q'+str(int(q[2])//3),'quarterly');check(k not in seen,'duplicate period');seen.add(k)
                if r['Suppressed'] or r['Data_value'] in ('','..','-'):continue
                n=float(r['Data_value']);check(math.isfinite(n),'invalid value');b[k]=n
                if r['STATUS']!='F':flags[k]=r['STATUS']
            old,_=local(x);row.update(comparison(old,b,flags,True));row['full_local_coverage']=set(old)<=set(b)
        else:
            q=json.loads(raw)
            row['native_schema']=summarize(q)
            if name=='seco':
                check(q['source_name']['en']=='State Secretariat for Economic Affairs (SECO)' and 'ks_i63_index_q' in q['hierarchy']['structure'],'SECO identity')
                row['exact_key_paths']=list(locate(q))[:12]
            else:
                check(sha==m['source_sha256'],'changed archive')
                check(len(q['timeseries'])==1,'ambiguous series')
                series=q['timeseries'][0];row['native_series']=summarize(series)
                check(series['metadata']=={'key':sid,'frequency':'P1M','scale':'3','unit':'CHF'} and x['unit']=='CHF millions' and x['frequency']=='monthly','mortgage metadata')
                check(series['header'][0]=={'dim':'Consolidation level','dimItem':'Bank office'} and series['header'][1]=={'dim':'Domestic and foreign','dimItem':'Domestic'},'mortgage dimensions')
                b={}
                for v in series['values']:
                    k=date_key(v['date'],'monthly',False)
                    check(k not in b and isinstance(v['value'],(int,float)) and math.isfinite(v['value']),'invalid/duplicate mortgage observation')
                    b[k]=v['value']/1000
                old,_=local(x);row.update(comparison(old,b,{},True));row.update(full_local_coverage=set(old)<=set(b),source_unit='CHF thousands',local_unit='CHF millions',scale_conversion='divide by 1000',pinned_vintage_only=True)
            if name=='seco':
                # Inspect any native data container without choosing a series by numeric similarity.
                check(q['labels']['structure']['ks_i63_index_q']['en']=='6.3 Consumer sentiment index' and q['units']['type']['index']['en']=='Index' and q['labels']['seas_adj']['csa']['en']=='Seasonally and calendar adjusted' and x['frequency']=='quarterly','SECO metadata')
                url='https://scheduler.swissdatas.ch/scheduled/ks-seco.csv'
                data,data_end=fetch(url,host);rd=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
                check(rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames) and set(rd.fieldnames)=={'structure','type','seas_adj','date','value'},'SECO CSV header: '+repr(rd.fieldnames))
                b={};seen=set()
                for v in rd:
                    if (v['structure'],v['type'],v['seas_adj'])!=('ks_i63_index_q','index','csa'):continue
                    check(re.fullmatch(r'\d{4}-(01|04|07|10)-01',v['date']),'SECO date')
                    k=date_key(v['date'],'quarterly',False);check(k not in seen,'duplicate period');seen.add(k)
                    if v['value'] in ('','-','..','NA'):continue
                    n=float(v['value']);check(math.isfinite(n),'invalid value');b[k]=n
                old,_=local(x);check(set(old)<=set(b),'incomplete source history')
                row.update(comparison(old,b,{},False));row.update(value_source_url=data_end,value_source_sha256=digest(data),native_definition='Quarterly consumer sentiment index, seasonally and calendar adjusted',native_unit='Index',metadata_proposal={'unit':'Punti indice','frequency':'quarterly','approved':False},full_local_coverage=True)
    except Exception as e:row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary={row['status']:1},observations_compared=row.get('overlap',0),rows=[row],baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p011y-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps({k:v for k,v in row.items() if k not in ('native_schema','native_series','exact_key_paths','data_containers')},ensure_ascii=False))
if __name__=='__main__':main()
