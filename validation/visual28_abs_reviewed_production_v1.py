"""Narrow one-edition ABS promotion; not a general revision waiver.
Pins from the original-workbook replay of run 48415188332.
Current-vintage data, not PIT data.
"""
import copy,hashlib,json
from urllib.parse import urlsplit
PINS={
    (79,"A2304151T"): ("5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c","dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043",22,"2026-09"),
    (80,"A2304157F"): ("5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c","dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043",23,"2026-09"),
    (81,"A2304183K"): ("5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c","dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043",52,"2026-09"),
    (82,"A2304187V"): ("5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c","dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043",37,"2026-09"),
    (83,"A2303944X"): ("5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c","dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043",87,"2026-09"),
    (41,"A2718577A"): ("4a55f3d60a43e3e976f4eb339137755bdc02e3ca4283db81762f1be1ec0760b4","b791b337b61260973efc56e57564fbf33d932b6170396d127cddc8c39382c324",130,"2026-10"),
    (42,"A2718603V"): ("4a55f3d60a43e3e976f4eb339137755bdc02e3ca4283db81762f1be1ec0760b4","b791b337b61260973efc56e57564fbf33d932b6170396d127cddc8c39382c324",171,"2026-10"),
    (43,"A2718594C"): ("4a55f3d60a43e3e976f4eb339137755bdc02e3ca4283db81762f1be1ec0760b4","b791b337b61260973efc56e57564fbf33d932b6170396d127cddc8c39382c324",171,"2026-10"),
    (78,"A2302939L"): ("98c1561f5640195b962b56e86898ae61dd017df56f3fefff937c571b2cb60ba5","73abd01719876b09e7201e8c5360925a8afd82dac812fb6e79ec5694d3a83ee9",268,"2026-09"),
    (134,"A2716040R"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",45,"2026-09"),
    (135,"A2716043W"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",38,"2026-09"),
    (136,"A2716046C"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",30,"2026-09"),
    (137,"A2716055F"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",45,"2026-09"),
    (138,"A2716059R"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",42,"2026-09"),
    (139,"A2716060X"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",33,"2026-09"),
    (140,"A2716061A"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",26,"2026-09"),
    (141,"A2716062C"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",27,"2026-09"),
    (142,"A2716063F"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",26,"2026-09"),
    (143,"A2716068T"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",35,"2026-09"),
    (144,"A2716069V"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",100,"2026-09"),
    (145,"A2716070C"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",41,"2026-09"),
    (146,"A2716071F"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",31,"2026-09"),
    (147,"A2716072J"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",24,"2026-09"),
    (148,"A2716073K"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",10,"2026-09"),
    (149,"A2716074L"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",15,"2026-09"),
    (150,"A2716075R"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",97,"2026-09"),
    (151,"A2716076T"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",36,"2026-09"),
    (152,"A2716077V"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",36,"2026-09"),
    (153,"A3605670A"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",36,"2026-09"),
    (154,"A3605672F"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",38,"2026-09"),
    (155,"A83722606A"): ("50beff5c0e22d1c8d66fd1f4dff35ee7183feacc94497afe9f8ffa1899f716c4","90c0808036c94758551d85b2abc554a1a70065dd64ff9c8f135cf8b05ed163ac",45,"2026-09"),
    (160,"A2298672A"): ("3ecae81512da766e4139c4e2ec9434d07061bb2801b53ad02b130601b90abf7f","f10d6d8bcf597daadf4c49ba96b07f9ffecb68a6fdbbf5b0baaf9eba687fb842",79,"2026-09"),
    (86,"DERIVED_A2304081W_YoY"): ("5f7808a2363b9b1743abc6d557933c79c2474302cef0defdc4c9cf25f5daf47c","dcb09dee6670745def73299a8782e1e560fdc844615a7418dc46e79de6eda043",264,"2026-09"),
    (87,"DERIVED_A2302939L_YoY"): ("98c1561f5640195b962b56e86898ae61dd017df56f3fefff937c571b2cb60ba5","73abd01719876b09e7201e8c5360925a8afd82dac812fb6e79ec5694d3a83ee9",264,"2026-09"),
}
def history_sha(row):
    return hashlib.sha256(json.dumps([row["dates"],row["values"]],separators=(",",":"),allow_nan=False).encode()).hexdigest()
def promote(c,i,old,new,receipt,linked):
    pin=PINS.get((i,old.get("source_series_id"))) if c=="AUD" else None
    if not pin or (c,i) in linked or old.get("context_only") is not True or old.get("latest_only"):return None
    if (old.get("staging_update_receipt") or {}).get("retained_previous_vintage"):return None
    r=new.get("staging_update_receipt") or {}
    hits=[x for x in receipt.get("revision_batch",[]) if x.get("currency")==c and x.get("site_index")==i]
    if len(hits)!=1 or hits[0]!=r:return None
    old_hash,new_hash,changed,last_date=pin
    if (r.get("status"),r.get("source_series_id"),r.get("original_source_sha256"),r.get("current_source_sha256"),r.get("revised"),r.get("last_date"),r.get("added"),r.get("first_release_PIT_certified"))!=("REVISION_VINTAGE_TESTED",old.get("source_series_id"),old_hash,new_hash,changed,last_date,1,False):return None
    if r.get("original_history_sha256")!=history_sha(old) or r.get("revised_history_sha256")!=history_sha(new):return None
    u=urlsplit(r.get("current_source_url",""))
    if u.scheme!="https" or u.hostname!="www.abs.gov.au":return None
    n=len(old["dates"])
    if n<20 or new["dates"][:n]!=old["dates"] or len(new["dates"])!=n+1 or len(new["values"])!=n+1 or new["last_date"]!=last_date or new["dates"][-1]<=old["dates"][-1]:return None
    differences=[(d,a,b) for d,a,b in zip(old["dates"],old["values"],new["values"]) if a!=b]
    if len(differences)!=changed:return None
    out=copy.deepcopy(new)
    out["staging_update_receipt"]["retained_previous_vintage"]={"dates":list(old["dates"]),"values":list(old["values"]),"history_sha256":history_sha(old),"source_sha256":old_hash,"reviewed_run":48415188332}
    return out
