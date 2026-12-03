# Attività — Testo evidenziato in una nuova sezione, elenco che ricomincia

**Input** [Specifica](spec.md) e [piano](plan.md)

- [x] T001 [US2] `ElementoElenco.ricomincia` (omesso se falso), contratto OpenAPI 002 e tipi generati (FR-005, FR-008).
- [x] T002 [US2] `marcatori_elenchi` con la ripartenza, test in `tests/generazione/test_numerazione_elenchi.py` (SC-003).
- [x] T003 [US2] Editor: attributo della voce, conversione, `Contatore`, divisione senza ripartenza, `comandoRicomincia` (FR-005–FR-007).
- [x] T004 [US1] `selezionePerNuovaSezione`, `dividiInNuovaSezione`, `nomeSezioneDaBlocchi`, `conIdNuovi`, con test in `documento-editor.spec.ts` (FR-002–FR-004, SC-002).
- [x] T005 [US1, US2] Menu sull’evidenziazione e del tasto destro in ogni modello in bozza; `spostaInNuovaSezione` nel builder (FR-001, FR-006).
- [x] T006 Fuori specifica, richiesta dell’utente: «Anteprima» anche nella barra grigia che resta in alto, accanto a «Salva documento».
- [x] T007 Test di componente, manuale e formato, `docs:sync`, `docs:check`, lint, build, pytest completo.
- [ ] T008 Prova a schermo in Chrome con un bando incollato dal PDF.
