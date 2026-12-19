"""Research-only: separate exact arithmetic from editorial prose, then test on
the immutable Dec 19 archive. No model output is eligible for publication."""
import json,re,time,urllib.request
from decimal import Decimal
from pathlib import Path

def sign(x):
    return "aumento" if x>0 else "calo" if x<0 else "stabile"

def movement(values):
    """No forecast, no score or inferred causality. Exact decimal arithmetic."""
    v=[Decimal(str(x)) for x in values]
    assert len(v)>=3 and all(x.is_finite() for x in v)
    d,p=v[-1]-v[-2],v[-2]-v[-3]
    speed=("ultima variazione più ampia della precedente" if abs(d)>abs(p)
           else "ultima variazione meno ampia della precedente" if abs(d)<abs(p)
           else "ultima variazione di ampiezza invariata")
    level="superiore" if v[-1]>v[0] else "inferiore" if v[-1]<v[0] else "uguale"
    return {"ultima":sign(d),"precedente":sign(p),"ampiezza":speed,
            "livello_vs_inizio_finestra":level,
            "inversione_ultima_variazione":d*p<0}

def macro_fact(row):
    obs=row["observations"][-4:]
    assert len(obs)==4 and len({d for d,_ in obs})==4
    facts=movement([v for _,v in obs])
    return {"indicatore":row["label"],**facts,
            "livello_ultimo":"positivo" if obs[-1][1]>0 else "negativo" if obs[-1][1]<0 else "zero"}

def cot_fact(row):
    nn,ll,ss=(row[k][-3:] for k in ("net","long","short"))
    assert all(n==l-s for n,l,s in zip(nn,ll,ss))
    assert len(set(row["dates"][-3:]))==3
    dl,ds=ll[-1]-ll[-2],ss[-1]-ss[-2]
    return {"saldo_netto":movement(nn),
            "ultimo_saldo":"netto corto" if nn[-1]<0 else "netto lungo" if nn[-1]>0 else "neutro",
            "long":movement(ll),"short":movement(ss),
            "dominanza_delta":"incremento degli short maggiore dell’incremento dei long" if ds>dl>0
                else "incremento dei long maggiore dell’incremento degli short" if dl>ds>0
                else "variazioni da leggere separatamente"}

def pick(evidence,c,labels):
    rows=evidence["macro"][c]
    result={}
    for key,label in labels.items():
        matches=[r for r in rows if r["label"]==label]
        assert len(matches)==1,(c,label)
        result[key]=macro_fact(matches[0])
    return result

def cases(e):
    aud=pick(e,"AUD",{"lavoro":"Occupazione","disoccupazione":"Disoccupazione",
                    "inflazione":"CPI trimmed mean trimestrale",
                    "aspettative":"Aspettative inflazione famiglie 1Y · fine trimestre",
                    "crescita":"PIL reale YoY"})
    cad=pick(e,"CAD",{"spesa":"Retail volume","lavoro":"Occupazione","disoccupazione":"Disoccupazione"})
    nz=pick(e,"NZD",{"crescita":"PIL reale YoY","spesa":"Retail volume","disoccupazione":"Disoccupazione"})
    ct=cot_fact(e["cot_104w"]["AUD"])
    # Hard assertions anchor this historical regression. They are not used to
    # fabricate a prose output or silently alter the indicated facts.
    assert aud["lavoro"]["ultima"]=="aumento" and aud["lavoro"]["precedente"]=="calo" and aud["lavoro"]["livello_vs_inizio_finestra"]=="inferiore"
    assert aud["disoccupazione"]["ultima"]=="calo" and aud["inflazione"]["ultima"]=="aumento"
    assert cad["spesa"]["ultima"]=="calo" and cad["disoccupazione"]["ultima"]=="calo" and cad["lavoro"]["ultima"]=="aumento"
    assert nz["crescita"]["ultima"]=="calo" and nz["crescita"]["livello_ultimo"]=="positivo" and nz["spesa"]["ultima"]=="aumento"
    assert ct["saldo_netto"]["ultima"]=="calo" and ct["saldo_netto"]["precedente"]=="aumento" and ct["ultimo_saldo"]=="netto corto"
    return {
       "macro_AUD":(aud,{k:v["ultima"] for k,v in aud.items()},
                    "Australia. Distingui il recente cambiamento del lavoro dal livello ancora debole; separa l’inflazione osservata dalle aspettative delle famiglie. Spiega il dilemma per la banca centrale, non predire una decisione."),
       "macro_CAD":(cad,{k:v["ultima"] for k,v in cad.items()},
                    "Canada. Cerca il contrasto tra domanda reale e mercato del lavoro. Non diagnosticare una recessione da sole vendite al dettaglio; spiega il canale di trasmissione al reddito e ai consumi."),
       "COT_AUD":(ct,{k:ct[k]["ultima"] for k in ("saldo_netto","long","short")},
                    "Australia, posizionamento speculativo aggregato CFTC. Stabilisci se si interrompe il precedente miglioramento del saldo. Distingui contributo di long e short, senza dedurre chi abbia negoziato o i flussi della seduta. Indica cosa renderebbe più convincente una futura svolta."),
       "macro_NZD_holdout":(nz,{k:v["ultima"] for k,v in nz.items()},
                    "Nuova Zelanda. Il livello del tasso di crescita e la variazione di tale tasso sono cose diverse. Spiega se la spesa conferma il lavoro e l’attività complessiva; evita una diagnosi di contrazione sulla sola variazione del tasso.")
    }

RULES="""Sei un Senior Global Macro Strategist. Scrivi in italiano naturale, preciso e semplice, stile nota del desk. Il lettore vuole capire il contrasto economico e le conseguenze, non leggere una lista di dati. I fatti qualitativi sono già calcolati e verificati: non calcolare di nuovo, non modificarne il verso. 'Ultima' significa variazione rispetto alla rilevazione immediatamente precedente; 'precedente' è la variazione anteriore; il livello rispetto all'inizio finestra non è la variazione ultima. Il saldo netto è long meno short, quindi se è già negativo e diminuisce la posizione netta corta aumenta. L'ampiezza è assoluta: non significa automaticamente accelerazione della crescita. In assenza di date allineate non attribuire causalità. Non inventare numeri, notizie, dati, tassi, posizioni, probabilità o segnali di compravendita. Non inserire cifre, score, acronimi tecnici del motore, inglese superfluo o formule nel titolo e nella prosa. Inizia con una tesi concreta; collega evidenza contraria e conseguenza economica. Nella verifica indica quale dato o combinazione potrebbe confermare o invalidare la tesi, evitando frasi generiche. Non limitarti a ripetere i fatti e non trasformare un singolo dato in una svolta strutturale.
Rispondi ESCLUSIVAMENTE con un oggetto JSON con chiavi 'title', 'body', 'watch', 'claims'. Title: titolo breve italiano. Body: paragrafo di 55-110 parole. Watch: 20-50 parole. Claims: mappa di tutte le chiavi richieste, con valore esattamente aumento, calo o stabile. Claims è una ricevuta tecnica non destinata al lettore. Non aggiungere markdown o altre chiavi."""

def check_output(result,expected):
    errors=[]
    if not isinstance(result,dict) or set(result)!={"title","body","watch","claims"}:
        return ["schema"]
    if result["claims"]!=expected:errors.append("fact direction receipt mismatch")
    for field in ("title","body","watch"):
        value=result[field]
        if not isinstance(value,str) or not value.strip() or re.search(r"\d|<think>|\b(?:score|retail|trend|macro_AUD|macro_CAD|COT_AUD|holdout)\b|punteggio|velocità normalizzata",value,re.I):
            errors.append(field+": numeric or machine prose")
    if isinstance(result["body"],str) and not 45<=len(result["body"].split())<=125:errors.append("body length")
    if isinstance(result["watch"],str) and not 15<=len(result["watch"].split())<=65:errors.append("watch length")
    return errors

def main():
    e=json.loads(Path("visual28-editorial-evidence.json").read_text())
    assert e["snapshot_sha256"]=="7cbd57b4f7e763573c4c49590246f3d4a90842fef48746336314d8e1a8d70355"
    cases_out={}
    for name,(facts,expected,focus) in cases(e).items():
        user=focus+"\nFatti qualitativi: "+json.dumps(facts,ensure_ascii=False)+"\nChiavi richieste per claims: "+", ".join(expected)+"\n/no_think"
        body={"messages":[{"role":"system","content":RULES},{"role":"user","content":user}],
              "chat_template_kwargs":{"enable_thinking":False},"temperature":0.0,"max_tokens":450,
              "response_format":{"type":"json_object"}}
        t=time.monotonic()
        req=urllib.request.Request("http://127.0.0.1:8899/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=600) as f:r=json.load(f)
        choice=r["choices"][0];raw=choice["message"]["content"].strip()
        try:
            result=json.loads(raw);errors=check_output(result,expected)
        except (ValueError,TypeError,KeyError):
            result={"raw":raw};errors=["invalid JSON"]
        if choice.get("finish_reason")!="stop":errors.append("incomplete")
        row={"facts":facts,"output":result,"mechanical_errors":errors,"mechanical_pass":not errors,
             "seconds":round(time.monotonic()-t,1),"semantic_review":"REQUIRED"}
        cases_out[name]=row
        print("EDITORIAL_FACTS_PILOT",name,json.dumps(row,ensure_ascii=False),flush=True)
    Path("pilot-result-v2.json").write_text(json.dumps({"production":False,"status":"RESEARCH_ONLY_HUMAN_REVIEW_REQUIRED","model":"Qwen3-14B-Q4_K_M","cases":cases_out},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
