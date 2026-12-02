# Checklist della specifica — Sottosezioni ripetute nei bandi multipli

**Data** 2026-12-02

**Specifica** [Sottosezioni ripetute nei bandi multipli](../spec.md)

## Qualità del contenuto

- [x] I requisiti descrivono il risultato osservabile. L’analisi rimanda al codice per documentare il comportamento attuale.
- [x] Attori, obiettivi e perimetro sono espliciti.
- [x] La specifica usa il linguaggio dell’operatore e del dominio GEBAN.
- [x] Storie, casi limite, requisiti, entità, criteri di successo e assunzioni sono presenti.

## Completezza dei requisiti

- [x] Le assunzioni su cardinalità, posizionamento e numerazione sono esplicite.
- [x] Ogni requisito descrive un comportamento verificabile.
- [x] I criteri di successo hanno esiti osservabili in editor, al salvataggio o nel PDF.
- [x] Gli scenari coprono inserimento, incolla, salvataggio, anteprima e generazione.
- [x] I casi limite coprono liste vuote, più liste, segnaposto fuori contesto, appunti incompleti e ripetizioni annidate.
- [x] La compatibilità copre bozze precedenti, versioni pubblicate, modelli singoli e tabelle con righe ripetute.
- [x] Perimetro e dipendenze identificano il contratto dati vigente e le specifiche 014 e 017.

## Verifiche previste

| Requisiti | Scenari e risultati osservabili |
| --- | --- |
| FR-001–FR-003 | US1, US4.2, casi limite su più liste e annidamento, SC-001 e SC-003 |
| FR-004 | US2 e SC-002 |
| FR-005–FR-006 | US1.3, US1.5, US4.2, casi limite sui segnaposto, SC-004 |
| FR-007–FR-009 | US3, esempio di resa, caso limite sul salto di pagina, SC-003 |
| FR-010–FR-012 | US3.3, US4, casi limite su lista vuota e ripetizione annidata, SC-005 |

Checklist della bozza di specifica. Le prove applicative descritte sono criteri di collaudo della futura implementazione.
