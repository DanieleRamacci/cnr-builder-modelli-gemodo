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
- [x] T009 FR-006: blocco dell'eliminazione con edizioni collegate (backend,
      contratto 002 0.16.0 con `dettagli` in `Errore`, messaggio nell'elenco).
- [x] T010 FR-007: "Crea versione inglese" e "Crea variante" in fondo al menu;
      `docs/utenti/modelli.md` sezione 6 e domanda frequente.
- [x] T011 Verifiche: backend 650 su Postgres reale, frontend 261, build di
      produzione ok; e2e: 5/6 verdi, `builder-lifecycle` passa tutto salvo
      l'ultimo controllo a 390 px sul Registro attivita' (difetto noto di
      ottobre, pagina non toccata qui).
- [x] T006 FR-003: 8 cifre nel codice; `_nuova_identita` evita i codici gia'
      assegnati nel tipo; test della collisione simulata.
- [x] T012 Verifica su dev-gemodo dopo il deploy (2026-11-12, token dell'utente,
      script in un passaggio con pulizia): contratto builder 0.16.0 servito;
      `lingua=ENG` 200 come `EN`; `&nbsp;`/`&amp;` validi e assenti dal PDF
      generato; `α ≥ ✓ <p>` -> `CARATTERE_NON_AMMESSO`; etichette scritte male
      rifiutate e `{{ campo }}` accettato; codice con 8 cifre; versione inglese
      con la nota della variante; eliminazione bloccata (409); seconda sezione
      bando figlio rifiutata; tre modelli di verifica eliminati (204). Resta una
      generazione `verifica-018-1794492355` nel registro.
- [x] T013 FR-008: `edizioni_derivate` nel dettaglio (backend, contratto 0.17.0,
      tipi rigenerati); "Edizione inglese gia' creata → Vai"; `RiusoRotte`
      (`frontend/src/app/riuso-rotte.ts`) ricrea le pagine del modello quando
      cambia l'id. Test backend e frontend.
- [x] T014 FR-009: gruppi di segnaposto in `<details>` con freccetta; stile
      globale in `styles.scss` (la pagina del builder e' al limite di 16 kB).
