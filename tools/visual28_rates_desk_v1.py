"""Use the existing Visual 28 rates desk panel; no CSS, data or layout changes.
The archived canonical history is the sole input for the generated narrative.
Never claim an updated market view from stale or missing observations.
"""
import json,re
from validation.visual28_continuity_v1 import read,REG,PAT,need,links
from validation.visual28_g8_rates_v1 import audit
ANCHOR=re.compile(rb'function rdGov\(c\)\{[^\n]*\}(?=\r?\nsection=function\(id\))')
def integrate(out,raw):
    data=read(raw)
    need(len(links(raw,data))>0,"shared rate registry")
    registry=json.loads(REG.search(raw).group(1))
    result=audit(data,registry)
    reports={c:v["curves"].get("2Y10Y") for c,v in result["countries"].items()}
    # Strictly archived, generated on each build. Do not mix with live
    # browser-only additions; existing charts can display later observations.
    payload=json.dumps(reports,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()
    replacement=b"""const fxqArchivedCurveDeskV1="""+payload+""";
function rdGov(c){
 const q=fxqArchivedCurveDeskV1[c];
 if(!q||q.status!=='OK')return deskCall('Curva non validata','Identita, unita o date comuni insufficienti. Il grafico resta consultabile.','Nessun giudizio corrente senza dati comparabili.');
 const age=ratesDateAge(q.to,new Date().toISOString().slice(0,10));
 const fresh=Number.isFinite(age)&&age>=0&&age<=7;
 const shape=Math.abs(q.spread_change_bp)<.5?'Pendenza quasi invariata':q.spread_change_bp>0?'La curva si irripidisce':'La curva si appiattisce';
 const movement='Dal '+day(q.from)+' al '+day(q.to)+' (cinque intervalli comuni), il 2Y '+rdDir(q.delta_a_bp).toLowerCase()+' di '+deltaText(q.delta_a_bp)+' e il 10Y '+rdDir(q.delta_b_bp).toLowerCase()+' di '+deltaText(q.delta_b_bp)+'.';
 const lens=Math.abs(q.delta_a_bp)>Math.abs(q.delta_b_bp)?' Il movimento piu ampio riguarda il breve: controllare il repricing monetario.':' Il lungo si muove almeno quanto il breve: verificare crescita, inflazione e premio a termine.';
 const note=' Lettura dell’archivio, non quotazione live. Il movimento non identifica da solo il driver.';
 return deskCall((fresh?'':'Storico - ')+shape,movement+lens+note,'Confrontare il 2Y con le altre economie e verificare OIS, reale e breakeven su date omogenee. Nessun segnale operativo automatico.')+panel('Breve e lungo termine · cinque intervalli comuni',table(['2Y','10Y','Pendenza 10Y - 2Y'],[[deltaText(q.delta_a_bp),deltaText(q.delta_b_bp),deltaText(q.spread_change_bp)]]));
}""".encode("utf-8")
    matches=list(ANCHOR.finditer(out))
    need(len(matches)==1,"exact Visual 28 rates panel anchor")
    m=matches[0]
    candidate=out[:m.start()]+replacement+out[m.end():]
    need(PAT.search(candidate).group(1)==PAT.search(raw).group(1),"canonical snapshot unchanged")
    return candidate,{"curves_available":sum(v is not None and v["status"]=="OK" for v in reports.values()),"panel_replaced":True,"freshness_label":"ARCHIVED","live_source_freshness_verified":False}
