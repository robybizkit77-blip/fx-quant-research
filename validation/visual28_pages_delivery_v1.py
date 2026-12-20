"""Read-only final delivery check: HTTP 200 is not proof of correct content."""
import argparse,hashlib,json,re,time,urllib.request
URL="https://robybizkit77-blip.github.io/fx-quant-research/"
LIMIT=40_000_000

def verify(expected,attempts=12,delay=5,open_url=urllib.request.urlopen,sleep=time.sleep):
    if not re.fullmatch(r"[a-f0-9]{64}",expected):raise ValueError("Invalid expected SHA256")
    last=None
    for i in range(attempts):
        url=URL+"?verify="+expected[:16]+"-"+str(i)
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"FXQ delivery verification","Cache-Control":"no-cache"})
            with open_url(req,timeout=20) as r:
                if r.status!=200 or r.geturl()!=url:raise ValueError("Unexpected Pages HTTP response")
                raw=r.read(LIMIT+1)
            if not 0<len(raw)<=LIMIT:raise ValueError("Unexpected Pages size")
            actual=hashlib.sha256(raw).hexdigest()
            if actual==expected:return {"status":"PUBLIC_BYTES_VERIFIED","sha256":actual,"bytes":len(raw),"attempt":i+1}
            last="HASH_MISMATCH "+actual
        except Exception as e:last=str(e)
        if i+1<attempts:sleep(delay)
    raise RuntimeError("Pages delivery not verified: "+str(last))

def main():
    p=argparse.ArgumentParser();p.add_argument("--expected-sha",required=True);a=p.parse_args()
    print(json.dumps(verify(a.expected_sha)))
if __name__=="__main__":main()
