import json,os,zipfile,io
from pathlib import Path
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import read,sha,links
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[[211,\"CCS · disponibilità mutui famiglie\",\"sheet 2, row 18, Past three months\",78],[212,\"CCS · disponibilità credito non garantito famiglie\",\"sheet 4, row 19, Past three months\",78],[213,\"CCS · domanda mutui acquisto casa\",\"sheet 2, row 63, Past three months\",78],[214,\"CCS · domanda credito non garantito famiglie\",\"sheet 4, row 85, Past three months\",78],[215,\"CCS · domanda credito piccole imprese\",\"sheet 5, row 112, Past three months\",68],[216,\"CCS · domanda credito medie imprese\",\"sheet 5, row 115, Past three months\",78],[217,\"CCS · domanda credito grandi imprese\",\"sheet 5, row 118, Past three months\",78],[218,\"CCS · disponibilità credito piccole imprese\",\"sheet 5, row 47, Past three months\",68],[219,\"CCS · disponibilità credito medie imprese\",\"sheet 5, row 50, Past three months\",69],[220,\"CCS · default credito non garantito famiglie\",\"sheet 4, row 67, Past three months\",78],[221,\"CCS · default mutui famiglie\",\"sheet 2, row 57, Past three months\",78]]")
from datetime import datetime
from decimal import Decimal
def main():
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48644647381.zip") as z:raw=z.read("visual28.html")
    assert sha(raw)=="e000b41b4e3cbd88a490d5fc2c084031d38db2a1a254137b915f182c8a84978a"
    d=read(raw);linked=links(raw,d)
    files={"ccs":"https://www.bankofengland.co.uk/-/media/boe/files/credit-conditions-survey/2026/ccs-2026-q3-annex.xlsx","dmp":"https://www.bankofengland.co.uk/-/media/boe/files/decision-maker-panel-survey/2026/monthly-dmp-data-november-2026.xlsx"}
    for kind,u in files.items():
        try:
            raw,h=get(u);w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
            print("BOE_WORKBOOK",json.dumps({"kind":kind,"sha":h,"sheets":[[s.title,s.max_row,s.max_column] for s in w.worksheets]},default=str),flush=True)
            if kind=="ccs":
                for i,label,locator,n in SPECS:
                    import re
                    m=re.search(r"sheet (\d+), row (\d+)",locator);s=w.worksheets[int(m[1])-1];row=int(m[2])
                    a=d["macro"]["GBP"][i]
                    print("BOE_CCS_ROW",json.dumps({"i":i,"label":label,"sheet":s.title,"row":row,"header":[[k,[str(v) for v in x[:85]]] for k,x in enumerate(s.iter_rows(min_row=15,max_row=17,values_only=True),15)],"cells":[str(v) for v in next(s.iter_rows(min_row=row,max_row=row,values_only=True))],"site_dates":a["dates"],"site_values":a["values"]},default=str),flush=True)
            else:
                for i,tab,cols in [(20,"Overall uncertainty",[4,5]),(21,"Employment growth",[12,13]),(22,"Employment growth",[1,2]),(23,"Price growth",[12,13]),(24,"Price growth",[1,2]),(25,"Sales growth",[14,15]),(26,"Sales growth",[2,3]),(47,"CPI expectations",[3,4]),(48,"CPI expectations",[5,6])]:
                    a=d["macro"]["GBP"][i];s=w[tab];site={}
                    for day,v in zip(a["dates"],a["values"]):
                        try:day=datetime.strptime(day,"%b-%y").strftime("%Y-%m")
                        except ValueError:day=day[:7]
                        site[day]=Decimal(str(v))
                    result=[]
                    for col in cols+([99] if i==20 else []):
                        b={}
                        for r in s.iter_rows(values_only=True):
                            try:
                                day=r[0].strftime("%Y-%m") if isinstance(r[0],datetime) else datetime.strptime(str(r[0]),"%b-%y").strftime("%Y-%m")
                                val=Decimal(str(r[col])) if col!=99 else Decimal(str(r[4]))+Decimal(str(r[5]))
                                if val.is_finite():b[day]=val
                            except Exception:continue
                        k=set(site)&set(b)
                        result.append({"col":col+1,"overlap":len(k),"missing":len(set(site)-set(b)),"different":sum(site[x]!=b[x] for x in k),"max_abs":str(max((abs(site[x]-b[x]) for x in k),default=Decimal(0))),"examples":[[x,str(site[x]),str(b[x])] for x in sorted(k)[-3:]]})
                    print("BOE_DMP_MATCH",json.dumps({"i":i,"sheet":tab,"n":len(site),"candidates":result}),flush=True)
                for s in []:
                    print("BOE_DMP_HEADER",json.dumps({"sheet":s.title,"rows":[[str(v) for v in x[:45]] for x in s.iter_rows(min_row=1,max_row=min(14,s.max_row),values_only=True)]},default=str),flush=True)
        except Exception as e:print("BOE_WORKBOOK_ERROR",kind,str(e)[:250],flush=True)
if __name__=="__main__":main()
