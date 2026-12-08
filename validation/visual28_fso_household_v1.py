"""Inspect official annual household-account publication lineage without admitting static archives."""
import re
from collections import Counter
from urllib.parse import urljoin
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage,official
from validation.visual28_swiss_derived_v1 import fso
def review(data,cutoff):
    rows=fso(data,cutoff);url="https://statistik.admin.ch/en/asset/36813567"
    try:
        raw,h=get(url);parser=AssetPage();parser.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(parser.words).split())
        links=[{"url":urljoin(url,u),"label":label} for u,label in parser.links if u and official(urljoin(url,u))]
        # Record publication title, time metadata, dataset identifiers and possible
        # successor/release collection links. Do not equate archive presence with freshness.
        evidence={"page":url,"sha256":h,"body":body[:9000],"links":links[:120],"machine_readable_metadata":[x[:2500] for x in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',raw.decode("utf-8-sig"),re.S)[:4]],"asset_links":[x for x in links if re.search(r"/asset/\d+|/assets/\d+/master",x["url"])]}
    except Exception as e:evidence={"status":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]}
    need(len(rows)==11,"household account inventory")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"release_discovery":evidence}
