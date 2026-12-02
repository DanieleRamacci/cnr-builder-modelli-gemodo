# Piano — Sottosezione bando figlio nel punto del testo

**Branch** `test` · **Specifica** [020](spec.md)

Frontend Angular 21 / ProseMirror, in `frontend/src/features/builder/`, e la sola regola di cardinalità nel backend (`violazioni_ripetizioni`, `backend/app/quality/document_model.py`) con la descrizione OpenAPI. Il renderer espande già ogni sottosezione. Nessuna modifica a base dati, sicurezza o audit.

- **Punto d’inserimento** (`documento-editor.ts`). `comandoAggiungiSottosezione` lavora sulla riga col cursore (capoverso o voce): la sostituisce se vuota, altrimenti divide con `tr.split`; agli estremi inserisce prima o dopo. In tabella inserisce dopo. Gli id duplicati dalla divisione li rinnova `pluginId`; la numerazione prosegue con i contatori già usati da editor e renderer.
- **«+»** (`editor-sezione.component.ts`). L’editor riceve le liste (`gruppi`, vuoto nel singolo) e disegna il «+» sul bordo, all’altezza del cursore. `mousedown` senza default, come il resto della toolbar.
- **Evidenziazione**. `comandoSelezioneInSottosezione` divide le righe ai due estremi con la stessa funzione del «+» e avvolge i blocchi. Il menu si disegna sotto la selezione al rilascio del mouse. `pluginEtichette` riceve anche i nomi ammessi per lista.
- **Riquadro**. Un node view ProseMirror disegna l’intestazione con i comandi `comandoSottosezione` esistenti.
- **Più riquadri**. Lo schema del documento ammette blocchi e sottosezioni in sequenza; i comandi del riquadro ricevono la sua posizione.
- **Tasto destro**. Gestore `contextmenu` dell’editor, attivo solo nel testo comune.
- **Pannello** (`modello-anteprima.component.ts`). Il gruppo genitore segue `contestoRipetizione()`; via i pulsanti sotto la sezione.
- **Manuale** `docs/utenti/modelli.md`, poi `npm run docs:sync`.

## Constitution Check

I, III, IV, V: non toccati, perché formato, versioni, permessi e audit non cambiano. II: il contratto del builder toglie un limite, senza cambiare forma; OpenAPI e tipi si aggiornano insieme. VI: il manuale si aggiorna nello stesso lavoro. Esito: PASS.

## Verifiche

Test Vitest su comando e componente; lint, build e `docs:check`; prova a schermo in Chrome. Le prove backend 019 coprono salvataggio e PDF.
