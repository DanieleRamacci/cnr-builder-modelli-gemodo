import { describe, expect, it } from 'vitest';
import { EditorState, TextSelection, type Command } from 'prosemirror-state';
import type { DecorationSet } from 'prosemirror-view';

import {
  STILI,
  blocchiDaDocumento,
  comandoAggiungiColonna,
  comandoAggiungiRiga,
  comandoAggiungiSottosezione,
  comandoSelezioneInSottosezione,
  comandoElenco,
  comandoEnfasi,
  comandoInserisciTabella,
  comandoInterruzione,
  comandoLivello,
  comandoRipetiRiga,
  comandoStile,
  comandoTesto,
  comandoTogliColonna,
  comandoTogliRiga,
  comandoUnisciRighe,
  comandoRicomincia,
  conIdNuovi,
  creaStato,
  dividiInNuovaSezione,
  nomeSezioneDaBlocchi,
  numeraElenchi,
  selezionePerNuovaSezione,
  documentoDaBlocchi,
  pluginEtichette,
  impronta,
  porzioneDaIncollare,
  posizioneInTabella,
  type BloccoDocumento,
} from './documento-editor';
import type { FrammentoTesto } from './frammenti';

function blocco(
  id: string,
  frammenti: FrammentoTesto[],
  extra: Partial<BloccoDocumento> = {},
): BloccoDocumento {
  return {
    id,
    tipo: 'PARAGRAFO',
    frammenti,
    allineamento: null,
    elementi: [],
    posizionamento: 'BODY',
    ordine: 0,
    stile: null,
    placeholder_usati: [],
    regole_layout: {},
    asset_ref: null,
    colonne: [],
    ...extra,
  };
}

const NESSUNA_CRONOLOGIA = { annulla: () => undefined, ripeti: () => undefined };

function stato(blocchi: BloccoDocumento[]): EditorState {
  return creaStato(blocchi, () => 'art', NESSUNA_CRONOLOGIA);
}

function esegui(iniziale: EditorState, comando: Command): EditorState {
  let risultato = iniziale;
  comando(iniziale, (tr) => {
    risultato = iniziale.apply(tr);
  });
  return risultato;
}

/** Il testo cercato, come posizioni del documento: per selezionare come col mouse. */
function posizioneDi(s: EditorState, testo: string): { da: number; a: number } {
  let trovato: { da: number; a: number } | null = null;
  s.doc.descendants((nodo, pos) => {
    if (trovato || !nodo.isText) return;
    const indice = nodo.text!.indexOf(testo);
    if (indice >= 0) trovato = { da: pos + indice, a: pos + indice + testo.length };
  });
  if (!trovato) throw new Error(`"${testo}" non c'e'`);
  return trovato;
}

function seleziona(s: EditorState, da: string, a: string): EditorState {
  return s.apply(
    s.tr.setSelection(TextSelection.create(s.doc, posizioneDi(s, da).da, posizioneDi(s, a).a)),
  );
}

const ARTICOLO: BloccoDocumento[] = [
  blocco('t', [{ testo: 'Art. 3 - Requisiti' }], {
    tipo: 'TITOLO',
    allineamento: 'CENTRO',
    ordine: 0,
  }),
  blocco('p', [{ testo: 'VISTO', grassetto: true }, { testo: ' il decreto\nn. 127;' }], {
    allineamento: 'GIUSTIFICATO',
    ordine: 1,
  }),
  blocco('e', [], {
    tipo: 'ELENCO',
    ordine: 2,
    elementi: [
      { livello: 0, marcatore: 'NUMERICO', frammenti: [{ testo: 'Requisiti:' }] },
      {
        livello: 1,
        marcatore: 'ALFABETICO',
        frammenti: [{ testo: 'cittadinanza ' }, { testo: '{{nazione}}', corsivo: true }],
      },
    ],
  }),
  blocco('i', [], { tipo: 'INTERRUZIONE_PAGINA', ordine: 3 }),
  blocco('f', [{ testo: 'Il Presidente' }], {
    tipo: 'FIRMA',
    posizionamento: 'BOTTOM_RIGHT',
    ordine: 4,
  }),
];

describe('documento ProseMirror <-> blocchi (T074)', () => {
  it('un articolo torna uguale dopo andata e ritorno', () => {
    const ritorno = blocchiDaDocumento(documentoDaBlocchi(ARTICOLO));
    expect(impronta(ritorno)).toBe(impronta(ARTICOLO));
    expect(ritorno.map((b) => b.ordine)).toEqual([0, 1, 2, 3, 4]);
    expect(ritorno[2].placeholder_usati).toEqual(['nazione']);
  });

  it('un blocco che l editor non gestisce resta intatto', () => {
    const tabella = blocco('tab', [], { tipo: 'TABELLA', colonne: ['a', 'b'] });
    const ritorno = blocchiDaDocumento(documentoDaBlocchi([tabella]));
    expect(ritorno[0]).toEqual({ ...tabella, ordine: 0 });
  });

  it('una sezione vuota diventa una riga su cui scrivere', () => {
    const documento = documentoDaBlocchi([]);
    expect(documento.childCount).toBe(1);
    expect(documento.firstChild!.type.name).toBe('paragrafo');
  });

  it('i campi del formato che l editor non tocca non si perdono', () => {
    const conRegole = blocco('r', [{ testo: 'x' }], { regole_layout: { margine: 'ampio' } });
    expect(blocchiDaDocumento(documentoDaBlocchi([conRegole]))[0].regole_layout).toEqual({
      margine: 'ampio',
    });
  });
});

describe('comandi su piu capoversi (T076)', () => {
  it('il grassetto si applica a una selezione che attraversa tre blocchi', () => {
    const iniziale = seleziona(stato(ARTICOLO), 'Requisiti', 'Requisiti:');
    const blocchi = blocchiDaDocumento(esegui(iniziale, comandoEnfasi('grassetto')).doc);
    expect(blocchi[0].frammenti).toEqual([
      { testo: 'Art. 3 - ' },
      { testo: 'Requisiti', grassetto: true },
    ]);
    expect(blocchi[1].frammenti.every((f) => f.grassetto)).toBe(true);
    expect(blocchi[2].elementi![0].frammenti).toEqual([{ testo: 'Requisiti:', grassetto: true }]);
    expect(blocchi[2].elementi![1].frammenti[0].grassetto).toBeUndefined();
  });

  it('come in Word: l enfasi si toglie solo se tutta la selezione ce l ha gia', () => {
    const parziale = seleziona(stato(ARTICOLO), 'VISTO', 'il decreto');
    const dopo = esegui(parziale, comandoEnfasi('grassetto'));
    expect(blocchiDaDocumento(dopo.doc)[1].frammenti[0]).toEqual({
      testo: 'VISTO il decreto',
      grassetto: true,
    });
    const tolto = esegui(seleziona(dopo, 'VISTO', 'il decreto'), comandoEnfasi('grassetto'));
    expect(blocchiDaDocumento(tolto.doc)[1].frammenti[0]).toEqual({
      testo: 'VISTO il decreto\nn. 127;',
    });
  });

  it('un segnaposto in grassetto resta un frammento unico e sostituibile', () => {
    const iniziale = seleziona(stato(ARTICOLO), '{{nazione}}', '{{nazione}}');
    const blocchi = blocchiDaDocumento(esegui(iniziale, comandoEnfasi('grassetto')).doc);
    expect(blocchi[2].elementi![1].frammenti[1]).toEqual({
      testo: '{{nazione}}',
      grassetto: true,
      corsivo: true,
    });
    expect(blocchi[2].placeholder_usati).toEqual(['nazione']);
  });

  it('lo stile si applica a tutti i blocchi selezionati', () => {
    const iniziale = seleziona(stato(ARTICOLO), 'VISTO', 'Requisiti:');
    const h2 = STILI.find((s) => s.valore === 'H2')!;
    const blocchi = blocchiDaDocumento(esegui(iniziale, comandoStile(h2)).doc);
    expect(blocchi.map((b) => [b.tipo, b.stile])).toEqual([
      ['TITOLO', null],
      ['PARAGRAFO', 'H2'],
      ['PARAGRAFO', 'H2'],
      ['ELENCO', null],
      ['INTERRUZIONE_PAGINA', null],
      ['FIRMA', null],
    ]);
    // Il capoverso staccato dall'elenco ha un id suo: il formato li vuole unici.
    expect(new Set(blocchi.map((b) => b.id)).size).toBe(blocchi.length);
  });

  it('due capoversi diventano due voci dello stesso elenco, e tornano capoversi', () => {
    const due = [blocco('a', [{ testo: 'uno' }]), blocco('b', [{ testo: 'due' }], { ordine: 1 })];
    const selezionati = seleziona(stato(due), 'uno', 'due');
    const elenco = esegui(selezionati, comandoElenco('NUMERICO'));
    const blocchi = blocchiDaDocumento(elenco.doc);
    expect(blocchi).toHaveLength(1);
    expect(blocchi[0].elementi!.map((e) => e.marcatore)).toEqual(['NUMERICO', 'NUMERICO']);
    const ritorno = blocchiDaDocumento(esegui(elenco, comandoElenco('NUMERICO')).doc);
    expect(ritorno.map((b) => b.tipo)).toEqual(['PARAGRAFO', 'PARAGRAFO']);
    expect(new Set(ritorno.map((b) => b.id)).size).toBe(2);
  });

  it('il marcatore scelto col solo cursore cambia tutto l elenco', () => {
    const iniziale = stato(ARTICOLO);
    const pos = posizioneDi(iniziale, 'Requisiti:').da;
    const cursore = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, pos)),
    );
    const blocchi = blocchiDaDocumento(esegui(cursore, comandoElenco('PUNTATO')).doc);
    expect(blocchi[2].elementi!.map((e) => e.marcatore)).toEqual(['PUNTATO', 'PUNTATO']);
  });

  it('Tab non porta al secondo livello la prima voce di un elenco', () => {
    const iniziale = stato(ARTICOLO);
    const pos = posizioneDi(iniziale, 'Requisiti:').da;
    const cursore = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, pos)),
    );
    const dopo = esegui(cursore, comandoLivello(1));
    expect(blocchiDaDocumento(dopo.doc)[2].elementi![0].livello).toBe(0);
  });

  it('l interruzione su una riga vuota va prima della riga', () => {
    const vuota = stato([blocco('a', [{ testo: 'testo' }]), blocco('b', [], { ordine: 1 })]);
    const fine = vuota.apply(
      vuota.tr.setSelection(TextSelection.create(vuota.doc, vuota.doc.content.size - 1)),
    );
    const blocchi = blocchiDaDocumento(esegui(fine, comandoInterruzione).doc);
    expect(blocchi.map((b) => b.tipo)).toEqual(['PARAGRAFO', 'INTERRUZIONE_PAGINA', 'PARAGRAFO']);
  });

  it('un segnaposto inserito in un grassetto e in grassetto', () => {
    const iniziale = stato([blocco('a', [{ testo: 'VISTO', grassetto: true }])]);
    const pos = posizioneDi(iniziale, 'VISTO').a;
    const cursore = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, pos)),
    );
    const blocchi = blocchiDaDocumento(esegui(cursore, comandoTesto(' {{campo}}')).doc);
    expect(blocchi[0].frammenti).toEqual([{ testo: 'VISTO {{campo}}', grassetto: true }]);
    expect(blocchi[0].placeholder_usati).toEqual(['campo']);
  });
});

describe('incolla (T075)', () => {
  it('capoversi incollati a meta di un capoverso lo dividono, aperti ai due capi', () => {
    const iniziale = stato([blocco('a', [{ testo: 'prima dopo' }])]);
    const pos = posizioneDi(iniziale, ' dopo').da;
    const cursore = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, pos)),
    );
    const porzione = porzioneDaIncollare([
      { tipo: 'PARAGRAFO', frammenti: [{ testo: ' uno' }] },
      { tipo: 'PARAGRAFO', frammenti: [{ testo: 'due' }] },
    ]);
    const dopo = cursore.apply(cursore.tr.replaceSelection(porzione));
    const blocchi = blocchiDaDocumento(dopo.doc);
    expect(blocchi.map((b) => b.frammenti[0]?.testo)).toEqual(['prima uno', 'due dopo']);
    expect(new Set(blocchi.map((b) => b.id)).size).toBe(2);
  });
});

describe('unisci righe (riscontro del 2026-10-02)', () => {
  it('rispetta il confine di una sottosezione in una selezione del testo comune', () => {
    const iniziale = stato([
      blocco('prima', [{ testo: 'testo prima' }]),
      blocco('figli', [], {
        ordine: 1,
        tipo: 'SOTTOSEZIONE_RIPETUTA',
        ripeti_per: 'articolazioni',
        blocchi: [blocco('figlio', [{ testo: 'testo ripetuto' }])],
      }),
      blocco('dopo', [{ testo: 'testo dopo' }], { ordine: 2 }),
    ]);
    const selezione = seleziona(iniziale, 'testo prima', 'testo dopo');

    expect(comandoUnisciRighe(selezione)).toBe(false);
    expect(esegui(selezione, comandoUnisciRighe).doc).toEqual(iniziale.doc);
  });
  // I visti come li aveva salvati il vecchio editor: una riga del PDF per capoverso.
  const RIGHE: BloccoDocumento[] = [
    'IL VICEPRESIDENTE',
    'VISTO il D.Lgs 31 dicembre 2009 n. 213, “Riordino degli Enti di ricerca in attuazione dell’art. 1 della',
    'legge 27 settembre 2007, n. 165”;',
    'VISTO lo Statuto del CNR, emanato con provvedimento del Presidente del CNR n. 93 prot.',
    '0051080/2018 del 19/07/2018, di cui è stato dato l’avviso di pubbli-',
    'cazione sul sito del Ministero;',
  ].map((testo, i) =>
    blocco(
      `r${i}`,
      i === 1 ? [{ testo: 'VISTO', grassetto: true }, { testo: testo.slice(5) }] : [{ testo }],
      {
        ordine: i,
        allineamento: 'GIUSTIFICATO',
      },
    ),
  );

  it('ricompone i visti in capoversi interi, tenendo l enfasi e ricucendo le parole spezzate', () => {
    const tutto = stato(RIGHE);
    const selezione = tutto.apply(
      tutto.tr.setSelection(TextSelection.create(tutto.doc, 1, tutto.doc.content.size - 1)),
    );
    const blocchi = blocchiDaDocumento(esegui(selezione, comandoUnisciRighe).doc);
    expect(blocchi.map((b) => b.frammenti.map((f) => f.testo).join(''))).toEqual([
      'IL VICEPRESIDENTE',
      'VISTO il D.Lgs 31 dicembre 2009 n. 213, “Riordino degli Enti di ricerca in attuazione dell’art. 1 della legge 27 settembre 2007, n. 165”;',
      'VISTO lo Statuto del CNR, emanato con provvedimento del Presidente del CNR n. 93 prot. 0051080/2018 del 19/07/2018, di cui è stato dato l’avviso di pubblicazione sul sito del Ministero;',
    ]);
    expect(blocchi[1].frammenti[0]).toEqual({ testo: 'VISTO', grassetto: true });
    expect(blocchi.every((b) => b.allineamento === 'GIUSTIFICATO')).toBe(true);
    expect(new Set(blocchi.map((b) => b.id)).size).toBe(3);
  });

  it('il seguito di una voce si unisce alla voce, e una voce nuova resta una voce', () => {
    const conVoci = [
      {
        ...blocco('e', [], {
          tipo: 'ELENCO',
          ordine: 0,
          elementi: [
            {
              livello: 0 as const,
              marcatore: 'NUMERICO' as const,
              frammenti: [{ testo: 'ai sensi del' }],
            },
          ],
        }),
      },
      blocco('p', [{ testo: 'D.P.R. 487/1994;' }], { ordine: 1 }),
      {
        ...blocco('e2', [], {
          tipo: 'ELENCO',
          ordine: 2,
          elementi: [
            {
              livello: 0 as const,
              marcatore: 'NUMERICO' as const,
              frammenti: [{ testo: 'secondo comma' }],
            },
          ],
        }),
      },
    ];
    const tutto = stato(conVoci);
    const selezione = tutto.apply(
      tutto.tr.setSelection(TextSelection.create(tutto.doc, 1, tutto.doc.content.size - 1)),
    );
    const blocchi = blocchiDaDocumento(esegui(selezione, comandoUnisciRighe).doc);
    expect(blocchi.map((b) => b.tipo)).toEqual(['ELENCO', 'ELENCO']);
    expect(blocchi[0].elementi![0].frammenti).toEqual([{ testo: 'ai sensi del D.P.R. 487/1994;' }]);
  });
});

describe('tabella con riga ripetuta (014)', () => {
  function tabella(): BloccoDocumento {
    return blocco('posti', [], {
      tipo: 'TABELLA',
      colonne: ['Codice', 'Posti'],
      righe: [
        {
          ripeti_per: 'articolazioni',
          celle: [
            { frammenti: [{ testo: '{{articolazioni.campi.codice_bando}}' }] },
            { frammenti: [{ testo: '{{articolazioni.campi.numero_posti}}', grassetto: true }] },
          ],
        },
        {
          ripeti_per: null,
          celle: [
            { frammenti: [{ testo: 'Totale' }] },
            { frammenti: [{ testo: '{{numero_posti}}' }] },
          ],
        },
      ],
    });
  }

  function nellaCella(s: EditorState, testo: string): EditorState {
    const { da } = posizioneDi(s, testo);
    return s.apply(s.tr.setSelection(TextSelection.create(s.doc, da)));
  }

  it('torna uguale dopo andata e ritorno, con i segnaposti delle celle', () => {
    const [risultato] = blocchiDaDocumento(documentoDaBlocchi([tabella()]), 'art');
    expect(risultato.colonne).toEqual(['Codice', 'Posti']);
    expect(risultato.righe).toEqual(tabella().righe);
    expect(risultato.placeholder_usati).toEqual([
      'articolazioni.campi.codice_bando',
      'articolazioni.campi.numero_posti',
      'numero_posti',
    ]);
    expect(impronta([risultato])).toBe(
      impronta([{ ...tabella(), placeholder_usati: risultato.placeholder_usati }]),
    );
  });

  it('una tabella di prima della 014, senza righe, resta intatta', () => {
    const vecchia = blocco('t', [{ testo: 'testo libero' }], { tipo: 'TABELLA', colonne: ['A'] });
    const [risultato] = blocchiDaDocumento(documentoDaBlocchi([vecchia]), 'art');
    expect(risultato).toEqual(vecchia);
  });

  it('si inserisce, si allarga e si stringe tenendo una cella per colonna', () => {
    let s = esegui(stato([blocco('a', [{ testo: 'Premessa' }])]), comandoInserisciTabella(2));
    s = esegui(s, comandoAggiungiRiga);
    s = esegui(s, comandoAggiungiColonna);
    let [, tab] = blocchiDaDocumento(s.doc, 'art');
    expect(tab.tipo).toBe('TABELLA');
    expect(tab.colonne).toHaveLength(3);
    expect(tab.righe).toHaveLength(2);
    expect(tab.righe!.every((riga) => riga.celle.length === 3)).toBe(true);
    s = esegui(s, comandoTogliColonna);
    s = esegui(s, comandoTogliRiga);
    [, tab] = blocchiDaDocumento(s.doc, 'art');
    expect(tab.colonne).toHaveLength(2);
    expect(tab.righe).toHaveLength(1);
  });

  it('la riga col cursore si ripete per un campo e torna fissa', () => {
    let s = nellaCella(stato([tabella()]), 'Totale');
    expect(posizioneInTabella(s)).toMatchObject({ riga: 2, colonna: 0, ripetiPer: null });
    s = esegui(s, comandoRipetiRiga('articolazioni'));
    expect(blocchiDaDocumento(s.doc, 'art')[0].righe![1].ripeti_per).toBe('articolazioni');
    s = esegui(s, comandoRipetiRiga(null));
    expect(blocchiDaDocumento(s.doc, 'art')[0].righe![1].ripeti_per).toBeNull();
    // L'intestazione non si ripete.
    const intestazione = nellaCella(stato([tabella()]), 'Codice');
    expect(comandoRipetiRiga('articolazioni')(intestazione)).toBe(false);
  });

  it('Invio in una cella va a capo senza dividere la cella', () => {
    const s = nellaCella(stato([tabella()]), 'Totale');
    const dopo = esegui(s, (st, d) => {
      const evento = new KeyboardEvent('keydown', { key: 'Enter' });
      return creaStato([tabella()], () => 'art', NESSUNA_CRONOLOGIA).plugins.some((plugin) =>
        plugin.props.handleKeyDown?.call(plugin, { state: st, dispatch: d } as never, evento),
      );
    });
    const [tab] = blocchiDaDocumento(dopo.doc, 'art');
    expect(tab.righe![1].celle).toHaveLength(2);
    expect(tab.righe![1].celle[0].frammenti.map((f) => f.testo).join('')).toBe('\nTotale');
  });

  it('i comandi di stile ed elenco non toccano la tabella', () => {
    const s = nellaCella(stato([tabella()]), 'Totale');
    expect(comandoStile(STILI[1])(s)).toBe(false);
    expect(comandoElenco('NUMERICO')(s)).toBe(false);
  });
});

describe('etichette (016)', () => {
  it('{{ campo }} scritto con gli spazi diventa {{campo}} e resta in grassetto', () => {
    const iniziale = stato([blocco('a', [{ testo: 'VISTO', grassetto: true }])]);
    const pos = posizioneDi(iniziale, 'VISTO').a;
    const cursore = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, pos)),
    );
    const blocchi = blocchiDaDocumento(esegui(cursore, comandoTesto(' {{ codice_bando  }}')).doc);
    expect(blocchi[0].frammenti).toEqual([{ testo: 'VISTO {{codice_bando}}', grassetto: true }]);
    expect(blocchi[0].placeholder_usati).toEqual(['codice_bando']);
  });

  it('un etichetta con lo spazio dentro il nome non si tocca: si segnala', () => {
    const iniziale = stato([blocco('a', [{ testo: 'x' }])]);
    const fine = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, posizioneDi(iniziale, 'x').a)),
    );
    const blocchi = blocchiDaDocumento(esegui(fine, comandoTesto(' {{sede lavoro}}')).doc);
    expect(blocchi[0].frammenti).toEqual([{ testo: 'x {{sede lavoro}}' }]);
  });

  it('sottolinea in rosso difetti e campi non ammessi, con il motivo', () => {
    const plugin = pluginEtichette(() => new Set(['codice_bando']));
    const iniziale = creaStato(
      [
        blocco('a', [{ testo: 'Bando {{codice_bando}} sede {{sede lavoro}} e {{inventato}}' }]),
        blocco('b', [{ testo: 'Spezzata {{codice_', grassetto: true }, { testo: 'bando}}' }]),
      ],
      () => 'art',
      NESSUNA_CRONOLOGIA,
      [plugin],
    );
    const decorazioni = plugin.props.decorations!.call(plugin, iniziale) as DecorationSet;
    const segnalate = decorazioni
      .find()
      .map((d) => [
        iniziale.doc.textBetween(d.from, d.to),
        (d as unknown as { type: { attrs: Record<string, string> } }).type.attrs[
          'data-etichetta-errata'
        ],
      ]);
    expect(segnalate).toEqual([
      ['{{sede lavoro}}', "il nome non puo' contenere spazi"],
      ['{{inventato}}', 'campo non presente nella versione'],
      [
        '{{codice_bando}}',
        'spezzata da un cambio di formattazione: va riscritta tutta con lo stesso stile',
      ],
    ]);
  });
});

describe('tabella del bando multiplo (017)', () => {
  it('una tabella con riga ripetuta nasce con la riga sotto l intestazione gia ripetuta', () => {
    const iniziale = stato([blocco('a', [{ testo: 'Posti' }])]);
    const fine = iniziale.apply(
      iniziale.tr.setSelection(
        TextSelection.create(iniziale.doc, posizioneDi(iniziale, 'Posti').a),
      ),
    );
    const [, tabella] = blocchiDaDocumento(
      esegui(fine, comandoInserisciTabella(3, 'articolazioni')).doc,
    );
    expect(tabella.tipo).toBe('TABELLA');
    expect(tabella.righe?.map((riga) => riga.ripeti_per ?? null)).toEqual(['articolazioni']);
  });

  it('senza scelta la tabella resta fissa, come nel modello singolo', () => {
    const iniziale = stato([blocco('a', [{ testo: 'Posti' }])]);
    const fine = iniziale.apply(
      iniziale.tr.setSelection(
        TextSelection.create(iniziale.doc, posizioneDi(iniziale, 'Posti').a),
      ),
    );
    const [, tabella] = blocchiDaDocumento(esegui(fine, comandoInserisciTabella(3)).doc);
    expect(tabella.righe?.map((riga) => riga.ripeti_per ?? null)).toEqual([null]);
  });
});

describe('sottosezione nel punto del testo (020)', () => {
  const riga = (id: string, testo: string, ordine = 0) => blocco(id, [{ testo }], { ordine });
  const forma = (s: EditorState) =>
    blocchiDaDocumento(s.doc).map((b) =>
      b.blocchi
        ? b.blocchi.map((figlio) => figlio.frammenti.map((f) => f.testo).join(''))
        : b.frammenti.map((f) => f.testo).join(''),
    );
  const cursore = (s: EditorState, pos: number) =>
    s.apply(s.tr.setSelection(TextSelection.create(s.doc, pos)));

  it.each([
    ['inizio', 1, [[''], 'prima {{campo}} dopo']],
    ['fine', 21, ['prima {{campo}} dopo', ['']]],
    ['meta', 3, ['pr', [''], 'ima {{campo}} dopo']],
    ['etichetta', 10, ['prima {{campo}}', [''], ' dopo']],
  ])('inserisce dal cursore: %s', (_nome, pos, attesa) => {
    const iniziale = cursore(stato([riga('a', 'prima {{campo}} dopo')]), pos);
    const dopo = esegui(iniziale, comandoAggiungiSottosezione('articolazioni'));
    expect(forma(dopo)).toEqual(attesa);
    const ids = blocchiDaDocumento(dopo.doc).map((b) => b.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("prende il posto della riga vuota, anche se e' la sola", () => {
    const mezzo = stato([riga('a', 'uno'), riga('b', '', 1), riga('c', 'tre', 2)]);
    const pos = posizioneDi(mezzo, 'uno').a + 2;
    expect(forma(esegui(cursore(mezzo, pos), comandoAggiungiSottosezione('x')))).toEqual([
      'uno',
      [''],
      'tre',
    ]);
    expect(forma(esegui(stato([riga('a', '')]), comandoAggiungiSottosezione('x')))).toEqual([['']]);
  });

  it('avvolge la selezione senza spezzare le etichette e senza perdere testo', () => {
    const iniziale = stato([riga('a', 'uno {{campo}} due'), riga('b', 'tre quattro', 1)]);
    const dopo = esegui(
      seleziona(iniziale, 'mpo', 'tre'),
      comandoSelezioneInSottosezione('articolazioni'),
    );
    expect(forma(dopo)).toEqual(['uno ', ['{{campo}} due', 'tre'], ' quattro']);
  });

  it('non divide una tabella: il "+" va sotto, una selezione parziale la comprende', () => {
    const iniziale = stato([
      riga('a', 'prima'),
      blocco('t', [], {
        ordine: 1,
        tipo: 'TABELLA',
        colonne: ['C'],
        righe: [{ ripeti_per: null, celle: [{ frammenti: [{ testo: 'cella' }] }] }],
      }),
      riga('b', 'fine', 2),
    ]);
    const tipi = (s: EditorState) => blocchiDaDocumento(s.doc).map((b) => b.tipo);
    const inCella = cursore(iniziale, posizioneDi(iniziale, 'cella').da);
    expect(tipi(esegui(inCella, comandoAggiungiSottosezione('x')))).toEqual([
      'PARAGRAFO',
      'TABELLA',
      'SOTTOSEZIONE_RIPETUTA',
      'PARAGRAFO',
    ]);
    const avvolta = esegui(
      seleziona(iniziale, 'prima', 'cella'),
      comandoSelezioneInSottosezione('x'),
    );
    expect(tipi(avvolta)).toEqual(['SOTTOSEZIONE_RIPETUTA', 'PARAGRAFO']);
    expect(blocchiDaDocumento(avvolta.doc)[0].blocchi?.map((b) => b.tipo)).toEqual([
      'PARAGRAFO',
      'TABELLA',
    ]);
  });

  it("rifiuta una selezione con una riga gia' ripetuta", () => {
    const iniziale = stato([
      riga('a', 'prima'),
      blocco('t', [], {
        ordine: 1,
        tipo: 'TABELLA',
        colonne: ['C'],
        righe: [{ ripeti_per: 'x', celle: [{ frammenti: [{ testo: 'cella' }] }] }],
      }),
      riga('b', 'fine', 2),
    ]);
    expect(comandoSelezioneInSottosezione('x')(seleziona(iniziale, 'prima', 'fine'))).toBe(false);
  });
});

describe('nuova sezione dal testo evidenziato, elenco che ricomincia (021)', () => {
  const riga = (id: string, testo: string, ordine = 0) => blocco(id, [{ testo }], { ordine });
  const testi = (blocchi: BloccoDocumento[]) =>
    blocchi.map((b) =>
      b.elementi?.length
        ? b.elementi.map((e) => e.frammenti.map((f) => f.testo).join(''))
        : b.frammenti.map((f) => f.testo).join(''),
    );
  const elenco = (id: string, voci: [string, boolean?][], ordine = 0) =>
    blocco(id, [], {
      tipo: 'ELENCO',
      ordine,
      elementi: voci.map(([testo, ricomincia]) => ({
        livello: 0 as const,
        marcatore: 'NUMERICO' as const,
        frammenti: [{ testo }],
        ...(ricomincia ? { ricomincia: true } : {}),
      })),
    });

  it('divide la sezione in tre parti nei punti evidenziati', () => {
    const iniziale = stato([
      riga('a', 'Art. 1 Oggetto'),
      riga('b', 'Art. 2 Requisiti', 1),
      riga('c', 'Art. 3 Domande', 2),
    ]);
    const parti = dividiInNuovaSezione(seleziona(iniziale, 'Art. 2', 'Requisiti'))!;
    expect(testi(parti.prima)).toEqual(['Art. 1 Oggetto']);
    expect(testi(parti.spostati)).toEqual(['Art. 2 Requisiti']);
    expect(testi(parti.dopo)).toEqual(['Art. 3 Domande']);
  });

  it('divide a meta riga senza spezzare le etichette e senza perdere testo', () => {
    const iniziale = stato([riga('a', 'uno {{campo}} due'), riga('b', 'tre quattro', 1)]);
    const parti = dividiInNuovaSezione(seleziona(iniziale, 'mpo', 'tre'))!;
    expect(testi(parti.prima)).toEqual(['uno ']);
    expect(testi(parti.spostati)).toEqual(['{{campo}} due', 'tre']);
    expect(testi(parti.dopo)).toEqual([' quattro']);
  });

  it("dall'inizio della sezione: niente prima, il resto dopo", () => {
    const iniziale = stato([riga('a', 'primo'), riga('b', 'secondo', 1)]);
    const parti = dividiInNuovaSezione(seleziona(iniziale, 'primo', 'primo'))!;
    expect(parti.prima).toEqual([]);
    expect(testi(parti.spostati)).toEqual(['primo']);
    expect(testi(parti.dopo)).toEqual(['secondo']);
  });

  it('una voce divisa: la parte dopo non ricomincia', () => {
    const iniziale = stato([elenco('e', [['uno due', true]])]);
    const pos = posizioneDi(iniziale, ' due').da;
    const parti = dividiInNuovaSezione(
      iniziale.apply(iniziale.tr.setSelection(TextSelection.create(iniziale.doc, 1, pos))),
    )!;
    expect(parti.spostati[0].elementi?.[0].ricomincia).toBe(true);
    expect(parti.dopo[0].elementi?.[0].ricomincia).toBeUndefined();
  });

  it('non vale se la selezione comincia in un riquadro figlio', () => {
    const base = stato([riga('a', 'prima'), riga('b', 'dentro', 1), riga('c', 'dopo', 2)]);
    const iniziale = esegui(
      seleziona(base, 'dentro', 'dentro'),
      comandoSelezioneInSottosezione('x'),
    );
    expect(blocchiDaDocumento(iniziale.doc)[1].tipo).toBe('SOTTOSEZIONE_RIPETUTA');
    expect(selezionePerNuovaSezione(seleziona(iniziale, 'dentro', 'dopo'))).toBe(false);
    // Un riquadro compreso per intero si sposta col testo.
    const parti = dividiInNuovaSezione(seleziona(iniziale, 'prima', 'dopo'));
    expect(parti?.spostati.map((b) => b.tipo)).toEqual([
      'PARAGRAFO',
      'SOTTOSEZIONE_RIPETUTA',
      'PARAGRAFO',
    ]);
  });

  it('nome dalla prima riga, accorciato; id nuovi col nome della sezione', () => {
    expect(nomeSezioneDaBlocchi([riga('a', '  Art. 4   Commissione\naltro')])).toBe(
      'Art. 4 Commissione',
    );
    const lungo = 'parola '.repeat(20);
    expect(nomeSezioneDaBlocchi([riga('a', lungo)])!.length).toBeLessThanOrEqual(61);
    expect(nomeSezioneDaBlocchi([blocco('t', [], { tipo: 'TABELLA' })])).toBeNull();
    expect(conIdNuovi([riga('x', 'a'), riga('x', 'b', 1)], 'Art 4').map((b) => b.id)).toEqual([
      'Art 4-b1',
      'Art 4-b2',
    ]);
  });

  it('numera da 1 la voce che ricomincia, e prosegue da li', () => {
    const blocchi = [
      elenco('e1', [['a'], ['b']]),
      riga('p', 'capoverso', 1),
      elenco('e2', [['c', true], ['d']], 2),
    ];
    const marcatori = numeraElenchi(blocchi);
    expect(marcatori.get(blocchi[0])).toEqual(['1.', '2.']);
    expect(marcatori.get(blocchi[2])).toEqual(['1.', '2.']);
  });

  it('ricomincia e torna a proseguire, e Invio non ricomincia', () => {
    const iniziale = stato([elenco('e', [['uno'], ['due']])]);
    const suDue = iniziale.apply(
      iniziale.tr.setSelection(TextSelection.create(iniziale.doc, posizioneDi(iniziale, 'due').a)),
    );
    const ricomincia = esegui(suDue, comandoRicomincia());
    const voci = () => blocchiDaDocumento(ricomincia.doc)[0].elementi!;
    expect(voci()[1].ricomincia).toBe(true);
    expect(
      blocchiDaDocumento(esegui(ricomincia, comandoRicomincia()).doc)[0].elementi![1].ricomincia,
    ).toBeUndefined();
    // Il tondo si conserva da e verso i blocchi.
    expect(
      blocchiDaDocumento(documentoDaBlocchi(blocchiDaDocumento(ricomincia.doc)))[0].elementi![1]
        .ricomincia,
    ).toBe(true);
  });

  it('una voce puntata non ricomincia', () => {
    const iniziale = stato([
      blocco('e', [], {
        tipo: 'ELENCO',
        elementi: [{ livello: 0, marcatore: 'PUNTATO', frammenti: [{ testo: 'x' }] }],
      }),
    ]);
    expect(comandoRicomincia()(iniziale)).toBe(false);
  });
});
