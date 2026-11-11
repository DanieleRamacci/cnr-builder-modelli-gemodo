# Feature Specification: Controlli sul testo del modello e sui dati ricevuti

**Feature Branch**: `test`

**Created**: 2026-11-11

**Status**: In corso

**Input**: segnalazioni dall'uso in test del 2026-11-11. Dal PDF
`bozza-bando-2026-TI-4` gli spazi dei valori inviati da GEBAN escono come
`&nbsp;` ("CTER&nbsp;-&nbsp;con&nbsp;qualifiche&nbsp;speciali"). L'utente chiede:
"mettere un controllo sul testo che incollano: la correzione va bene, ma mi
devi segnalare quale etichetta non e' corretta, poi la riaggiungono loro;
aggiungere un controllo sui dati che mi mandano per vedere se ci sono caratteri
che per il momento non accettiamo; correggere 'Data e Firma'".

Riferimenti: `docs/contratto-dati.md` (validazione dei dati),
`docs/formato-documentale.md` (segnaposti), spec `003` (validazione dei
segnaposti), `012` (editor e renderer), `014` (campi ripetibili).

## Clarifications

### Session 2026-11-11

- Q: Da dove vengono i `&nbsp;`? → A: Dai **valori** che GEBAN manda in `dati`.
  Chi scrive in GEBAN usa testo normale; il loro editor salva gli spazi come
  `&nbsp;` e GEMODO li stampava cosi' com'erano. Non dal testo del modello.
- Q: Cosa e' un'etichetta? → A: Tutto cio' che nel testo del modello sta fra
  `{{` e `}}`, scritto a mano, incollato o inserito dal menu. Se si vedono le
  doppie graffe e' un'etichetta, e deve essere valida e ammessa.
- Q: Etichetta con spazi ai bordi (`{{ sede }}`)? → A: Si corregge da sola
  (`{{sede}}`): il nome e' giusto, sono solo spazi in piu'.
- Q: Etichetta scritta male? → A: Si segna in rosso nell'editor con il motivo,
  e chi scrive la riaggiunge giusta. Il documento non si salva ne' si pubblica
  finche' resta, come gia' succede per un segnaposto che non esiste.
- Q: Caratteri che non accettiamo nei dati? → A: Quelli che il PDF non sa
  stampare: verificato che i caratteri assenti dal font Titillium (`α`, `≥`,
  `✓`, emoji) **spariscono senza avviso** dal documento. In piu' i caratteri di
  controllo e i tag HTML, che uscirebbero come testo. I codici HTML (`&nbsp;`,
  `&amp;`) invece si accettano: si traducono (FR-001).
- Q: "Data e Firma" sparso sulla riga? → A: Verificato che il renderer non
  allarga l'ultima riga di un paragrafo giustificato (nessun `Tw` sulla riga
  finale). Lo spazio viene quindi dal testo del modello (spazi o tabulazioni
  fra le parole): va verificato sul modello vero prima di correggere (T020).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Valori di GEBAN stampati come testo normale (Priority: P1)

Come ufficio che genera il bando, voglio che i valori scritti in GEBAN escano
nel PDF come li vedo, senza codici HTML.

**Independent Test**: generare con `descrizione` =
`CTER&nbsp;-&nbsp;con&nbsp;qualifiche&nbsp;speciali`; nel PDF si legge
"CTER - con qualifiche speciali".

**Acceptance Scenarios**:

1. **Given** un valore con `&nbsp;`, `&amp;`, `&agrave;`, `&#8217;`, **When** si
   genera, **Then** il PDF stampa spazio, `&`, `à`, `’`.
2. **Given** un valore lungo con tutti gli spazi codificati, **When** si genera,
   **Then** va a capo come lo stesso valore con spazi normali.

### User Story 2 - Etichette del modello sempre valide (Priority: P1)

Come autore del modello, voglio vedere in rosso ogni etichetta scritta male o
non ammessa, con il motivo, per riaggiungerla giusta prima di confermare.

**Independent Test**: incollare un testo con `{{sede lavoro}}`, `{{sede`,
`{{ codice_bando }}`: la prima e la seconda sono in rosso con il motivo, la
terza diventa `{{codice_bando}}`; il salvataggio e la pubblicazione con le
prime due sono rifiutati con l'elenco.

**Acceptance Scenarios**:

1. **Given** `{{ codice_bando }}` nel testo, **When** lo si scrive o incolla,
   **Then** diventa `{{codice_bando}}`; se arriva cosi' dall'API, la
   generazione lo riempie comunque.
2. **Given** un'etichetta con spazi o caratteri non ammessi nel nome, vuota,
   con graffe non chiuse o non aperte, o spezzata da un cambio di formattazione,
   **When** la si scrive, **Then** e' sottolineata in rosso con il motivo e il
   riepilogo la elenca.
3. **Given** un'etichetta ben scritta ma non fra i campi della versione,
   **Then** e' in rosso ("campo non presente nella versione").
4. **Given** una di queste etichette, **When** si salva o si pubblica (anche
   dall'API, senza editor), **Then** il backend rifiuta con
   `PLACEHOLDER_NON_VALIDO` e una violazione per etichetta, con sezione e motivo.
5. **Given** un testo con `{{campo}}` che l'elenco `placeholder_usati` del
   blocco non dichiara, **When** il backend lo legge, **Then** lo vede lo
   stesso: le etichette si leggono dal testo.

### User Story 3 - Caratteri non accettati nei dati (Priority: P2)

Come integratore, voglio che `valida` e `genera` mi dicano quale campo contiene
caratteri che il documento non sa stampare, invece di un PDF con lettere
mancanti.

**Independent Test**: `valida` con `titolo` = "Prova α ≥ 3" risponde
`valido: false` con `CARATTERE_NON_AMMESSO` sul campo `titolo` e i caratteri
`α` (U+03B1), `≥` (U+2265).

**Acceptance Scenarios**:

1. **Given** un valore di testo con un carattere assente dal font del PDF,
   **Then** errore `CARATTERE_NON_AMMESSO` con il campo e i caratteri.
2. **Given** un valore con un tag HTML (`<p>`, `<br>`), **Then** stesso codice,
   il messaggio dice che i tag non sono interpretati.
3. **Given** un valore con `&nbsp;` o `&agrave;`, **Then** e' valido (si traduce).
4. **Given** un campo ripetibile, **Then** il controllo vale anche per codice,
   descrizione e sotto-campi di ogni elemento, con il percorso dell'elemento.
5. **Given** dati con caratteri non accettati, **When** si chiama `genera`,
   **Then** nessun PDF: lo stesso rifiuto di `valida`.

### Edge Cases

- A capo (`\n`, `\r`) e tabulazione nei valori sono ammessi; la tabulazione si
  stampa come spazio (il font non la disegna).
- `{{{campo}}}`: l'etichetta e' valida, le graffe in piu' sono un difetto.
- `{campo}` con graffe singole non e' un'etichetta.

## Requirements *(mandatory)*

- **FR-001**: La generazione traduce i codici HTML dei valori nei caratteri
  corrispondenti; `&nbsp;` diventa uno spazio normale.
- **FR-002**: Le etichette si leggono dal testo di paragrafi, voci di elenco e
  celle di tabella; il backend non si limita a `placeholder_usati` dichiarato.
- **FR-003**: Un'etichetta valida e' `{{nome}}` con `nome` fatto di lettere
  senza accenti, cifre, `_`, `.`, `-`. Gli spazi ai bordi si tollerano: l'editor
  li toglie, la generazione li riempie.
- **FR-004**: Sono difetti: nome con spazi o caratteri non ammessi, nome vuoto,
  `{{` senza `}}`, `}}` senza `{{`, etichetta spezzata da un cambio di
  formattazione. Ciascuno con testo e motivo.
- **FR-005**: L'editor sottolinea in rosso difetti ed etichette non ammesse,
  con il motivo al passaggio del mouse, e li elenca nel riepilogo prima della
  pubblicazione.
- **FR-006**: Salvataggio e pubblicazione con un difetto sono rifiutati dal
  backend con `PLACEHOLDER_NON_VALIDO`.
- **FR-007**: `valida`/`genera` rifiutano con `CARATTERE_NON_AMMESSO` i valori di
  testo con caratteri assenti dal font del PDF, caratteri di controllo diversi
  da a capo e tabulazione, o tag HTML; il controllo si fa dopo la traduzione
  dei codici HTML.
- **FR-008**: "Data e Firma": da correggere dopo aver visto il testo del modello.

## Success Criteria *(mandatory)*

- **SC-001**: Il bando 2026/TI/4 rigenerato non contiene `&nbsp;`.
- **SC-002**: Nessuna etichetta fra doppie graffe arriva in un modello
  pubblicato senza essere valida e ammessa.
- **SC-003**: Nessun PDF esce con caratteri spariti: o si stampa tutto, o la
  validazione dice quali caratteri e in quale campo.
