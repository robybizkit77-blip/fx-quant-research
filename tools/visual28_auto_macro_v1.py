"""Conservative dated reading of five independent macro families.

This is conditional evidence synthesis, not a forecast or regenerated analyst edition.
No scores, external requests, or edits to market observations.
"""
import datetime as dt
import math
import re
import json
from pathlib import Path

ROOT=Path(__file__).parent
MONTHS=("gennaio","febbraio","marzo","aprile","maggio","giugno","luglio","agosto","settembre","ottobre","novembre","dicembre")
NAMES={"USD":"Stati Uniti","EUR":"area euro","GBP":"Regno Unito","JPY":"Giappone","CHF":"Svizzera","CAD":"Canada","AUD":"Australia","NZD":"Nuova Zelanda"}
FAMILIES=("growth","inflation","labour","demand","industry")
# Changes smaller than 0.05 percentage points are described as little changed;
# this is a wording tolerance, not statistical significance or a trading rule.
TOL=0.05

def ordinal(value,frequency):
    m=re.fullmatch(r"(\d{4})-?Q([1-4])",value)
    if m and frequency=="quarterly":return int(m[1])*4+int(m[2])-1
    m=re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])(?:-\d{2})?",value)
    if not m:raise ValueError("Unrecognized period")
    year,month=map(int,m.groups())
    return year*(12 if frequency=="monthly" else 4)+(month-1 if frequency=="monthly" else (month-1)//3)

def period_label(value,frequency):
    p=ordinal(value,frequency)
    if frequency=="monthly":year,month=divmod(p,12);return MONTHS[month]+" "+str(year)
    year,q=divmod(p,4);return ("I","II","III","IV")[q]+" trimestre "+str(year)

def observe(rows,spec,asof):
    matches=[r for r in rows if r.get("label")==spec["label"] and r.get("source_series_id")==spec["source_series_id"]]
    if len(matches)!=1:return None,"identità della serie non confermata"
    r=matches[0]
    if any(r.get(k)!=spec[k] for k in ("unit","frequency","source_url")) or "fonte primaria non esposta" in str(r.get("source_name","")).lower():
        return None,"definizione o provenienza da riconfermare"
    f=spec["frequency"];mode=spec["mode"];dates=r.get("dates",[]);values=r.get("values",[])
    n=14 if mode in ("index_yoy","nsa_yoy_delta") else 3 if mode=="level" else 2
    if len(dates)!=len(values) or len(values)<n or dates[-1]!=r.get("last_date") or values[-1]!=r.get("last_value"):return None,"storico incompleto"
    try:
        p=[ordinal(v,f) for v in dates[-n:]]
        age=ordinal(asof,f)-p[-1]
    except (ValueError,TypeError):return None,"periodo non riconosciuto"
    # Quarterly observations older than the preceding quarter and monthly
    # observations older than two months cannot be used as recent evidence.
    if age<0 or age>(2 if f=="monthly" else 1):return None,"ultimo periodo troppo arretrato o successivo all’archivio"
    if any(b-a!=1 for a,b in zip(p,p[1:])):return None,"periodi non consecutivi"
    v=values[-n:]
    if not all(type(a) in (float,int) and math.isfinite(a) for a in v):return None,"valori mancanti"
    if mode=="level":
        if min(v)<=0:return None,"livelli non confrontabili"
        previous=(v[-2]/v[-3]-1)*100;latest=(v[-1]/v[-2]-1)*100
    elif mode=="index_yoy":
        if min(v)<=0:return None,"indici non confrontabili"
        previous=(v[-2]/v[-14]-1)*100;latest=(v[-1]/v[-13]-1)*100
    elif mode=="nsa_yoy_delta":
        previous=v[-2]-v[-14];latest=v[-1]-v[-13]
    else:previous,latest=v[-2:]
    if mode=="pmi" and not all(0<=x<=100 for x in (previous,latest)):return None,"scala PMI non valida"
    return {"label":spec["label"],"source":spec["source_url"],"source_name":spec["source_name"],"frequency":f,"period":period_label(dates[-1],f),"date":dates[-1],"previous":previous,"latest":latest,"change":latest-previous,"mode":mode,"unit":spec["unit"],"display":spec.get("display",spec["label"]),"horizon":spec.get("horizon")},None

def direction(x):
    return "up" if x>TOL else "down" if x<-TOL else "flat"

def growth_text(g):
    if g is None:return "Il PIL non dispone di un confronto recente verificabile."
    time="mese" if g["frequency"]=="monthly" else "trimestre"
    a,b=g["latest"],g["previous"]
    if a>TOL and b<-TOL:return "Il PIL reale torna a crescere dopo una contrazione; una sola rilevazione non basta a confermare una svolta."
    if a<-TOL and b>TOL:return "Il PIL reale passa dalla crescita alla contrazione; occorre capire se la frenata si estende alla domanda interna."
    if abs(a)<=TOL:return "Il PIL reale è pressoché fermo nell’ultimo "+time+" disponibile."
    d=direction(g["change"])
    if a>0:return "Il PIL reale continua a crescere, "+{"up":"accelerando rispetto al periodo precedente","down":"ma a un ritmo più lento rispetto al periodo precedente","flat":"a un ritmo simile al periodo precedente"}[d]+"."
    return "Il PIL reale si contrae; "+{"up":"la flessione si attenua","down":"la flessione diventa più profonda","flat":"la flessione procede a un ritmo simile"}[d]+"."

def inflation_text(c,i):
    if i is None:return "Non è disponibile un confronto recente dei prezzi sufficientemente verificato."
    label="L’inflazione complessiva" if "headline" in i["label"] else "L’inflazione misurata dal PCE core" if i["label"]=="Core PCE" else "L’inflazione a media troncata" if "trim" in i["label"].lower() else "L’inflazione di fondo"
    return label+" "+{"up":"accelera","down":"rallenta","flat":"rimane sostanzialmente stabile"}[direction(i["change"])]+ " rispetto alla rilevazione precedente, in termini annui."

def labour_text(c,l):
    if l is None:return "Il dato sul lavoro non consente una lettura recente verificabile."
    if l["mode"]=="nsa_yoy_delta":
        d=direction(l["latest"])
        return "La disoccupazione registrata è "+{"up":"più elevata","down":"più bassa","flat":"sostanzialmente invariata"}[d]+" rispetto allo stesso mese dell’anno precedente; il confronto evita di attribuire alla congiuntura la stagionalità mensile."
    return "La disoccupazione "+{"up":"aumenta","down":"diminuisce","flat":"resta sostanzialmente stabile"}[direction(l["change"])]+ "; va confrontata con occupazione, partecipazione e ore lavorate prima di parlare di svolta."

def policy_text(c,i,l):
    if not i or not l:return "Non emerge una base sufficiente per aggiornare il giudizio sulla banca centrale; servono riscontri sui prezzi e sul lavoro."
    inf=direction(i["change"]); jobs=direction(l["latest"] if l["mode"]=="nsa_yoy_delta" else l["change"])
    if inf=="up" and jobs=="up":return "Prezzi in accelerazione e maggiore disoccupazione creano un dilemma: sostenere la domanda potrebbe ostacolare il controllo dei prezzi."
    if inf=="down" and jobs=="up":return "Prezzi meno dinamici e disoccupazione in aumento possono ampliare il margine per una politica meno restrittiva, se il quadro persiste. Non costituiscono una previsione di decisione."
    if inf=="up" and jobs=="down":return "Prezzi in accelerazione e disoccupazione in calo riducono la forza dell’argomento per un allentamento immediato. Contano soprattutto salari, servizi e aspettative."
    if inf=="down" and jobs=="down":return "La moderazione dei prezzi senza aumento della disoccupazione sarebbe coerente con un riequilibrio ordinato; la persistenza e l’attività reale restano decisive."
    return "I segnali di prezzi e lavoro non indicano una direzione univoca per la politica monetaria. La prossima decisione dipende anche dal livello dell’inflazione, dai salari e dalle aspettative."

def sector_text(x,spec):
    name=spec["display"]
    if x is None:return name+": manca un confronto recente verificabile."
    a,b=x["latest"],x["previous"]
    d=direction(x["change"])
    prefix=name+" ("+x["period"]+"): "
    if x["mode"]=="pmi":
        level="espansione" if a>50+TOL else "contrazione" if a<50-TOL else "equilibrio"
        move={"up":"l’indice risale","down":"l’indice scende","flat":"l’indice è quasi invariato"}[d]
        crossing=(a>50+TOL and b<50-TOL) or (a<50-TOL and b>50+TOL)
        return prefix+"l’indagine segnala "+level+"; "+move+". "+("Il passaggio della soglia richiede conferma. " if crossing else "")+"Il PMI non misura direttamente la produzione."
    horizon="annua" if spec["horizon"]=="annuo" else spec["horizon"]
    if a>TOL and b<-TOL:read="la variazione "+horizon+" torna positiva dopo una flessione; il recupero richiede conferma."
    elif a<-TOL and b>TOL:read="la variazione "+horizon+" torna negativa dopo la crescita; non è ancora una svolta accertata."
    elif abs(a)<=TOL:read="la variazione "+horizon+" è pressoché nulla."
    elif a>0:read="la crescita "+horizon+" "+{"up":"accelera","down":"rallenta","flat":"mantiene un ritmo simile"}[d]+"."
    else:read="la contrazione "+horizon+" "+{"up":"si attenua","down":"si accentua","flat":"mantiene un ritmo simile"}[d]+"."
    return prefix+read

def sector_context(demand,industry):
    if not demand or not industry:return "La conferma incrociata tra spesa e industria resta incompleta."
    if industry["mode"]=="pmi":
        return "Confrontare la spesa osservata con il segnale dell’indagine: non sono la stessa misura e possono riferirsi a periodi diversi."
    a,b=direction(demand["latest"]),direction(industry["latest"])
    if a=="up" and b=="down":return "La spesa cresce, mentre l’attività produttiva si contrae: la domanda non si traduce necessariamente in una ripresa industriale. I periodi possono differire."
    if a=="down" and b=="up":return "L’industria cresce, ma la spesa si contrae: occorre distinguere vendite domestiche, domanda estera e scorte. I periodi possono differire."
    if a=="down" and b=="down":return "Spesa e industria mostrano entrambe debolezza; la conferma di un deterioramento diffuso richiede periodi comparabili."
    if a=="up" and b=="up":return "Spesa e industria sono entrambe positive nei rispettivi periodi; non basta una rilevazione per confermare una ripresa diffusa."
    return "Il quadro settoriale non indica un movimento uniforme; serve conferma nei prossimi dati."
    
def generate(snapshot,asof,root=ROOT):
    dt.date.fromisoformat(asof)
    spec=json.loads((root/"visual28_auto_macro_sources_v1.json").read_text())
    result={}
    for c,config in spec.items():
        obs={};holds={}
        for family in FAMILIES:
            v,reason=observe(snapshot["macro"].get(c,[]),config[family],asof)
            obs[family]=v
            if reason:holds[family]=reason
        g,i,l,demand,industry=[obs[k] for k in FAMILIES]
        if g is None:title="Attività da riconfermare: lettura parziale"
        elif g["latest"]<-TOL and i and direction(i["change"])=="up":title="Attività in contrazione e prezzi in accelerazione"
        elif g["latest"]<-TOL:title="L’attività reale si contrae"
        elif g["latest"]>TOL and direction(g["change"])=="down":title="La crescita prosegue, ma perde slancio"
        elif g["latest"]>TOL and direction(g["change"])=="up":title="La crescita accelera; resta il test dei prezzi"
        elif g["latest"]>TOL:title="La crescita prosegue senza una svolta del ritmo"
        else:title="L’attività reale resta quasi ferma"
        watch=[]
        for family,name,why in (("growth","Attività reale","Confrontare il prossimo PIL con domanda interna, consumi e investimenti, non soltanto con le scorte."),
                                ("inflation","Prezzi","Separare persistenza dei servizi, salari e contributi temporanei prima di modificare la tesi monetaria."),
                                ("labour","Mercato del lavoro","Verificare se occupazione, partecipazione e ore confermano il segnale della disoccupazione.")):
            x=obs[family]
            watch.append([config[family]["label"],name,why if x else "Prima di formulare un giudizio occorre riconfermare un periodo recente della serie."])
        result[c]={"title":title,"macro":" ".join([growth_text(g),sector_text(demand,config["demand"]),sector_text(industry,config["industry"]),sector_context(demand,industry),inflation_text(c,i),labour_text(c,l)]),"policy":policy_text(c,i,l),
                   "fx":"La lettura macro è domestica, non una conferma di forza relativa. Il confronto con l’altra valuta richiede differenziali dei rendimenti e prezzo su una finestra comune; non attribuiamo un orientamento operativo.",
                   "watch":watch,"evidence":obs,"holds":holds}
    return {"as_of":asof,"status":"DATED_CONDITIONAL_READING","countries":result}
