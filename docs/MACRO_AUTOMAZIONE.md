# Macro G8 + lente settori — automazione GitHub

Formalizzato 31/12/2026, settima sezione dello schema unico
(acquisizione → snapshot datato → rigenerazione → validatori →
pubblicazione → semaforo). Nessun restyling, nessuna pubblicazione
manuale da questa formalizzazione.

## Catena attuale (verificata)

Acquisizione pomeridiana → checkpoint → moduli
`visual28_auto_macro_v1.py` e `visual28_macro_narrative_v1.py`
integrati nel monolite → validatori → Pages con gate. Sito
aggiornato da solo 30–31/12/2026. Input macro misti
mensili/trimestrali: la freschezza si giudica per cadenza della
serie, non per data unica.

## Contratto

- Ogni serie dichiara **cadenza** (mensile/trimestrale), **data di
  riferimento** (periodo a cui il dato si riferisce) e **data di
  pubblicazione** (quando è uscito): sono due date diverse e in
  pagina servono entrambe.
- Oltre cadenza+grazia senza dichiarazione = blocco del controllo;
  serie lenta ma in cadenza non è un guasto.
- Confronti tra paesi solo con **definizione comparabile**
  dichiarata (stesso concetto, stessa trasformazione); definizioni
  diverse si mostrano affiancate con etichetta, non si classificano.
- Paesi **non valutabili** (noti: USD e CHF nella fotografia
  22/12) dichiarati tali in pagina, mai con giudizio inventato.
- Giudizio paese/valuta editoriale dichiarato, non modello
  quantitativo; sorprese vs consenso e revisioni solo dove il
  matcher calendario le ha davvero.
- **Lente settori** (matrice rilevanza PR #193, dentro Macro G8,
  non sezione nuova): massimo tre indicatori per settore —
  anticipatore, coincidente, stress/prezzo. Slot senza fonte
  inventariata = N.V. dichiarato.

## Inventario slot lente: stato e fattibilità

Stato dichiarato in `tools/sector_lens/sector_lens.json`:
permessi/cantieri/insolvenze non mostrati nelle sezioni
inventariate il 22/12; ricerca codice upstream a zero risultati ma
incompleta. L'inventario delle ~1.240 serie Macro esistenti è
fattibile in sola lettura da repo/upstream (metadati serie:
nome, paese, frequenza, fonte) e va fatto **prima** di aggiungere
fonti nuove: attivare ciò che esiste già, aggiungere solo con
fonte gratuita e cadenza nota, resto N.V. Finché l'inventario non
è completo, gli slot restano `da_inventariare` e il controllo
blocca valori senza fonte inventariata.

## Controllo

`tools/macro_section/check_macro_section.py` →
`MACRO_SECTION=OK|BLOCCATO:<motivo>`, workflow feriale pronto in
`tools/macro_section/macro-section-check.workflow.yml` da
collocare in `.github/workflows/` (connessione senza permesso
workflows).

## Resta

- Collocare workflow e prima run pulita.
- Inventario 1.240 serie e attivazione slot lente con parallelo.
- Snapshot macro separato dal monolite; pubblicazione per sezione.
