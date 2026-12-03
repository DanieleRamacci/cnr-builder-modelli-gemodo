# Attività — Sottosezione bando figlio nel punto del testo

**Input** [Specifica](spec.md) e [piano](plan.md)

- [x] T001 [US1] Inserimento nel punto del cursore in `documento-editor.ts`, con test in `documento-editor.spec.ts` (FR-002, FR-003, SC-002).
- [x] T002 [US1] «+» con scelta della lista in `editor-sezione.component.ts` e `.scss` (FR-001, FR-003).
- [x] T002b [US1b] Menu sull’evidenziazione e trasformazione in sottosezione, etichette non del figlio in rosso (FR-007, FR-008, SC-004).
- [x] T003 [US2] Intestazione del riquadro con i comandi, e rimozione dei pulsanti sotto la sezione (FR-004).
- [x] T004 [US3] Pannello dei segnaposto secondo il contesto in `modello-anteprima.component.ts` (FR-005).
- [x] T004b [US3] Passare dal testo a un’etichetta non avvia il salvataggio automatico (FR-009; trovato nella prova a schermo).
- [x] T005 Test di componente per US1–US3 in `modello-anteprima.component.spec.ts`; regressioni 019 (FR-006, SC-003).
- [x] T006 Manuale, `docs:sync`, `docs:check`, lint, build e prova a schermo (SC-001).
- [x] T007 Prima revisione in sessione indipendente (PASS) e correzioni; `adev` non è installato. Rilievo MEDIUM, menu non raggiungibile da tastiera: ripreso in T009.
- [x] T008 [US1] Più sottosezioni per sezione: regola backend, OpenAPI e tipi, schema dell’editor, comandi, controlli, test backend e documentazione (FR-010).
- [x] T009 [US1, US1b] Menu del tasto destro, con test (FR-011).
- [x] T010 Verifiche complete, prova a schermo e seconda revisione indipendente (PASS, solo rilievi LOW).
