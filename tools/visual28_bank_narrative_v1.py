"""Editorial refinement of the existing Dark Desk bank panel; no model changes."""
JS = r"""
function fxqBankNarrativeV1(c,b,m,p,archive){
 const t=b.target, valid=Number.isFinite, f=x=>num(x,2), join=(...x)=>x.filter(Boolean).join(' ');
 const target=t?.ok?join(t.label+': '+f(t.value)+'% ('+t.period+').',
   valid(t.prev)?(t.value===t.prev?'Invariata rispetto alla rilevazione precedente.':'Era '+f(t.prev)+'% nella rilevazione precedente.'):'',
   t.status+'.'):'Misura del mandato non utilizzabile.';
 const pace=valid(b.speed)&&valid(b.accel)?(
   b.speed>0?(b.accel>0?'Le pressioni sui prezzi si rafforzano e accelerano.':b.accel<0?'Le pressioni sui prezzi aumentano, ma con meno slancio.':'Le pressioni sui prezzi aumentano.'):
   b.speed<0?(b.accel<0?'L’attenuazione delle pressioni normalizzate si intensifica.':b.accel>0?'Le pressioni si attenuano, ma l’attenuazione perde slancio.':'Le pressioni si attenuano.'):'La direzione delle pressioni normalizzate è neutrale.'):'La dinamica aggregata dei prezzi non è valutabile.';
 const directional=b.want==='Pressione a mantenere restrizione'?'Il mandato sui prezzi suggerisce prudenza prima di allentare.':
 b.want==='Pressione verso accomodamento'?'Il mandato sui prezzi offre un argomento per allentare, non una conferma di taglio.':
 b.want==='Mandato: quadro bilanciato'?'Il mandato sui prezzi non determina da solo una direzione dei tassi.':'Non attribuisco un orientamento alla banca sulla base di dati incompleti.';
 const context=(b.context||[]).filter(r=>r.ok&&valid(r.value)&&['Salari','Servizi','Prezzi domestici (proxy)','Aspettative inflazione'].includes(r.role)).slice(0,2);
 const corroboration=context.map(r=>r.label+': '+f(r.value)+' '+r.display+' ('+r.period+').').join(' ');
 const want=join(b.want+'.',target,pace,directional,corroboration,context.length?'Questi dati aiutano a giudicare la persistenza dei prezzi; non sono aspettative di mercato.':'');
 const areas=(m.areas||[]).filter(a=>a.area!=='Inflazione'&&valid(a.score));
 const missing=Object.entries(b.scores||{}).filter(([,v])=>!valid(v)).map(([k])=>k);
 const weak=areas.filter(a=>a.score<0),strong=areas.filter(a=>a.score>0);
 const pick=(list)=>list.map(a=>({a,row:fxqCountryArea(a).row})).filter(x=>x.row).sort((a,b)=>Math.abs(b.row.speedRank||0)-Math.abs(a.row.speedRank||0))[0];
 const w=pick(weak),s=pick(strong);
 const real=weak.some(a=>['Attività','Lavoro'].includes(a.area)),financial=weak.some(a=>['Credito','Immobiliare'].includes(a.area));
 const implication=b.can==='Non determinabile'?'Non c’è copertura sufficiente per una conclusione sulla capacità di assorbire altri rialzi.':
 real&&financial?'Un’ulteriore stretta potrebbe amplificare la debolezza della domanda e la trasmissione finanziaria.':
 real?'La fragilità dell’economia reale rende più delicato mantenere o aumentare la restrizione.':
 financial?'La trasmissione attraverso credito e immobiliare è un possibile freno alla domanda futura.':
 'La tenuta delle aree disponibili non garantisce che l’economia possa sopportare altri rialzi.';
 const can=join(b.can+'.',weak.length?'Segnali in peggioramento: '+weak.map(x=>x.area).join(', ')+'.':'',strong.length?'Segnali in miglioramento: '+strong.map(x=>x.area).join(', ')+'.':'',
 w?fxqCountryEvidence(w.row):'',s?fxqCountryEvidence(s.row):'',implication,missing.length?'Copertura insufficiente: '+missing.join(', ')+'.':'');
 const node=archive?.nodes?.['6m'],age=node?ratesDateAge(node.as_of,b.asOf):NaN;
 const historical=!valid(age)||age<0||age>5||!p.next_meeting||p.next_meeting<=b.asOf||node?.as_of<p.last_date;
 let price=archive?.narrative||'Pricing non validato.';
 if(historical)price=join('Non disponiamo di un confronto monetario attuale verificato.',price);
 else price=join('Ultimo riferimento disponibile; non quotazione in tempo reale.',price);
 if(archive?.weekly_comparison_verified&&archive.kind!=='PROXY FUTURES'&&archive.kind!=='FUTURES SECONDARI'&&!historical&&valid(node?.weekly_change_bp)){
   const d=node.weekly_change_bp;
   price=join(price,d>0?'Il rialzo del riferimento a sei mesi è coerente con aspettative di tassi più elevati; il sostegno alla valuta dipende anche dalle altre economie.':d<0?'Il calo del riferimento a sei mesi è coerente con aspettative di tassi più bassi; non prova che la banca centrale taglierà.':'Il riferimento a sei mesi non mostra repricing settimanale.');
 }
 const validMeeting=/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(p.next_meeting||'')&&p.next_meeting>b.asOf;
 const watch=join(validMeeting?'Prossima riunione registrata: '+day(p.next_meeting)+'.':'Verificare la decisione e il calendario ufficiale prima di interpretare il pricing.',
 b.want==='Pressione a mantenere restrizione'?'Un nuovo rafforzamento dei prezzi confermerebbe la necessità di prudenza; un rallentamento persistente la ridurrebbe.':
 b.want==='Pressione verso accomodamento'?'Un ritorno delle pressioni inflazionistiche ridurrebbe l’argomento per allentare; una debolezza persistente lo rafforzerebbe.':'Verificare la prossima misura del mandato e la sua persistenza.',
 w?'Seguire '+w.row.label+': una stabilizzazione ridurrebbe la fragilità evidenziata dal modello; un ulteriore peggioramento la confermerebbe.':'',s?'Verificare se il miglioramento di '+s.row.label+' si estende alle altre aree.':'',
 'Confrontare la reazione dei tassi a breve con le aspettative precedenti e con quelle delle altre banche centrali. Il giudizio WANT/CAN non è una probabilità né un segnale Forex.');
 return {want,can,price,watch};
}
"""

def integrate_bank_narrative(out):
    s=out.decode('utf-8')
    anchor='const fxqPriorBankSectionV1=section;'
    start=" p0.textContent=b.want+'. '+b.wantReason"
    end=" const watch=hero.querySelector('.bv01-watch');"
    if s.count(anchor)!=1 or s.count(start)!=1 or s.count(end)!=1:
        raise ValueError('Canonical bank panel narrative anchors changed')
    i=s.index(start);j=s.index(end,i)
    s=s[:i]+""" const read=fxqBankNarrativeV1(c,b,m,p,fxqArchivedPricingDeskV1[c]);
 p0.textContent=read.want;
 p1.textContent=read.can;
 p2.textContent=read.price;
 decision.querySelector('strong').textContent='Cosa può cambiare il quadro';
 decision.querySelector('p').textContent=read.watch;
"""+s[j:]
    return s.replace(anchor,JS+'\n'+anchor,1).encode('utf-8')
