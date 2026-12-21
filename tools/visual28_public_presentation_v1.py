"""Presentation-only terminology and period labels. No changes to series."""
def integrate_public_presentation(out):
    s=out.decode('utf-8')
    def patch(a,b):
        nonlocal s
        if s.count(a)!=1:
            raise ValueError('Public presentation anchor missing: '+a[:120])
        s=s.replace(a,b,1)
    patch("const esc=s=>String(s??'—').replace",r"""const fxqPublicTextV1=s=>String(s??'—')
.replace(/Motore FX Quant \(fonte primaria non esposta\)/gi,'Fonte primaria non documentata')
.replace(/\s*[·;]\s*motore FX Quant\b/gi,'')
.replace(/\bdal motore(?: FX Quant| MACRO_SERIES\.json)?\b/gi,'dall’archivio dati')
.replace(/\bdel motore(?: FX Quant)?\b/gi,'dell’archivio dati')
.replace(/\bcon il motore\b/gi,'con l’archivio dati')
.replace(/\bnel motore\b/gi,'nell’archivio dati')
.replace(/\bmotore FX Quant\b/gi,'archivio FX Quant');
const fxqPublicPeriodV1=(v,f)=>{
 const m=/^(\d{4})-(\d{2})(?:-\d{2})?$/.exec(v??'');
 if(!m)return day(v);
 const frequency=String(f??'').toLowerCase();
 if(/quarter|trimestr/.test(frequency))return 'T'+(Math.floor((Number(m[2])-1)/3)+1)+' '+m[1];
 if(/month|mensil/.test(frequency))return m[2]+'/'+m[1];
 return day(v);
};
const esc=s=>fxqPublicTextV1(s).replace""")
    patch("Ultimo prezzo dell’analisi: '+day(fx29Archive.p1)+' · confronto rendimenti G8: '+day(fx29Archive.rd)",
          "Classifica storica del '+day(fx29Archive.asOf)+' · fixing '+day(fx29Archive.p1)+' · rendimenti comuni G8 '+day(fx29Archive.rd)")
    patch("esc(day(s.last_date||book.raw.at(-1)?.[0]))","esc(fxqPublicPeriodV1(s.last_date||book.raw.at(-1)?.[0],s.frequency||e.freq))")
    patch("esc(day(last?.[0]))+(gap?","esc(fxqPublicPeriodV1(last?.[0],s.frequency||e.freq))+(gap?")
    return s.encode('utf-8')
