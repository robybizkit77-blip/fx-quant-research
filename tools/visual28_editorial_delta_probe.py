"""Read-only change-based editorial draft. Never writes the canonical edition."""
import json, re, sys, pathlib, hashlib, zipfile

def read_packet(path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, "artifact digest mismatch"
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ['visual28-editorial-evidence.json']
        return json.loads(z.read(z.namelist()[0]))

def value_at(edition, path):
    for k in path.split('/'):
        edition = edition[k]
    assert isinstance(edition, str)
    return edition

def prepare(old, new, edition):
    assert edition['snapshot_sha256'] == old['snapshot_sha256']
    for key, marker in [('pricing_archive_sha256','fxqArchivedPricingDeskV1'), ('curve_archive_sha256','fxqArchivedCurveDeskV1'), ('cot_archive_sha256','cotArchive'), ('calendar_archive_sha256','calendarEvents'), ('calendar_coverage_sha256','calendarCoverage')]:
        assert edition[key] == old['marker_sha256'][marker], key
    assert sum(map(len,new['macro'].values())) == 1240
    assert set(edition['forex']['pairs']) == set(new['fx']['pairs'])
    changes = {}
    for c, rows in new['macro'].items():
        prior = {r['label']:r for r in old['macro'][c]}
        assert set(prior) == {r['label'] for r in rows}
        for r in rows:
            if prior[r['label']] != r:
                changes[c+'/'+r['label']] = {'before':prior[r['label']]['observations'][-4:], 'after':r['observations'][-4:], 'unit':r['unit']}
    deltas = {key:[c for c in new[key] if old[key].get(c)!=new[key][c]] for key in ('rates','banks','curves','cross','pricing','liquidity')}
    assert set(changes)=={'USD/Treasury 10Y','USD/Treasury 2Y','USD/Breakeven 5Y','USD/Fed · Overnight Reverse Repo','CHF/Confed Spot 10Y'}, 'unreviewed change scope'
    assert deltas == {'rates':['USD','CHF'],'banks':['JPY'],'curves':['USD','CHF'],'cross':['NASDAQCOM'],'pricing':[],'liquidity':[]}, deltas
    assert all(old[k]==new[k] for k in ('fx','cot_latest','cot_104w','calendar','dxy'))
    p={r['Date']:r for r in new['fx']['prices']}
    def pair(q, e):
        a,b=q[:3],q[3:]; h=[dict(e['rates'][c]['history2']['observations']) for c in (a,b)]
        dates=sorted(set(h[0])&set(h[1])&set(p))[-6:]
        assert len(dates)==6
        s,t=dates[0],dates[-1]
        return {'window':[s,t],'spread_change_bp':round(100*((h[0][t]-h[1][t])-(h[0][s]-h[1][s])),4),
                'fx_change_pct':round(100*((p[t][b]/p[t][a])/(p[s][b]/p[s][a])-1),4)}
    windows={q:{'before':pair(q,old),'after':pair(q,new)} for q in new['fx']['pairs']}
    moved={q:v for q,v in windows.items() if v['before']!=v['after']}
    assert set(moved)=={'AUDUSD','EURUSD','GBPUSD','NZDUSD','USDCAD','USDJPY'},moved
    macro_context={}
    for c, labels in {'USD':['Consumi reali','Sussidi disoccupazione iniziali','Permessi edilizi','Real yield 10Y','Breakeven 10Y'],'CHF':['PIL reale · crescita trimestrale standard','CPI prodotti domestici YoY','Produzione industriale'],'JPY':['Consumi reali famiglie · variazione annua','Salari reali · crescita annua','CPI servizi YoY']}.items():
        rows={r['label']:r for r in new['macro'][c]}
        macro_context[c]={k:{'obs':rows[k]['observations'][-4:], 'unit':rows[k]['unit']} for k in labels}
    paths=['scope/control/policy','scope/control/fx','scope/USD/fx','scope/CHF/fx','scope/JPY/policy','banks/JPY/price','rates/global/curve','rates/USD/curve','rates/CHF/curve','forex/overview','liquidity/USD/system','cross/equity']+[f'forex/pairs/{q}/market' for q in sorted(moved)]
    facts={'macro_changes':changes,'section_changes':deltas,'curves':{c:new['curves'][c] for c in ('USD','CHF','JPY')},
           'BoJ':{k:new['banks']['JPY'][k] for k in ('action','rate','policy_meeting_date','policy_effective_date','policy_change_bp')},
           'context':macro_context,'pair_changes':moved,'nasdaq':new['cross']['NASDAQCOM']['history'][-4:],
           'previous_prose':{path:value_at(edition,path) for path in paths},
           'coverage':'Partial sample: further dependent titles, policy, pair macro/price/watch, and calendar narrative require review. No edition date or hashes are advanced.'}
    assert new['curves']['USD']['delta_b_bp']>new['curves']['USD']['delta_a_bp']>0
    assert new['curves']['CHF']['latest_individual_dates'][0]==new['curves']['CHF']['to']
    assert changes['CHF/Confed Spot 10Y']['after'][-1][1]<new['curves']['CHF']['latest_b']
    return facts

def validate(facts, raw):
    answer={}
    for line in raw.strip().splitlines():
        path, value=line.split('|',1)
        value=value.strip()
        assert path in facts['previous_prose'] and path not in answer, path
        assert 20<=len(value)<=650 and not re.search(r'\d|<|>|\||punteggio|score|differenziale termico|differenziale temporale',value,re.I),path
        assert value != facts['previous_prose'][path],path
        if path.startswith('forex/pairs/'):
            assert not re.search(r'differenziale (negativo|positivo)|cambio (negativo|positivo)|valuta (base|quotata)|dollaro quotato',value,re.I), 'technical or misleading FX language: '+path
            assert re.search(r'spost|ampli|riduc|ridott|restring|ristrett|variaz|moviment|a favore|verso',value,re.I), path
        answer[path]=value
    assert set(answer)==set(facts['previous_prose'])
    assert len(set(answer.values()))==len(answer), 'duplicate prose'
    for path in ('scope/CHF/fx','rates/CHF/curve'):
        s=answer[path].lower()
        assert any(re.search(r'decennale|lungo', clause) and re.search(r'sces|scend|diminui|calat|calo|flession|riduz|ridott',clause) and not re.search(r'salit|salit|risalit|aument|rialz',clause) for clause in re.split(r'[,;.]|mentre| ma | ma ',s)), 'CHF long direction needs review'
        assert re.search(r'biennale|breve',s) and re.search(r'arretrat|datat|non.*aggiornat|manca|precedente',s)
    return {'status':'EDITORIAL_HOLD','publication_authorized':False,'review_required':True,
            'proposed_replacements':answer,'proposed_pair_windows':{q:v['after']['window'] for q,v in facts['pair_changes'].items()},'coverage':facts['coverage']}

if __name__=='__main__':
    d=pathlib.Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        old=read_packet(d/'old.zip','39a70949f193584c9aad372895e2b7bdea223e01417d16d4fb8893610a241443')
        new=read_packet(d/'evidence.zip','0d955bc79d5b6cb277f7cfe751944c0e611babb352d236aec6bb207dabf5b86a')
        assert old['checkpoint']['run']==50545267588 and new['checkpoint']['run']==50611115642
        facts=prepare(old,new,json.loads(pathlib.Path(sys.argv[3]).read_text()))
        (d/'facts.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2))
        prompt="""Sei l'analista senior italiano di FX Quant Research. Revisiona soltanto i campi elencati in previous_prose sulla base delle evidenze. Conserva la lettura utile precedente, correggi le affermazioni superate. Testo semplice da analista, non elenco di numeri, senza gergo artificiale e senza previsioni certe. Spiega cosa cambia, perché conta e quale conferma monitorare quando pertinente. USD breve e lungo salgono con il lungo più forte; non scomporre il decennale con dati non sincronizzati. CHF decennale sceso, breve arretrato: non dedurre la curva corrente. BoJ rialzo deliberato, efficace dal lunedì successivo; non dedurre repricing post-annuncio. Nasdaq non implica flussi o breadth. Reverse Repo non implica acquisti di azioni né pari aumento riserve. Per le coppie, spread_change_bp è SOLO la variazione del differenziale, NON il suo livello: non scrivere mai differenziale positivo/negativo. Se positivo, il differenziale si sposta verso la prima valuta; se negativo, verso la seconda. fx_change_pct misura il movimento del cambio, non il suo livello. Usa i nomi delle valute, non valuta base/quotata; distingui USDJPY quasi invariato. In scope/CHF/fx, rates/CHF/curve e rates/global/curve esplicita che il decennale è sceso rispetto alla vecchia finestra e il biennale è ancora fermo alla rilevazione arretrata: non dire che il breve è salito nella settimana attuale. Non generalizzare il segno del differenziale USD tra tutte le coppie. Non attribuire al saldo speculativo cambiamenti se i dati COT non sono cambiati. Non chiamare una mancanza di dati una controprova. Rispondi una riga per ciascun percorso, formato percorso|testo; nessun markdown, nessuna cifra, massimo 650 caratteri per testo. Non aggiungere altri percorsi. EVIDENZE:\n"""
        (d/'prompt.txt').write_text(prompt+json.dumps(facts,ensure_ascii=False,separators=(',',':')))
        print(len(facts['previous_prose']), 'proposed fields')
    elif sys.argv[1]=='validate':
        result=validate(json.loads((d/'facts.json').read_text()),(d/'answer.txt').read_text())
        (d/'candidate.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
