"""Actual Chrome navigation on the digest-verified generated HTML.
Network blocked intentionally: verify archived display independently of live acquisition.
"""
import argparse,json,shutil,threading,functools
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import quote
from pathlib import Path
from playwright.sync_api import sync_playwright
from validation.visual28_continuity_v1 import need
G8=("USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD")
def check(path):
    handler=functools.partial(SimpleHTTPRequestHandler,directory=str(path.resolve().parent))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:return check_http('http://127.0.0.1:'+str(server.server_port)+'/'+quote(path.name))
    finally:server.shutdown();server.server_close();thread.join()

def check_http(url):
    executable=next((x for x in (shutil.which("google-chrome"),shutil.which("chromium"),shutil.which("chromium-browser")) if x),None)
    need(executable,"Chrome executable available")
    errors=[];blocked=[];results={}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=executable,headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--disable-background-networking"])
        page=browser.new_page(viewport={"width":1440,"height":1000})
        page.on("pageerror",lambda e: errors.append(str(e)))
        def route(r):
            if r.request.url.startswith(("http://127.0.0.1:","data:","blob:")):r.continue_()
            else:
                blocked.append(r.request.url.split("?")[0])
                r.abort()
        page.route("**/*",route)
        page.goto(url,wait_until="load",timeout=60000)
        delivery=page.locator("#visual28-live-status.railfoot")
        need(delivery.count()==1,"canonical archive delivery status")
        # The stamp is static HTML but the rail stays hidden until boot
        # completes; reading inner_text right after load races the boot and
        # returns empty (runs 53009101275, 53010038030). Wait for the
        # visible dated stamp, then keep every check below unchanged.
        try:
            page.wait_for_function(r"()=>/^Archivio \d{2}\/\d{2}\/\d{4}$/.test(document.querySelector('#visual28-live-status.railfoot')?.innerText||'')",timeout=30000)
        except Exception:
            print("STAMP_DIAGNOSTIC "+json.dumps({"page_errors":errors,"stamp_text":delivery.text_content(),"stamp_visible":delivery.is_visible(),"body_preview":page.locator("#page").inner_text()[:250]},ensure_ascii=False))
            raise
        stamp=delivery.inner_text().removeprefix("Archivio ")
        need(len(stamp)==10 and stamp[2]=="/" and stamp[5]=="/","archive checkpoint date")
        need("Archivio verificato "+stamp in (delivery.get_attribute("title") or "") and "osservazioni" not in delivery.get_attribute("title"),"public archive provenance without inventory")
        need(page.get_by_text("Archivio verificato · "+stamp,exact=True).count()==1,"current checkpoint note")
        need(page.get_by_text("Coerenza e aggiornamento · 6 dicembre",exact=True).count()==0,"obsolete freshness note")
        try:
            page.locator("#nav a[href='#rates']").wait_for(state="attached",timeout=15000)
            page.evaluate("navigateSection('rates')")
            page.locator("main.rv10").wait_for(timeout=15000)
        except Exception:
            print("BROWSER_START_DIAGNOSTIC "+json.dumps({"url":page.url,"page_errors":errors,"nav_links":page.locator("#nav a").count(),"main_count":page.locator("main.rv10").count(),"runtime":page.evaluate("typeof navigateSection"),"body_preview":page.locator("#page").inner_text()[:250]},ensure_ascii=False))
            raise
        edition=page.evaluate("typeof fxqEditorialEditionV1 === 'object' ? fxqEditorialEditionV1 : null")
        page.locator('[data-rv10-page="global"]').click()
        hero=page.locator("article.rv10-summary").first
        need("dati archiviati" in (hero.locator(".over").text_content() or "").casefold(),"global archival label: "+str(hero.locator(".over").text_content()))
        rates_current=bool(edition and edition.get("current_macro") and not (edition["archive_match"] and edition["pricing_archive_match"] and edition["curve_archive_match"]))
        if rates_current:
            expected=page.evaluate("fxqRatesGlobalReadV1(fxqArchivedPricingDeskV1,fxqArchivedCurveDeskV1,fxqEditorialEditionV1.current_macro.as_of)")
            need(hero.locator("h2").inner_text()==expected["title"] and expected["text"] in hero.inner_text() and expected["pricing"] in hero.inner_text(),"global current rates narrative")
            need("/".join(reversed(edition["current_macro"]["as_of"].split("-"))) in hero.locator(".fxq-edition-stamp").inner_text(),"global rates checkpoint")
        elif edition:
            need(hero.locator("h2").inner_text()==edition["rates"]["global"]["title"] and edition["rates"]["global"]["curve"] in hero.inner_text(),"global approved narrative")
        else:
            need("confronto settimanale omogeneo" in hero.inner_text(),"global narrative")
        for c in G8:
            page.locator('[data-rv10-country="'+c+'"]').first.click()
            hero=page.locator("article.rv10-summary").first
            need(c in (hero.locator(".over").text_content() or ""),"country routing "+c)
            text=hero.inner_text().casefold()
            if rates_current:
                e=page.evaluate("(c)=>{const d=fxqEditorialEditionV1.current_macro.as_of,g=fxqArchivedCurveDeskV1[c],q=fxqArchivedPricingDeskV1[c];return {p:fxqRatesPricingReadV1(q,g,d),curve:fxqRatesCurveReadV1(g,D.rates[c],d),forward:fxqRatesForwardReadV1(pc09Series(c))}}",c)
                need(hero.locator("h2").inner_text()==(e["curve"]["title"] if e["curve"]["valid"] else e["p"]["title"]),"current rates title "+c)
                need(all(v in hero.inner_text() for v in [e["p"]["text"],e["curve"]["text"],e["p"]["link"],e["forward"]]),"current curve, pricing and forward narrative "+c)
                rate_stamp=hero.locator(".fxq-edition-stamp").inner_text()
                need("Lettura condizionata" in rate_stamp and "/".join(reversed(edition["current_macro"]["as_of"].split("-"))) in rate_stamp,"current rates checkpoint "+c)
            elif edition:
                e=edition["rates"][c]
                need(hero.locator("h2").inner_text()==e["title"] and e["curve"] in hero.inner_text() and e["pricing"] in hero.inner_text(),"approved rates narrative "+c)
                need("Analisi del " in hero.locator(".fxq-edition-stamp").inner_text(),"dated rates archive "+c)
            else:
                need("dati archiviati" in text and "non da una quotazione live" in text,"archival narrative "+c)
                need("governativi:" in text,"government curve "+c)
                archived=hero.locator("details").filter(has=page.locator("summary",has_text="Lettura editoriale precedente")).first
                need(archived.count()==1 and not archived.evaluate("(el)=>el.open"),"previous prose archived "+c)
            results[c]=hero.locator("h2").inner_text()
        page.locator('[data-rv10-page="global"]').click()
        need("G8" in (page.locator("article.rv10-summary .over").first.text_content() or ""),"return to global")
        page.locator('[data-rv10-page="fx"]').click()
        need(page.locator("main.rv10").count()==1,"rates FX route")
        # Reuse the canonical WANT/CAN engine instead of inventing a second model.
        bank=page.evaluate("""() => {
          const out={};
          for(const c of currencies){
            const b=bankMacroEvaluate(c),m=macroPilotEvaluate(c,b.asOf),p=D.banks[c];
            out[c]={want:b.want,can:b.can,target_valid:b.target.ok,cycle_score:m.score,as_of:b.asOf,meeting_due:!p.next_meeting||(/^\d{4}-\d{2}-\d{2}$/.test(p.next_meeting)?p.next_meeting<=b.asOf:null),has_want_reason:!!b.wantReason,has_can_reason:!!b.canReason};
          }
          return out;
        }""")
        need(set(bank)==set(G8),"bank inventory")
        need(all(x["has_want_reason"] and x["has_can_reason"] for x in bank.values()),"bank rationale")
        print("G8_BANK_EXISTING_MODEL_AUDIT "+json.dumps(bank,ensure_ascii=False,sort_keys=True))
        page.evaluate("navigateSection('banks')")
        page.locator(".bv01-hero").wait_for(timeout=15000)
        for c in G8:
            page.locator('[data-bank-country="'+c+'"]').first.click()
            hero=page.locator(".bv01-hero")
            need(hero.locator(".mv03-date").count()==1,"bank date label "+c)
            if edition:
                active=bool(edition.get("current_macro") and not (edition["archive_match"] and edition["pricing_archive_match"] and edition["curve_archive_match"]))
                if active:
                    e=page.evaluate("(c)=>fxqCurrentBankV1(c)",c)
                    need(e is not None,"current bank reading available "+c)
                    need(e["date"]==edition["current_macro"]["as_of"],"bank checkpoint binding "+c)
                    bank_stamp=hero.locator(".mv03-date").inner_text()
                    need("Lettura condizionata" in bank_stamp and "/".join(reversed(e["date"].split("-"))) in bank_stamp,"current bank date "+c)
                    need("non comunicato ufficiale" in bank_stamp,"bank qualitative label "+c)
                    need(e["title"]==hero.locator(".mv02-title").inner_text(),"current bank title "+c)
                    need(e["want"] in hero.locator(".bv01-drivers article").nth(0).inner_text(),"current WANT "+c)
                    need(e["can"] in hero.locator(".bv01-drivers article").nth(1).inner_text(),"current CAN "+c)
                    need(e["price"] in hero.locator(".bv01-drivers article").nth(2).inner_text(),"current pricing "+c)
                    need(e["watch"] in hero.locator(".bv01-decision").inner_text(),"current invalidation "+c)
                else:
                    e=edition["banks"][c]
                    need("Analisi del " in hero.locator(".mv03-date").inner_text(),"bank edition label "+c)
                    need(e["want"] in hero.locator(".bv01-drivers article").nth(0).inner_text(),"approved WANT "+c)
                    need(e["can"] in hero.locator(".bv01-drivers article").nth(1).inner_text(),"approved CAN "+c)
                    need(e["price"] in hero.locator(".bv01-drivers article").nth(2).inner_text(),"approved pricing "+c)
            else:
                need("calcolo automatico" in hero.locator(".mv03-date").inner_text().casefold(),"bank automatic label "+c)
                need(bank[c]["want"] in hero.locator(".bv01-drivers article").nth(0).inner_text(),"WANT alignment "+c)
                need(bank[c]["can"] in hero.locator(".bv01-drivers article").nth(1).inner_text(),"CAN alignment "+c)
                need(hero.locator("details").filter(has=page.locator("summary",has_text="Lettura precedente")).count()==1,"bank archive "+c)
            if bank[c]["meeting_due"] is True:
                need("data scaduta: verificare decisione e calendario" in hero.locator(".bv01-policy").inner_text().casefold() if edition else "verificare" in hero.locator(".bv01-decision").inner_text().casefold(),"meeting freshness guard "+c)
        print("G8_BANK_PANEL_PASS "+json.dumps({"countries":8,"existing_model":True,"ranking_recomputed":False,"live_network_tested":False}))
        # Exercise the actual macro renderer for every currency; no additional scoring model.
        page.evaluate("navigateSection('macro')")
        macro=page.evaluate("""() => {
          const out={};
          for(const c of currencies){
            state.ccy=c;
            const t=document.createElement('template');t.innerHTML=section('macro');
            const hero=t.content.querySelector('#macro-editorial');
            const m=macroPilotEvaluate(c),b=bankMacroEvaluate(c,m.asOf),q=coh10Country(c,m,b);
            out[c]={title:hero?.querySelector('.mv02-title')?.textContent,automatic:hero?.querySelector('.mv03-date')?.textContent?.includes('Calcolo automatico'),regime:q.regime,aligned:hero?.querySelector('.mv02-copy')?.textContent?.includes(q.regime),watch:hero?.querySelectorAll('.mv02-watch article')?.length,hold:q.hold,copy:hero?.querySelector('.mv02-copy')?.textContent,stamp:hero?.querySelector('.mv03-date')?.textContent};
          }
          return out;
        }""")
        need(set(macro)==set(G8),"macro inventory")
        if edition:
            current=edition.get("current_macro",{}).get("countries") if not edition["archive_match"] else None
            expected=current or edition["scope"]
            label="Lettura condizionata ai dati dell’archivio" if current else "Analisi del "
            need(all(x["title"]==expected[c]["title"] and expected[c]["macro"] in x["copy"] and expected[c]["policy"] in x["copy"] and x["watch"]==3 and label in x["stamp"] for c,x in macro.items()),"macro exact dated narrative and watch alignment")
        else:
            need(all(x["automatic"] and x["aligned"] and x["watch"]==3 for x in macro.values()),"macro model-panel alignment")
        print("G8_MACRO_PANEL_PASS "+json.dumps(macro,ensure_ascii=False,sort_keys=True))
        page.evaluate("navigateSection('desk')")
        # Owner decision 2026-12-31: clean Control Room replaces the legacy
        # front page (Atlas included); country narratives stay validated in
        # the Macro section above. Archive date remains verified: the home
        # data-archive must equal the railfoot checkpoint stamp.
        home=page.locator("#fxq-control-home")
        need(home.count()==1 and home.is_visible(),"clean control home")
        archive_iso=home.get_attribute("data-archive") or ""
        need(len(archive_iso)==10 and archive_iso[4]=="-" and archive_iso[7]=="-" and archive_iso<="-".join(reversed(stamp.split("/"))),"control home fixing date coherent with checkpoint stamp")
        need("/".join(reversed(archive_iso.split("-"))) in home.inner_text(),"control home fixing date declared in page")
        if edition:
            need(home.get_attribute("data-edition")==edition["as_of"],"control home edition date")
            need(edition["scope"]["control"]["title"] in home.inner_text(),"control home signed edition title")
        need(page.locator(".c3-detail").count()==0,"legacy atlas removed from desk")
        need("Atlante macro" not in page.locator("#page").inner_text(),"legacy atlas text removed")
        need(page.get_by_text("Archivio verificato \u00b7 "+stamp,exact=True).count()==1,"desk archive checkpoint note")
        print("CONTROL_HOME_PASS archive="+stamp)
        page.evaluate("navigateSection('forex')")
        # Observed price strength is independent of the model/vintage gate.
        price=page.evaluate("""() => {
          const element=fxqPriceStrengthV1(), asOf=calendarToday(),w=cr04FxWindows(asOf),d=w?.daily;
          const rows=[...element.querySelectorAll('[data-price-currency]')].map(e=>({c:e.dataset.priceCurrency,v:Number(e.dataset.priceReturn)}));
          const last=d&&D.prices.find(x=>x.Date===d.last),first=d&&D.prices.find(x=>x.Date===d.first);
          const expected=d?currencies.map(c=>({c,v:currencies.filter(k=>k!==c).reduce((a,k)=>a+100*Math.log((last[k]/last[c])/(first[k]/first[c])),0)/7})):null;
          const future=fxqPriceStrengthV1('2099-01-01');
          return {present:!!element,rows,expected,last:d?.last||null,shown:element.dataset.fixing||null,old:null,
                  hold:!fv12Review().ok, archive:!document.querySelector('#fx-price-strength-v1')&&!document.querySelector('.fx29-archived'),staleRows:future.querySelectorAll('[data-price-currency]').length,staleCopy:future.textContent};
        }""")
        need(price["present"] and price["staleRows"]==0 and "non disponibile" in price["staleCopy"],"price strength stale guard")
        if price["last"]:
            need(price["shown"]==price["last"] and len(price["rows"])==8 and {r["c"] for r in price["rows"]}==set(G8),"price strength inventory and fixing date")
            expected={r["c"]:r["v"] for r in price["expected"]}
            need(all(abs(r["v"]-expected[r["c"]])<1e-10 for r in price["rows"]),"independent price strength calculation")
            need(abs(sum(r["v"] for r in price["rows"]))<1e-10 and all(a["v"]>=b["v"] for a,b in zip(price["rows"],price["rows"][1:])),"price strength zero sum and order")
        else:
            need(not price["rows"] and price["shown"] is None,"no stale price values rendered as current")
        need(price["archive"],"legacy forex overview replaced, not rendered")
        print("G8_PRICE_STRENGTH_PASS "+json.dumps(price,ensure_ascii=False))
        home=page.evaluate("""() => {
          const el=document.querySelector('#fxq-forex-home');
          if(!el)return {present:false};
          const data=fxqHomeSeriesV1(),end=data.rows.length-1;
          const score={};FXQ_HOME_CURR.forEach(c=>score[c]=fxqHomeScoreV1(data.series,c,end));
          const expected=[...FXQ_HOME_CURR].sort((a,b)=>score[b]-score[a]);
          const rank=[...el.querySelectorAll('[data-fh-rank]')].map(e=>e.dataset.fhRank);
          const pairs=[...el.querySelectorAll('[data-fh-pair]')].map(e=>e.dataset.fhPair);
          const wins=[...el.querySelectorAll('[data-fh-win]')].map(e=>Number(e.dataset.fhWin));
          const charts=[...el.querySelectorAll('[data-fh-chart]')].map(e=>Number(e.dataset.fhChart));
          const first=el.querySelector('h2')?.textContent||'';
          const beforeLegacy=!document.querySelector('#fx-price-strength-v1')&&!document.querySelector('.fxq-editorial-pairs');
          return {present:true,fixing:el.dataset.fixing,last:data.dates.at(-1),rows:data.rows.length,rank,expected,pairs,wins,charts,first,beforeLegacy:!!beforeLegacy,
                  watch:el.textContent.includes('Cosa guardo domani'),visible:!!el.offsetParent};
        }""")
        need(home["present"] and home["visible"] and home["beforeLegacy"],"forex home replaces legacy overview")
        need(home["fixing"]==home["last"] and home["rows"]>365,"forex home fixing date and history depth")
        need(home["rank"]==home["expected"] and len(home["rank"])==8,"forex home temporal ranking recomputed")
        need(len(home["pairs"])==28 and len(set(home["pairs"]))==28,"forex home 28 pairs")
        need(len(home["wins"])==7 and set([260,132,66,22,6,2]).issubset(set(home["wins"])) and home["charts"]==home["wins"],"forex home selectable windows")
        need(bool(home["first"]) and home["watch"],"forex home narrative and watch line")
        print("FX_FOREX_HOME_PASS "+json.dumps(home,ensure_ascii=False))
        credit=page.evaluate("""() => {
          const p=D.fxResearchInputs.reviewedCredit;
          if(!p)return null;
          const before=JSON.stringify(D.macro),config=JSON.stringify(macroPilotConfig),roles=JSON.stringify(macroPilotContextRoles);
          const date=p.reviewed_as_of, m=Object.fromEntries(['EUR','CAD'].map(c=>[c,fx31CreditMacro(c,date)]));
          const subset=fx30Subset(date);
          const c=Object.fromEntries(['EUR','CAD'].map(c=>[c,{available:!!m[c],areas:m[c]?.areas?.filter(z=>z.area!=='Inflazione').map(z=>z.score),last:p[c].map(r=>r.last_date),count:p[c].map(r=>r.observation_count)}]));
          const row=p.CAD[1],saved=row.values[0];row.values[0]=saved+1;
          const tamper=fx31CreditMacro('CAD',date)===null;row.values[0]=saved;
          return {c,review:date,subset:{ok:subset.ok,universe:subset.universe,excluded:subset.excluded,full:subset.full},tamper,
                  expired:!fxqCreditReviewAvailableV1('2099-01-01'),same:before===JSON.stringify(D.macro)&&config===JSON.stringify(macroPilotConfig)&&roles===JSON.stringify(macroPilotContextRoles),full:fv12Review(date).ok,
                  fixture:D.fxResearchInputs.status};
        }""")
        if credit:
            need(credit["tamper"] and credit["expired"] and credit["same"] and credit["fixture"]=="BASELINE_FIXTURE_ONLY","reviewed credit guard and isolation")
            need(all(v["available"] for v in credit["c"].values()),"reviewed credit calculation")
            need(not credit["full"] and not credit["subset"]["full"] and "CHF" not in credit["subset"]["universe"],"no partial G8 promotion")
            print("FX_REVIEWED_CREDIT_PASS "+json.dumps(credit,ensure_ascii=False))
        chf=page.evaluate("""() => {
          const asOf='2026-12-20',before=JSON.stringify(D.macro),holds=JSON.stringify(m18SeasonalityHold),config=JSON.stringify(macroPilotConfig);
          const m=macroPilotEvaluate('CHF',asOf),old=macroPilotEvaluate('CHF','2026-12-08');
          const certs=Object.values(fxqCHFSeasonalV1);
          // Check exact reviewed vintages only; a different vintage must remain subject to normal admission.
          const matches=certs.every(z=>{const s=D.macro.CHF.find(x=>x.label===z.label);return s&&s.dates.length===z.count&&fx31Fingerprint(s)===z.fp;});
          const restored=m.areas.flatMap(a=>a.rows).filter(x=>x.sourceReview).map(r=>({label:r.label,ok:r.ok,reason:r.reason}));
          const row=D.macro.CHF.find(x=>x.source_series_id==='CH_EMPLOYMENT_history_value'),v=row.values[0];row.values[0]=v+1;
          const tamper=!macroPilotEvaluate('CHF',asOf).areas.flatMap(a=>a.rows).some(r=>r.label==='Occupazione'&&r.sourceReview);row.values[0]=v;
          return {matches,restored,areas:m.areas.map(a=>[a.area,a.score,a.active,a.total]),old:old.areas.flatMap(a=>a.rows).filter(x=>x.sourceReview).length,tamper,
            same:before===JSON.stringify(D.macro)&&holds===JSON.stringify(m18SeasonalityHold)&&config===JSON.stringify(macroPilotConfig),full:fv12Review(asOf).ok,score:m.score,excluded:fx30Subset(asOf).excluded.CHF};
        }""")
        need(chf["old"]==0 and chf["tamper"] and chf["same"],"Swiss reviewed series guarded and isolated")
        if chf["matches"]:
            need(len(chf["restored"])==3 and all(r["ok"] for r in chf["restored"]),"Swiss three official SA series admitted")
            need(all(a[1] is not None for a in chf["areas"] if a[0] in ("Attività","Lavoro")),"Swiss activity and employment area restoration")
            need(chf["score"] is None and not chf["full"] and chf["excluded"],"Swiss incomplete full model not promoted")
        print("CHF_SA_REVIEW_PASS "+json.dumps(chf,ensure_ascii=False))
        fx=page.evaluate("""() => {
          const book=fxCurrentCountryBook(),pairs=Object.keys(D.fx.pairs),asOf=calendarToday();
          const rows=pairs.map(p=>{
            const q=fxCurrentPairEvidence(p,book),x=fx11Assess(q,asOf);
            const expected=Number.isFinite(book[q.a].score)&&Number.isFinite(book[q.b].score)?book[q.a].score-book[q.b].score:null;
            return {pair:p,gap:q.gap,expected,consistent:q.gap===expected,side:q.side,fav:q.fav,market:x.evidence,validMarket:!!x.validMarket,stale:!!q.w.stale,last:q.w.last?.[0]||null};
          });
          return {rows,rank:Object.values(book).map(q=>({c:q.c,score:q.score,valid:q.valid,total:q.total})),researchReady:!!fv12Review(asOf).ok,researchBlock:fv12Review(asOf).reason||null,marketDates:pairs.map(p=>{const q=fxCurrentPairEvidence(p,book);return {p,fixing:q.m.last?.[0]||null,common:q.w.last?.[0]||null}}),asOf};
        }""")
        need(len(fx["rows"])==28 and len({x["pair"] for x in fx["rows"]})==28,"28 pair inventory")
        need(len(fx["rank"])==8 and all(x["consistent"] for x in fx["rows"]),"shared macro score alignment")
        need(all(x["fav"] is None for x in fx["rows"] if x["gap"] is None),"missing macro not a direction")
        print("G8_FX_EXISTING_MODEL_AUDIT "+json.dumps(fx,ensure_ascii=False,sort_keys=True))
        if edition:
            current_fx=bool(edition.get("current_macro") and not (edition["archive_match"] and edition["pricing_archive_match"] and edition["curve_archive_match"] and edition["cot_archive_match"]))
            need(bool(page.evaluate("fxqCurrentFXDateV1()"))==current_fx,"FX mode follows verified dependencies")
            if current_fx:
                if not page.evaluate("fv12Review().ok"):
                    need(page.locator("#fxq-forex-home [data-fh-pair]").count()==28,"current FX home pair inventory")
                    need(page.locator(".fxq-editorial-pairs").count()==0,"legacy FX table replaced")
                page.evaluate("()=>{state.pair='EURUSD';fv01UI.view='pair';navigateSection('forex')}")
                expected=page.evaluate("""()=>{const p='EURUSD',q=fxCurrentPairEvidence(p,fxCurrentCountryBook()),x=fx11Assess(q,calendarToday()),r=fv12Review(),v=fv13Review(),ready=r.ok&&v.ok,z=ready?v.rows.find(z=>z.p===p):null;return fxqEditorialPriorPairReadV1(q,x,{ok:ready&&!!z,z},fx26Bilateral(p));}""")
                hero=page.locator("#fx-current-judgment,.fv17-hold").first
                need(all(expected[k] in hero.inner_text() for k in ["macro","policy","market","price","cot","forward","watch"]),"current FX detail narrative exact match")
                need("/".join(reversed(edition["current_macro"]["as_of"].split("-"))) in hero.locator(".fxq-edition-stamp").inner_text(),"FX detail checkpoint date")
                page.evaluate("()=>{fv01UI.view='overview';navigateSection('forex')}")
        page.evaluate("navigateSection('liquidity')")
        liq=page.evaluate("""() => {
          const out={};
          for(const c of currencies){
            state.ccy=c;lrSelection.area='system';
            const t=document.createElement('template');t.innerHTML=section('liquidity');
            const hero=t.content.querySelector('.desk-call');
            const rows=['system','economy','risk'].flatMap(a=>lrRows(c,a));
            const chosen=[lrRows(c,'system')[0],lrRows(c,'economy')[0]].filter(Boolean);
            const read=typeof fxqCurrentLiquidityDateV1==='function'&&fxqCurrentLiquidityDateV1(c,'system')?fxqLiqReadV1(c,'system',calendarToday()):null;
            out[c]={activeRenderer:liquidityDesk===lrDesk,aligned:chosen.every(r=>hero?.textContent?.includes(lrText(r))),obs:rows.map(r=>({key:r.key,to:lrPoints(r.item).at(-1)?.[0],delta:lrDelta(r),unit:lrMeasure(r)})),noCausalClaim:hero?.textContent?.includes('non basta per concludere'),copy:hero?.textContent,currentParts:read?.parts,currentWatch:read?.watch};
          }return out;
        }""")
        need(set(liq)==set(G8) and all(x["activeRenderer"] for x in liq.values()),"active liquidity data renderer")
        if edition and edition.get("current_macro") and not edition["archive_match"]:
            need(all(x.get("currentParts") and all(p in x["copy"] for p in x["currentParts"]) and x["currentWatch"] in x["copy"] for x in liq.values()),"current liquidity narrative exact match")
        elif edition:
            need(all(edition["liquidity"][c]["system"] in x["copy"] for c,x in liq.items()),"approved liquidity narrative")
        else:
            need(all(x["aligned"] and x["noCausalClaim"] for x in liq.values()),"active liquidity narrative alignment: "+json.dumps(liq))
        print("G8_LIQUIDITY_PANEL_PASS "+json.dumps(liq,ensure_ascii=False,sort_keys=True))
        if edition:
            page.evaluate("()=>{caView='overview';navigateSection('cross')}")
            cross_read=page.evaluate("fxqCrossOverviewV1(calendarToday())")
            hero=page.locator(".desk-call").first
            need(cross_read["body"] in hero.inner_text() and cross_read["watch"] in hero.inner_text(),"active cross-asset narrative")
            current_cross=bool(edition.get("current_macro") and not (edition["archive_match"] and edition["curve_archive_match"]))
            need(bool(page.evaluate("fxqCurrentCrossDateV1()"))==current_cross,"cross mode follows verified dependencies")
            if current_cross:
                need("Lettura condizionata" in hero.inner_text(),"conditional cross archive label")
                page.evaluate("()=>{caView='credit';navigateSection('cross')}")
                expected=page.evaluate("fxqCurrentCrossTabReadV1(['IG_OAS','HY_OAS'],fxqCurrentCrossDateV1())")
                need(expected in page.locator("#page").inner_text(),"cross credit dated reading")
                page.evaluate("()=>{caView='credit';navigateSection('cross')}")
                expected=page.evaluate("fxqCurrentCrossFXReadV1(fxqCurrentCrossDateV1())")
                need(expected in page.locator("#page").inner_text(),"cross FX dated reading")
            page.evaluate("navigateSection('research')")
            if current_fx:
                need("Lettura condizionata" in page.locator(".desk-call").first.inner_text() and "non un notiziario live" in page.locator(".desk-call").first.inner_text(),"current research summary is not a report publication")
            else:
                need(edition["research"]["body"] in page.locator(".desk-call").first.inner_text(),"approved research summary")
        page.evaluate("navigateSection('cot')")
        cot=page.evaluate("""() => {
          const out={};
          for(const c of currencies){
            state.cotCurrency=c;
            const h=cotArchive[c],r=cotArchiveReading(c),m=r.m;
            const t=document.createElement('template');t.innerHTML=section('cot');
            const hero=t.content.querySelector('.cot-story');
            out[c]={date:m.date,net:m.net,weekly:m.weekly,percentile:m.p,z:m.z,history:h.dates.length,accounting:m.net===h.long.at(-1)-h.short.at(-1)&&m.weekly===r.long-r.short,archiveMatch:D.cot.currencies[c].net===m.net&&D.cot.currencies[c].date===m.date,hasSource:hero?.textContent?.includes('Non-commercial'),copy:hero?.textContent,freshness:cotFreshness(m),previous:h.dates.at(-2),dateStamp:hero?.querySelector('.fxq-edition-stamp')?.textContent,read:typeof fxqCotReadV1==='function'?fxqCotReadV1(c,r,h,referencePair[c],D.dxy?.history):null};
          }return out;
        }""")
        need(set(cot)==set(G8),"COT inventory")
        need(all(x["accounting"] and x["history"]>=104 and 0<=x["percentile"]<=100 for x in cot.values()),"COT history accounting: "+json.dumps(cot))
        if edition:
            for c,x in cot.items():
                previous="/".join(reversed(x["previous"].split("-")))
                latest="/".join(reversed(x["date"].split("-")))
                need(previous in x["dateStamp"] and latest in x["dateStamp"],"COT exact comparison dates "+c)
                import datetime as dt
                gap=(dt.date.fromisoformat(x["date"])-dt.date.fromisoformat(x["previous"])).days
                need(("Intervallo non settimanale" in x["dateStamp"]) == (not 6<=gap<=8),"COT interval classification "+c)
                if edition["cot_archive_match"] and x["date"]==edition["cot_date"]:
                    need(edition["cot"][c]["body"] in x["copy"] and "Edizione del desk" in x["dateStamp"],"approved COT narrative "+c)
                else:
                    need("Lettura condizionata" in x["dateStamp"] and all(p in x["copy"] for p in x["read"]["parts"]),"COT current reconciled reading "+c)
        else:
            need(all(x["hasSource"] for x in cot.values()),"COT category source")
        need(all(x["archiveMatch"] for x in cot.values()),"COT archive snapshot mismatch: "+json.dumps(cot))
        print("G8_COT_PANEL_PASS "+json.dumps(cot,ensure_ascii=False,sort_keys=True))
        page.evaluate("navigateSection('desk')")
        brief=page.evaluate("""() => {
          const q=deskCurrentBrief(),t=document.createElement('template');t.innerHTML=deskBriefing();
          return {cards:t.content.querySelectorAll('.desk-brief-grid article').length,asOf:q.asOf,fxDate:q.fxDate,fxOK:q.fxOK,riskOK:q.riskOK,nonLive:t.content.textContent.includes('non un notiziario live')};
        }""")
        need(brief["cards"]==5 and brief["nonLive"],"briefing dynamic cards")
        print("DESK_BRIEF_DYNAMIC_PASS "+json.dumps(brief,ensure_ascii=False))
        need(page.get_by_text("Archivio verificato · "+stamp,exact=True).count()==1,"checkpoint note persists after navigation")
        need(not any("api.github.com/repos/robybizkit77-blip/global-macro-fx-quant/" in x or "raw.githubusercontent.com/robybizkit77-blip/global-macro-fx-quant/" in x for x in blocked),"redundant upstream browser request")
        print("CANONICAL_ARCHIVE_DELIVERY_PASS "+stamp+"; zero legacy upstream requests")
        browser.close()
    need(not errors,"uncaught browser errors: "+str(errors[:4]))
    print("G8_PRICING_BROWSER_PASS "+json.dumps({"countries":len(results),"global_navigation":True,"fx_navigation":True,"headings":results,"uncaught_errors":len(errors),"external_requests_blocked":len(blocked),"live_network_tested":False},ensure_ascii=False))
def main():
    p=argparse.ArgumentParser();p.add_argument("--html",type=Path,required=True);a=p.parse_args();check(a.html)
if __name__=="__main__":main()

