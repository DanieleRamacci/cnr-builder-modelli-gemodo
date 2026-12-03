# Piano — Testo evidenziato in una nuova sezione, elenco che ricomincia

**Branch** `test` · **Specifica** [021](spec.md)

- **Formato** (`backend/app/documentale/schemas.py`). `ElementoElenco.ricomincia: bool = False`; contratto OpenAPI 002 e tipi generati (`frontend/scripts/genera-tipi-api.sh`).
- **PDF** (`backend/app/generazione/renderer.py`). `marcatori_elenchi` azzera il contatore del livello della voce che ricomincia.
- **Editor** (`documento-editor.ts`). Attributo `ricomincia` della voce, conversione da e verso i blocchi, `Contatore.voce` con la ripartenza (usato da `numeraElenchi` e dai marcatori dell’editor), divisione di una voce senza ripartenza, `comandoRicomincia`. `dividiInNuovaSezione` riusa `confineBlocco` della 020 e restituisce le tre parti come blocchi.
- **Menu** (`editor-sezione.component.ts`). Il menu sull’evidenziazione e quello del tasto destro valgono in ogni modello in bozza; le voci dipendono dal contesto. L’editor emette `nuovaSezione` con le parti.
- **Builder** (`modello-anteprima.component.ts`). `spostaInNuovaSezione` ricorda lo stato, sostituisce la sezione con le parti, dà nomi liberi e id nuovi alle sezioni nuove, porta il cursore nella sezione spostata.
- **Documentazione** `docs/formato-documentale.md`, `docs/utenti/modelli.md`, poi `npm run docs:sync`.

## Constitution Check

I (formato controllato): un campo booleano in più, con default, nel modello rigido; nessun contenuto libero. II: OpenAPI e tipi insieme. III, IV, V: versioni, permessi e audit invariati. VI: manuale e formato aggiornati. Esito: PASS.

## Verifiche

Test pytest su schema e renderer; Vitest su comandi, conversione e builder; lint, build, `docs:check`, test di allineamento della documentazione.
