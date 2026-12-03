# Feature Specification: Testo evidenziato in una nuova sezione, elenco che ricomincia

**Feature Branch**: `test`

**Created**: 2026-12-03

**Status**: Implementata nel branch `test`, da collaudare

**Input**: «Per facilitare la creazione di un bando i colleghi copiano e incollano l’intero PDF in una sezione, poi evidenziando man mano le varie parti scelgono, col tasto destro o dal menu che compare, se metterle in una sezione normale fuori dalla sezione corrente oppure in una sezione figlio. Serve a mantenere l’ordine del PDF. Oggi la numerazione 1, 2, 3 / a, b, c non riparte: se nella sezione c’è un secondo elenco, continua quello iniziale, come se in una sezione potesse esserci un solo elenco.»

## Stato verificato e perimetro

| Area | Comportamento attuale | Perché non basta |
| --- | --- | --- |
| Dividere il testo incollato | La 020 porta il testo evidenziato in una sezione figlio. Per una sezione normale bisogna aggiungere una sezione, tagliare e incollare. | Con un bando di decine di articoli il taglia e incolla è lungo e sbaglia l’ordine. |
| Menu sull’evidenziazione e tasto destro | Solo nei modelli multipli e solo per la sezione figlio. | Un modello singolo non ha nessun comando sul testo evidenziato. |
| Numerazione | Il primo livello prosegue in tutta la sezione e riparte solo a inizio sezione, dopo un `TITOLO` o dopo un elenco puntato (`numeraElenchi`, `marcatori_elenchi`). | Due elenchi separati da un capoverso diventano 1, 2, 3, 4: non si può far ripartire da 1 (o da a) il secondo. |

Fuori perimetro: rotte API, base dati, permessi, contratto dati GEBAN, la regola che fa proseguire i commi fra capoversi (resta quella di oggi).

## Clarifications

### Session 2026-12-03

- Q: Come si chiama il comando? → A (utente): «Sposta testo evidenziato in una nuova sezione».
- Q: La numerazione riparte da sola dopo un capoverso o con un comando? → A (utente): con un comando che fa ripartire l’elenco da 1 (o da a). La regola automatica romperebbe i commi che oggi proseguono apposta.
- Q: Dove va la nuova sezione? → A: subito dopo la parte che resta, così l’ordine del PDF non cambia. Il testo prima dell’evidenziazione resta nella sezione; quello dopo va in un’altra sezione nuova, che segue. Se prima non c’è testo, la sezione corrente tiene il testo che segue e la nuova la precede.
- Q: Che nome prende la nuova sezione? → A: la prima riga del testo che contiene (di solito il titolo dell’articolo), accorciata; si può rinominare come ogni sezione.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Dividere il PDF incollato in sezioni (P1)

Come operatore, incollo tutto il bando in una sezione ed evidenzio un articolo alla volta per farne una sezione.

**Prova indipendente**. Incollare tre articoli in una sezione, evidenziare il secondo e scegliere il comando.

1. **Dato** del testo evidenziato nel testo comune di una sezione, **quando** rilascio il mouse o premo il tasto destro, **allora** vedo «Sposta testo evidenziato in una nuova sezione», anche in un modello singolo.
2. **Dato** il secondo di tre articoli evidenziato, **quando** scelgo il comando, **allora** ho tre sezioni nell’ordine del PDF: il primo articolo nella sezione di prima, il secondo in una sezione nuova, il terzo in un’altra sezione nuova.
3. **Dato** il primo articolo evidenziato, **quando** scelgo il comando, **allora** il primo articolo è in una sezione nuova, prima della sezione di partenza, che tiene il resto.
4. **Dato** un’evidenziazione che comincia o finisce a metà di un capoverso o di una voce, **quando** scelgo il comando, **allora** la riga si divide in quel punto, senza perdere testo, formattazione o etichette.
5. **Data** la divisione appena fatta, **quando** premo Annulla, **allora** torno alla sezione unica in un passo.
6. **Dato** che tutta la sezione è evidenziata, **quando** scelgo il comando, **allora** un messaggio dice che il testo è già tutta la sezione.

### User Story 2 — Far ripartire un elenco da 1 o da a (P1)

1. **Data** una voce numerata o a lettere, **quando** premo il tasto destro su di essa, **allora** vedo «Ricomincia elenco da 1» (o «da a»).
2. **Dato** il comando scelto, **quando** guardo l’editor, l’anteprima e il PDF, **allora** quella voce è 1. (o a)) e le seguenti proseguono da lì.
3. **Data** una voce che ricomincia, **quando** premo il tasto destro su di essa, **allora** vedo «Continua la numerazione», che toglie la ripartenza.
4. **Dato** Invio alla fine di una voce che ricomincia, **quando** scrivo la voce nuova, **allora** questa prosegue la numerazione e non ricomincia.

### Edge Cases

- **Evidenziazione che comincia o finisce in un riquadro figlio**: il comando non compare. Un riquadro compreso per intero si sposta con il testo.
- **Evidenziazione dentro una sola tabella**: il comando non compare; se tocca solo in parte una tabella, la comprende intera (come la 020).
- **Nome già usato**: si aggiunge un progressivo, come per «Aggiungi sezione».
- **Testo senza parole nella prima riga** (una tabella): la sezione si chiama `sezione-N`.
- **Voce puntata**: non offre «Ricomincia», perché non ha numero.
- **Voce di secondo livello**: ricomincia il secondo livello.
- **Modello in sola lettura**: nessun comando.

## Requirements *(mandatory)*

- **FR-001**. Con testo comune evidenziato, in qualunque modello in bozza, il menu sull’evidenziazione e quello del tasto destro devono offrire «Sposta testo evidenziato in una nuova sezione», accanto ai comandi della 020 nei multipli.
- **FR-002**. Il comando divide la sezione nei punti dell’evidenziazione (con la regola di divisione della 020) e porta il testo evidenziato in una sezione nuova nello stesso punto del documento; il testo che segue, se c’è anche testo prima, va in un’altra sezione nuova.
- **FR-003**. Nessun testo, formattazione, etichetta o riquadro deve andare perso; l’operazione si annulla in un passo.
- **FR-004**. La nuova sezione prende come nome la prima riga del suo testo (al massimo 60 caratteri), unico nella versione; il cursore va al suo inizio.
- **FR-005**. Una voce di elenco può portare `ricomincia: true`. Il suo contatore, al suo livello, riparte: la voce è 1. o a), e le seguenti proseguono da lì. Editor, anteprima e PDF applicano la stessa regola.
- **FR-006**. Il tasto destro su una voce numerata o a lettere offre «Ricomincia elenco da 1» / «da a», o «Continua la numerazione» se la voce ricomincia già.
- **FR-007**. Dividere una voce che ricomincia (Invio o un comando di divisione) non deve far ricominciare la parte dopo.
- **FR-008**. Il formato documentale accetta `ricomincia` sulle voci e il server lo conserva; un documento senza il campo resta valido e invariato.

## Success Criteria *(mandatory)*

- **SC-001**. Un bando incollato in una sezione si divide in N sezioni con N comandi, senza taglia e incolla.
- **SC-002**. Il testo del documento composto prima e dopo la divisione è identico.
- **SC-003**. Due elenchi separati da un capoverso, il secondo con «Ricomincia», escono 1, 2 / 1, 2 nell’editor e nel PDF.

## Assumptions

- Le liste di elenchi a lettere e a numeri condividono il contatore, come oggi; «Ricomincia» è il modo per separarle.
