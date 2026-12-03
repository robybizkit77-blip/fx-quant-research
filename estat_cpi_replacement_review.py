"""P0.11v: current e-Stat CPI archive probe, pinned official identity."""
import csv,io,json,re
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
from live_reconcile import load,history,check,digest,BASELINE
URL='https://www.e-stat.go.jp/en/stat-search/file-download?fileKind=1&statInfId=000040482953'
SHA='bff8cb2c35514f2f1ec7302a82636692436a7a1ed6ed7cbdcb94d65ddf11e040'
def main():
    d,a=load();x=d['macro']['JPY'][3];p=x['history_extension_20261202_v400']
    check(x['source_series_id']=='CPALTT01JPM659N' and ('JPY',x['label']) not in a and x['unit']=='Percent YoY' and x['frequency']=='monthly','local identity')
    check(p['source_url']==URL and p['sha256']==SHA and p['definition']=='0001, CPI totale, YoY pubblicata','archive provenance')
    row=dict(currency='JPY',index=3,label=x['label'],source_url=URL,local_count=len(history(x)),automatic_publication=False,prior_source_stale=True)
    try:
        with urlopen(URL,timeout=45) as f:
            u=urlparse(f.geturl());check(u.scheme=='https' and u.hostname=='www.e-stat.go.jp','redirect mismatch')
            raw=f.read(40_000_001);check(0<len(raw)<=40_000_000,'archive size')
        sha=digest(raw);row['source_sha256']=sha
        check(sha==SHA,'archive changed, fresh vintage required')
        for enc in ('utf-8-sig','cp932'):
            try:t=raw.decode(enc);break
            except UnicodeDecodeError:pass
        else:raise ValueError('unsupported encoding')
        rd=csv.reader(io.StringIO(t));rows=list(rd);check(rows and len(rows)<100000,'CSV size')
        row.update(status='ARCHIVE_HASH_MATCH_SCHEMA_REVIEW',encoding=enc,row_count=len(rows),preview=[v[:30] for v in rows[:20]],column_counts=sorted(set(map(len,rows))),value_reconciliation_required=True)
        # Expose only exact code matches, not guesses about layout or values.
        row['headline_code_examples']=[dict(row=i,preview=v[:30]) for i,v in enumerate(rows) if '0001' in v[:12]][:8]
        row['core_code_examples']=[dict(row=i,preview=v[:30]) for i,v in enumerate(rows) if '0161' in v[:12]][:8]
        from live_reconcile import compare,period
        import math
        results=[]
        check(rows[1][0]=='Group/Item' and rows[2][0]=='類・品目符号(Group/Item code)','e-Stat exact header')
        for index,code,title in ((3,'0001','All items'),(2,'0161','All items, less fresh food')):
            item=d['macro']['JPY'][index];p=item['history_extension_20261202_v400']
            check(p['source_url']==URL and p['sha256']==SHA and p['definition'].startswith(code+',') and item['frequency']=='monthly' and item['unit']=='Percent YoY','stored definition')
            check(rows[2].count(code)==1,'ambiguous code')
            col=rows[2].index(code);check(rows[1][col]==title,'title mismatch')
            b={};seen=set()
            for v in rows[6:]:
                if not re.fullmatch(r'\d{6}',v[0]):continue
                k=period(v[0][:4]+'-'+v[0][4:],'monthly')
                check(k not in seen,'duplicate observation');seen.add(k)
                if v[col] in ('','-','...','…'):continue
                n=float(v[col]);check(math.isfinite(n),'invalid observation');b[k]=n
            old=history(item);check(set(old)<=set(b),'incomplete source coverage')
            out=compare(item,b);out.update(currency='JPY',index=index,id=code,label=item['label'],source_url=URL,source_sha256=sha,full_local_coverage=True,pinned_vintage_only=True,release_verification_required=True)
            results.append(out)
        row.update(status='VALUE_RECONCILIATION_COMPLETE',results=results,observations_compared=sum(r['overlap'] for r in results))

    except Exception as e:row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(rows=[row],baseline_sha256=BASELINE,observations_compared=row.get('observations_compared',0),deployment=False)
    Path('estat-cpi-replacement-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in row.items() if k not in ('preview','headline_code_examples','core_code_examples')},ensure_ascii=False))
if __name__=='__main__':main()
