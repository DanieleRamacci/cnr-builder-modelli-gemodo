# Tasks: Verifiche dalle prove in test

**Input**: [spec.md](./spec.md)

- [x] T001 FR-001: `normalizza_lingua` in `backend/app/catalog/api.py` per
      `lingua` e `dimensione[lingua]`; test `tests/builder/test_verifiche_018.py`
      (fallisce senza la correzione).
- [x] T002 Documentazione: `docs/casi/geban.md`, `docs/riferimento-api.md`
      (sigle di lingua accettate dal catalogo). *In `integrazione-sistema-esterno.md`.*
- [x] T003 Chiedere a GEBAN con quale `lingua` cercano per un bando inglese.
      *Non serve per la diagnosi: GEBAN trova l'edizione inglese derivata (coppia 27778860/eb1cfe7d); resta utile sapere se usano `edizioni_derivate` o `lingua=EN`.*
- [x] T004 FR-002: leggere le sezioni del modello
      `bando-concorso-ti-collaboratore-tecnico-er-it-c58b455f...` in test.
      *Trovato `{{numero_posti}}ù` nel testo.*
- [x] T005 FR-004: leggere i modelli del contesto `geban` in test (lingua,
      variante, `derivato_da_modello_id`, stato) e ricostruire la sequenza.
      *Sequenza nella spec.*
- [x] T007 FR-004: `gruppiModelli` con `multiplo` nella chiave; etichetta
      "edizione EN" sulle edizioni derivate (`integrazioni-manager`); test col
      caso visto in test.
- [x] T008 FR-005: `crea_edizione_derivata` copia la `nota` dell'origine; test
      in `test_verifiche_018.py` (fallisce senza la correzione).
- [ ] T009 FR-006, FR-007: decisioni dell'utente.
- [ ] T006 FR-003: decisione dell'utente sul formato del codice.
