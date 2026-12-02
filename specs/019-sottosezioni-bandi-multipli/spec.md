# Feature Specification: Sottosezioni ripetute nei bandi multipli

**Feature Branch**: `test`

**Created**: 2026-12-02

**Status**: Implementata nel branch `test`

**Input**: L’operatore può aggiungere, dentro una sezione del modello, una sottosezione in cui incollare un estratto di PDF con capoversi ed elenchi numerici e alfabetici. La sottosezione usa i segnaposto del bando figlio e si ripete nel punto scelto, una volta per ogni figlio.

## Stato verificato e perimetro

Il branch `test`, aggiornato da Baltig al commit `9b8cdbf`, contiene l’applicazione. Le specifiche [014](../014-articolazioni-bando/spec.md) e [017](../017-builder-bando-genitore-figlio/spec.md) hanno introdotto i bandi multipli e il selettore del tipo di sezione. La [018](../018-verifiche-prove-test/tasks.md) registra l’ultimo collaudo di quel flusso. L’analisi qui si basa sul codice di `test`.

| Area | Comportamento verificato | Impatto della modifica |
| --- | --- | --- |
| Builder | Il menu nell’intestazione assegna la ripetizione all’intera sezione. La scelta «Bando figlio» si disabilita se un’altra sezione usa già lo stesso campo. | La sezione contiene il testo comune. L’operatore inserisce e posiziona la parte ripetuta nel suo contenuto. |
| Incolla e numerazione | L’editor riconosce capoversi e marcatori come `1.`, `1)`, `a)` e `a.`. Da PDF in testo semplice ricompone le righe spezzate tramite euristiche. Editor e PDF calcolano i marcatori. | L’incolla deve funzionare dentro la sottosezione. Ogni copia deve avere la propria numerazione, mentre il testo comune prosegue nella stessa sezione. |
| Validazione e generazione | Il salvataggio verifica i segnaposto rispetto alla sezione o riga ripetuta. L’anteprima e la generazione espandono sezioni intere nell’ordine dei dati ricevuti. | I controlli devono riconoscere il contesto della sottosezione e la generazione deve espandere solo quel contenuto nel punto in cui è inserito. |

Riferimenti al codice del [builder](../../frontend/src/features/builder/modello-anteprima.component.ts), dell’[incolla](../../frontend/src/features/builder/frammenti.ts), della [validazione](../../backend/app/quality/document_model.py) e della [generazione](../../backend/app/generazione/renderer.py).

La modifica riguarda l’editor, il salvataggio del modello, l’anteprima e la generazione. GEBAN continua a inviare il bando genitore e la lista dei figli secondo il [contratto dati esistente](../../docs/contratto-dati.md#campi-ripetibili-080). GEMODO produce un unico PDF per il bando genitore, con i dettagli dei figli nei punti previsti dal modello. Sono fuori perimetro l’importazione di file PDF e il riconoscimento del testo nelle scansioni.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Inserire la parte del bando figlio nel punto giusto (P1)

Come operatore del builder, voglio scrivere il testo comune di un articolo e inserire al suo interno una sottosezione per i dati dei figli, così da tenere insieme l’articolo e i suoi dettagli.

**Prova indipendente**. Creare una sezione «Requisiti», scrivere due capoversi comuni, inserire la sottosezione tra i due, salvare e riaprire la bozza.

1. **Dato** un modello multiplo, **quando** aggiungo una sezione, **allora** posso scriverne subito il contenuto e usare «Aggiungi sottosezione bando figlio» nel punto desiderato. L’intestazione della sezione mostra il titolo e le normali azioni della sezione.
2. **Data** una sottosezione inserita tra due blocchi, **quando** la salvo e riapro il modello, **allora** la ritrovo nella stessa posizione, con il suo contenuto e l’indicazione «Si ripete per ogni bando figlio».
3. **Dato** il cursore dentro la sottosezione, **quando** apro il menu `/` o uso il pannello dei segnaposto, **allora** posso inserire i campi del figlio associato. Nel testo comune posso inserire i campi del genitore.
4. **Date** le sezioni «Requisiti» e «Sedi», **quando** aggiungo in entrambe una sottosezione collegata alla stessa lista, **allora** posso salvare entrambe e vedere i dettagli dei figli nei rispettivi punti del documento.
5. **Dato** un segnaposto già inserito, **quando** torno nello stesso contesto e riapro il menu `/` o il pannello, **allora** vedo che è già usato e posso inserirlo di nuovo.

### User Story 2 — Incollare un estratto di PDF mantenendo la struttura (P1)

Come operatore, voglio copiare un estratto da un PDF e incollarlo in una sola operazione, così da poter riutilizzare capoversi ed elenchi e inserire le etichette dove servono.

**Prova indipendente**. Incollare nella sottosezione un estratto con un capoverso iniziale, tre voci numeriche, due sottovoci alfabetiche e un capoverso finale. Usare un estratto con parole distribuite su più righe.

1. **Dati** gli appunti con confini e marcatori riconoscibili, **quando** incollo, **allora** vedo i capoversi e le voci nell’ordine di origine, con un solo marcatore per voce. Le sottovoci `a)` e `b)` restano sotto la voce numerica a cui appartengono.
2. **Dato** il testo incollato, **quando** separo due capoversi, cambio il rientro di una voce o sostituisco una sede con un segnaposto, **allora** la struttura resta modificabile e viene conservata al salvataggio.

### User Story 3 — Generare un solo PDF con le copie al loro posto (P1)

Come operatore, voglio verificare nell’anteprima che ciascun figlio riceva il proprio testo e che il PDF mantenga la sequenza dell’articolo.

**Prova indipendente**. Configurare una sezione con testo comune prima e dopo la sottosezione. Visualizzare l’anteprima e generare il PDF da un payload con due figli che hanno valori distinti.

1. **Dati** i figli in ordine `B, A`, **quando** genero, **allora** il PDF contiene il testo comune iniziale, l’intera copia per `B`, l’intera copia per `A` e il testo comune finale. Il titolo comune compare una volta.
2. **Date** liste numerate nella parte comune e nella sottosezione, **quando** ci sono due copie, **allora** ciascuna copia usa la propria sequenza e il successivo elenco comune riprende la sua numerazione. L’anteprima mostra lo stesso comportamento con due figli di esempio.
3. **Dati** due figli con valori diversi per la stessa etichetta, **quando** il PDF viene prodotto, **allora** ogni copia contiene i valori del proprio figlio. I campi facoltativi assenti seguono il comportamento previsto dal contratto dati.

### User Story 4 — Continuare a usare i modelli già creati (P2)

Come operatore, voglio poter riprendere una bozza con una sezione figlio esistente e continuare a generare documenti dalle versioni pubblicate.

1. **Data** una bozza precedente con una sezione interamente ripetuta, **quando** la riapro nella nuova interfaccia, **allora** ritrovo la parte ripetuta come sottosezione che contiene il testo precedente, nello stesso punto della sequenza delle sezioni e con lo stesso risultato nel PDF.
2. **Dati** una versione pubblicata in precedenza, un modello singolo e un modello multiplo con una riga di tabella ripetuta, **quando** li uso, **allora** i rispettivi flussi di anteprima o generazione conservano l’ordine dei contenuti, la numerazione e la sostituzione dei campi previsti per ciascun modello.
3. **Data** una sezione con una tabella a riga ripetuta nel testo comune e una tabella a righe fisse nella sottosezione, **quando** genero con due figli, **allora** la prima tabella ha una riga per figlio e ciascuna copia della seconda contiene solo i dati del figlio corrente.

### Edge Cases

- **Un solo figlio**. La sottosezione produce una sola copia. Una lista obbligatoria assente o vuota viene respinta secondo il contratto di generazione vigente.
- **Più liste dichiarate**. L’operatore sceglie la lista quando aggiunge la sottosezione. Con una sola lista l’associazione è automatica. È visibile il nome della lista quando serve a distinguere più gruppi.
- **Segnaposto nel contesto sbagliato**. Un campo del padre dentro la sottosezione, uno del figlio nel testo comune o un campo di un’altra lista viene segnalato indicando la sezione, la posizione e l’etichetta da correggere. La stessa regola vale per digitazione, incolla, menu `/` e trascinamento.
- **Appunti incompleti**. Il testo in chiaro può perdere marcatori, rientri o confini originali. Il builder conserva l’ordine delle righe ricevute, ricostruisce la struttura riconoscibile e lascia correggere capoversi e voci prima del salvataggio.
- **Sottosezione vuota**. Si può salvare in bozza. Per pubblicare, l’operatore deve compilarla o rimuoverla. Ogni lista obbligatoria deve risultare rappresentata almeno da una sottosezione con contenuto o da una riga di tabella ripetuta.
- **Ripetizione annidata**. Il builder impedisce di aggiungere una riga di tabella ripetuta o una seconda sottosezione dentro la sottosezione esistente. Il servizio respinge tali definizioni.
- **Salto di pagina**. Se una copia attraversa due pagine, il PDF mantiene l’ordine e i marcatori, prosegue il testo nella pagina successiva e riprende poi il contenuto comune.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**. In un modello multiplo il builder deve offrire «Aggiungi sottosezione bando figlio» nel corpo di ogni sezione, in sostituzione del selettore «Bando genitore / Bando figlio» dell’intestazione. Il modello singolo mantiene le azioni già disponibili.
- **FR-002**. La sottosezione deve poter stare a inizio sezione, tra due blocchi o a fine sezione. Il gestore può modificarne il contenuto, cambiarne la posizione tra i blocchi della stessa sezione e rimuoverla. Il salvataggio conserva l’ordine reciproco di sottosezione e blocchi comuni.
- **FR-003**. Una sezione può contenere una sottosezione ripetuta. Sezioni diverse possono usare la stessa lista di figli. Il builder deve associare la sottosezione a una lista dichiarata e mostrarne la ripetizione all’operatore. La sottosezione ripetuta è l’unico livello interno di ripetizione.
- **FR-004**. Nella sottosezione l’operatore deve poter incollare in un’unica azione capoversi ed elenchi da appunti di un PDF con testo selezionabile. Il testo risultante deve conservare l’ordine, i confini riconoscibili dei capoversi e la struttura delle liste numeriche e alfabetiche fino a due livelli. I normali comandi di modifica del testo e delle liste devono essere disponibili.
- **FR-005**. I comandi di inserimento dei segnaposto devono rendere disponibili quelli del genitore nel contenuto comune e quelli del figlio della lista associata nella sottosezione. Il sistema deve indicare quali segnaposto sono già usati e permetterne il riuso nel contesto valido.
- **FR-006**. Il sistema deve verificare posizione e lista di ogni segnaposto e segnalare l’origine di una violazione al salvataggio e prima della pubblicazione, anche se il contenuto è stato scritto a mano, incollato o inviato direttamente al servizio. I campi ripetibili sconosciuti e i blocchi ripetuti in modelli singoli devono essere rifiutati.
- **FR-007**. GEMODO deve produrre un unico PDF riferito al bando genitore. In ogni sezione il contenuto comune esce una volta. Nel punto della sottosezione, GEMODO inserisce una copia completa per elemento nell’ordine della lista ricevuta, popolata con i dati di quell’elemento.
- **FR-008**. Gli elenchi devono mantenere stile, ordine e gerarchia dall’editor al PDF. Ogni copia della sottosezione parte con i propri contatori. Il contenuto comune dopo la ripetizione riprende i contatori precedenti della stessa sezione, secondo le regole già previste per i titoli. La numerazione mantiene la continuità quando il testo va a capo pagina.
- **FR-009**. Il PDF di anteprima deve mostrare due figli di esempio distinguibili per lista, nello stesso ordine e nelle stesse posizioni previste per la generazione. L’editor mostra una sola sottosezione modificabile per inserimento.
- **FR-010**. Una sezione comune può continuare a usare le righe di tabella ripetute già disponibili e può ospitare anche una sottosezione. Nella sottosezione sono ammesse tabelle con righe fisse compilate con i dati del figlio corrente. Una riga ripetuta all’interno della sottosezione deve essere rifiutata.
- **FR-011**. Prima della pubblicazione ogni lista obbligatoria deve avere almeno una sottosezione con contenuto o una riga di tabella ripetuta. Per la generazione valgono l’attuale forma dei dati GEBAN e le relative regole di validazione, incluse liste vuote, campi mancanti e campi facoltativi.
- **FR-012**. Nel nuovo editor, per le bozze precedenti, l’intero corpo di una sezione in precedenza ripetuta deve restare disponibile come contenuto della sottosezione, senza perdita di ordine, formattazione o segnaposto. Le versioni pubblicate prima della modifica devono restare immutabili e generabili con la resa precedente. I PDF già prodotti conservano file, riferimenti e tracciabilità.

### Key Entities

- **Sezione del modello**. Contenitore ordinato del documento. Comprende contenuto comune e una sottosezione facoltativa.
- **Sottosezione bando figlio**. Parte della sezione con una posizione, una lista associata e contenuto modificabile, per esempio capoversi, elenchi e tabelle con righe fisse.
- **Bando figlio**. Un elemento della lista ricevuta da GEBAN, con codice, descrizione e valori dei campi del figlio.
- **Copia della sottosezione**. Contenuto espanso nel PDF per uno specifico figlio, nello stesso punto della sezione e con la propria numerazione.

### Esempio di resa

Con i figli **Milano** e **Roma** in questo ordine, una sola sezione «Art. 3 – Requisiti» rende il contenuto seguente. Ogni riga indentata appartiene alla sottosezione ripetuta.

```text
Art. 3 – Requisiti
1. La domanda si presenta online.

    Sede: Milano
    1. Titolo di studio
       a) Diploma
       b) Titolo equivalente
    2. Esperienza documentata

    Sede: Roma
    1. Titolo di studio
       a) Diploma
       b) Titolo equivalente
    2. Esperienza documentata

2. Si applicano i termini indicati nell’articolo successivo.
```

## Success Criteria *(mandatory)*

- **SC-001**. Un operatore crea una sezione con un capoverso prima e uno dopo la sottosezione, la sposta tra i blocchi, salva e ritrova la posizione esatta alla riapertura, utilizzando l’azione nel corpo della sezione.
- **SC-002**. In un estratto di prova con due capoversi all’interno della sottosezione, tre voci numeriche `1.`–`3.` e due sottovoci `a)`–`b)`, tutti i capoversi e le voci compaiono nell’ordine previsto dopo l’incolla, alla riapertura e nel PDF. Ogni voce mostra un solo marcatore.
- **SC-003**. Per richieste valide con uno, due e tre figli, viene prodotto un PDF per richiesta e ciascuna sottosezione compare esattamente una, due e tre volte rispettivamente. In un modello con due sottosezioni in sezioni diverse, entrambe seguono l’ordine ricevuto e il testo comune appare una volta per sezione.
- **SC-004**. I segnaposto di un altro contesto vengono segnalati in tutti i casi di prova: campo figlio nel testo comune, campo padre nella sottosezione e campo di un’altra lista nella sottosezione. Anche il salvataggio diretto viene respinto negli stessi casi.
- **SC-005**. Il confronto con il comportamento corrente copre un modello singolo, una tabella con riga ripetuta, una bozza con sezione interamente ripetuta e una versione pubblicata precedente. Ognuno conserva sequenza, valori e marcatori attesi nel PDF.

## Assumptions

- «Una sottosezione» è interpretato come una per sezione del documento, con possibilità di usare la stessa lista in più sezioni. Questo aggiorna i requisiti 017 FR-001–FR-003 per la composizione dei nuovi modelli.
- La sottosezione si inserisce tra blocchi completi. Per posizionarla in mezzo a un capoverso o a un elenco l’operatore può prima dividere il contenuto in blocchi.
- I numeri e le lettere sono calcolati dal documento come oggi. Se si incolla un estratto che in origine parte dal punto `4.`, il punto entra nella sequenza della destinazione. L’ordine delle voci e il rapporto tra voce e sottovoci vanno preservati.
- Al piano tecnico spettano il formato documentale della sottosezione, la compatibilità delle operazioni del builder che salvano o copiano i modelli, il riuso dell’incolla e l’allineamento di contratto e documentazione del builder. Il contratto GEBAN per i dati dei figli è quello esistente.
