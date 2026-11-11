---

description: "Task list per 017 - Bando genitore e bando figlio nel builder"
---

# Tasks: Bando genitore e bando figlio nel builder

**Input**: [spec.md](./spec.md)

**Tests**: inclusi, contro Postgres reale e l'editor reale.

## Phase 1: US1 - Tipo di sezione (P1)

- [x] T001 Backend: in `violazioni_ripetizioni` al massimo una sezione ripetuta
      per campo ripetibile (FR-002); test di integrazione HTTP.
      *`backend/tests/builder/test_genitore_figlio_017.py`.*
- [x] T002 Builder: menu in evidenza in cima alla sezione con "Sezione bando
      genitore" / "Sezione bando figlio" e la spiegazione (FR-001, FR-003).
- [x] T003 Builder: "figlio" non selezionabile se un'altra sezione lo e' gia',
      con il nome della sezione; stesso controllo nel riepilogo (FR-002).
      *Opzione disabilitata con "— già: {sezione}"; blocco nel riepilogo.*
- [x] T004 Etichette nel riepilogo, nella nota del sommario e nei messaggi:
      "genitore"/"figlio" al posto di "fissa"/"ripetuta".

## Phase 2: US2 - Etichette separate (P1)

- [x] T005 Colonna di destra: "Segnaposto bando genitore" e "Segnaposto bando
      figlio" nel multiplo (FR-005).
- [x] T006 Menu `/` a gruppi con titolo nel multiplo (FR-004): `VoceSegnaposto`
      con il gruppo, `menu-segnaposto.component.ts`.

## Phase 3: US3 - Etichette usate (P2)

- [x] T007 Conteggio delle etichette usate nel documento locale; segno "usata"
      e attenuazione nel pannello e nel menu `/` (FR-006).

## Phase 4: US4 - Tabella fissa o ripetuta (P1)

- [x] T011 Inserimento tabella nel multiplo: scelta "Tabella fissa" / "Tabella
      con riga ripetuta per ogni bando figlio" (FR-008).
- [x] T012 Riga ripetuta evidenziata e menu riga con i nomi nuovi.

## Phase 5: Anteprima (richiesta 2026-11-11)

- [x] T013 Nota sopra il PDF dell'anteprima: quale sezione e' del bando figlio,
      perche' esce due volte (dati d'esempio (1) e (2)), e le tabelle con la
      riga ripetuta (FR-009). Le due copie c'erano gia' (014 FR-016f).

## Phase 6: Chiusura

- [x] T008 Test frontend; e2e `bando-multiplo.spec.ts` aggiornato.
      *Frontend 257; e2e `bando-multiplo.spec.ts` aggiornato e verde su stack reale, gli altri 4 e2e verdi. L'e2e ha trovato un difetto preesistente: il menu della riga mostrava "Riga fissa" su una riga ripetuta (`[value]` sul select prima delle opzioni), corretto con `[selected]` sulle opzioni.*
- [x] T009 `docs/formato-documentale.md`, `docs/contratto-dati.md`: i nomi
      genitore/figlio e la sezione figlio unica; `npm run docs:sync`.
- [x] T010 Suite complete backend e frontend, build. *2026-11-11: backend 645 su
      Postgres reale, frontend 257, build ok; e2e 6/6 verdi su stack reale.*
