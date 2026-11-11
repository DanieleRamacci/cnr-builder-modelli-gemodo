---

description: "Task list per 016 - Controlli sul testo del modello e sui dati ricevuti"
---

# Tasks: Controlli sul testo del modello e sui dati ricevuti

**Input**: [spec.md](./spec.md)

**Tests**: inclusi, contro Postgres reale, il renderer reale e l'editor reale.

## Phase 1: US1 - Codici HTML nei valori (P1)

- [x] T001 `_testo_valore` in `backend/app/generazione/renderer.py`: `html.unescape`,
      `&nbsp;` come spazio normale, usata da segnaposti, elementi ripetibili e
      modelli senza sezioni. *Fatto 2026-11-11, commit d4867a6.*
- [x] T002 Test in `backend/tests/generazione/test_renderer_frammenti.py` con i
      valori del PDF segnalato, a capo, elementi ripetibili; falliscono senza T001.
- [x] T003 `docs/contratto-dati.md`: i valori di testo e i codici HTML.

## Phase 2: US2 - Etichette valide (P1)

- [x] T004 `difetti_etichette` in `backend/app/documentale/schemas.py`: difetti
      di FR-004 con testo e motivo, letti dal testo concatenato dei frammenti.
- [x] T005 `_blocchi_per_sezione` (`backend/app/builder/repository.py`):
      `placeholder_usati` di ogni blocco = dichiarati + trovati nel testo (FR-002).
- [x] T006 `violazioni_etichette` (`backend/app/quality/document_model.py`) per
      sezione, cablata in `_valida_documento` (`PLACEHOLDER_NON_VALIDO`, FR-006).
- [x] T007 `_sostituisci_nei_frammenti`: riempie anche `{{ campo }}` (FR-003).
- [x] T008 Test di integrazione HTTP: salvataggio rifiutato per ogni difetto,
      etichetta nel testo ma non dichiarata, `{{ campo }}` generato.
      *`backend/tests/builder/test_controlli_016.py`.*
- [x] T009 Frontend `frammenti.ts`: `difettiEtichette`, specchio di T004.
- [x] T010 Editor (`documento-editor.ts`): plugin che toglie gli spazi ai bordi
      delle etichette e plugin che sottolinea in rosso difetti ed etichette non
      ammesse con il motivo; `editor-sezione.component.ts` riceve gli ammessi.
- [x] T011 Riepilogo prima della pubblicazione (`blocchiDocumento`): i difetti
      per sezione.
- [x] T012 Test frontend (frammenti, editor, riepilogo).

## Phase 3: US3 - Caratteri non accettati nei dati (P2)

- [x] T013 `ErrorCode.CARATTERE_NON_AMMESSO`; caratteri stampabili letti dal font
      del renderer, in `backend/app/generazione/caratteri.py` insieme a
      `testo_da_valore` (la tabulazione si stampa come spazio).
- [x] T014 `backend/app/validation/service.py`: controllo dei valori di testo e
      degli elementi dei campi ripetibili (FR-007).
- [x] T015 Test di integrazione: `valida` e `genera` rifiutano, codici HTML
      ammessi, percorso dell'elemento.
- [x] T016 `infra/openapi/errors.md`, `docs/riferimento-api.md`,
      `docs/contratto-dati.md`, `npm run docs:sync`. Il contratto OpenAPI di
      `valida` non elenca i codici in `errori` (stringa libera): invariato.

## Phase 4: Chiusura

- [x] T017 `docs/formato-documentale.md`: cos'e' un'etichetta valida.
- [x] T018 Suite complete backend e frontend, build. *2026-11-11: backend 643
      passati su Postgres reale, frontend 250, build di produzione ok.*
- [x] T019 Nota di deploy: nessuna migrazione. Avviso per GEBAN: un valore con
      caratteri non stampabili ora e' un errore di validazione.
      *2026-11-11: testo consegnato all'utente.*
- [ ] T020 "Data e Firma" (FR-008): leggere il testo della sezione nel modello
      del bando 2026/TI/4 e correggere la causa. *2026-11-11: escluse con prove
      sul renderer l'ultima riga giustificata allargata, la riga prima di un a
      capo e il blocco FIRMA (nessuna spaziatura aggiunta da fpdf2); nel PDF gli
      spazi fra le parole sono uguali (~80 px) e c'e' spazio anche prima di
      "Data": probabile testo con molti spazi. Serve il testo della sezione.*
