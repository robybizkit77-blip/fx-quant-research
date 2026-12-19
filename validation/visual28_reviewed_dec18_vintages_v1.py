"""Individually reviewed publisher vintages, pinned to Dec 18 evidence.
Existing providers retain their identity and chronology checks. A newer
download may extend a reviewed numerical prefix, never alter it silently.
"""
import copy,re,json
from validation.visual28_continuity_v1 import need
from validation.visual28_eurostat_full_revision_v1 import fingerprint

PINS=json.loads("{\"fred_residual_us:19\":{\"old\":\"0ef6da54eb780aac909ada166872b142d15c3ce686fab8391607e46c3cfb00f3\",\"current\":\"9c25af301b472467085d83f008209b0cc7cf14187e2e02a3f30bbfa43998775f\",\"revised\":1,\"added\":1,\"through\":\"2026-12-12\",\"old_last\":\"2026-12-05\",\"digests\":{\"source_sha256\":\"453332d7b4e46a455b7f5144d39b1e033eb47425f144e4414ea158a3efdecf5a\",\"table_sha256\":\"d7dbefe8c9d4eb82456882c432a7f6c11e6eebcf7b548cfbf9011fb0b851ed78\"}},\"abs_exact_residual:6\":{\"old\":\"a8e57e47e1cce2638f114bfd78e8eb6112b613c7c3585597abf27cd2142f7c6e\",\"current\":\"d367eed62cba94e9cd1c3f55d13b8d0aee431909d141f09f1363223dae3c3f38\",\"revised\":584,\"added\":1,\"through\":\"2026-11\",\"old_last\":\"2026-10\",\"digests\":{\"page_sha\":\"d93d315bafe465cefb4fee55e9bcdb4d010fc03391aa8707ce2c744690b6e425\",\"sha\":\"f0885587b20e6193cec778e6193ba46d343fcc34c9176a7649d7ddd273e3098c\"}},\"abs_exact_residual:7\":{\"old\":\"281517e652bfd815c931834a540f39e4b8227198909c2d245fec5a38c25b4a01\",\"current\":\"a3650a7f8fa6f5e56ca1381252cb943c66018c230c3222317b00c7da47be32e0\",\"revised\":585,\"added\":1,\"through\":\"2026-11\",\"old_last\":\"2026-10\",\"digests\":{\"page_sha\":\"d93d315bafe465cefb4fee55e9bcdb4d010fc03391aa8707ce2c744690b6e425\",\"sha\":\"f0885587b20e6193cec778e6193ba46d343fcc34c9176a7649d7ddd273e3098c\"}},\"eurostat_core_residual:30\":{\"old\":\"4f27462f9481c17b22ee7b3592015d651b20b5d3fdf43ff333996257726b041e\",\"current\":\"d2fcb82c0e4dd6dcfd8a8808884b3baf3aeb974def1bf48ef5bbae1995f41084\",\"revised\":11,\"added\":1,\"through\":\"2026-10\",\"old_last\":\"2026-09\",\"digests\":{\"tsv\":\"0e6e17ffbb96cf3982d28ffa03aec25f95ec4da39d601d9057303c952143682e\",\"json\":\"4231f657938936dd38aa5b5d22d98d7a6a9eb8e5b62e79e2aa8699f5fdcb5b19\"}},\"boc_boj_exact_residual:14\":{\"old\":\"b67b4cef0b5152dbd198c1cad12e9fa5d75088f3ef771047ffb9bf79869c2b75\",\"current\":\"a555fc407490966334bca933164b8966ac08a21df65d163dbe18e4c709641413\",\"revised\":15,\"added\":1,\"through\":\"2026-10\",\"old_last\":\"2026-09\",\"digests\":{\"sha\":\"04a289860d87cbe0dbe09285e41e7f5ae8e2c306db89b7db2ce4b4d36a3475c8\"}},\"statsnz_gdp:0\":{\"old\":\"90952d35e5f3861163e17147d5756a6760b9a37d62000d03aeab240278e44837\",\"current\":\"4b323bbe0bd85d0e87f16a5ae47e8996fee562b058ac42d8f9fd4c851540a8c0\",\"revised\":30,\"added\":1,\"through\":\"2026-Q3\",\"old_last\":\"2026-Q2\",\"digests\":{\"sha\":\"3c927b6a5f7ed339a2b0a4d72b75d17fa9802b14cfb36a9dc441148eb392db1b\"}},\"ecb_financial_reviewed:15\":{\"old\":\"2e74a0b482803121a9291d88a7b46ff6362d699dee69ed078fb4e182498b7417\",\"current\":\"c1007cbe157324cf9929157d8b5c6ffff6df0f21efd2af71c9fddf46fc48c814\",\"revised\":12,\"added\":4,\"through\":\"2026-12-17\",\"old_last\":\"2026-12-11\",\"digests\":{\"sha\":\"7e0b9c97f4135e777c3de63287fd81e0d296ffb643b53dc226801264d2b965dd\"}},\"ecb_financial_reviewed:16\":{\"old\":\"87c16bdeb1acba0091710e99316345ade3784ba3bf99b11864253dc3368072e6\",\"current\":\"d1bf77bb4e4da091cd1831c1fda941f4d265edd76f96f7238b827889e3be795b\",\"revised\":1,\"added\":2,\"through\":\"2026-12-17\",\"old_last\":\"2026-12-15\",\"digests\":{\"sha\":\"b2c50eadd3e853c97c15bc172df7acd31f794f31c554edb8cb117a3929855de7\"}},\"ca_labour_final:1\":{\"old\":\"af4d33ae0dab5cf1d2fd79a339b4a785bb26e97b0d587974cfdb21879b4bae2f\",\"current\":\"d00b08356e4802b5db8457a41bc13c27b5e9b95b1636ef78c4305522f5ab4900\",\"revised\":3,\"added\":1,\"through\":\"2026-10\",\"old_last\":\"2026-09\",\"digests\":{\"meta_sha\":\"6a147fc7053b513884f121dabe81250ae56dd4060ef0a2fabbafeaa6409a4a84\",\"sha\":\"947658704ac7efa984f4e92c93a05e6d1b53f5b29d7fb0b60029b4122252a173\"}}}")
REVIEW_RUN=50538870525

def approved(key,old,source,digests,comparison=None):
    pin=PINS[key]
    source={k:q for k,q in source.items() if k>=min(old)}
    prefix={k:q for k,q in source.items() if k<=pin["through"]}
    need(fingerprint(old)==pin["old"] and max(old)==pin["old_last"],"reviewed previous fingerprint")
    need(set(old)<=set(prefix) and set(k for k in prefix if k<=max(old))==set(old),"reviewed complete overlap")
    need(fingerprint(prefix)==pin["current"] and max(prefix)==pin["through"],"reviewed source prefix fingerprint")
    need(sum(old[k]!=(comparison if comparison is not None else prefix)[k] for k in old)==pin["revised"] and len(set(prefix)-set(old))==pin["added"],"reviewed delta count")
    need(set(digests)==set(pin["digests"]) and all(re.fullmatch(r"[a-f0-9]{64}",v) for v in digests.values()),"reviewed source digest contract")
    if max(source)==pin["through"]:
        need(digests==pin["digests"],"reviewed exact source edition")
    return pin

def preserve(s,prior=None):
    return {"reviewed_run":REVIEW_RUN,"first_release_PIT_certified":False,
            "previous_site_history":{k:copy.deepcopy(s[k]) for k in
            ("dates","values","observation_count","last_date","last_value") if k in s},
            "prior_staging_update_receipt":copy.deepcopy(prior if prior is not None else s.get("staging_update_receipt"))}


# The exact official receipts were already verified by PR139. Recover only the
# two still-unapplied vintages, not a general automatic revision fallback.
ARCHIVE_RUN=50321651200
ARCHIVE_ZIP="14e5bad3714c5c5285af9bd5f7da5ed74b511f9f61a9f8f3c88c55dd6d88e2e7"
ARCHIVE_HTML="77706d48a5412fdc2a4559cb769a126a385623f7eefedc437da08a28ed28036b"

def archived_row(kind,index):
    import io,os,zipfile
    from validation.visual28_checkpoint_v1 import acquire,checkpoint
    from validation.visual28_persist_v1 import MAX_ACQUISITION_RECEIPT
    need((kind,index) in (("fred_residual_us_v1",19),("ecb_financial_reviewed_v1",16)),"archive fallback scope")
    raw=acquire(ARCHIVE_RUN,17239545845,ARCHIVE_ZIP,os.environ["GH_TOKEN"],
                "visual28-checkpoint-20261218-50321651200","visual28-verified-shadow-50321651200.zip")
    checkpoint(raw,ARCHIVE_ZIP,ARCHIVE_HTML)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.getinfo("acquisition_evidence/receipt.json")
        need(0<info.file_size<=MAX_ACQUISITION_RECEIPT,"archive evidence size")
        receipt=json.loads(z.read(info))
    evidence=receipt[kind]
    need(evidence["cutoff"]=="2026-12-18","exact archive cutoff")
    row=copy.deepcopy(evidence["rows"][str(index)])
    need(row["status"]=="ACQUIRED","approved archive row unavailable")
    if kind=="fred_residual_us_v1":
        pin=PINS["fred_residual_us:19"]
        need(row["code"]=="ICSA" and row["source_sha256"]==pin["digests"]["source_sha256"] and row["table_sha256"]==pin["digests"]["table_sha256"],"claims source archive pin")
    else:
        pin=PINS["ecb_financial_reviewed:16"]
        need(row["sha"]==pin["digests"]["sha"],"ECB source archive pin")
    row["archived_cutoff"]=evidence["cutoff"]
    row["archived_checkpoint_run"]=ARCHIVE_RUN
    return row
