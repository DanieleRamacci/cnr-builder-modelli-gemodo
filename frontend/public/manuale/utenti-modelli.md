# Creare e pubblicare un modello

Questa guida è per chi ha il permesso di **gestore modelli** in un contesto.

## 1. Scegliere il contesto

Da **Contesti** si apre il contesto su cui lavorare (**Apri contesto**). Si vedono
solo i contesti in cui si ha il permesso di gestore.

## 2. L'elenco dei modelli

La pagina **Modelli** elenca i modelli del contesto. Si possono filtrare per
stato, lingua, tipologia, profilo e livello, e azzerare i filtri in un clic.

Da qui si crea un nuovo modello, si apre l'editor di un modello esistente, si
fanno avanzare le versioni (vedi il punto 5) e si elimina un modello. La
colonna **Creato da** dice chi ha creato ciascun modello; gli amministratori
trovano nel menu della riga anche lo **storico** delle azioni. Per creare
nuovi modelli serve almeno un'integrazione **connessa**: altrimenti la pagina lo
segnala.

## 3. Creare il modello: la categorizzazione

**Nuovo modello** apre tre passi: *Categorizzazione*, *Generazione struttura*,
*Editor documento*.

1. **Tipo documento**: l'elenco arriva dal vivo dall'integrazione.
2. **Livelli**: si scende nell'albero un livello alla volta (per esempio
   tipologia, poi profilo) fino a una foglia. Il riquadro *Categorizzazione
   corrente* riassume le scelte fatte.
3. **Attributi del modello**: sono le dimensioni dichiarate dalla foglia, come
   lingua o livello. Per ognuna si sceglie un valore. Dove l'amministratore lo
   consente si può lasciare *Nessun valore specifico*: il modello vale allora per
   tutti i valori.
4. **Campi del contratto**: a destra compaiono i campi della foglia; quelli
   obbligatori sono segnati.
5. **Genera modello** crea il modello in bozza e apre l'editor.

Se per quella categorizzazione esiste già un modello, GEMODO lo dice e mostra
*In cosa differisce*. Si può allora creare una **variante** (**Crea variante**).

## 4. Scrivere il documento: l'editor

L'editor mostra il documento come apparirà nel PDF.

- **Sezioni**: il documento è diviso in sezioni (per esempio "Premesse",
  "Art. 1"). Si aggiungono, si spostano su e giù e si rimuovono dal pannello
  *Sezioni del modello*.
- **Segnaposto**: scrivendo `/` nel testo si apre il menu dei segnaposto. Si
  scorre con le frecce, si inserisce con Invio, si chiude con Esc. Il pannello
  *Segnaposto* elenca tutti i campi disponibili, con la ricerca. Si possono usare
  solo i campi del modello. I gruppi di segnaposto si chiudono e si riaprono
  con la freccetta accanto al titolo.
- **Stile del blocco**: titolo, paragrafo, elenco, allineamento, grassetto e
  corsivo.
- **Elenco che riparte da 1**: nella stessa sezione la numerazione prosegue
  da un elenco all'altro. Per far ripartire un elenco premi il **tasto
  destro** sulla sua prima voce e scegli **Ricomincia elenco da 1** (o **da
  a**); **Continua la numerazione** toglie la ripartenza.
- **Interruzione di pagina**: forza l'inizio di una nuova pagina.
- **Intestazione e piè di pagina**: sono comuni a tutti i modelli dello stesso
  tipo documento e si modificano da *Modifica intestazione e piè di pagina* (vedi
  [Amministrazione](amministrazione.md#intestazione-e-pie-di-pagina)).
- **Salva documento** registra le modifiche.
- **Anteprima** e **Impaginazione** mostrano il PDF come verrà generato.
  **Salva documento** e **Anteprima** sono anche nella barra grigia, che resta
  in alto mentre scorri il documento.

Il riquadro **Pronto per la pubblicazione** segnala cosa manca prima di poter
pubblicare. Per esempio, un segnaposto che non corrisponde a un campo del
modello.

### Dividere in sezioni un bando incollato

1. Incolla in una sezione il testo intero, copiato dal PDF o da Word.
2. **Evidenzia un articolo** (o la parte che vuoi separare): sotto il testo
   compare **Sposta testo evidenziato in una nuova sezione**, che c'è anche con
   il tasto destro.
3. Il testo evidenziato diventa una sezione nuova, nello stesso punto del
   documento, con il nome della sua prima riga (lo puoi cambiare). Il testo
   prima resta nella sezione; quello dopo va in un'altra sezione, che segue.
   L'ordine del PDF non cambia; **Annulla** torna indietro in un passo.
4. Ripeti articolo per articolo. Ogni sezione riparte la numerazione da 1.

### Inserire il testo dei bandi figli

1. Incolla nella sezione il testo intero, copiato dal PDF o da Word.
2. **Evidenzia la parte che riguarda i sottobandi**: sotto il testo compare
   **Inserisci in sezione figlio** (c'è anche con il tasto destro). Il testo entra nel riquadro *Bando
   figlio*, nello stesso punto. Se invece la parte va riscritta, cancellala, e
   nel punto voluto premi il **tasto destro** e scegli **Aggiungi sezione figlio
   vuota**, oppure usa il **+** sul bordo della sezione. Con più liste si sceglie
   quale usare. Per il menu del browser tieni premuto Maiusc.
3. Nel riquadro vanno solo le etichette del bando figlio. Quelle del genitore
   sono segnate in rosso: selezionale e scegli al loro posto una del gruppo
   *Segnaposto bando figlio*, oppure scrivi `/`. Finché ce ne sono, il documento
   non si salva. I comandi in alto nel riquadro lo spostano, aggiungono testo
   comune prima o dopo, o lo rimuovono. Una sezione può avere più riquadri.
4. Salva e apri l’anteprima. Vedrai due copie di esempio nel punto scelto.
   Nel PDF generato, il contenuto comune compare una volta e la sottosezione
   si ripete per ogni figlio, nell’ordine dei dati ricevuti.

## 5. Dalla bozza alla pubblicazione

| Stato | Azione per avanzare |
|---|---|
| Bozza | **Invia in revisione** |
| In revisione | **Approva**: la versione resta pronta per la pubblicazione |
| Approvata | **Pubblica** |
| Pubblicata | da qui il sistema esterno può generare documenti |

Pubblicando una nuova versione, quella pubblicata in precedenza per la stessa
categorizzazione viene archiviata: c'è sempre una sola versione in uso.

Una versione pubblicata **non cambia** se poi il sistema esterno modifica i
propri campi: continua a chiedere i dati di quando è stata creata. Per adeguarla
si crea e si pubblica una nuova versione.

## 6. Versione inglese e varianti

- **Crea versione inglese**, in alto nell'editor del modello italiano, crea
  l'**edizione inglese collegata**: stesso testo e stessi campi, da tradurre,
  in bozza. È lo stesso di *Altre azioni → Crea modello derivato* con l'inglese
  già scelto. Se l'edizione inglese esiste già, al suo posto c'è **Edizione
  inglese già creata → Vai**, che la apre. Il sistema esterno genera italiano e
  inglese insieme e trova
  l'inglese attraverso il modello italiano: va pubblicata anche l'edizione
  inglese, e deve essere dello stesso tipo (bando singolo o multiplo). Un
  modello inglese creato a sé, senza il collegamento, non viene abbinato.
- **Crea variante**, in fondo ad *Altre azioni*, crea una **copia nella stessa
  lingua** con una differenza da descrivere (per esempio "senza prova
  preselettiva"). Non serve per l'inglese.
- Nell'elenco un'edizione collegata porta l'etichetta **edizione EN**.
- Un modello con edizioni collegate **non si elimina**: GEMODO dice quali sono,
  e vanno eliminate prima.

## Domande frequenti

**Non vedo il tipo documento o la categoria che mi serve.** L'elenco arriva dal
vivo dal sistema esterno: se non c'è lì, non c'è in GEMODO. Se l'integrazione
non risponde, va avvisato un amministratore.

**Il segnaposto che cerco non c'è.** I segnaposto sono i campi della foglia
scelta. Se il sistema esterno ha aggiunto un campo dopo la creazione della
versione, serve una nuova versione.

**Ho due campi con lo stesso nome.** Per i bandi con più articolazioni si usa il
bando multiplo: vedi [Contratto dati](../contratto-dati.md#campi-ripetibili-080).

**Il sistema esterno non propone il modello inglese.** Verificare che sia
l'edizione collegata del modello italiano (etichetta *edizione EN*), che sia
pubblicata e che sia dello stesso tipo, singolo o multiplo, del modello
italiano usato per il bando.
