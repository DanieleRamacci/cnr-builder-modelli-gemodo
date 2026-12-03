# Feature Specification: Sottosezione bando figlio nel punto del testo

**Feature Branch**: `test`

**Created**: 2026-12-02

**Status**: Implementata nel branch `test`, da collaudare

**Input**: «Nell’aggiungere una sezione, dentro c’è un più per aggiungere una sottosezione figlio a quella sezione. Copio e incollo un paragrafo intero dal PDF o dal modello Word, che contiene una parte relativa ai sottobandi. A ridosso di quella parte la cancello e voglio aggiungere, in quel punto del testo, una sezione bando figlio dove vanno solo le etichette del sottobando.»

## Stato verificato e perimetro

La [019](../019-sottosezioni-bandi-multipli/spec.md) ha introdotto la sottosezione ripetuta: formato, validazione, anteprima e PDF fanno ciò che serve e restano invariati. Il limite è nell’editor.

| Area | Comportamento della 019 | Perché non basta |
| --- | --- | --- |
| Dove si aggiunge | Un pulsante di testo sotto la sezione. | Il comando è lontano dal punto in cui si lavora; non c’è il «più» dentro la sezione. |
| Punto d’inserimento | Prima o dopo il blocco intero. In un elenco, dopo tutto l’elenco. | Tolta la voce 2 di un elenco, la sottosezione finisce dopo l’ultima voce. Un capoverso non si può dividere. |
| Riga svuotata | Resta nel testo accanto alla sottosezione. | Chi ha cancellato la parte deve togliere anche la riga vuota. |
| Comandi | Cinque pulsanti sotto la sezione. | Non si vede che agiscono sul riquadro tratteggiato. |
| Etichette | Il gruppo del genitore, spento, precede quello del figlio. | Dentro la sottosezione le etichette utili sono in fondo al pannello. |

Fuori perimetro: struttura del formato documentale, rotte API, resa PDF e contratto dati GEBAN.

## Clarifications

### Session 2026-12-02

Decisioni prese dalla richiesta e dalla 019, da confermare al collaudo.

- Q: La parte dei sottobandi viene trasformata in sottosezione o cancellata? → A (utente, 2026-12-02): «Evidenzio un blocco di testo e col tasto destro, oppure con un menu che esce, lo aggiungo dentro una sezione figlio; poi sostituisco le etichette». L’evidenziazione è il percorso principale; il «+» resta per una sottosezione vuota.
- Q: Tasto destro o menu? → A (utente, 2026-12-02): evidenziando il testo, «Inserisci in sezione figlio»; con il cursore, tasto destro e «Aggiungi sezione figlio vuota».
- Q: Che cosa succede se il cursore è dentro un capoverso o un elenco? → A: Il testo si divide in quel punto. La parte seguente resta comune; gli elenchi proseguono la numerazione.
- Q: Quante sottosezioni per sezione? → A (utente, 2026-12-02): più di una. Supera 019 FR-003 e la sua assunzione sulla cardinalità.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Il «+» nel punto del testo (P1)

Come operatore, incollo un articolo intero, cancello la parte dei sottobandi e in quel punto aggiungo la sottosezione bando figlio.

**Prova indipendente**. Incollare un articolo con un elenco di tre voci, cancellare il testo della seconda e premere «+».

1. **Data** una sezione di un modello multiplo, **quando** metto il cursore nel testo, **allora** vedo un «+» sul bordo della sezione all’altezza del cursore.
2. **Dato** il cursore su una riga svuotata, **quando** premo «+», **allora** la sottosezione prende il posto della riga.
3. **Dato** il cursore tra due voci di un elenco, **quando** premo «+», **allora** la sottosezione sta tra le due voci; le voci seguenti proseguono la numerazione.
4. **Dato** il cursore a metà di un capoverso, **quando** premo «+», **allora** il testo precedente resta sopra e quello seguente sotto, senza perdere testo o formattazione.
5. **Data** una sezione appena aggiunta, **quando** la guardo, **allora** il «+» è già visibile.

### User Story 1b — Evidenziare un blocco e farne la sottosezione (P1)

Come operatore, incollo un articolo intero, evidenzio la parte dei sottobandi e la metto nella sottosezione, poi sostituisco le etichette.

1. **Dato** del testo evidenziato nella parte comune, **quando** rilascio il mouse (o seleziono da tastiera), **allora** esce un menu con «Inserisci in sezione figlio».
2. **Data** l’evidenziazione di capoversi o voci, anche parziali, **quando** scelgo il comando, **allora** quel testo, con la sua formattazione, è nella sottosezione nello stesso punto e il resto è invariato.
3. **Data** un’etichetta del genitore nel testo spostato, **quando** guardo la sottosezione, **allora** è segnata in rosso finché non la sostituisco.

### User Story 2 — Riconoscere e gestire il riquadro (P1)

1. **Data** una sottosezione, **quando** la guardo, **allora** il riquadro ha un’intestazione «Bando figlio» che dice che si ripete, con il nome della lista se ce n’è più di una, e i comandi per spostarla, aggiungere testo comune prima o dopo e rimuoverla.
2. **Dato** un comando del riquadro, **quando** lo uso con mouse o tastiera, **allora** agisce su quella sottosezione e si può annullare.

### User Story 3 — Solo le etichette del sottobando (P1)

1. **Dato** il cursore nella sottosezione, **quando** guardo il pannello dei segnaposto, **allora** il gruppo del genitore è chiuso, quello del figlio è aperto e utilizzabile, e un avviso dice che qui vanno solo le sue etichette.
2. **Dato** il cursore nel testo comune, **quando** guardo il pannello, **allora** il gruppo del genitore è aperto e utilizzabile e quello del figlio non è utilizzabile.

### Edge Cases

- **Più liste**. Il «+» apre la scelta della lista; con una sola lista inserisce subito.
- **Cursore in una tabella**. La sottosezione va dopo la tabella.
- **Cursore dentro un’etichetta** `{{campo}}`. L’etichetta resta intera: il testo si divide dopo di essa.
- **Evidenziazione dentro una sola tabella**. Il menu non compare. Se l’evidenziazione tocca solo in parte una tabella, la comprende intera. Con una riga già ripetuta il comando spiega perché non si può.
- **Sezione mai toccata**. La sottosezione va in fondo.
- **Cursore in un riquadro**, **modello singolo** o **versione in sola lettura**. Il «+» e il menu non compaiono; il tasto destro è quello del browser, come con Maiusc.
- **Evidenziazione che tocca un riquadro**. Il menu sull’evidenziazione non compare: i riquadri non si annidano.

## Requirements *(mandatory)*

- **FR-001**. In un modello multiplo in bozza ogni sezione deve mostrare, fuori dai riquadri, un «+» all’altezza del cursore, o in fondo se non è mai stata toccata. Sostituisce il pulsante sotto la sezione (019 FR-001).
- **FR-002**. Il «+» deve inserire nel punto del cursore: al posto di una riga vuota, prima o dopo una riga se il cursore è a un suo estremo, dividendola altrimenti. Supera l’assunzione 019 sull’inserimento tra blocchi completi.
- **FR-003**. L’inserimento non deve cancellare testo, formattazione o etichette, e deve potersi annullare in un passo.
- **FR-004**. Il riquadro deve contenere i propri comandi, usabili anche da tastiera, al posto dei pulsanti sotto la sezione.
- **FR-005**. Il pannello dei segnaposto deve seguire il contesto del cursore come in US3.
- **FR-007**. In un modello multiplo in bozza, con testo comune evidenziato, deve comparire un menu che trasforma quel testo nella sottosezione, senza perdere testo, formattazione o etichette, annullabile in un passo. Il menu non deve comparire mentre si trascina.
- **FR-008**. Nella sottosezione le etichette che non sono della sua lista devono essere segnate in rosso con il motivo.
- **FR-009**. Il clic su un’etichetta del pannello non deve andare perso mentre è in corso un salvataggio.
- **FR-010**. Una sezione può contenere più sottosezioni, anche della stessa lista. Salvataggio, anteprima e PDF devono mantenerne l’ordine, ripetendo ciascuna nel suo punto con contatori propri.
- **FR-011**. Nel testo comune il tasto destro deve offrire «Inserisci in sezione figlio» sul testo evidenziato e «Aggiungi sezione figlio vuota» altrove, nel punto del clic; anche da tastiera con il tasto menu.
- **FR-006**. Salvo la cardinalità di FR-010, formato salvato, controlli del server e PDF devono restare quelli della 019.

## Success Criteria *(mandatory)*

- **SC-001**. Da un articolo incollato, l’operatore ottiene la sottosezione al posto della parte cancellata con un solo clic.
- **SC-002**. Nei casi di prova (riga vuota, inizio, fine e metà di un capoverso, tra due voci, tabella, etichetta) il testo comune prima e dopo l’inserimento è identico.
- **SC-004**. Evidenziato il blocco, la sottosezione si ottiene con un solo clic.
- **SC-003**. Dopo il salvataggio la sottosezione si trova nello stesso punto, e le prove 019 su salvataggio e PDF restano valide.

## Assumptions

- Dividere una voce di elenco produce due voci, come il tasto Invio.
