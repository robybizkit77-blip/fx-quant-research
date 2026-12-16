"""Narrative refinement using only the existing CFTC Legacy archive."""
JS=r"""
function fxqCotReadV1(c,r,h,pair,proxy){
 const m=r.m,v=Number.isFinite,sg=n=>Math.sign(n),fmt=n=>signed(n,0),d=m.weekly,ld=r.long,sd=r.short;
 const count=Math.min(h.dates.length,h.net.length),valid=count>=2&&h.dates.length===h.net.length&&h.long.length===count&&h.short.length===count&&[d,ld,sd,m.net].every(v)&&d===ld-sd&&new Set(h.dates).size===count&&m.net===h.net.at(-1)&&m.net===h.long.at(-1)-h.short.at(-1);
 if(!valid)return {title:'Posizionamento non riconciliato · '+c,parts:['La variazione netta non è riconciliata con le gambe long e short: nessuna interpretazione.'],watch:'Verificare l’archivio CFTC prima di formulare un giudizio.'};
 const level=m.net>0?'net long':m.net<0?'net short':'neutro',title=d>0?'Saldo in aumento':d<0?'Saldo in calo':'Saldo stabile';
 const first='Non-commercial · '+level+' ('+fmt(m.net)+' contratti). Variazione settimanale '+fmt(d)+'. Percentile 104 settimane '+num(m.p,0)+'; Z-score '+(v(m.z)?num(m.z,2):'non disponibile')+'. '+(m.band==='long'?'Fascia storica alta.':m.band==='short'?'Fascia storica bassa.':'Fascia intermedia.')+' Un estremo storico non implica un’inversione.';
 const legs='Long '+fmt(ld)+', short '+fmt(sd)+'. ';
 const both=ld>0&&sd>0?'Aumentano entrambe le gambe.':ld<0&&sd<0?'Si riducono entrambe le gambe.':ld>0&&sd<0?'Aumentano i long e si riducono gli short.':ld<0&&sd>0?'Si riducono i long e aumentano gli short.':'Una o entrambe le gambe restano stabili.';
 const dominant=Math.abs(ld)>Math.abs(sd)?(ld>0?'L’aumento dei long prevale.':'La riduzione dei long prevale, coerente con liquidazioni aggregate.'):Math.abs(sd)>Math.abs(ld)?(sd<0?'La riduzione degli short prevale, coerente con ricoperture aggregate.':'L’aumento degli short prevale.'):'Le due gambe contribuiscono con ampiezza uguale.';
 const flow=legs+both+' '+dominant+' Le variazioni dello stock dei contratti non identificano i flussi lordi dei singoli operatori.';
 const contiguous=n=>count>n&&h.dates.slice(-n-1).every((x,i,a)=>i===0||(Date.parse(x)-Date.parse(a[i-1]))/864e5>=6&&(Date.parse(x)-Date.parse(a[i-1]))/864e5<=8);
 const lastw=contiguous(2)?h.net.at(-2)-h.net.at(-3):null;
 const four=contiguous(4)?h.net.at(-1)-h.net.at(-5):null,old=contiguous(8)?h.net.at(-5)-h.net.at(-9):null;
 const pace=(now,prev)=>!v(prev)?'confronto precedente insufficiente':sg(now)*sg(prev)<0?'direzione invertita':Math.abs(now)>Math.abs(prev)?'variazione più ampia':Math.abs(now)<Math.abs(prev)?'variazione meno ampia':'ampiezza simile';
 const signs=contiguous(4)?h.net.slice(-4).map((x,i)=>sg(x-h.net[count-5+i])):[];
 const momentum='Ultima settimana: '+(v(lastw)?'rispetto alla precedente ('+fmt(lastw)+'), '+pace(d,lastw):'ritmo non valutabile')+'. '+(v(four)?'Quattro settimane: '+fmt(four)+' contratti; '+pace(four,old)+'. '+(d?'Direzione dell’ultima settimana presente in '+signs.filter(s=>s===sg(d)).length+'/4 variazioni settimanali.':'Ultima variazione netta nulla.'):'Confronto a quattro settimane non omogeneo.');
 const other=pair.startsWith(c)?pair.slice(3):pair.slice(0,3),date0=h.dates.at(-2),date1=m.date;
 const fx=v(r.fx)?'Fixing '+c+'/'+other+' sulle date COT '+day(date0)+'–'+day(date1)+': '+signed(r.fx,2)+'%. '+(Math.abs(r.fx)<.05||!d?'Riscontro direzionale contenuto.':sg(r.fx)===sg(d)?'Direzione concorde con la variazione del saldo, non evidenza causale.':'Prezzo e saldo divergono.'):'Fixing comune alla rilevazione non disponibile.';
 const price4=(r.aligned||[]).find(x=>x[0]===h.dates.at(-5)),last=(r.aligned||[]).find(x=>x[0]===m.date);
 const longer=contiguous(4)&&price4&&last&&price4[2]>0&&v(last[2])?' Su quattro settimane il fixing varia di '+signed(100*(last[2]/price4[2]-1),2)+'%.':' Confronto del fixing a quattro settimane non disponibile.';
 let extra='';
 if(c==='USD'){
  extra=' Il contratto USD è sull’indice, non sulla singola coppia EUR/USD.';
  const a=proxy?.find(x=>x.date===date0)?.value,b=proxy?.find(x=>x.date===date1)?.value;
  if(v(a)&&a>0&&v(b))extra+=' DXY sintetico BCE sulle stesse date: '+signed(100*(b/a-1),2)+'%; proxy informativo, non quotazione ufficiale ICE.';
 }
 const watch=d>0?'Verificare se il saldo continua a salire'+(sd<0&&Math.abs(sd)>Math.abs(ld)?' e se alla riduzione degli short si aggiunge crescita dei long':'')+'.':d<0?'Verificare se il saldo continua a scendere'+(ld<0&&Math.abs(ld)>Math.abs(sd)?' e se alla riduzione dei long si aggiunge aumento degli short':'')+'.':'Attendere un movimento netto distinguibile.';
 return {title:title+' · '+c,parts:[first,flow,momentum,fx+longer+extra],watch:watch+' Una variazione opposta nelle prossime rilevazioni o una divergenza persistente con il fixing riduce la convinzione nella lettura; un estremo non determina il timing. Il COT è settimanale, non un segnale operativo.'};
}
"""
def integrate_cot_narrative(out):
    s=out.decode('utf-8')
    anchor='function cotCurrentNarrative(c,r){'
    end='function cotStory(){'
    original='let [title,body,scenario]=current?cotEditorial[c]:cotCurrentNarrative(c,r);'
    body="<p>'+esc(body)+'</p><div class=\"cot-story-metrics\">"
    if any(s.count(x)!=1 for x in [anchor,end,original,body]) or 'fxqCotReadV1' in s:raise ValueError('Canonical COT editorial anchors changed')
    i,j=s.index(anchor),s.index(end,s.index(anchor))
    s=s[:i]+JS+"""
function cotCurrentNarrative(c,r){const q=fxqCotReadV1(c,r,cotArchive[c],referencePair[c],D.dxy?.history);return [q.title,q.parts.join(' '),q.watch];}
"""+s[j:]
    s=s.replace(original,"const read=fxqCotReadV1(c,r,cotArchive[c],pair,D.dxy?.history);\n let [title,body,scenario]=cotCurrentNarrative(c,r);\n let parts=read.parts.slice();",1)
    s=s.replace("body='Ultima rilevazione '+day(m.date)+'. '+body+' È un quadro storico, non una conferma corrente.';","parts[0]='Ultima rilevazione '+day(m.date)+'. '+parts[0]+' È un quadro storico, non una conferma corrente.';",1)
    s=s.replace(body,"'+parts.map(p=>'<p>'+esc(p)+'</p>').join('')+'<div class=\"cot-story-metrics\">",1)
    return s.encode('utf-8')
