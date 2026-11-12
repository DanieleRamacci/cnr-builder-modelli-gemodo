# Feature Specification: Verifiche dalle prove in test di una collega

**Feature Branch**: `test`

**Created**: 2026-11-12

**Status**: Implementata e verificata in test 2026-11-12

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

## Verifica sui dati di test (2026-11-12, token dell'utente, sola lettura)

Scaricati in sola lettura da `dev-gemodo`: 19 modelli del contesto `geban`, le
sezioni delle 18 versioni, gli storici e il registro attivita' da novembre.

- **1, lettera accentata: non e' un difetto del software.** Nel testo del
  modello `c58b455f` (sezione-1) c'e' `{{numero_posti}}ù`: una "ù" scritta
  subito dopo l'etichetta. Il PDF stampa il testo del modello. Va corretto il
  modello.
- **4, variante "spostata": ricostruita dal registro (ore UTC).**
  - 10:19 la collega porta in revisione `aa242142`, "Direttori - Tecnologo -
    IT - VARIANTE_1" (del 2026-10-07);
  - 10:20 "Crea variante" su `aa242142`: nasce `841f2d77`, IT VARIANTE_2 (una
    copia italiana, non inglese), pubblicata alle 10:23 ed eliminata alle 10:38;
  - 10:22 "Crea modello derivato" con lingua EN su `aa242142`: nasce `f6116d27`,
    EN, che **eredita VARIANTE_1** dall'origine; pubblicata alle 10:34;
  - 10:39 edizione EN del multiplo italiano `fbd9e25d`: nasce `d7ecc4af`, EN
    multiplo, **ancora in bozza**;
  - 10:43 elimina `aa242142`: l'edizione EN `f6116d27` resta senza origine;
  - 10:45 crea `bb5780c6`, "Direttori - Ricercatore - EN", modello inglese a
    se', e lo pubblica.

  L'elenco raggruppava per categorizzazione e dimensioni **ma non per
  singolo/multiplo**: `d7ecc4af` (EN, multiplo, STANDARD, bozza) faceva da capo
  gruppo e `f6116d27` (EN, singolo, VARIANTE_1, pubblicato) compariva sotto come
  "variante - descrizione non indicata". E' esattamente "il pubblicato spostato
  come variante in inglese, e il padre in bozza in inglese". Nessun modello e'
  stato modificato: era la presentazione.
- **3 e 5, modello inglese non proposto da GEBAN.** Il registro mostra che
  GEBAN genera **italiano e inglese insieme** (stesso istante) e che le
  generazioni in inglese di novembre usano tutte `eb1cfe7d` EN, **edizione
  derivata** di `27778860` IT, generato nello stesso istante. GEBAN quindi trova
  l'edizione inglese collegata all'italiano (annidata in `edizioni_derivate` o
  cercando con `EN`: il registro non dice quale, le letture del catalogo non si
  registrano). Per il bando "Direttori - Tecnologo" (multiplo, generato alle
  10:08 col multiplo italiano `fbd9e25d`) l'edizione inglese multipla
  `d7ecc4af` e' **in bozza**, quindi non e' nel catalogo; `f6116d27` e' un bando
  singolo e la sua origine e' eliminata. `bb5780c6` e' un modello inglese a se',
  non collegato a un italiano. La sigla `ENG` (FR-001) **non era la causa**:
  la correzione resta, perche' allinea il catalogo al discovery.
- **Confusione fra "Crea variante" e "Crea modello derivato"**: la collega voleva
  la versione inglese e ha usato prima "Crea variante", che fa una copia nella
  stessa lingua.

## Requirements *(mandatory)*

- **FR-001**: Il catalogo accetta `ENG`/`ITA` (anche minuscole) come `EN`/`IT`,
  in `lingua` e in `dimensione[lingua]`; una sigla sconosciuta resta un 400.
- **FR-002**: Lettera accentata: e' nel testo del modello (`{{numero_posti}}ù`),
  da correggere nel modello; nessuna modifica al software.
- **FR-003**: Codice leggibile: slug + 8 cifre esadecimali dell'id al posto di
  32, per i modelli nuovi (decisione 2026-11-12). Un codice gia' assegnato nel
  tipo documento, anche di un modello eliminato, non si riusa: si riprova con
  un altro id.
- **FR-004**: L'elenco dei modelli separa singolo e multiplo, e un'edizione
  derivata porta l'etichetta "edizione EN" (o del valore che cambia).
- **FR-005**: L'edizione derivata di una variante ne eredita la descrizione.
- **FR-006**: Un modello con edizioni collegate non eliminate non si elimina:
  409 `MODELLO_HA_EDIZIONI_COLLEGATE` con le edizioni in `dettagli`, e l'elenco
  le nomina (decisione 2026-11-12).
- **FR-008**: Se l'edizione inglese esiste gia', al posto di "Crea versione
  inglese" c'e' **Edizione inglese gia' creata → Vai**, che la apre (richiesta
  2026-11-12, dopo l'errore "Esiste gia' un'edizione derivata"). Il dettaglio
  del modello espone `edizioni_derivate` (contratto 002 0.17.0). Passando da un
  modello all'altro la pagina si ricrea: prima l'indirizzo cambiava ma restava
  il modello di prima (anche dopo "Crea variante").
- **FR-009**: I gruppi di segnaposto della colonna di destra (genitore e figlio)
  si chiudono e si riaprono con una freccetta visibile.
- **FR-007**: Pulsante **Crea versione inglese** in evidenza nell'editor: stesso
  flusso di "Crea modello derivato" con l'inglese gia' scelto. **Crea variante**
  resta com'e', messa da parte in fondo ad "Altre azioni" (decisione
  2026-11-12).
