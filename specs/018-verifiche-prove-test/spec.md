# Feature Specification: Verifiche dalle prove in test di una collega

**Feature Branch**: `test`

**Created**: 2026-11-12

**Status**: In corso

**Input**: segnalazioni di una collega che ha provato GEMODO con GEBAN in test,
riportate dall'utente il 2026-11-12:

1. "Vedo sul campo numero posti una lettera accentata che non c'e' nel campo
   di partenza. Usando il secondo e terzo modello proposto non mi capita, quindi
   immagino ci sia qualche spazio in piu' nel modello
   `bando-concorso-ti-collaboratore-tecnico-er-it-c58b455fb2244ee4bf57bda9fa74fedb`."
2. "Il codice del modello non puo' essere piu' leggibile? Tutto il codice
   proposto e' un po' brutto."
3. "Ho creato un bando in inglese ed ho creato il modello in GEMODO variante
   inglese, ma non mi presenta il modello per associarlo al bando."
4. "Nel creare la variante inglese mi ha spostato il primo modello 'Pubblicato'
   come variante e mi ha messo lingua inglese, e poi vedo il modello 'padre' in
   bozza sempre in inglese."
5. "Ho creato un modello inglese (non variante) che mi ha fatto pubblicare
   normalmente ma non lo vedo da GEBAN."

## Verifiche fatte (2026-11-12)

- **3 e 5, lingua inglese nel catalogo**: il discovery GEBAN dichiara le lingue
  con `ENG` (`docs/casi/geban.md`), che GEMODO normalizza a `EN` alla lettura
  dell'albero: i modelli inglesi sono salvati con `EN`. Il catalogo accettava
  solo `lingua=IT|EN`: `lingua=ENG` rispondeva **400 CONTESTO_NON_VALIDO** e
  `dimensione[lingua]=ENG` cercava un valore che nessun modello ha. Provato con
  una richiesta vera all'applicazione. Se GEBAN cerca con la sua sigla, un bando
  inglese non trova mai un modello. **Corretto** (FR-001). Non e' ancora provato
  che GEBAN mandi `ENG`: va visto con loro o nel log del server.
  Altra causa possibile, lato GEBAN: senza filtro di lingua l'edizione inglese
  derivata arriva **annidata** nel modello italiano (`edizioni_derivate`), non
  al primo livello; con `lingua=EN` arriva al primo livello.
- **4, variante inglese**: nel codice `crea_edizione_derivata` crea un modello
  nuovo (bozza, lingua cambiata, `derivato_da_modello_id`) e **non modifica**
  l'origine; `crea_variante` copia le dimensioni dell'origine, quindi non cambia
  lingua. Nessun percorso sposta o rinomina il modello pubblicato. L'elenco
  raggruppa per categorizzazione **e dimensioni** e mette per primo lo
  `STANDARD`: un'edizione inglese con variante diversa da `STANDARD` appare
  come "variante" sotto un altro modello inglese. Serve vedere i modelli veri
  del contesto `geban` in test per capire cosa ha visto la collega.
- **1, lettera accentata**: il renderer non aggiunge caratteri ai valori (i
  codici HTML si traducono, 016). Ipotesi: nel testo del modello, vicino a
  `{{numero_posti}}`, c'e' un carattere invisibile incollato da Word, per
  esempio un accento "combinante" (U+0301) che si appoggia alla cifra prima.
  Serve il testo della sezione di quel modello.
- **2, codice del modello**: oggi e' `slug-<uuid di 32 cifre esadecimali>`
  (`_identita_modello`). Il suffisso garantisce l'unicita' anche rispetto ai
  modelli eliminati, che tengono il codice. Proposta in FR-003.

## Requirements *(mandatory)*

- **FR-001**: Il catalogo accetta `ENG`/`ITA` (anche minuscole) come `EN`/`IT`,
  in `lingua` e in `dimensione[lingua]`; una sigla sconosciuta resta un 400.
- **FR-002**: [da verificare sui dati] Causa della lettera accentata; se e' un
  carattere invisibile nel testo del modello, l'editor lo segnala o lo toglie.
- **FR-003**: [da decidere con l'utente] Codice leggibile: slug + 8 cifre
  esadecimali al posto di 32, solo per i modelli nuovi.
- **FR-004**: [da verificare sui dati] Variante inglese: ricostruire cosa e'
  successo nel contesto `geban` di test e, se l'elenco confonde, mostrare
  l'edizione derivata con "edizione inglese di ..." invece che come variante.
