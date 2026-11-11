# Feature Specification: Bando genitore e bando figlio nel builder

**Feature Branch**: `test`

**Created**: 2026-11-11

**Status**: Implementata 2026-11-11, da provare in test

**Input**: correzioni chieste dall'utente il 2026-11-11 dopo l'uso del modello
multiplo (spec `014`, fase 7 sezione ripetuta): "una sezione che chiamerei
sezione bando figlio, con la spiegazione che si ripete in automatico per quanti
sottobandi esistono, e sezione bando genitore. Una volta creata una sezione
figlio non ce ne possono essere due, perche' si ripete quella. Deve essere piu'
visibile il menu a tendina sopra con questa scelta. Con `/` devo vedere separate
le etichette del bando genitore da quelle del bando figlio. Ogni volta che viene
aggiunta un'etichetta deve oscurarsi o deve comparire qualcosa che fa capire che
e' stata usata. Nella colonna di destra, sopra i segnaposto del bando padre,
deve esserci scritto 'Segnaposto bando genitore'."

Riferimenti: spec `014` (FR-008, FR-009, FR-016b, FR-016i), `docs/formato-documentale.md`,
`docs/contratto-dati.md` (campi ripetibili).

## Stato attuale (verificato nel codice il 2026-11-11)

- Nel modello multiplo ogni sezione ha, nell'intestazione, un `select` piccolo
  (`form-select-sm`) con "Sezione fissa" e "Ripeti per ogni elemento di
  {campo}" (`modello-anteprima.component.ts`, `ripetiSezione`).
- Le sezioni ripetute possono essere piu' d'una: `violazioni_ripetizioni`
  (`backend/app/quality/document_model.py`) non ne limita il numero.
- Colonna di destra: i campi del bando principale sotto il titolo
  "Segnaposto"; quelli dei sottobandi in un gruppo "Bando multiplo {campo}".
- Menu `/` (`editor-sezione.component.ts`, `vociSlash`): un elenco unico,
  primi 8 risultati, campi del bando e dei sottobandi mescolati.
- Nessun segno di "gia' usata" ne' nel pannello ne' nel menu `/`.

## Clarifications

### Session 2026-11-11

- Q: Come si chiamano i due tipi di sezione? → A: **Sezione bando genitore**
  (esce una volta, con i dati del bando principale) e **Sezione bando figlio**
  (si ripete in automatico, una copia per ogni sottobando presente nei dati).
  Sostituiscono "Sezione fissa" e "Ripeti per ogni elemento di ...".
- Q: Quante sezioni figlio? → A: **Una sola** per campo ripetibile: e' quella
  che si ripete. Scelta una, l'opzione "figlio" non e' piu' disponibile sulle
  altre sezioni; il backend rifiuta una seconda.
- Q: Etichetta usata: si puo' riusare? → A: Si' (risposta dell'utente), ma
  deve essere chiaro che e' gia' stata usata: segno "usata" con il numero di
  volte, ben visibile, nel pannello e nel menu `/`.
- Q: La riga di tabella ripetuta resta? → A: Si', ma si deve distinguere bene:
  quando si crea una tabella in un modello multiplo si sceglie subito se e'
  **fissa** o **con la riga ripetuta per ogni bando figlio**, e la riga
  ripetuta si riconosce a colpo d'occhio.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Scegliere il tipo di sezione (Priority: P1)

Come autore di un modello multiplo, voglio vedere subito se una sezione e' del
bando genitore o del bando figlio, e cambiarlo da un menu evidente.

**Acceptance Scenarios**:

1. **Given** un modello multiplo, **When** guardo una sezione, **Then** in alto
   c'e' un menu ben visibile con "Sezione bando genitore" e "Sezione bando
   figlio", con una riga di spiegazione: "si ripete in automatico, una volta per
   ogni sottobando".
2. **Given** una sezione figlio gia' presente, **When** apro il menu su
   un'altra sezione, **Then** "Sezione bando figlio" non e' selezionabile e dice
   quale sezione lo e' gia'.
3. **Given** due sezioni figlio arrivate dall'API, **When** si salva, **Then** il
   backend rifiuta con una violazione chiara.
4. **Given** un modello singolo, **Then** il menu non compare (come oggi).

### User Story 2 - Etichette separate per genitore e figlio (Priority: P1)

**Acceptance Scenarios**:

1. **Given** un modello multiplo, **When** scrivo `/`, **Then** il menu mostra
   due gruppi con titolo, "Bando genitore" e "Bando figlio", ciascuno con le
   sue etichette.
2. **Given** la colonna di destra, **Then** sopra i campi del bando principale
   c'e' il titolo "Segnaposto bando genitore", e il gruppo dei sottobandi si
   chiama "Segnaposto bando figlio".
3. **Given** un modello singolo, **Then** il titolo resta "Segnaposto" e il
   menu `/` un elenco unico.

### User Story 3 - Vedere quali etichette sono gia' usate (Priority: P2)

**Acceptance Scenarios**:

1. **Given** un'etichetta inserita nel testo, **Then** nella colonna di destra e
   nel menu `/` appare attenuata con il segno "usata" (e il numero di volte se
   piu' di una).
2. **Given** l'etichetta tolta dal testo, **Then** torna normale.

### User Story 4 - Tabella fissa o ripetuta (Priority: P1)

**Acceptance Scenarios**:

1. **Given** un modello multiplo, **When** inserisco una tabella, **Then**
   scelgo fra "Tabella fissa" e "Tabella con riga ripetuta per ogni bando
   figlio"; la seconda nasce con l'intestazione e una riga gia' ripetuta.
2. **Given** una riga ripetuta, **Then** e' evidenziata (colore e scritta "si
   ripete per ogni bando figlio") e il suo menu dice "Riga ripetuta per ogni
   bando figlio" / "Riga fissa".
3. **Given** un modello singolo, **Then** la tabella si inserisce come oggi.

## Requirements *(mandatory)*

- **FR-001**: Nel modello multiplo le sezioni sono "Sezione bando genitore" o
  "Sezione bando figlio"; la figlio ha una spiegazione visibile.
- **FR-002**: Al massimo una sezione figlio per campo ripetibile, nel builder e
  nel backend (nuova regola in `violazioni_ripetizioni`).
- **FR-003**: Il menu del tipo di sezione e' in evidenza in cima alla sezione
  (non un `select` piccolo).
- **FR-004**: Menu `/` diviso in "Bando genitore" e "Bando figlio" nel multiplo.
- **FR-005**: Colonna di destra: "Segnaposto bando genitore" e "Segnaposto
  bando figlio" nel multiplo.
- **FR-006**: Le etichette usate nel documento si attenuano e portano il segno
  "usata", nel pannello e nel menu `/`.
- **FR-007**: Nessun cambio al formato salvato: il tipo resta `ripeti_per`.
- **FR-008**: Nel multiplo l'inserimento di una tabella chiede fissa o con
  riga ripetuta; la riga ripetuta e' evidenziata e etichettata.
- **FR-009**: L'anteprima del multiplo spiega, sopra il PDF, che la sezione
  bando figlio e le righe ripetute escono due volte con dati d'esempio (1) e
  (2), e che nel documento vero escono una volta per sottobando (richiesta del
  2026-11-11).

## Success Criteria *(mandatory)*

- **SC-001**: Chi compone un multiplo distingue a colpo d'occhio sezioni ed
  etichette del genitore e del figlio.
- **SC-002**: Nessun modello multiplo con due sezioni figlio sullo stesso campo.
