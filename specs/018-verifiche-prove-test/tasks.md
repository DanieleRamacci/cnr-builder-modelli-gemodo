# Tasks: Verifiche dalle prove in test

**Input**: [spec.md](./spec.md)

- [x] T001 FR-001: `normalizza_lingua` in `backend/app/catalog/api.py` per
      `lingua` e `dimensione[lingua]`; test `tests/builder/test_verifiche_018.py`
      (fallisce senza la correzione).
- [x] T002 Documentazione: `docs/casi/geban.md`, `docs/riferimento-api.md`
      (sigle di lingua accettate dal catalogo). *In `integrazione-sistema-esterno.md`.*
- [ ] T003 Chiedere a GEBAN con quale `lingua` cercano per un bando inglese.
- [ ] T004 FR-002: leggere le sezioni del modello
      `bando-concorso-ti-collaboratore-tecnico-er-it-c58b455f...` in test.
- [ ] T005 FR-004: leggere i modelli del contesto `geban` in test (lingua,
      variante, `derivato_da_modello_id`, stato) e ricostruire la sequenza.
- [ ] T006 FR-003: decisione dell'utente sul formato del codice.
