# Piano — Sottosezioni ripetute nei bandi multipli

**Branch** `test` · **Specifica** [019](spec.md)

Nel formato documentale della spec `012`, un blocco `SOTTOSEZIONE_RIPETUTA` contiene il codice del campo ripetibile e una sequenza ordinata di blocchi già supportati. La posizione del blocco stabilisce dove espanderlo. Le sezioni sono già conservate in JSON, quindi la modifica è additiva e non richiede una migrazione della base dati. Le versioni storiche con `ripeti_per` sulla sezione restano leggibili e generabili. L’editor le rappresenta con un blocco che avvolge il contenuto originale alla prima modifica della bozza.

- **Editor**. Usare un nodo ProseMirror non annidabile che contenga i tipi già usati nella sezione. Inserimento, spostamento e rimozione sono transazioni dell’editor. Il contesto del cursore governa il menu `/`, il pannello dei segnaposto e le azioni sulle righe di tabella.
- **Contratti e salvataggio**. Estendere il contratto delle sezioni e i contratti che lo referenziano. Controllare profondità, cardinalità, segnaposto, contenuti ammessi e copertura delle liste tramite la validazione server. Mantenere il salvataggio atomico delle sezioni e le autorizzazioni e gli eventi audit già applicati a quel flusso.
- **Resa**. Lo stesso passaggio di espansione alimenta anteprima, misure dell’editor e generazione ufficiale. Le copie seguono l’ordine della lista, con contatori indipendenti e tracciamento del blocco originale anche a cavallo pagina. L’anteprima PDF usa due figli di esempio e l’editor ne misura uno. Il riferimento, il contratto GEBAN e l’idempotenza della generazione seguono il flusso attuale.
- **Verifiche**. Coprire con test mirati il percorso incolla → salvataggio, i controlli diretti sul documento, la numerazione nel PDF con più figli e la compatibilità con forme precedenti. Eseguire i controlli dei contratti, la sincronizzazione del manuale e la build di produzione prima del push.
