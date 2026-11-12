# Catalogo Errori Funzionali

Elenco stabile dei codici errore pubblici esposti dalle API GEMODO verso GEBAN e altri
sistemi richiedenti (`CatalogoErroriFunzionali`, `backend/app/quality/schemas.py`). Ogni
riga e' referenziabile da un contratto OpenAPI tramite `catalogo_errori_ref` (vedi
`infra/openapi/README.md`) e dagli scenari end-to-end del mock GEBAN
(`mock-geban/scenarios/`).

I messaggi pubblici sono sanificati: nessuno stack trace, segreto o dettaglio tecnico
interno (FR-045). Il payload di errore segue la forma gia' definita dal contratto
`001-catalogo-contratto-geban` (`ErrorResponse { codice, messaggio }`,
`ErroreValidazione { campo, codice, messaggio }`).

| Codice | HTTP status | Api scope | Messaggio pubblico | Condizione | Azione suggerita | Audit | Spec owner |
|---|---|---|---|---|---|---|---|
| `CAMPO_OBBLIGATORIO` | 400 | GEBAN | Campo obbligatorio mancante nel payload | Un campo richiesto dal contratto dati del modello non e' presente o e' vuoto | Verificare i campi richiesti restituiti da `GET /catalogo/modelli/{id}/campi-richiesti` | No | `001-catalogo-contratto-geban` |
| `CODICE_ELEMENTO_DUPLICATO` | 400 | GEBAN | Codice di elemento ripetuto | Due elementi di un campo ripetibile (es. `articolazioni`) hanno lo stesso `codice`; l'errore e' sul campo ripetibile | Dare a ogni elemento un `codice` unico nella lista | No | `014-articolazioni-bando` |
| `CARATTERE_NON_AMMESSO` | 400 | GEBAN | Carattere non stampabile | Un valore di testo contiene caratteri che il font del PDF non ha (lettere greche, `≥`, `✓`, emoji), caratteri di controllo o tag HTML; il messaggio elenca i caratteri. I codici HTML come `&nbsp;` sono ammessi | Inviare testo semplice senza quei caratteri | No | `016-controlli-testo-e-dati` |
| `TIPOLOGIA_SOL_NON_VALIDA` | Legacy | GEBAN | Codice storico, non emesso dalla ricerca v0.4 | Validazione contro allowlist locale ritirata da 010 FR-016 | Nessuna corrispondenza nella ricerca corrente produce HTTP 200 con modelli vuoti | No | `001-catalogo-contratto-geban` |
| `DISCOVERY_NON_CONFIGURATA` | 503 | BUILDER | Endpoint discovery non configurato | Mappa operativa assente/non valida per il tipo documento | Configurare URL approvata, nessun fallback locale | No | `010-configurazione-cataloghi-integrazioni` |
| `DISCOVERY_NON_DISPONIBILE` | 503 | BUILDER | Servizio discovery non disponibile | Timeout/errore HTTP/rete esterna | Verificare disponibilita' del servizio | No | `010-configurazione-cataloghi-integrazioni` |
| `DISCOVERY_NON_CONFORME` | 502 | BUILDER | Risposta discovery non conforme | Violazione forma comune o limiti trasporto | Correggere la risposta esterna | No | `010-configurazione-cataloghi-integrazioni` |
| `CAMPO_INGLESE_MANCANTE` | Legacy | GEBAN | Codice ritirato | Dal 2026-09-21 la lingua deriva dalla versione modello e ogni campo obbligatorio mancante usa `CAMPO_OBBLIGATORIO` | Aggiornare il client al contratto senza `bando_inglese` | No | `001-catalogo-contratto-geban` |
| `MODELLO_NON_TROVATO` | 404 | GEBAN | Modello o versione non trovati o non pubblicati | `modello_versione_id` non esiste o non e' in stato `PUBBLICATO` alla data richiesta | Richiedere nuovamente il catalogo modelli validi alla data di inserimento | No | `002-builder-modelli` |
| `MODELLO_HA_EDIZIONI_COLLEGATE` | 409 | BUILDER | Edizioni collegate | Eliminazione di un modello che ha edizioni derivate (per esempio l'inglese) non eliminate; `dettagli` le elenca con codice, nome e dimensioni | Eliminare prima le edizioni collegate | No | `018-verifiche-prove-test` |
| `GENERAZIONE_CONFLITTO_IDEMPOTENTE` | Legacy | GEBAN | Codice ritirato dalla 013 | La stessa chiave puo' essere riusata quante volte serve, anche con dati diversi; ogni chiamata registra una nuova generazione | Aggiornare il client al contratto `generazione-documenti` 0.4.0; non aspettarsi piu' 409 per idempotenza | No | `005-storage-idempotenza-consultazione` / `013-generazione-registro-verifica` |
| `GENERAZIONE_FALLITA` | 422 | GEBAN | Generazione documento non completata | Il rendering PDF o la validazione server-side non sono andati a buon fine | Consultare lo stato generazione; ripetere la richiesta dopo la correzione | Si | `004-generazione-documenti-pdf` |
| `REGISTRO_GENERAZIONI_NON_DISPONIBILE` | 503 | GEBAN | Documento non consegnato: la generazione non si e' potuta registrare | Il registro delle generazioni non ha accettato la riga; senza registrazione il PDF non si consegna (013 FR-006) | Ripetere la chiamata a `genera` | Si | `013-generazione-registro-verifica` |
| `ACCESSO_NON_AUTENTICATO` | 401 | GEBAN, BUILDER, ADMIN | Token mancante o non valido | Il JWT Keycloak e' assente, scaduto o con firma/issuer/audience non validi | Ottenere un nuovo token dal client tecnico o dalla sessione SSO | Si | `006-sicurezza-autorizzazioni-audit` |
| `ACCESSO_NON_AUTORIZZATO` | 403 | GEBAN, BUILDER, ADMIN | Operazione non autorizzata | Il JWT Keycloak e' valido ma client, ruolo o claim non autorizzano l'operazione richiesta | Usare un client/ruolo abilitato o verificare la configurazione Keycloak/GEMODO | Si | `006-sicurezza-autorizzazioni-audit` |
| `PROFILO_INTEGRAZIONE_NON_ABILITATO` | 403 | GEBAN | Client o profilo non abilitato per l'operazione richiesta | Il token e' valido ma il client/sistema richiedente non ha un profilo di integrazione GEMODO attivo che autorizza tipo documento, categoria, modello o operazione | Verificare il profilo di integrazione associato al sistema richiedente | Si | `006-sicurezza-autorizzazioni-audit` |
| `MODELLO_DOCUMENTALE_NON_VALIDO` | 422 | BUILDER, ADMIN | Struttura del modello documentale non valida | Il modello contiene HTML/CSS/script liberi - anche dentro il testo di un frammento di paragrafo (012) -, blocchi non ammessi, `livello` di elenco fuori da {0,1}, `elementi` su un blocco che non e' `ELENCO`, collegamenti con schema non ammesso, placeholder non presenti nel contratto dati o asset non referenziati correttamente | Correggere la struttura usando solo blocchi, stili, asset e placeholder ammessi | No | `003-sezioni-placeholder-versionamento` |

## Note

- Gli errori con `Audit: Si` devono generare un evento audit secondo
  `infra/local/audit-expectations.yaml` (introdotto dalla User Story 2).
- Nuovi codici errore vanno aggiunti qui **prima** di essere restituiti da un endpoint
  runtime, mantenendo coerenza con il relativo contratto OpenAPI (FR-040, FR-042).
