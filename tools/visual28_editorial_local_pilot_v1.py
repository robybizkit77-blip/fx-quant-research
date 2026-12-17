"""One-off editorial shadow pilot. Only loopback inference; never publish."""
import argparse,json,re,hashlib
from pathlib import Path
from urllib.request import Request,urlopen

PATTERNS = ("pil reale", "cpi headline", "cpi core", "disoccupazione", "consumi reali", "pmi manifatturiero")
def compact(packet):
    if packet["status"]!="EVIDENCE_ONLY_NOT_ANALYSIS":
        raise ValueError("Not a canonical evidence packet")
    facts={}
    for c,rows in packet["macro"].items():
        selection=[]
        for phrase in PATTERNS:
            row=next((x for x in rows if x.get("label","").casefold()==phrase),None)
            if row:
                selection.append([row["label"],row.get("unit"),row["observations"][-4:]])
        rates=packet["rates"][c]
        facts[c]={"macro":selection,"policy":{k:v for k,v in packet["banks"][c].items()
                    if k in ("rate_text","last_date","action","next_meeting","policy_change_bp","policy_source_review_asof")},
                  "rates":{k:rates.get(k) for k in ("date","quality","freshness_status","2Y","10Y")},
                  "curve":packet["curves"].get(c),"pricing":packet["pricing"].get(c),
                  "cot":packet["cot_latest"].get("currencies",{}).get(c)}
    return {"checkpoint":packet["checkpoint"],"snapshot_sha256":packet["snapshot_sha256"],
            "G8":facts,"cross":{k:{j:v for j,v in x.items() if j in ("date","previous_date","value","previous","unit","quality")}
                              for k,x in packet["cross"].items()},
            "ECB_fixings":packet["fx"]["prices"][-6:],"FX_common_price_asof":packet["fx"]["price_asof"],
            "COT_asof":packet["cot_latest"].get("as_of")}

SYSTEM="""Sei un analista Global Macro FX. Scrivi in italiano semplice, senza numeri nella prosa.
Analizza solo le osservazioni fornite, senza inventare comunicati, probabilità, eventi o flussi.
Le date delle serie sono diverse: non presentare una rilevazione vecchia come una novità o un dato live.
Usa le cifre per interpretare cambiamento, persistenza, divergenza; non riversarle nel testo.
Distingui repricing di breve da driver del lungo, prezzi da posizionamento; il fixing ECB esprime unità
di valuta per euro. Non inferire causalità o direzione dei flussi dagli open interest.
Se dati o pricing non sono omogenei o sono obsoleti, dillo. Non inventare una tesi per ogni valuta.
Scrivi una Control Room originale con titolo, lead, macro, policy, fx, tre coppie cosa osservare/perché.
Spiega almeno due divergenze e una evidenza contraria, poi catalizzatori concreti.
Restituisci SOLO un oggetto JSON con title, lead, macro, policy, fx (stringhe), watch (tre liste di due stringhe),
evidence (lista separata di fatti verificabili utilizzati con currency, campo, date, valori; qui i numeri sono ammessi).
Nessun consiglio di ingresso o promessa di rendimento, nessun gergo del motore. Non usare fonti esterne."""

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--packet",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    facts=compact(json.loads(a.packet.read_text(encoding="utf-8")))
    raw=json.dumps(facts,ensure_ascii=False,separators=(",",":"))
    payload={"model":"pilot","messages":[{"role":"system","content":SYSTEM},{"role":"user","content":raw}],
             "temperature":0.1,"max_tokens":1600,"seed":1729,"response_format":{"type":"json_object"}}
    r=Request("http://127.0.0.1:8080/v1/chat/completions",data=json.dumps(payload).encode(),
              headers={"Content-Type":"application/json"})
    with urlopen(r,timeout=420) as response:
        result=json.load(response)
    answer=result["choices"][0]["message"]["content"]
    # Save the raw draft even if schema fails. Never promote automatically.
    errors=[]
    try:
        draft=json.loads(answer)
        fields=("title","lead","macro","policy","fx")
        for field in fields:
            v=draft.get(field)
            if not isinstance(v,str) or not v.strip() or re.search(r"\d|punteggio|score|velocità normalizzata",v,re.I):
                errors.append(field+": nonconforming editorial text")
        w=draft.get("watch")
        if not isinstance(w,list) or len(w)!=3 or any(not isinstance(x,list) or len(x)!=2 or
            any(not isinstance(v,str) or not v.strip() or re.search(r"\d",v) for v in x) for x in w):
            errors.append("watch schema")
        if not isinstance(draft.get("evidence"),list) or not draft["evidence"]:
            errors.append("missing evidence")
    except (ValueError,TypeError,AttributeError):
        draft=None;errors.append("invalid JSON")
    output={"status":"SHADOW_UNREVIEWED","schema_errors":errors,"facts":facts,
            "input_sha256":hashlib.sha256(raw.encode()).hexdigest(),"draft":draft,"raw":answer,
            "note":"Structural checks only: factual and editorial review still required, no site changes."}
    a.output.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
    print("SHADOW_UNREVIEWED",json.dumps(errors))
    print("DRAFT",answer)

if __name__=="__main__":
    main()
