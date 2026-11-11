# Contratto dati: discovery, campi e validazione

Questa pagina è il **riferimento unico** per chi integra un sistema esterno con
GEMODO e per gli agenti che leggono questa documentazione.
Descrive la grammatica generica con cui un sistema esterno dichiara come è
organizzato il proprio dominio e quali dati servono, come GEMODO la verifica e
come valida i dati che riceve per generare un documento.

Vale per qualunque sistema, contesto e tipo documento. I valori concreti del
primo caso, il bando di concorso di GEBAN, sono in [Caso GEBAN](casi/geban.md);
qui gli esempi sono volutamente generici o di più domini.

| Versione del contratto discovery | Stato |
|---|---|
| **0.8.0** | **Attiva.** È quella che GEMODO applica oggi. Aggiunge il campo ripetibile (casi multipli, per esempio le articolazioni di un bando) e rende non conformi le chiavi sconosciute dentro un campo (spec `014`). Le sezioni che la descrivono sono marcate *0.8.0*. |
| 0.7.0 | Precedente. Ogni albero valido con la 0.7.0 resta valido, salvo i campi con chiavi sconosciute, che prima venivano scartate in silenzio. |

Fonti autorevoli, in ordine:

1. il contratto OpenAPI dell'endpoint discovery, pubblicato su
   `/docs/geban-discovery-endpoint`
   (sorgente `specs/010-configurazione-cataloghi-integrazioni/contracts/geban-discovery-endpoint.openapi.yaml`);
2. per la 0.8.0, lo schema
   `specs/014-articolazioni-bando/contracts/discovery-0.8.0.schema.json` e gli
   esempi nella stessa cartella;
3. il codice che li applica: `backend/app/discovery/schemas.py` (lettura del
   discovery) e `backend/app/validation/service.py` (validazione dei dati).

Le rotte, l'autenticazione e il flusso di chiamate sono in
[Integrare un sistema esterno](integrazione-sistema-esterno.md); l'elenco
completo delle API in [Riferimento API](riferimento-api.md).

## In una frase

L'integratore descrive la **forma** (un albero di categorie che finisce in
foglie con i campi), GEMODO salva una **copia** dei campi in ogni versione di
modello, e poi valida i **valori** che l'integratore invia contro quella copia.

```text
  DISCOVERY (integratore)          MODELLO (GEMODO)               DATI (integratore)
  albero vivo, letto a ogni   ->   la versione salva i campi  ->  /documenti/valida
  operazione: categorie,           scelti dalla foglia: e' una    /documenti/genera
  dimensioni, campi                copia, non un riferimento      { "dati": {...} }
  "che forma hanno i dati"         "cosa chiede questo modello"   "i valori di questo documento"
```

Tre conseguenze:

- l'albero può cambiare quando vuole l'integratore; GEMODO lo rilegge dal vivo;
- un modello già pubblicato non cambia se l'albero cambia: valida sempre con i
  campi di quando è stato creato;
- la validazione dei dati non legge il discovery: legge la copia del modello.

## Struttura generica del discovery

Un solo URL `GET`, che risponde con un oggetto JSON. Ogni chiave è un codice di
tipo documento; ogni valore è un albero di nodi a profondità libera.

```json
{
  "<CODICE_TIPO_DOCUMENTO>": {
    "validita": "2026-10-07T08:00:00Z",
    "nodi": [
      {
        "codice": "<codice livello 1>",
        "descrizione": "<testo leggibile>",
        "tipo_livello": "<nome libero del livello>",
        "figli": [
          {
            "codice": "<codice livello 2>",
            "descrizione": "...",
            "figli": [
              {
                "codice": "<codice foglia>",
                "descrizione": "...",
                "<dimensione>": ["<valore>", "<valore>"],
                "campi": [
                  {
                    "codice": "<codice campo>",
                    "etichetta": "<testo per il gestore>",
                    "tipo": "string",
                    "obbligatorio": true,
                    "ordine": 1
                  }
                ]
              }
            ]
          }
        ]
      }
    ]
  }
}
```

- **Categorizzazione:** quanti livelli e quanti rami decide l'integratore. Un
  tipo documento può avere un livello, due o più. GEMODO non assume un numero
  fisso.
- **Foglia:** è il nodo che porta i `campi`. Un modello si crea sempre su una
  foglia, identificata dal percorso completo dei codici dalla radice.
- **Dimensioni:** sono attributi della foglia con una lista di stringhe, per
  esempio `livelli_possibili`, `lingue` o `area_geografica`. Distinguono più
  modelli sulla stessa foglia.
- **Campi:** il contratto dati della foglia, cioè quali valori servono per
  generare un documento.

Più tipi documento possono stare nella stessa risposta, ciascuno con la propria
chiave: vedi la sezione seguente.

## Più tipi documento e più contesti

La grammatica non è legata al bando. Le regole sono tre.

- **Un discovery per integrazione, non per tipo documento.** La risposta è
  una mappa: ogni chiave è un tipo documento. Lo stesso discovery può
  dichiarare quanti tipi vuole, ognuno con il proprio albero, le proprie
  dimensioni e i propri campi. GEMODO li verifica tutti a ogni test di
  connessione.
- **Un tipo documento appartiene a una sola integrazione.** Due discovery non
  possono dichiarare lo stesso codice (`TIPO_DOCUMENTO_ALTRA_INTEGRAZIONE`).
- **Un contesto può avere più integrazioni.** Un altro ufficio o un altro
  sistema si aggiunge con un proprio contesto e un proprio discovery, nello
  stesso formato.

```text
Contesto "geban"
 └─ Integrazione GEBAN ── un solo URL discovery
     ├─ BANDO_CONCORSO            (2 livelli: tipologia, profilo; lingua e livello)
     ├─ AVVISO_MOBILITA           (1 livello, nessuna dimensione)          esempio
     └─ CONTRATTO_COLLABORAZIONE  (3 livelli; dimensione area_geografica)  esempio

Contesto "altro-ufficio"                                                   esempio
 └─ Integrazione "Altro sistema" ── il suo URL discovery, stesso formato
     └─ <i suoi tipi documento>
```

| Relazione | Regola |
|---|---|
| Integrazione → tipi documento | Uno o più, tutti nella stessa risposta |
| Tipo documento → integrazione | Esattamente una |
| Contesto → integrazioni | Una o più |
| Permessi | Valgono nel contesto che li concede: chi ha ruoli solo in `geban` non vede i modelli di `altro-ufficio` |

**Un solo discovery con tre tipi documento.** Oggi il discovery GEBAN dichiara
solo `BANDO_CONCORSO`. Gli altri due tipi sono esempi di cosa potrebbe
aggiungere nella stessa risposta, senza alcuna modifica a GEMODO:

- `AVVISO_MOBILITA` ha un solo livello e nessuna dimensione: la foglia è
  direttamente un nodo radice;
- `CONTRATTO_COLLABORAZIONE` ha tre livelli con nomi propri e una dimensione
  nuova, `area_geografica`, di cui l'amministratore imposterà la policy.

```json
{
  "BANDO_CONCORSO": {
    "validita": "2026-10-07T08:00:00Z",
    "nodi": [
      {
        "codice": "TD",
        "descrizione": "Tempo Determinato",
        "tipo_livello": "tipologia",
        "figli": [
          {
            "codice": "RICERCATORE",
            "descrizione": "Ricercatore",
            "tipo_livello": "profilo",
            "livelli_possibili": ["I", "II", "III"],
            "lingue_possibili": ["IT", "EN"],
            "campi": [
              { "codice": "codice_bando", "etichetta": "Codice bando", "tipo": "string", "obbligatorio": true, "ordine": 1 },
              { "codice": "numero_posti", "etichetta": "Numero posti", "tipo": "number", "obbligatorio": true, "ordine": 2 }
            ]
          }
        ]
      }
    ]
  },
  "AVVISO_MOBILITA": {
    "validita": "2026-10-07T08:00:00Z",
    "nodi": [
      {
        "codice": "INTERNA",
        "descrizione": "Mobilità interna",
        "campi": [
          { "codice": "codice_avviso", "etichetta": "Codice avviso", "tipo": "string", "obbligatorio": true, "ordine": 1 },
          { "codice": "data_scadenza", "etichetta": "Scadenza domande", "tipo": "date", "obbligatorio": true, "ordine": 2 },
          { "codice": "telelavoro", "etichetta": "Telelavoro ammesso", "tipo": "boolean", "obbligatorio": false, "ordine": 3 }
        ]
      }
    ]
  },
  "CONTRATTO_COLLABORAZIONE": {
    "validita": "2026-10-07T08:00:00Z",
    "nodi": [
      {
        "codice": "RICERCA",
        "descrizione": "Attività di ricerca",
        "tipo_livello": "area",
        "figli": [
          {
            "codice": "ASSEGNO",
            "descrizione": "Assegno di ricerca",
            "tipo_livello": "tipologia",
            "figli": [
              {
                "codice": "POST_DOC",
                "descrizione": "Post-dottorato",
                "tipo_livello": "profilo",
                "area_geografica": ["NORD", "CENTRO", "SUD"],
                "campi": [
                  { "codice": "nominativo", "etichetta": "Nominativo", "tipo": "string", "obbligatorio": true, "ordine": 1 },
                  { "codice": "importo_annuo", "etichetta": "Importo annuo", "tipo": "number", "obbligatorio": true, "ordine": 2, "validazione": { "minimum": 0 } },
                  { "codice": "data_inizio", "etichetta": "Data di inizio", "tipo": "date", "obbligatorio": true, "ordine": 3 }
                ]
              }
            ]
          }
        ]
      }
    ]
  }
}
```

Ogni tipo si cerca nel catalogo per conto proprio, per esempio
`tipo_documento=CONTRATTO_COLLABORAZIONE&codice_tipologia=ASSEGNO&profilo=POST_DOC&dimensione[area_geografica]=NORD`.

**Un altro contesto.** Se gli stessi contratti li gestisse un altro ufficio,
con il proprio sistema e i propri utenti, `CONTRATTO_COLLABORAZIONE` starebbe
nel discovery di quel sistema invece che in quello di GEBAN. L'amministratore
creerebbe un'integrazione nel contesto `altro-ufficio` e ACE assegnerebbe quel
contesto ai suoi utenti. Il JSON avrebbe la stessa forma: cambia solo chi lo
espone e chi ha i permessi.

## Regole del nodo

| Regola | Se violata |
|---|---|
| `codice` (non vuoto) e `descrizione` sempre presenti | non conforme |
| `figli` **oppure** `campi`, mai entrambi e mai nessuno dei due | non conforme |
| `codice` unico fra i fratelli (e fra i nodi radice) | non conforme |
| `codice` dei campi unico nella foglia | non conforme |
| `livelli_possibili`, `livello_base`, `lingue_possibili` solo sulle foglie | non conforme |
| Valori duplicati in `livelli_possibili` o `lingue_possibili` | non conforme |
| `livello_base` deve stare fra i `livelli_possibili` | non conforme |
| `validita` è una data ISO 8601 con fuso orario | non conforme |
| `tipo_livello` | facoltativo, nome libero; non serve a camminare l'albero (vedi sotto) |

Alias accettati per compatibilità: `lingue` per `lingue_possibili` (con `ENG`
per `EN`) e `livelloBase` per `livello_base`. Se arrivano sia l'alias sia il
nome canonico con valori diversi, la risposta è non conforme.

**`tipo_livello` e la ricerca nel catalogo.** L'albero si cammina solo con
`figli` e `campi`, qualunque nome abbiano i livelli. Due valori però hanno un
effetto: quando si crea un modello, GEMODO ne ricava i due filtri con cui un
sistema esterno lo cercherà nel catalogo.

- `profilo`: il codice del nodo del percorso con `tipo_livello: "profilo"`;
  se non c'è, il codice della foglia.
- `codice_tipologia`: il codice del nodo con `tipo_livello: "tipologia"`; se
  non c'è, resta vuoto.

Il catalogo non cerca per percorso completo. Se lo stesso codice di foglia
compare in più rami, per avere una ricerca univoca si marcano i livelli con
`tipologia`/`profilo` oppure si usano codici di foglia unici nel tipo documento.

**Chiavi sconosciute sul nodo:** non fanno fallire la risposta.

- Se portano una lista non vuota di stringhe diventano **dimensioni**, mostrate
  all'amministratore come "non configurate" finché non ne imposta la policy.
- Altrimenti sono conservate ma non usate.

## Il campo: grammatica chiusa

La forma di un campo è identica a qualunque livello e per qualunque tipo
documento. È l'unica parte del contratto che non varia.

| Chiave | Obbligatoria | Significato |
|---|---|---|
| `codice` | sì | Identificativo tecnico. È la chiave del valore nei `dati` e il nome del segnaposto nel modello. Unico nella foglia. |
| `etichetta` | sì | Testo mostrato al gestore nel builder. |
| `tipo` | sì | `string`, `number`, `date` (data ISO 8601, es. `2026-10-07`), `boolean`, `array`, `object`. Non esiste un tipo `enum`: le opzioni vanno in `validazione`. |
| `obbligatorio` | sì | Se `true`, i dati di generazione devono contenere un valore non nullo. |
| `ordine` | sì | Intero da 1 in su: ordine di presentazione. |
| `descrizione` | no | Spiegazione del campo. |
| `lingua` | no | `IT` o `EN`. Dalla 0.7.0 la lingua sta sulla foglia; sul campo vale solo come restrizione a una lingua sola. |
| `validazione` | no | Vincoli (`minLength`, `minimum`, …) o riferimento a un attributo del profilo (`{"fonte_opzioni": "profilo.livelli_possibili"}`). |
| `campi` | no, *0.8.0* | Solo su `tipo: "array"`: i sotto-campi di ogni elemento. Vedi [Campi ripetibili](#campi-ripetibili-080). |

### Chiavi non previste dentro un campo

| | 0.7.0 (prima) | 0.8.0 (attiva, spec `014`) |
|---|---|---|
| `campi` su un campo `array` | **scartata in silenzio** | letta: sotto-campi del campo ripetibile |
| `campi` su un campo non `array` | scartata in silenzio | **non conforme** |
| Altra chiave sconosciuta | scartata in silenzio | **non conforme**, con nome della chiave e percorso |
| Chiave che inizia con `_` (es. `_comment`) | scartata | ignorata come annotazione |

Il passaggio da "scartata" a "non conforme" serve perché un dato che
l'integratore pensa di inviare non sparisca senza che nessuno se ne accorga.
Un discovery che usa sui campi solo le chiavi della tabella resta conforme
anche con la 0.8.0. Il discovery GEBAN di test lo è, verificato il 2026-10-07 e
di nuovo il 2026-10-26 su tutte le 65 foglie ([Caso GEBAN](casi/geban.md)).

## Verifica di conformità del discovery

Quando un amministratore registra l'URL dell'integratore, GEMODO esegue il
**test di connessione**. Il test legge la risposta e controlla le regole sopra.
L'esito è:

- `CONFORME`: l'integrazione diventa `CONNESSA` e si possono creare modelli;
- `NON_CONFORME`: forma non rispettata. L'esito elenca gli errori con il
  **percorso** del punto difforme;
- `NON_RAGGIUNGIBILE`: errore di rete, timeout o risposta HTTP diversa da 200.

Il test controlla la **forma**, non i valori. Una risposta con tipologie,
profili o campi diversi dagli esempi è conforme, se rispetta la grammatica.

Limiti della lettura: il tempo massimo è il timeout dell'integrazione (da 1 a
10 secondi, 5 se non indicato), al massimo 2 MiB di JSON, 64 pagine, 64
livelli. Superare i limiti di dimensione rende la risposta non conforme; il
timeout la rende non raggiungibile. Durante l'uso gli stessi controlli
producono `DISCOVERY_NON_CONFORME` (HTTP 502), `DISCOVERY_NON_DISPONIBILE`
(HTTP 503) o `DISCOVERY_TIMEOUT` (HTTP 504); sono esiti di GEMODO, non errori
che l'integratore deve emettere.

## Cosa può cambiare l'integratore senza toccare GEMODO

| Cambiamento nel discovery | Effetto |
|---|---|
| Nuovo ramo o nuova foglia | Visibile subito nel builder: si possono creare modelli sulla nuova foglia. |
| Più livelli in un ramo | Nessuna modifica: la profondità è libera. |
| Nuova dimensione sulla foglia (es. `area_geografica`) | Compare come dimensione non configurata; l'amministratore ne imposta la policy. Finché non lo fa vale la regola prudente: valore esplicito richiesto. |
| Nuovo campo su una foglia | Disponibile per le **nuove** versioni di modello su quella foglia. Le versioni esistenti non lo chiedono. |
| Un campo passa da facoltativo a obbligatorio (o viceversa) | Vale per le nuove versioni. Le versioni pubblicate validano con l'obbligatorietà salvata. |
| Un campo viene rimosso | Le versioni pubblicate continuano a chiederlo. Una nuova versione non può più includerlo. |
| Una foglia viene rimossa | I modelli esistenti restano; non si possono creare nuove versioni su quel ramo. |

Per adeguare un modello pubblicato a un contratto cambiato si crea una nuova
versione e la si pubblica.

## Cosa si imposta dall'interfaccia di amministrazione

| Dove | Cosa | Effetto |
|---|---|---|
| **Policy dati da struttura** (tipo documento) | Tipologie, profili, attributi con valori ammessi e default, combinazioni, lingue, campi con `obbligatorio` | Genera il JSON del discovery atteso, da consegnare all'integratore come contratto. Usa la stessa grammatica di campo del discovery. Oggi genera un albero a due livelli (tipologia, profilo). |
| **Dimensioni e policy** (integrazione) | Per ogni dimensione dell'albero vivo: `consente_valore_generico` e `valore_default` | Decide se un modello può non avere un valore per quella dimensione (fallback nel catalogo) e la preselezione nel builder. Non rende obbligatorio un campo dati. |
| **Builder** (modello) | Quali campi della foglia entrano nella versione | Il modello chiede solo i campi scelti; i segnaposti del documento devono essere fra questi. |

Per un'integrazione dal vivo, l'obbligatorietà di un campo la decide
l'integratore nel discovery. Il test di connessione non confronta l'albero vivo
con la struttura definita da interfaccia: quella serve a produrre il contratto
da consegnare.

## Validazione dei dati

`POST /api/v1/documenti/valida` e `POST /api/v1/documenti/genera` ricevono lo
stesso corpo. Le chiavi di `dati` sono i `codice` dei campi della versione.

```json
{
  "sistema_richiedente": "CONTRATTI",
  "external_context_id": "CTR-2026-000045",
  "modello_versione_id": 318,
  "data_riferimento": "2026-10-07",
  "dati": { "nominativo": "Mario Rossi", "importo_annuo": 24000, "data_inizio": "2026-11-01" }
}
```

Regole applicate contro la copia dei campi salvata nella versione:

| Controllo | Codice errore |
|---|---|
| Chiave in `dati` non prevista dalla versione | `CAMPO_NON_AMMESSO` |
| Campo obbligatorio assente o `null` | `CAMPO_OBBLIGATORIO` |
| Valore del tipo sbagliato (`date` deve essere una data ISO 8601, `number` non accetta booleani) | `TIPO_NON_VALIDO` |
| Valore di testo con caratteri che il PDF non sa stampare, caratteri di controllo o tag HTML | `CARATTERE_NON_AMMESSO` |

Ogni errore indica il `campo` interessato. I vincoli in `validazione` (per
esempio `minLength`) sono pubblicati nello schema JSON di
`GET /api/v1/catalogo/modelli/{id}/campi-richiesti`, utile per validare prima
di inviare. La validazione di GEMODO controlla presenza, tipo e campi non
ammessi; per i campi ripetibili controlla anche ogni elemento (vedi
[Validazione degli elementi](#validazione-degli-elementi)).

I valori di testo si inviano come testo semplice. Se arrivano con i codici
HTML di un editor web (`&nbsp;`, `&amp;`, `&agrave;`, `&#8217;`), la
generazione li traduce nei caratteri corrispondenti prima di scriverli nel
PDF; `&nbsp;` diventa uno spazio normale, così un valore lungo va a capo.
Dopo la traduzione, `CARATTERE_NON_AMMESSO` segnala, con il campo e i
caratteri (es. `'α' (U+03B1)`):

- i caratteri che il font del PDF (Titillium Web) non ha, per esempio lettere
  greche, simboli matematici come `≥`, `✓`, emoji: nel PDF sparirebbero;
- i caratteri di controllo, tranne a capo e tabulazione (che si stampa come spazio);
- i tag HTML (`<p>`, `<br>`), che non vengono interpretati.

Lettere accentate, `€`, `§`, `«»`, virgolette e trattini tipografici sono
ammessi. Il controllo vale anche per codice, descrizione e sotto-campi di ogni
elemento di un campo ripetibile. `genera` con un valore così non produce il PDF
e restituisce `DATI_NON_VALIDI` con lo stesso errore.

## Campi ripetibili (0.8.0)

*Attiva dalla 0.8.0 (spec `014`).*

In breve: **campo ripetibile** è la regola generale del contratto;
`articolazioni` è il codice che usano i bandi; un **elemento** (per un bando,
un sottobando o tematica) è una voce della lista nei `dati`; il titolo del
gruppo nel builder è l'`etichetta` del campo dichiarata nel discovery.

Serve quando uno stesso documento contiene più gruppi di dati con la stessa
forma. Per esempio un bando con più **articolazioni** (tematiche, sedi, linee),
ognuna con il proprio codice, numero di posti e sede. Senza questo meccanismo
servirebbero nomi artificiali come `codice_bando_01`, `codice_bando_02`, che
non funzionano perché il numero cambia da procedura a procedura.

La regola è una sola: **un campo con `tipo: "array"` può dichiarare `campi`,
l'elenco dei sotto-campi di ogni elemento.**

- I sotto-campi hanno la stessa forma di un campo normale.
- I sotto-campi sono scalari: `string`, `number`, `date`, `boolean`. È ammesso
  un solo livello di annidamento.
- `articolazioni` non è una parola riservata: è il `codice` scelto per i bandi.
  Un altro tipo documento può dichiarare `lotti` o `sedi` con la stessa regola.
- Un campo `array` senza `campi` resta ammesso, come lista di valori senza
  struttura.
- Una foglia può avere più campi ripetibili.

### Nel discovery: si dichiara la forma

```json
{
  "codice": "articolazioni",
  "etichetta": "Articolazioni del bando",
  "tipo": "array",
  "obbligatorio": false,
  "ordine": 7,
  "descrizione": "Parti distinte della procedura, ciascuna con i propri dati",
  "campi": [
    { "codice": "codice_bando", "etichetta": "Codice articolazione", "tipo": "string", "obbligatorio": true, "ordine": 1 },
    { "codice": "numero_posti", "etichetta": "Numero posti", "tipo": "number", "obbligatorio": true, "ordine": 2 },
    { "codice": "sede_lavoro", "etichetta": "Sede lavoro", "tipo": "string", "obbligatorio": true, "ordine": 3 }
  ]
}
```

Il discovery non elenca le articolazioni reali: dice solo com'è fatta
un'articolazione.

### Nei dati: si inviano gli elementi

Ogni elemento ha sempre tre chiavi:

- `codice`: tecnico, unico nella lista;
- `descrizione`: leggibile, identifica l'elemento nel documento e negli errori;
- `campi`: i valori dei sotto-campi.

```json
"dati": {
  "codice_bando": "BANDO-CD-RIC-2026-001",
  "numero_posti": 3,
  "articolazioni": [
    {
      "codice": "TEMA_A",
      "descrizione": "Tematica A - Scienze del clima, Roma",
      "campi": { "codice_bando": "BANDO-CD-RIC-2026-001-A", "numero_posti": 1, "sede_lavoro": "Istituto di Roma" }
    },
    {
      "codice": "TEMA_B",
      "descrizione": "Tematica B - Biologia marina, Napoli",
      "campi": { "codice_bando": "BANDO-CD-RIC-2026-001-B", "numero_posti": 2, "sede_lavoro": "Istituto di Napoli" }
    }
  ]
}
```

I valori stanno dentro `campi`, non accanto a `codice` e `descrizione`, perché
un sotto-campo può chiamarsi come le chiavi dell'elemento: un campo con codice
`descrizione` esiste, per esempio, nel caso GEBAN.

### Validazione degli elementi

| Controllo | Errore e percorso |
|---|---|
| Campo ripetibile assente o lista vuota (nel modello multiplo è sempre obbligatorio) | `CAMPO_OBBLIGATORIO` su `articolazioni` |
| Campo ripetibile inviato a un modello singolo | `CAMPO_NON_AMMESSO` su `articolazioni` |
| Elemento che non è un oggetto | `TIPO_NON_VALIDO` su `articolazioni[1]` (indice da 0) |
| Elemento senza `codice` | `CAMPO_OBBLIGATORIO` su `articolazioni[1].codice` (indice da 0) |
| Chiave dell'elemento diversa da `codice`, `descrizione`, `campi` | `CAMPO_NON_AMMESSO` su `articolazioni[TEMA_A].<chiave>` |
| Due elementi con lo stesso `codice` | `CODICE_ELEMENTO_DUPLICATO` su `articolazioni` |
| Elemento senza `descrizione` | `CAMPO_OBBLIGATORIO` su `articolazioni[TEMA_A].descrizione` |
| Sotto-campo obbligatorio mancante | `CAMPO_OBBLIGATORIO` su `articolazioni[TEMA_A].campi.numero_posti` |
| Sotto-campo non dichiarato | `CAMPO_NON_AMMESSO` su `articolazioni[TEMA_A].campi.<codice>` |
| Sotto-campo del tipo sbagliato | `TIPO_NON_VALIDO` su `articolazioni[TEMA_A].campi.<codice>` |

Un sotto-campo può avere lo stesso codice di un campo principale (sopra,
`codice_bando` e `numero_posti`): il percorso li distingue. Lo schema JSON di
`campi-richiesti` descrive gli elementi in `items`, e la lista dei campi
riporta i sotto-campi in `campi`.

### Modello singolo e modello multiplo

Una foglia con un campo ripetibile vale per due modelli distinti, che si
scelgono alla creazione e non si cambiano dopo:

| | Modello singolo | Modello multiplo |
|---|---|---|
| Campi ripetibili nella versione | no | sì, sempre obbligatori |
| `articolazioni` nei `dati` | rifiutato (`CAMPO_NON_AMMESSO`) | richiesto, almeno un elemento |
| Catalogo | `multiplo: false`, trovato senza filtro | `multiplo: true`, trovato con `multiplo=true` |

I due modelli della stessa categorizzazione coesistono pubblicati. Chi genera
sceglie nel catalogo:

```text
GET /api/v1/catalogo/modelli?tipo_documento=BANDO_CONCORSO&codice_tipologia=TD&profilo=COLLABORATORE_TECNICO_ER&livello_professionale=V&lingua=IT&multiplo=true
```

Senza `multiplo` la ricerca restituisce solo i modelli singoli, come prima
della 0.8.0. Il gestore può creare il multiplo partendo dal testo del singolo
(`POST /api/v1/builder/modelli/{modelloId}/multiplo`).

### Nel builder e nel documento

Il builder mostra i campi principali sotto "Segnaposto bando genitore" e,
separato, un gruppo "Segnaposto bando figlio" per ogni campo ripetibile, con la
sua `etichetta`; anche il menu `/` li divide in "Bando genitore" e "Bando
figlio". Un segnaposto già presente nel testo resta usabile e porta il segno
"già usata" con il numero di volte. Un solo documento
per richiesta, qualunque sia il numero di elementi.

Gli elementi si impaginano in due modi, anche insieme nello stesso modello:

- la **sezione bando figlio** (sezione ripetuta, `ripeti_per`): il gestore
  sceglie per la sezione il tipo "Sezione bando figlio"; nel PDF la sezione
  intera (testo, elenchi, tabelle) esce una volta per elemento, nell'ordine dei
  dati, al posto in cui sta nel documento. Serve per esempio a scrivere un
  articolo per tematica. Ne è ammessa **una** per campo ripetibile: è quella
  che si ripete. Le altre sono sezioni bando genitore ed escono una volta;
- una **riga di tabella ripetuta**, in una sezione bando genitore: inserendo
  una tabella il gestore sceglie "Tabella fissa" o "Tabella con riga ripetuta
  per ogni bando figlio", e può cambiare ogni riga fra "Riga fissa" e "Riga
  ripetuta per ogni bando figlio"; nel PDF la riga ripetuta esce una volta per
  elemento, nell'ordine dei dati. Le altre righe della tabella sono fisse (per
  esempio un totale). Nell'editor la riga ripetuta è evidenziata e porta la
  scritta "per ogni bando figlio".

Nella sezione o nella riga ripetuta i segnaposti si riferiscono all'elemento:

| Segnaposto | Valore |
|---|---|
| `{{articolazioni.codice}}` | `codice` dell'elemento |
| `{{articolazioni.descrizione}}` | `descrizione` dell'elemento |
| `{{articolazioni.campi.numero_posti}}` | il sotto-campo; se è facoltativo e manca, al suo posto non esce nulla |

Regole controllate prima della pubblicazione:

- i segnaposti di un elemento stanno solo in una sezione o in una riga ripetuta
  sul loro campo, e lì non vanno segnaposti del padre: uscirebbero uguali in
  ogni copia, e vanno in una sezione o in una riga fissa;
- in una sezione ripetuta non si mette una riga di tabella ripetuta;
- una sola sezione ripetuta (bando figlio) per campo ripetibile;
- `{{articolazioni}}` da solo non è un segnaposto: una lista non si stampa
  com'è;
- un modello multiplo deve avere, per ogni campo ripetibile, almeno una sezione
  ripetuta o una riga ripetuta;
- nella stessa tabella una sola riga ripetuta per campo; in tabelle diverse si
  può, e il builder lo segnala come avviso.

L'anteprima della bozza mostra due elementi d'esempio, (1) e (2), così si vede
la ripetizione, e una nota sopra il PDF dice quale sezione e quali tabelle si
ripetono; l'editor mostra la sezione ripetuta una volta, con il bordo a
tratti, e misura i fogli su una copia.

## Esempi completi

Verificati contro lo schema 0.8.0; il bando singolo è valido anche con la 0.7.0.

| Caso | Discovery | Dati |
|---|---|---|
| Bando singolo | `specs/014-articolazioni-bando/contracts/discovery-bando-singolo.json` | `specs/014-articolazioni-bando/contracts/dati-bando-singolo.json` |
| Bando con articolazioni | `specs/014-articolazioni-bando/contracts/discovery-bando-articolato.json` | `specs/014-articolazioni-bando/contracts/dati-bando-articolato.json` |

Il bando singolo è il caso di partenza: senza campi ripetibili tutto funziona
come prima, e un modello già pubblicato non cambia.

## Checklist per una nuova integrazione

1. Scegliere il codice del tipo documento e i livelli della categorizzazione;
   dare a ogni nodo `codice` e `descrizione`.
2. Mettere i `campi` solo sulle foglie, con le cinque chiavi obbligatorie.
3. Dichiarare come dimensioni, sulla foglia, le liste di valori che distinguono
   modelli diversi (lingua, livello, area).
4. Per i gruppi ripetuti usare un campo `array` con `campi` (*0.8.0*), non
   codici numerati.
5. Non aggiungere chiavi proprie dentro un campo; per le note usare il prefisso
   `_`.
6. Esporre l'endpoint, farlo registrare all'amministratore GEMODO e superare il
   test di connessione.
7. Per generare: catalogo per ottenere `modello_versione_id`, `campi-richiesti`
   per sapere cosa inviare, poi `valida` e `genera`.

## Regole per agenti e strumenti automatici

- Il discovery descrive la **forma**; i **valori** viaggiano solo in `dati`.
  Non inserire valori nel discovery né forme nei dati.
- Le chiavi strutturali fisse sono `nodi`, `figli`, `campi`, `codice`,
  `descrizione`. I nomi dei livelli, delle dimensioni e dei campi sono liberi.
- Una foglia è un nodo con `campi`; un nodo non ha mai `figli` e `campi`
  insieme.
- La grammatica del campo è chiusa (vedi la tabella). Non inventare chiavi come
  `id`, `label`, `required`, `type`.
- Un modello pubblicato valida con la propria copia dei campi, non con il
  discovery corrente.
- La versione attiva è `VERSIONE_CONTRATTO_DISCOVERY` in
  `backend/app/discovery/schemas.py` (0.8.0): campi ripetibili e grammatica
  chiusa sono attivi. Un bando con elementi si genera solo con un modello
  multiplo, che si cerca nel catalogo con `multiplo=true`.
- La variante a collegamenti successivi (`url_figli`) descritta in
  [Discovery per nodi](discovery-per-nodi-esempio.md) è una proposta non
  implementata. Il formato in uso è l'albero completo.
