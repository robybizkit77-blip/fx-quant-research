"""StatCan 34100292 reviewed current vintage of eight building permit values; no unreviewed revision."""
import copy,json
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period,period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_statcan_direct_bulk_v1 import fetch,coord
SPECS=json.loads("[{\"i\":211,\"label\":\"Permessi edilizi · valore · Totale\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Total residential and non-residential\",\"metadata\":{\"vectorId\":1675119645,\"productId\":34100292,\"coordinate\":\"1.1.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Total residential and non-residential;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"17be8c5266c94a8f5f58407eb7dee915ab85d716e1d37509cfbeda264b472c58\",\"current\":\"ffca58be0ccd57dfdd77db02ed6438a2157901dc892f970c5a5e17fa76e2c1f5\",\"overlap\":105,\"delta\":[[\"2026-08\",\"13429.718\",\"13515.119\"],[\"2026-09\",\"12876.924\",\"12486.856\"]],\"tail\":[[\"2026-10\",\"13607.077\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":212,\"label\":\"Permessi edilizi · valore · Residenziali\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Total residential\",\"metadata\":{\"vectorId\":1675119646,\"productId\":34100292,\"coordinate\":\"1.4.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Total residential;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"5cef7c97b7e63cdd149dd18bfa6d87659ac66dba85a271b4ee24600d6feb947d\",\"current\":\"e216e3bae2acd14203c4fdd4245dcb972437bbf6f2e9fe6efca2caff858767bd\",\"overlap\":105,\"delta\":[[\"2026-08\",\"8261.239\",\"8333.7550\"],[\"2026-09\",\"7785.532\",\"7460.2050\"]],\"tail\":[[\"2026-10\",\"8599.5980\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":213,\"label\":\"Permessi edilizi · valore · Unifamiliari\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Single dwelling building total\",\"metadata\":{\"vectorId\":1675119647,\"productId\":34100292,\"coordinate\":\"1.7.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Single dwelling building total;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"6cc06fbf1f7eebcf79432c9b58a46894d8a57ecdfb00663e37309a2ef0c88764\",\"current\":\"138bacfbed9612daf2bb33282a0628f18acfb5abc8dda02951132ed2f2f0307f\",\"overlap\":105,\"delta\":[[\"2026-08\",\"2641.18\",\"2634.6140\"],[\"2026-09\",\"2694.78\",\"2611.0490\"]],\"tail\":[[\"2026-10\",\"2661.1940\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":214,\"label\":\"Permessi edilizi · valore · Plurifamiliari\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Multiple dwelling building total\",\"metadata\":{\"vectorId\":1675119648,\"productId\":34100292,\"coordinate\":\"1.15.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Multiple dwelling building total;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"700760da710a5f4fa8d89a5fccdb8c2ee32a1121247f297b6905f5b858d37cd5\",\"current\":\"38eaf5cc581e8052e070fc1777ef9e13722a7e68a7073a606922a7435d76880a\",\"overlap\":105,\"delta\":[[\"2026-08\",\"5620.059\",\"5699.1410\"],[\"2026-09\",\"5090.752\",\"4849.1560\"]],\"tail\":[[\"2026-10\",\"5938.4040\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":215,\"label\":\"Permessi edilizi · valore · Non residenziali\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Total non-residential\",\"metadata\":{\"vectorId\":1675119649,\"productId\":34100292,\"coordinate\":\"1.33.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Total non-residential;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"79f9b4e8aef72ee2061d443478cad41705cd1387b316df8025be85964fba8f21\",\"current\":\"e596b308782c78479b9070ce53e683ec0eeddd9ffb2df6323f3598171dd1530b\",\"overlap\":105,\"delta\":[[\"2026-08\",\"5168.478\",\"5181.3640\"],[\"2026-09\",\"5091.392\",\"5026.6510\"]],\"tail\":[[\"2026-10\",\"5007.4790\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":216,\"label\":\"Permessi edilizi · valore · Industriali\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Total industrial\",\"metadata\":{\"vectorId\":1675119650,\"productId\":34100292,\"coordinate\":\"1.36.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Total industrial;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"ea8b64d9649466fecc5eb1dd0dd421981e4366f044385ec3a87a1f5649b613f5\",\"current\":\"7279b8c7853055254084c8af1ddddda813135126d43f5aea1f608a86a7fee44e\",\"overlap\":105,\"delta\":[[\"2026-08\",\"1174.664\",\"1233.1580\"],[\"2026-09\",\"1265.586\",\"1401.9060\"]],\"tail\":[[\"2026-10\",\"1510.2280\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":217,\"label\":\"Permessi edilizi · valore · Commerciali\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Total commercial\",\"metadata\":{\"vectorId\":1675119651,\"productId\":34100292,\"coordinate\":\"1.49.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Total commercial;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"27533e98b1aa8b7503e05bc4956519dbef478dbf43e585a97664925e4d1b3f13\",\"current\":\"7ed768601ed822a695d8132481bd7be22e5497cfe701c295d73a8a18c23a6c05\",\"overlap\":105,\"delta\":[[\"2026-08\",\"2235.786\",\"2199.2710\"],[\"2026-09\",\"2239.253\",\"2052.2810\"]],\"tail\":[[\"2026-10\",\"2097.5960\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"},{\"i\":218,\"label\":\"Permessi edilizi · valore · Istituzionali e pubblici\",\"unit\":\"Milioni CAD correnti, SA\",\"source_id\":\"34100292:CA:Seasonally adjusted, current:Total institutional and governmental\",\"metadata\":{\"vectorId\":1675119652,\"productId\":34100292,\"coordinate\":\"1.73.1.1.2.0.0.0.0.0\",\"SeriesTitleEn\":\"Canada;Total institutional and governmental;Types of work, total;Value of permits;Seasonally adjusted, current\",\"memberUomCode\":81,\"scalarFactorCode\":3,\"frequencyCode\":6},\"old\":\"68d07243a0f00fb22ef73d8a955e5cc64adb951ebe8386c656f6e31b027603ee\",\"current\":\"be150e3532282325e26a8ee8b31586fcd47aa2a04bd05388cfdc8466c9b27d06\",\"overlap\":105,\"delta\":[[\"2026-08\",\"1758.027\",\"1748.9350\"],[\"2026-09\",\"1586.553\",\"1572.4640\"]],\"tail\":[[\"2026-10\",\"1399.6550\"]],\"archive_sha\":\"6186a15ccffc5d894e69ced39804feef09cb2230a9e634cdeca068b5ebacd9f6\"}]")
STATUS="STATCAN_PERMIT_VALUES_REVIEWED"
def acquire(d,cutoff):
    rows={}
    for group in (SPECS[:5],SPECS[5:]):
        got=fetch([(p["metadata"]["vectorId"],max(140,len(d["macro"]["CAD"][p["i"]]["dates"])+24)) for p in group])
        for p in group:
            i=p["i"];v=p["metadata"]["vectorId"]
            try:
                a,m,h,mh,err=got[v];need(err is None and a and m,err or "WDS unavailable")
                rows[str(i)]={"a":a,"m":m,"sha":h,"meta_sha":mh}
            except Exception as e:rows[str(i)]={"error":str(e)[:250]}
    def enc(x):
        if isinstance(x,Decimal) and x.is_finite():return str(x)
        raise TypeError("Unsupported receipt value")
    return json.loads(json.dumps({"cutoff":cutoff.isoformat(),"rows":rows},default=enc,allow_nan=False))
def promote(d,current,receipt,linked):
    ev=receipt.get("cad_permit_values_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"];spec=p["metadata"];v=spec["vectorId"]
        try:
            s=current["macro"]["CAD"][i];need(d["macro"]["CAD"][i]==s and ("CAD",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s["source_series_id"])==(p["label"],p["unit"],"monthly",p["source_id"]),"site identity")
            pr=s["current_vintage_provenance"];dim=pr["dimensions"]
            need(pr["file_sha256"]==p["archive_sha"] and pr["dimension_key"]==p["source_id"] and dim["GEO"]=="Canada" and dim["Adjustment"]=="Seasonally adjusted, current" and dim["Type of work"]=="Types of work, total" and dim["Type of structure"]==spec["SeriesTitleEn"].split(";")[1] and dim["UOM"]=="Dollars" and dim["source_scale"]=="thousands","original archive identity")
            r=ev["rows"][str(i)];a,m=r["a"],r["m"]
            need(all(int(x["vectorId"])==v and int(x["productId"])==34100292 and coord(x["coordinate"])==coord(spec["coordinate"]) for x in (a,m)),"vector identity")
            need(m["SeriesTitleEn"]==spec["SeriesTitleEn"] and int(m["frequencyCode"])==6 and int(m["scalarFactorCode"])==3 and int(m["memberUomCode"])==81 and int(m["terminated"])==0,"metadata unit")
            old=history(s,"M");z={};flags={}
            for x in a["vectorDataPoint"]:
                if x.get("value") is None:continue
                k=period(x["refPer"],"M")
                if k<min(old) or ending(k,"M")>cutoff:continue
                q=Decimal(str(x["value"]))*Decimal(".001")
                need(int(x["frequencyCode"])==6 and int(x["scalarFactorCode"])==3 and int(x.get("securityLevelCode",0))==0 and q.is_finite() and k not in z,"observation identity")
                z[k]=q;flags[k]=x
            window={k:q for k,q in z.items() if k<=max(old)};need(set(old)==set(window),"complete overlap")
            delta=sorted(k for k in old if old[k]!=window[k]);tail=sorted(k for k in z if k>max(old));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            ordinal=lambda k:int(k[:4])*12+int(k[-2:])
            need(all(ordinal(b)==ordinal(a)+1 for a,b in zip([max(old)]+tail,tail)),"monthly continuity")
            if first:
                need(len(old)==p["overlap"] and fingerprint(old)==p["old"] and fingerprint(z)==p["current"],"exact reviewed vintage")
                need(delta==[x[0] for x in p["delta"]] and all(old[k]==Decimal(a) and z[k]==Decimal(b) for k,a,b in p["delta"]) and tail==[x[0] for x in p["tail"]] and all(z[k]==Decimal(q) for k,q in p["tail"]),"reviewed revision and tail")
            else:
                need(fingerprint(history(prior["previous_site_history"],"M"))==p["old"] and not delta,"active revision requires review")
            for k in delta+tail:
                x=flags[k];need(x.get("statusCode")==0 and x.get("symbolCode") in (0,3,4,5,6) and isinstance(x.get("releaseTime"),str) and date.fromisoformat(x["releaseTime"][:10])<=cutoff,"publisher flags or release review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k in tail];out["values"]=[float(z[period(k,"M")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"M")==z,"numeric roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49294970451,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                rec.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"vector":v,"source_sha256":r["sha"],"metadata_sha256":r["meta_sha"],"added":len(tail),"revised":len(delta),"revised_periods":delta})
                out["staging_update_receipt"]=rec;d["macro"]["CAD"][i]=out
                rows.append({"currency":"CAD","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if delta or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(old),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
