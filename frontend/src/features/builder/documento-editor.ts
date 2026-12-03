/**
 * L'interno dell'editor di sezione su ProseMirror (spec 012, T073-T076).
 *
 * Una sezione e' un solo documento ProseMirror, cosi' che selezione, enfasi,
 * copia e incolla attraversino i capoversi come in Word: con un'area di
 * scrittura per blocco il browser non estende una selezione da un'area
 * all'altra (riscontro del 2026-10-02). Lo schema ricalca `GEMODO_DOCUMENT_V1`
 * e nient'altro: cio' che l'editor puo' contenere e' cio' che il formato
 * ammette, e la conversione da e verso i blocchi e' tutta qui.
 *
 * Le voci di un elenco sono nodi piatti (`voce`), non annidati: Invio, Tab e
 * Backspace restano operazioni su un capoverso. Le voci consecutive con lo
 * stesso `id` sono un blocco `ELENCO`.
 */
import {
  Fragment,
  Mark,
  Schema,
  Slice,
  type MarkType,
  type Node as NodoPm,
} from 'prosemirror-model';
import {
  EditorState,
  Plugin,
  TextSelection,
  type Command,
  Selection,
  type Transaction,
} from 'prosemirror-state';
import { Decoration, DecorationSet } from 'prosemirror-view';
import { baseKeymap, chainCommands, splitBlockAs, toggleMark } from 'prosemirror-commands';
import { keymap } from 'prosemirror-keymap';

import {
  ETICHETTA_CON_SPAZI,
  difettiEtichette,
  gruppiDiRighe,
  normalizzaFrammenti,
  parolaSpezzata,
  placeholderNeiFrammenti,
  type BloccoIncollato,
  type ElementoElenco,
  type FrammentoTesto,
  type TipoMarcatore,
} from './frammenti';

export type Allineamento = 'SINISTRA' | 'CENTRO' | 'DESTRA' | 'GIUSTIFICATO';

/** Il blocco di `GEMODO_DOCUMENT_V1` come lo scambiano editor e servizio. */
export type BloccoDocumento = {
  id: string;
  tipo: string;
  frammenti: FrammentoTesto[];
  allineamento?: Allineamento | null;
  elementi?: ElementoElenco[];
  posizionamento: string;
  ordine: number;
  stile?: string | null;
  placeholder_usati: string[];
  regole_layout?: Record<string, string>;
  asset_ref?: string | null;
  colonne?: string[];
  righe?: RigaTabella[];
  ripeti_per?: string;
  blocchi?: BloccoDocumento[];
};

export const SOTTOSEZIONE_RIPETUTA = 'SOTTOSEZIONE_RIPETUTA';

export function blocchiConFigli(blocchi: BloccoDocumento[]): BloccoDocumento[] {
  return blocchi.flatMap((blocco) => [blocco, ...(blocco.blocchi ?? [])]);
}

/** Una riga di tabella (014): `ripeti_per` la ripete per ogni elemento di quel campo. */
export type RigaTabella = {
  celle: { frammenti: FrammentoTesto[] }[];
  ripeti_per?: string | null;
};

export type TipoBloccoInseribile = 'PARAGRAFO' | 'TITOLO' | 'ELENCO' | 'FIRMA';

/** Una voce del menu Stile: che cosa diventa il blocco col cursore. */
export type VoceStile = {
  valore: string;
  etichetta: string;
  tipo: TipoBloccoInseribile;
  stile?: 'H1' | 'H2';
  marcatore?: TipoMarcatore;
};

/**
 * Le voci del menu Stile. Fuori, per ora: `TABELLA` (fuori scope della spec),
 * `LOGO` (gli asset versionati non esistono ancora), `FOOTER` e
 * `INTESTAZIONE` (si ripetono su ogni pagina: sono la cornice, US3).
 */
export const STILI: VoceStile[] = [
  { valore: 'PARAGRAFO', etichetta: 'Paragrafo', tipo: 'PARAGRAFO' },
  { valore: 'TITOLO', etichetta: "Titolo d'articolo", tipo: 'TITOLO' },
  { valore: 'H1', etichetta: 'Titolo 1', tipo: 'PARAGRAFO', stile: 'H1' },
  { valore: 'H2', etichetta: 'Titolo 2', tipo: 'PARAGRAFO', stile: 'H2' },
  {
    valore: 'ELENCO_NUMERICO',
    etichetta: 'Elenco numerato',
    tipo: 'ELENCO',
    marcatore: 'NUMERICO',
  },
  {
    valore: 'ELENCO_ALFABETICO',
    etichetta: 'Elenco a lettere',
    tipo: 'ELENCO',
    marcatore: 'ALFABETICO',
  },
  { valore: 'ELENCO_PUNTATO', etichetta: 'Elenco puntato', tipo: 'ELENCO', marcatore: 'PUNTATO' },
  { valore: 'FIRMA', etichetta: 'Firma', tipo: 'FIRMA' },
];

// L'allineamento che il renderer deduce dal posizionamento quando il blocco
// non lo dichiara (`_ALLINEAMENTO` in `renderer.py`): l'editor mostra lo stesso.
const ALLINEAMENTO_DA_POSIZIONAMENTO: Record<string, Allineamento> = {
  TOP: 'CENTRO',
  BODY: 'SINISTRA',
  BOTTOM_LEFT: 'SINISTRA',
  BOTTOM_RIGHT: 'DESTRA',
  BOTTOM_CENTER: 'CENTRO',
  INLINE: 'SINISTRA',
  COLUMN_LEFT: 'SINISTRA',
  COLUMN_RIGHT: 'DESTRA',
};

export const ALLINEAMENTO_CSS: Record<Allineamento, string> = {
  SINISTRA: 'left',
  CENTRO: 'center',
  DESTRA: 'right',
  GIUSTIFICATO: 'justify',
};

export function allineamentoEffettivo(blocco: {
  allineamento?: Allineamento | null;
  posizionamento: string;
}): Allineamento {
  return blocco.allineamento ?? ALLINEAMENTO_DA_POSIZIONAMENTO[blocco.posizionamento] ?? 'SINISTRA';
}

/** Sotto un elenco numerato si va per lettere (`a)`), sotto uno puntato si resta puntati. */
export function sottoMarcatore(radice: TipoMarcatore): TipoMarcatore {
  return radice === 'NUMERICO' ? 'ALFABETICO' : 'PUNTATO';
}

export function formattaMarcatore(
  marcatore: TipoMarcatore,
  numero: number,
  livello: 0 | 1,
): string {
  if (marcatore === 'NUMERICO') return `${numero}.`;
  if (marcatore === 'ALFABETICO') return `${String.fromCharCode(96 + ((numero - 1) % 26) + 1)})`;
  // Gli stessi simboli della resa, che li disegna come cerchi (pieno, vuoto).
  return livello === 0 ? '●' : '○';
}

/**
 * I marcatori di ogni voce degli elenchi di una sequenza di blocchi. Il
 * contatore del primo livello prosegue fra elenchi e si azzera a ogni `TITOLO`
 * e a ogni blocco il cui `ordine` apre una sezione (`inizi`); quello del
 * secondo si azzera a ogni voce di primo livello. E' la regola di
 * `marcatori_elenchi` nel renderer: l'editor mostra cio' che il PDF scrive.
 */
export function numeraElenchi(
  blocchi: BloccoDocumento[],
  inizi: Set<number> = new Set(),
): Map<BloccoDocumento, string[]> {
  const marcatori = new Map<BloccoDocumento, string[]>();
  const contatore = new Contatore();
  for (const blocco of blocchi) {
    if (blocco.tipo === 'TITOLO' || inizi.has(blocco.ordine)) contatore.azzera();
    if (blocco.tipo === SOTTOSEZIONE_RIPETUTA) {
      for (const [figlio, voci] of numeraElenchi(blocco.blocchi ?? [])) marcatori.set(figlio, voci);
    }
    if (blocco.tipo !== 'ELENCO') continue;
    marcatori.set(
      blocco,
      (blocco.elementi ?? []).map((elemento) =>
        contatore.voce(elemento.livello, elemento.marcatore, !!elemento.ricomincia),
      ),
    );
  }
  return marcatori;
}

class Contatore {
  private primo = 0;
  private secondo = 0;

  azzera(): void {
    this.primo = 0;
    this.secondo = 0;
  }

  /** `ricomincia`: la voce riparte da 1 (o da a) al suo livello (021 FR-005). */
  voce(livello: 0 | 1, marcatore: TipoMarcatore, ricomincia = false): string {
    // Un punto elenco non consuma numeri, come in Word.
    const conta = marcatore === 'PUNTATO' ? 0 : 1;
    if (livello === 0) {
      this.secondo = 0;
      if (ricomincia) this.primo = 0;
      this.primo += conta;
      return formattaMarcatore(marcatore, this.primo, 0);
    }
    if (ricomincia) this.secondo = 0;
    this.secondo += conta;
    return formattaMarcatore(marcatore, this.secondo, 1);
  }
}

// --- Schema -----------------------------------------------------------------

const ETICHETTE_RISERVATO: Record<string, string> = {
  TABELLA: 'Tabella',
  LOGO: 'Logo',
  INTESTAZIONE: 'Intestazione',
  FOOTER: 'Piè di pagina',
  COLONNE: 'Colonne',
};

/** Gli attributi comuni dei blocchi di testo, letti e scritti come `data-*`. */
const ATTRIBUTI_TESTO = {
  id: { default: null },
  allineamento: { default: null },
  posizionamento: { default: 'BODY' },
  stile: { default: null },
  // Campi del formato che l'editor non tocca ma non deve perdere.
  extra: { default: null },
};

type AttributiTesto = {
  id: string | null;
  allineamento: Allineamento | null;
  posizionamento: string;
  stile: string | null;
  extra: Pick<BloccoDocumento, 'regole_layout' | 'asset_ref' | 'colonne'> | null;
};

function domTesto(
  nodo: NodoPm,
  tipo: string,
  classi: string[],
): [string, Record<string, string>, 0] {
  const attrs = nodo.attrs as AttributiTesto;
  const allineamento = allineamentoEffettivo(attrs);
  const dom: Record<string, string> = {
    class: ['editor-text', ...classi].join(' '),
    'data-block-type': tipo,
    style: `text-align: ${ALLINEAMENTO_CSS[allineamento]}`,
  };
  if (attrs.id) dom['data-block-id'] = attrs.id;
  if (attrs.allineamento) dom['data-allineamento'] = attrs.allineamento;
  if (attrs.posizionamento !== 'BODY') dom['data-posizionamento'] = attrs.posizionamento;
  if (attrs.stile) dom['data-stile'] = attrs.stile;
  return ['p', dom, 0];
}

function leggiAttributiTesto(elemento: HTMLElement): Partial<AttributiTesto> {
  return {
    id: elemento.getAttribute('data-block-id'),
    allineamento: (elemento.getAttribute('data-allineamento') as Allineamento | null) ?? null,
    posizionamento: elemento.getAttribute('data-posizionamento') ?? 'BODY',
    stile: elemento.getAttribute('data-stile'),
  };
}

export const schema = new Schema({
  nodes: {
    doc: { content: '(blocco | sottosezione)+' },
    // Il primo del gruppo e' il blocco che nasce da Invio a fine titolo.
    paragrafo: {
      group: 'blocco',
      content: 'inline*',
      attrs: ATTRIBUTI_TESTO,
      parseDOM: [
        {
          tag: 'p[data-block-type="PARAGRAFO"]',
          priority: 60,
          getAttrs: (dom) => leggiAttributiTesto(dom as HTMLElement),
        },
        { tag: 'p' },
        { tag: 'h1', attrs: { stile: 'H1' } },
        { tag: 'h2', attrs: { stile: 'H2' } },
      ],
      toDOM: (nodo) =>
        domTesto(
          nodo,
          'PARAGRAFO',
          nodo.attrs['stile'] === 'H1'
            ? ['style-h1']
            : nodo.attrs['stile'] === 'H2'
              ? ['style-h2']
              : [],
        ),
    },
    titolo: {
      group: 'blocco',
      content: 'inline*',
      attrs: ATTRIBUTI_TESTO,
      defining: true,
      parseDOM: [
        {
          tag: 'p[data-block-type="TITOLO"]',
          priority: 70,
          getAttrs: (dom) => leggiAttributiTesto(dom as HTMLElement),
        },
      ],
      toDOM: (nodo) => domTesto(nodo, 'TITOLO', ['block-titolo']),
    },
    firma: {
      group: 'blocco',
      content: 'inline*',
      attrs: { ...ATTRIBUTI_TESTO, posizionamento: { default: 'BOTTOM_RIGHT' } },
      defining: true,
      parseDOM: [
        {
          tag: 'p[data-block-type="FIRMA"]',
          priority: 70,
          getAttrs: (dom) => leggiAttributiTesto(dom as HTMLElement),
        },
      ],
      toDOM: (nodo) => domTesto(nodo, 'FIRMA', ['block-firma']),
    },
    voce: {
      group: 'blocco',
      content: 'inline*',
      attrs: {
        ...ATTRIBUTI_TESTO,
        livello: { default: 0 },
        marcatore: { default: 'NUMERICO' },
        ricomincia: { default: false },
      },
      defining: true,
      parseDOM: [
        {
          tag: 'li[data-marcatore-tipo]',
          priority: 70,
          getAttrs: (dom) => {
            const elemento = dom as HTMLElement;
            return {
              ...leggiAttributiTesto(elemento),
              livello: elemento.getAttribute('data-livello') === '1' ? 1 : 0,
              marcatore: elemento.getAttribute('data-marcatore-tipo') ?? 'NUMERICO',
              ricomincia: elemento.hasAttribute('data-ricomincia'),
            };
          },
        },
      ],
      toDOM: (nodo) => {
        const [, dom] = domTesto(nodo, 'ELENCO', []);
        const livello = nodo.attrs['livello'] as number;
        return [
          'li',
          {
            ...dom,
            class: `editor-item${livello === 1 ? ' level-1' : ''}`,
            'data-livello': String(livello),
            'data-marcatore-tipo': nodo.attrs['marcatore'] as string,
            ...(nodo.attrs['ricomincia'] ? { 'data-ricomincia': '' } : {}),
          },
          0,
        ];
      },
    },
    interruzione: {
      group: 'blocco',
      atom: true,
      selectable: true,
      attrs: { id: { default: null } },
      parseDOM: [{ tag: 'div[data-block-type="INTERRUZIONE_PAGINA"]' }],
      toDOM: (nodo) => [
        'div',
        {
          class: 'page-break',
          'data-block-type': 'INTERRUZIONE_PAGINA',
          ...(nodo.attrs['id'] ? { 'data-block-id': nodo.attrs['id'] as string } : {}),
          contenteditable: 'false',
        },
        ['span', 'Interruzione di pagina'],
      ],
    },
    sottosezione: {
      content: 'blocco+',
      attrs: { id: { default: null }, ripetiPer: {} },
      defining: true,
      isolating: true,
      parseDOM: [
        {
          tag: 'section[data-sottosezione]',
          contentElement: '.sottosezione-testo',
          getAttrs: (dom) => ({
            id: (dom as HTMLElement).getAttribute('data-block-id'),
            ripetiPer: (dom as HTMLElement).getAttribute('data-sottosezione'),
          }),
        },
      ],
      toDOM: (nodo) => [
        'section',
        {
          'data-sottosezione': nodo.attrs['ripetiPer'] as string,
          'data-block-id': nodo.attrs['id'] as string,
        },
        [
          'div',
          { contenteditable: 'false', class: 'sottosezione-titolo' },
          'Si ripete per ogni bando figlio',
        ],
        ['div', { class: 'sottosezione-testo' }, 0],
      ],
    },
    // Un blocco che l'editor non sa modificare (una tabella, un logo): resta
    // nel documento intatto, e si puo' solo spostare o eliminare.
    riservato: {
      group: 'blocco',
      atom: true,
      selectable: true,
      attrs: { blocco: { default: null } },
      toDOM: (nodo) => {
        const blocco = nodo.attrs['blocco'] as BloccoDocumento;
        return [
          'div',
          {
            class: 'reserved-block',
            'data-block-type': blocco.tipo,
            'data-block-id': blocco.id,
            contenteditable: 'false',
          },
          `${ETICHETTE_RISERVATO[blocco.tipo] ?? blocco.tipo}: non modificabile dall'editor`,
        ];
      },
    },
    // 014: la tabella. L'intestazione e' testo semplice (`colonne` del
    // formato); le celle delle righe sono testo con enfasi e segnaposti. Una
    // riga con `ripeti_per` si ripete nel PDF per ogni elemento di quel campo.
    tabella: {
      group: 'blocco',
      content: 'riga_intestazione riga+',
      attrs: { id: { default: null } },
      isolating: true,
      parseDOM: [
        {
          tag: 'table[data-block-type="TABELLA"]',
          getAttrs: (dom) => ({
            id: (dom as HTMLElement).getAttribute('data-block-id'),
          }),
        },
      ],
      toDOM: (nodo) => [
        'table',
        {
          class: 'editor-tabella',
          'data-block-type': 'TABELLA',
          ...(nodo.attrs['id'] ? { 'data-block-id': nodo.attrs['id'] as string } : {}),
        },
        ['tbody', 0],
      ],
    },
    riga_intestazione: {
      content: 'cella_intestazione+',
      parseDOM: [{ tag: 'tr.riga-intestazione' }],
      toDOM: () => ['tr', { class: 'riga-intestazione' }, 0],
    },
    cella_intestazione: {
      content: 'text*',
      marks: '',
      isolating: true,
      parseDOM: [{ tag: 'th' }],
      toDOM: () => ['th', 0],
    },
    riga: {
      content: 'cella+',
      attrs: { ripeti_per: { default: null } },
      parseDOM: [
        {
          tag: 'tr',
          getAttrs: (dom) => ({
            ripeti_per: (dom as HTMLElement).getAttribute('data-ripeti-per'),
          }),
        },
      ],
      toDOM: (nodo) => {
        const ripeti = nodo.attrs['ripeti_per'] as string | null;
        return ripeti
          ? [
              'tr',
              {
                class: 'riga-ripetuta',
                'data-ripeti-per': ripeti,
                title: 'Riga ripetuta: nel documento esce una volta per ogni bando figlio',
              },
              0,
            ]
          : ['tr', {}, 0];
      },
    },
    cella: {
      content: 'inline*',
      isolating: true,
      parseDOM: [{ tag: 'td' }],
      toDOM: () => ['td', 0],
    },
    text: { group: 'inline' },
    a_capo: {
      inline: true,
      group: 'inline',
      selectable: false,
      parseDOM: [{ tag: 'br' }],
      toDOM: () => ['br'],
    },
  },
  marks: {
    collegamento: {
      attrs: { href: {} },
      inclusive: false,
      parseDOM: [
        {
          tag: 'a[href]',
          getAttrs: (dom) => ({ href: (dom as HTMLElement).getAttribute('href') }),
        },
      ],
      toDOM: (mark) => ['a', { href: mark.attrs['href'] as string, rel: 'noopener' }, 0],
    },
    grassetto: {
      parseDOM: [{ tag: 'strong' }, { tag: 'b' }],
      toDOM: () => ['strong', 0],
    },
    corsivo: {
      parseDOM: [{ tag: 'em' }, { tag: 'i' }],
      toDOM: () => ['em', 0],
    },
    sottolineato: {
      parseDOM: [{ tag: 'u' }],
      toDOM: () => ['u', 0],
    },
  },
});

const N = schema.nodes;
const M = schema.marks;
export type AttributoEnfasi = 'grassetto' | 'corsivo' | 'sottolineato';

// --- Conversione ------------------------------------------------------------

function inlineDaFrammenti(frammenti: FrammentoTesto[]): NodoPm[] {
  const nodi: NodoPm[] = [];
  for (const frammento of frammenti) {
    const marchi: Mark[] = [];
    if (frammento.collegamento)
      marchi.push(M['collegamento'].create({ href: frammento.collegamento }));
    if (frammento.grassetto) marchi.push(M['grassetto'].create());
    if (frammento.corsivo) marchi.push(M['corsivo'].create());
    if (frammento.sottolineato) marchi.push(M['sottolineato'].create());
    frammento.testo.split('\n').forEach((riga, indice) => {
      if (indice > 0) nodi.push(N['a_capo'].create(null, null, marchi));
      if (riga) nodi.push(schema.text(riga, marchi));
    });
  }
  return nodi;
}

function frammentiDaInline(nodo: NodoPm): FrammentoTesto[] {
  const frammenti: FrammentoTesto[] = [];
  nodo.forEach((figlio) => {
    const frammento: FrammentoTesto = {
      testo: figlio.isText ? (figlio.text ?? '') : '\n',
    };
    for (const marchio of figlio.marks) {
      if (marchio.type === M['collegamento'])
        frammento.collegamento = marchio.attrs['href'] as string;
      else frammento[marchio.type.name as AttributoEnfasi] = true;
    }
    frammenti.push(frammento);
  });
  return normalizzaFrammenti(frammenti);
}

function attributiDa(blocco: BloccoDocumento): AttributiTesto {
  const conExtra =
    Object.keys(blocco.regole_layout ?? {}).length ||
    !!blocco.asset_ref ||
    !!blocco.colonne?.length;
  const extra = conExtra
    ? { regole_layout: blocco.regole_layout, asset_ref: blocco.asset_ref, colonne: blocco.colonne }
    : null;
  return {
    id: blocco.id,
    allineamento: blocco.allineamento ?? null,
    posizionamento: blocco.posizionamento,
    stile: blocco.stile ?? null,
    extra,
  };
}

/** I blocchi di una sezione come documento ProseMirror; una sezione vuota ha una riga vuota. */
export function documentoDaBlocchi(blocchi: BloccoDocumento[]): NodoPm {
  const nodi: NodoPm[] = [];
  for (const blocco of [...blocchi].sort((a, b) => a.ordine - b.ordine)) {
    const attrs = attributiDa(blocco);
    switch (blocco.tipo) {
      case SOTTOSEZIONE_RIPETUTA:
        nodi.push(
          N['sottosezione'].create(
            { id: blocco.id, ripetiPer: blocco.ripeti_per },
            documentoDaBlocchi(blocco.blocchi ?? []).content,
          ),
        );
        break;
      case 'PARAGRAFO':
        nodi.push(N['paragrafo'].create(attrs, inlineDaFrammenti(blocco.frammenti)));
        break;
      case 'TITOLO':
        nodi.push(N['titolo'].create(attrs, inlineDaFrammenti(blocco.frammenti)));
        break;
      case 'FIRMA':
        nodi.push(N['firma'].create(attrs, inlineDaFrammenti(blocco.frammenti)));
        break;
      case 'ELENCO':
        for (const elemento of blocco.elementi ?? []) {
          nodi.push(
            N['voce'].create(
              {
                ...attrs,
                livello: elemento.livello,
                marcatore: elemento.marcatore,
                ricomincia: !!elemento.ricomincia,
              },
              inlineDaFrammenti(elemento.frammenti),
            ),
          );
        }
        break;
      case 'INTERRUZIONE_PAGINA':
        nodi.push(N['interruzione'].create({ id: blocco.id }));
        break;
      case 'TABELLA':
        // Una tabella di prima della 014, senza righe, resta com'era.
        if (blocco.righe?.length && blocco.colonne?.length) {
          nodi.push(tabellaDaBlocco(blocco));
          break;
        }
        nodi.push(N['riservato'].create({ blocco: structuredClone(blocco) }));
        break;
      default:
        nodi.push(N['riservato'].create({ blocco: structuredClone(blocco) }));
    }
  }
  if (!nodi.length) nodi.push(N['paragrafo'].create());
  return N['doc'].create(null, nodi);
}

function tabellaDaBlocco(blocco: BloccoDocumento): NodoPm {
  const colonne = blocco.colonne ?? [];
  const intestazione = N['riga_intestazione'].create(
    null,
    colonne.map((testo) => N['cella_intestazione'].create(null, testo ? schema.text(testo) : null)),
  );
  const righe = (blocco.righe ?? []).map((riga) =>
    N['riga'].create(
      { ripeti_per: riga.ripeti_per ?? null },
      colonne.map((_, i) =>
        N['cella'].create(null, inlineDaFrammenti(riga.celle[i]?.frammenti ?? [])),
      ),
    ),
  );
  return N['tabella'].create({ id: blocco.id }, [intestazione, ...righe]);
}

function bloccoDaTabella(nodo: NodoPm, id: string): BloccoDocumento {
  const colonne: string[] = [];
  nodo.firstChild!.forEach((cella) => colonne.push(cella.textContent));
  const righe: RigaTabella[] = [];
  nodo.forEach((riga, _pos, indice) => {
    if (indice === 0) return;
    const celle: RigaTabella['celle'] = [];
    riga.forEach((cella) => celle.push({ frammenti: frammentiDaInline(cella) }));
    righe.push({ celle, ripeti_per: (riga.attrs['ripeti_per'] as string | null) ?? null });
  });
  return {
    ...baseBlocco(id, 'TABELLA', {
      allineamento: null,
      posizionamento: 'BODY',
      stile: null,
      extra: null,
    }),
    colonne,
    righe,
  };
}

const TIPO_DI_NODO: Record<string, string> = {
  paragrafo: 'PARAGRAFO',
  titolo: 'TITOLO',
  firma: 'FIRMA',
};

/**
 * Il documento ProseMirror come blocchi del formato. `ordine` e
 * `placeholder_usati` si ricalcolano qui, cosi' che non possano divergere dal
 * testo; le voci consecutive con lo stesso `id` sono un elenco.
 */
export function blocchiDaDocumento(documento: NodoPm, prefisso = 'b'): BloccoDocumento[] {
  const generatore = new GeneratoreId(prefisso, idPresenti(documento));
  return leggiBlocchi(documento, generatore);
}

function leggiBlocchi(documento: NodoPm, generatore: GeneratoreId): BloccoDocumento[] {
  const blocchi: BloccoDocumento[] = [];
  let elenco: BloccoDocumento | null = null;
  documento.forEach((nodo) => {
    const attrs = nodo.attrs as AttributiTesto & {
      livello: 0 | 1;
      marcatore: TipoMarcatore;
      ricomincia: boolean;
    };
    if (nodo.type === N['voce']) {
      const id = attrs.id ?? generatore.nuovo();
      if (!elenco || elenco.id !== id) {
        elenco = {
          ...baseBlocco(id, 'ELENCO', attrs),
          elementi: [],
        };
        blocchi.push(elenco);
      }
      elenco.elementi!.push({
        livello: attrs.livello === 1 ? 1 : 0,
        marcatore: attrs.marcatore,
        frammenti: frammentiDaInline(nodo),
        ...(attrs.ricomincia ? { ricomincia: true } : {}),
      });
      return;
    }
    elenco = null;
    if (nodo.type === N['sottosezione']) {
      blocchi.push({
        id: attrs.id ?? generatore.nuovo(),
        tipo: SOTTOSEZIONE_RIPETUTA,
        posizionamento: 'BODY',
        ordine: 0,
        frammenti: [],
        placeholder_usati: [],
        ripeti_per: nodo.attrs['ripetiPer'] as string,
        blocchi: leggiBlocchi(nodo, generatore),
      });
      return;
    }
    if (nodo.type === N['interruzione']) {
      blocchi.push({
        ...baseBlocco(
          (nodo.attrs['id'] as string | null) ?? generatore.nuovo(),
          'INTERRUZIONE_PAGINA',
          {
            allineamento: null,
            posizionamento: 'BODY',
            stile: null,
            extra: null,
          },
        ),
      });
      return;
    }
    if (nodo.type === N['riservato']) {
      blocchi.push(structuredClone(nodo.attrs['blocco'] as BloccoDocumento));
      return;
    }
    if (nodo.type === N['tabella']) {
      blocchi.push(
        bloccoDaTabella(nodo, (nodo.attrs['id'] as string | null) ?? generatore.nuovo()),
      );
      return;
    }
    blocchi.push({
      ...baseBlocco(attrs.id ?? generatore.nuovo(), TIPO_DI_NODO[nodo.type.name], attrs),
      frammenti: frammentiDaInline(nodo),
    });
  });
  return blocchi.map((blocco, ordine) => ({
    ...blocco,
    ordine,
    placeholder_usati: placeholderNeiFrammenti([
      ...blocco.frammenti,
      ...(blocco.elementi ?? []).flatMap((elemento) => elemento.frammenti),
      ...(blocco.righe ?? []).flatMap((riga) => riga.celle.flatMap((cella) => cella.frammenti)),
    ]),
  }));
}

function baseBlocco(id: string, tipo: string, attrs: Omit<AttributiTesto, 'id'>): BloccoDocumento {
  return {
    id,
    tipo,
    frammenti: [],
    allineamento: attrs.allineamento ?? null,
    elementi: [],
    posizionamento: attrs.posizionamento,
    ordine: 0,
    stile: tipo === 'PARAGRAFO' ? (attrs.stile ?? null) : null,
    placeholder_usati: [],
    regole_layout: attrs.extra?.regole_layout ?? {},
    asset_ref: attrs.extra?.asset_ref ?? null,
    colonne: attrs.extra?.colonne ?? [],
  };
}

/**
 * Una forma confrontabile dei blocchi: cio' che conta per il documento, con
 * gli attributi falsi omessi e le chiavi in ordine fisso. Serve a capire se i
 * blocchi arrivati da fuori sono gia' quelli nell'editor.
 */
export function impronta(blocchi: BloccoDocumento[]): string {
  return JSON.stringify(
    [...blocchi]
      .sort((a, b) => a.ordine - b.ordine)
      .map((blocco) => [
        blocco.id,
        blocco.tipo,
        blocco.allineamento ?? null,
        blocco.posizionamento,
        blocco.stile ?? null,
        normalizzaFrammenti(blocco.frammenti ?? []),
        (blocco.elementi ?? []).map((elemento) => [
          elemento.livello,
          elemento.marcatore,
          normalizzaFrammenti(elemento.frammenti),
        ]),
        blocco.tipo === 'TABELLA' ? (blocco.colonne ?? []) : [],
        (blocco.righe ?? []).map((riga) => [
          riga.ripeti_per ?? null,
          riga.celle.map((cella) => normalizzaFrammenti(cella.frammenti)),
        ]),
        blocco.ripeti_per ?? null,
        blocco.blocchi ? impronta(blocco.blocchi) : null,
      ]),
  );
}

function idPresenti(documento: NodoPm): Set<string> {
  const id = new Set<string>();
  documento.descendants((nodo) => {
    const valore = (nodo.attrs['id'] ?? (nodo.attrs['blocco'] as BloccoDocumento | null)?.id) as
      string | null | undefined;
    if (valore) id.add(valore);
    return nodo.type === N['sottosezione'];
  });
  return id;
}

class GeneratoreId {
  private progressivo: number;

  constructor(
    private readonly prefisso: string,
    private readonly usati: Set<string>,
  ) {
    this.progressivo = usati.size + 1;
  }

  nuovo(): string {
    while (this.usati.has(`${this.prefisso}-b${this.progressivo}`)) this.progressivo += 1;
    const id = `${this.prefisso}-b${this.progressivo}`;
    this.usati.add(id);
    return id;
  }
}

/**
 * Ogni blocco ha un `id` suo, unico nella sezione, come vuole il formato.
 * Dividere un capoverso, incollarne una copia o staccare un elenco in due
 * duplicherebbe l'id: qui chi arriva dopo ne riceve uno nuovo. Le voci
 * consecutive con lo stesso id restano un elenco solo e cambiano nome insieme.
 */
function pluginId(prefisso: () => string): Plugin {
  return new Plugin({
    appendTransaction: (transazioni, _prima, stato) => {
      if (!transazioni.some((tr) => tr.docChanged)) return null;
      const generatore = new GeneratoreId(prefisso(), idPresenti(stato.doc));
      const visti = new Set<string>();
      const tr = stato.tr;
      const visita = (contenitore: NodoPm, inizio: number): void => {
        // Le voci consecutive conservano lo stesso id all'interno di un ambito.
        let elenco: { originale: string | null; assegnato: string } | null = null;
        contenitore.forEach((nodo, offset) => {
          const pos = inizio + offset;
          if (nodo.type === N['riservato']) {
            const blocco = nodo.attrs['blocco'] as BloccoDocumento;
            const id = visti.has(blocco.id) ? generatore.nuovo() : blocco.id;
            if (id !== blocco.id) tr.setNodeMarkup(pos, undefined, { blocco: { ...blocco, id } });
            visti.add(id);
            elenco = null;
            return;
          }
          const id = nodo.attrs['id'] as string | null;
          const voce = nodo.type === N['voce'];
          if (voce && elenco && elenco.originale === id) {
            if (id !== elenco.assegnato) {
              tr.setNodeMarkup(pos, undefined, { ...nodo.attrs, id: elenco.assegnato });
            }
            return;
          }
          let assegnato = id;
          if (!assegnato || visti.has(assegnato)) {
            assegnato = generatore.nuovo();
            tr.setNodeMarkup(pos, undefined, { ...nodo.attrs, id: assegnato });
          }
          visti.add(assegnato);
          elenco = voce ? { originale: id, assegnato } : null;
          if (nodo.type === N['sottosezione']) visita(nodo, pos + 1);
        });
      };
      visita(stato.doc, 0);
      return tr.docChanged ? tr : null;
    },
  });
}

/** I marcatori delle voci, calcolati e mai scritti nel testo (FR-015). */
const pluginMarcatori = new Plugin({
  props: {
    decorations: (stato) => {
      const decorazioni: Decoration[] = [];
      const visita = (contenitore: NodoPm, inizio: number): void => {
        const contatore = new Contatore();
        contenitore.forEach((nodo, offset) => {
          const pos = inizio + offset;
          if (nodo.type === N['sottosezione']) visita(nodo, pos + 1);
          if (nodo.type === N['titolo']) contatore.azzera();
          if (nodo.type !== N['voce']) return;
          const marcatore = contatore.voce(
            nodo.attrs['livello'] as 0 | 1,
            nodo.attrs['marcatore'] as TipoMarcatore,
            nodo.attrs['ricomincia'] as boolean,
          );
          decorazioni.push(
            Decoration.node(pos, pos + nodo.nodeSize, { 'data-marcatore': marcatore }),
          );
        });
      };
      visita(stato.doc, 0);
      return DecorationSet.create(stato.doc, decorazioni);
    },
  },
});

/**
 * `{{ campo }}` diventa `{{campo}}` mentre si scrive o si incolla (016 FR-003):
 * il nome e' giusto, gli spazi sono in piu'. Solo dentro un pezzo di testo con
 * la stessa formattazione; un'etichetta spezzata la segnala `pluginEtichette`.
 */
const pluginSpaziEtichette = new Plugin({
  appendTransaction: (transazioni, _prima, stato) => {
    if (!transazioni.some((tr) => tr.docChanged)) return null;
    const tr = stato.tr;
    stato.doc.descendants((nodo, pos) => {
      if (!nodo.isText) return true;
      for (const trovata of (nodo.text ?? '').matchAll(ETICHETTA_CON_SPAZI)) {
        if (!trovata[1] && !trovata[3]) continue;
        const da = tr.mapping.map(pos + trovata.index!);
        const a = tr.mapping.map(pos + trovata.index! + trovata[0].length);
        tr.replaceWith(da, a, schema.text(`{{${trovata[2]}}}`, nodo.marks));
      }
      return false;
    });
    return tr.docChanged ? tr : null;
  },
});

/**
 * Le etichette scritte male o non ammesse, sottolineate in rosso con il motivo
 * (016 FR-005). Ogni capoverso, voce e cella si legge da solo, a pezzi di
 * formattazione uguale come i frammenti che si salvano: ogni carattere del
 * testo e ogni a capo occupano una posizione, quindi lo scarto nel testo e'
 * lo scarto nel documento. `ammessi` nullo: solo i difetti di scrittura. Nella
 * sottosezione sono ammesse solo le etichette della sua lista (020 FR-008).
 */
export function pluginEtichette(
  ammessi: () => ReadonlySet<string> | null,
  ammessiFiglio: (campo: string) => ReadonlySet<string> | null = () => null,
): Plugin {
  return new Plugin({
    props: {
      decorations: (stato) => {
        const decorazioni: Decoration[] = [];
        const insieme = ammessi();
        stato.doc.descendants((nodo, pos) => {
          if (!nodo.isTextblock) return true;
          const pezzi: string[] = [];
          let marchi: readonly Mark[] | null = null;
          nodo.forEach((figlio) => {
            const testo = figlio.isText ? (figlio.text ?? '') : '\n';
            if (marchi && Mark.sameSet(marchi, figlio.marks)) pezzi[pezzi.length - 1] += testo;
            else pezzi.push(testo);
            marchi = figlio.marks;
          });
          const campo = sottosezioneAlCursore(stato, pos);
          const figlio = campo === null ? null : ammessiFiglio(campo);
          for (const difetto of difettiEtichette(pezzi, figlio ?? insieme)) {
            const nome = difetto.scritto.slice(2, -2).trim();
            const motivo =
              figlio && insieme?.has(nome) && !figlio.has(nome)
                ? "non e' del bando figlio: sostituiscila con una sua etichetta"
                : difetto.motivo;
            decorazioni.push(
              Decoration.inline(pos + 1 + difetto.da, pos + 1 + difetto.a, {
                class: 'etichetta-errata',
                title: `${difetto.scritto}: ${motivo}`,
                'data-etichetta-errata': motivo,
              }),
            );
          }
          return false;
        });
        return DecorationSet.create(stato.doc, decorazioni);
      },
    },
  });
}

// --- Comandi ----------------------------------------------------------------

/**
 * I blocchi di primo livello toccati dalla selezione, con la loro posizione.
 * Una selezione che finisce all'inizio di un capoverso non lo tocca, come in
 * Word con il triplo clic.
 */
function blocchiAlLivello(stato: EditorState): { nodo: NodoPm; pos: number }[] {
  const { $from } = stato.selection;
  const dentro = $from.depth > 0 && $from.node(1).type === N['sottosezione'];
  const contenitore = dentro ? $from.node(1) : stato.doc;
  const inizio = dentro ? $from.start(1) : 0;
  const blocchi: { nodo: NodoPm; pos: number }[] = [];
  contenitore.forEach((nodo, offset) => blocchi.push({ nodo, pos: inizio + offset }));
  return blocchi;
}

function blocchiSelezionati(stato: EditorState): { nodo: NodoPm; pos: number }[] {
  const { from, to, empty, $to } = stato.selection;
  const fine = empty
    ? from + 1
    : $to.parent.isTextblock && $to.parentOffset === 0 && to > from
      ? to - 1
      : to;
  const blocchi = blocchiAlLivello(stato);
  const trovati = blocchi.filter(
    ({ nodo, pos }) => pos < Math.max(fine, from + 1) && pos + nodo.nodeSize > from,
  );
  return trovati.length ? trovati : blocchi.slice(-1);
}

/** Con il solo cursore in una voce, tutte le voci del suo elenco. */
function elencoIntero(
  stato: EditorState,
  blocchi: { nodo: NodoPm; pos: number }[],
): { nodo: NodoPm; pos: number }[] {
  if (!stato.selection.empty || blocchi.length !== 1 || blocchi[0].nodo.type !== N['voce']) {
    return blocchi;
  }
  const id = blocchi[0].nodo.attrs['id'] as string | null;
  const tutti = blocchiAlLivello(stato);
  let inizio = tutti.findIndex((voce) => voce.pos === blocchi[0].pos);
  let fine = inizio;
  const stesso = (i: number) =>
    tutti[i]?.nodo.type === N['voce'] && tutti[i].nodo.attrs['id'] === id;
  while (stesso(inizio - 1)) inizio -= 1;
  while (stesso(fine + 1)) fine += 1;
  return tutti.slice(inizio, fine + 1);
}

/** Il blocco col cursore (l'inizio della selezione). */
export function bloccoCorrente(stato: EditorState): NodoPm {
  return blocchiSelezionati(stato)[0].nodo;
}

const TESTUALI = new Set(['paragrafo', 'titolo', 'firma', 'voce']);

function testuale(nodo: NodoPm): boolean {
  return TESTUALI.has(nodo.type.name);
}

/** La voce del menu Stile che descrive il blocco; vuota se non e' testo. */
export function stileDelNodo(nodo: NodoPm): string {
  switch (nodo.type.name) {
    case 'voce':
      return `ELENCO_${radiceDi(nodo)}`;
    case 'paragrafo':
      return (nodo.attrs['stile'] as string | null) ?? 'PARAGRAFO';
    case 'titolo':
      return 'TITOLO';
    case 'firma':
      return 'FIRMA';
    default:
      return '';
  }
}

function radiceDi(voce: NodoPm): TipoMarcatore {
  const marcatore = voce.attrs['marcatore'] as TipoMarcatore;
  if (voce.attrs['livello'] === 0) return marcatore;
  return marcatore === 'ALFABETICO' ? 'NUMERICO' : marcatore;
}

/** Cio' che la toolbar mostra per la selezione corrente. */
export type StatoSelezione = {
  stile: string;
  allineamento: Allineamento | null;
  marchi: Record<AttributoEnfasi, boolean>;
  sottosezione: string | null;
  /** 014: il cursore in una tabella, con la riga e se si ripete. */
  tabella: {
    riga: number;
    colonna: number;
    ripetiPer: string | null;
    intestazione: boolean;
  } | null;
};

export function statoSelezione(stato: EditorState): StatoSelezione {
  const nodo = bloccoCorrente(stato);
  const marchi = (tipo: MarkType): boolean => {
    const { from, to, empty } = stato.selection;
    if (empty) return !!tipo.isInSet(stato.storedMarks ?? stato.selection.$from.marks());
    return stato.doc.rangeHasMark(from, to, tipo);
  };
  return {
    stile: stileDelNodo(nodo),
    allineamento: testuale(nodo) ? allineamentoEffettivo(nodo.attrs as AttributiTesto) : null,
    marchi: {
      grassetto: marchi(M['grassetto']),
      corsivo: marchi(M['corsivo']),
      sottolineato: marchi(M['sottolineato']),
    },
    sottosezione: sottosezioneAlCursore(stato),
    tabella: (() => {
      const posizione = posizioneInTabella(stato);
      return posizione
        ? {
            riga: posizione.riga,
            colonna: posizione.colonna,
            ripetiPer: posizione.ripetiPer,
            intestazione: posizione.intestazione,
          }
        : null;
    })(),
  };
}

export function sottosezioneAlCursore(
  stato: EditorState,
  pos = stato.selection.from,
): string | null {
  const $pos = stato.doc.resolve(pos);
  return $pos.depth > 0 && $pos.node(1).type === N['sottosezione']
    ? ($pos.node(1).attrs['ripetiPer'] as string)
    : null;
}

/** I confini esterni di ogni blocco, compreso un intero elenco. */
function segmentiSezione(doc: NodoPm): { nodo: NodoPm; da: number; a: number }[] {
  const segmenti: { nodo: NodoPm; da: number; a: number }[] = [];
  doc.forEach((nodo, da) => {
    const a = da + nodo.nodeSize;
    const ultimo = segmenti.at(-1);
    if (
      ultimo?.nodo.type === N['voce'] &&
      nodo.type === N['voce'] &&
      ultimo.nodo.attrs['id'] === nodo.attrs['id']
    ) {
      ultimo.a = a;
    } else {
      segmenti.push({ nodo, da, a });
    }
  });
  return segmenti;
}

/** Il punto di una riga in cui dividerla senza spezzare un'etichetta `{{campo}}`. */
function fuoriDaEtichetta(riga: NodoPm, scarto: number, verso: 'inizio' | 'fine'): number {
  const testo = riga.textBetween(0, riga.content.size, '\n', '\n');
  for (const trovata of testo.matchAll(/\{\{[^{}]*\}\}/g)) {
    const fine = trovata.index + trovata[0].length;
    if (scarto > trovata.index && scarto < fine) return verso === 'inizio' ? trovata.index : fine;
  }
  return scarto;
}

/**
 * Il confine fra due blocchi nel punto dato, dividendo la riga se serve: agli
 * estremi, contando anche i soli spazi, si usa il bordo della riga, e una
 * tabella non si divide mai. `verso` dice se li' comincia o finisce la parte.
 */
function confineBlocco(tr: Transaction, pos: number, verso: 'inizio' | 'fine'): number {
  const $pos = tr.doc.resolve(pos);
  if ($pos.depth === 0) return pos;
  const [prima, dopo] = [$pos.before(1), $pos.after(1)];
  if ($pos.depth > 1 || !$pos.parent.isTextblock) return verso === 'inizio' ? prima : dopo;
  const riga = $pos.parent;
  const scarto = fuoriDaEtichetta(riga, $pos.parentOffset, verso);
  const vuotoPrima = !riga.textBetween(0, scarto).trim();
  const vuotoDopo = !riga.textBetween(scarto, riga.content.size).trim();
  if (vuotoPrima && vuotoDopo) return verso === 'inizio' ? prima : dopo;
  if (vuotoPrima) return prima;
  if (vuotoDopo) return dopo;
  // La seconda meta' di una voce che ricomincia prosegue (021 FR-007).
  tr.split(
    $pos.start() + scarto,
    1,
    riga.type === N['voce']
      ? [{ type: N['voce'], attrs: { ...riga.attrs, ricomincia: false } }]
      : undefined,
  );
  return $pos.start() + scarto + 1;
}

/**
 * Una sottosezione bando figlio vuota nel punto del cursore (020 FR-002): al
 * posto di una riga vuota, altrimenti fra due righe, dividendo quella col
 * cursore se serve. Da una tabella o da un riquadro gia' presente si va sotto.
 */
export function comandoAggiungiSottosezione(campo: string): Command {
  return (stato, dispatch) => {
    if (!dispatch) return true;
    const { $to } = stato.selection;
    const nodo = N['sottosezione'].create({ ripetiPer: campo }, N['paragrafo'].create());
    const tr = stato.tr;
    let pos: number;
    if ($to.depth === 1 && $to.parent.isTextblock && !$to.parent.textContent.trim()) {
      pos = $to.before(1);
      tr.replaceWith(pos, $to.after(1), nodo);
    } else {
      pos = confineBlocco(tr, $to.pos, 'fine');
      tr.insert(pos, nodo);
    }
    tr.setSelection(TextSelection.create(tr.doc, pos + 2));
    dispatch(tr.scrollIntoView());
    return true;
  };
}

/** La selezione puo' diventare una sottosezione: testo comune, non solo celle di una tabella. */
export function selezionePerSottosezione(stato: EditorState): boolean {
  const { $from, $to, empty } = stato.selection;
  if (empty) return false;
  let conRiquadro = false;
  stato.doc.nodesBetween($from.pos, $to.pos, (nodo) => {
    conRiquadro ||= nodo.type === N['sottosezione'];
    return !conRiquadro;
  });
  if (conRiquadro) return false;
  const stessaTabella = $from.depth > 1 && $to.depth > 1 && $from.before(1) === $to.before(1);
  return !stessaTabella && !!stato.doc.textBetween($from.pos, $to.pos, '\n', '\n').trim();
}

/**
 * Il testo selezionato diventa la sottosezione bando figlio, nello stesso
 * punto (020 FR-007). Non vale se contiene una riga di tabella gia' ripetuta, che
 * nella sottosezione non puo' stare.
 */
export function comandoSelezioneInSottosezione(campo: string): Command {
  return (stato, dispatch) => {
    if (!selezionePerSottosezione(stato)) return false;
    const tr = stato.tr;
    const fineIniziale = confineBlocco(tr, stato.selection.to, 'fine');
    const passi = tr.steps.length;
    const inizio = confineBlocco(tr, stato.selection.from, 'inizio');
    const fine = tr.mapping.slice(passi).map(fineIniziale);
    if (fine <= inizio) return false;
    const contenuto = tr.doc.slice(inizio, fine).content;
    let ripetuta = false;
    contenuto.descendants((nodo) => {
      ripetuta ||= !!nodo.attrs['ripeti_per'];
    });
    if (ripetuta) return false;
    if (dispatch) {
      tr.replaceWith(inizio, fine, N['sottosezione'].create({ ripetiPer: campo }, contenuto));
      tr.setSelection(Selection.near(tr.doc.resolve(inizio + 1)));
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

// --- Nuova sezione dal testo evidenziato, elenco che ricomincia (021) --------

/**
 * La selezione puo' diventare una sezione a se': non comincia ne' finisce in
 * un riquadro (uno compreso per intero si sposta col testo) e non sta tutta
 * dentro una tabella.
 */
export function selezionePerNuovaSezione(stato: EditorState): boolean {
  const { $from, $to, empty } = stato.selection;
  if (empty) return false;
  const nelRiquadro = ($pos: typeof $from) =>
    $pos.depth > 0 && $pos.node(1).type === N['sottosezione'];
  if (nelRiquadro($from) || nelRiquadro($to)) return false;
  if ($from.depth > 1 && $to.depth > 1 && $from.before(1) === $to.before(1)) return false;
  let conRiquadro = false;
  stato.doc.nodesBetween($from.pos, $to.pos, (nodo) => {
    conRiquadro ||= nodo.type === N['sottosezione'];
    return !conRiquadro;
  });
  return conRiquadro || !!stato.doc.textBetween($from.pos, $to.pos, '\n', '\n').trim();
}

/** Le tre parti di una sezione divisa dall'evidenziazione; vuota se non c'e' testo. */
export type PartiSezione = {
  prima: BloccoDocumento[];
  spostati: BloccoDocumento[];
  dopo: BloccoDocumento[];
};

/**
 * La sezione divisa nei punti dell'evidenziazione (021 FR-002), con la regola
 * della 020: una riga si divide nel punto, senza spezzare un'etichetta; una
 * tabella toccata in parte va intera. Lo stato dell'editor non cambia: le
 * parti le dispone il builder, che ne fa sezioni.
 */
export function dividiInNuovaSezione(stato: EditorState): PartiSezione | null {
  if (!selezionePerNuovaSezione(stato)) return null;
  const tr = stato.tr;
  const fineIniziale = confineBlocco(tr, stato.selection.to, 'fine');
  const passi = tr.steps.length;
  const inizio = confineBlocco(tr, stato.selection.from, 'inizio');
  const fine = tr.mapping.slice(passi).map(fineIniziale);
  if (fine <= inizio) return null;
  const parte = (da: number, a: number): BloccoDocumento[] => {
    const contenuto = tr.doc.content.cut(da, a);
    let conTesto = false;
    contenuto.forEach((nodo) => {
      conTesto ||= nodo.type !== N['paragrafo'] || !!nodo.textContent.trim();
    });
    return conTesto ? blocchiDaDocumento(N['doc'].create(null, contenuto)) : [];
  };
  return {
    prima: parte(0, inizio),
    spostati: parte(inizio, fine),
    dopo: parte(fine, tr.doc.content.size),
  };
}

/**
 * Il nome di una sezione nuova (021 FR-004): la sua prima riga con del testo,
 * di solito il titolo dell'articolo, al massimo 60 caratteri. Nullo se non ha
 * testo (una tabella sola).
 */
export function nomeSezioneDaBlocchi(blocchi: BloccoDocumento[]): string | null {
  for (const blocco of blocchiConFigli(blocchi)) {
    const frammenti = blocco.elementi?.length ? blocco.elementi[0].frammenti : blocco.frammenti;
    const riga = frammenti
      .map((frammento) => frammento.testo)
      .join('')
      .split('\n')
      .map((parte) => parte.replace(/\s+/g, ' ').trim())
      .find(Boolean);
    if (!riga) continue;
    if (riga.length <= 60) return riga;
    const taglio = riga.slice(0, 60);
    const spazio = taglio.lastIndexOf(' ');
    return (spazio > 30 ? taglio.slice(0, spazio) : taglio).trimEnd() + '…';
  }
  return null;
}

/**
 * Gli stessi blocchi con id nuovi, dal nome della sezione che li riceve: chi
 * viene da un'altra sezione o da una riga divisa non deve portarsi l'id.
 */
export function conIdNuovi(blocchi: BloccoDocumento[], prefisso: string): BloccoDocumento[] {
  let progressivo = 0;
  const rinomina = (lista: BloccoDocumento[]): BloccoDocumento[] =>
    lista.map((blocco) => ({
      ...blocco,
      id: `${prefisso}-b${++progressivo}`,
      ...(blocco.blocchi ? { blocchi: rinomina(blocco.blocchi) } : {}),
    }));
  return rinomina(blocchi);
}

/** La voce numerata o a lettere col cursore, se c'e': il tasto destro offre di farla ricominciare. */
export function voceNumerata(
  stato: EditorState,
): { marcatore: TipoMarcatore; ricomincia: boolean } | null {
  const nodo = stato.selection.$from.parent;
  if (nodo.type !== N['voce'] || nodo.attrs['marcatore'] === 'PUNTATO') return null;
  return {
    marcatore: nodo.attrs['marcatore'] as TipoMarcatore,
    ricomincia: !!nodo.attrs['ricomincia'],
  };
}

/** La voce col cursore ricomincia da 1 (o da a), o torna a proseguire (021 FR-006). */
export function comandoRicomincia(): Command {
  return (stato, dispatch) => {
    const { $from } = stato.selection;
    if (!voceNumerata(stato)) return false;
    if (dispatch) {
      const nodo = $from.parent;
      dispatch(
        stato.tr.setNodeMarkup($from.before(), undefined, {
          ...nodo.attrs,
          ricomincia: !nodo.attrs['ricomincia'],
        }),
      );
    }
    return true;
  };
}

/** I comandi del riquadro che comincia in `pos`. */
export function comandoSottosezione(
  azione: 'su' | 'giu' | 'rimuovi' | 'prima' | 'dopo',
  pos: number,
): Command {
  return (stato, dispatch) => {
    const segmenti = segmentiSezione(stato.doc);
    const indice = segmenti.findIndex(
      ({ nodo, da }) => da === pos && nodo.type === N['sottosezione'],
    );
    if (indice < 0) return false;
    const { nodo, da, a } = segmenti[indice];
    if (azione === 'rimuovi') {
      if (dispatch) {
        const tr =
          segmenti.length === 1
            ? stato.tr.replaceWith(da, a, N['paragrafo'].create())
            : stato.tr.delete(da, a);
        tr.setSelection(Selection.near(tr.doc.resolve(da)));
        dispatch(tr.scrollIntoView());
      }
      return true;
    }
    if (azione === 'prima' || azione === 'dopo') {
      if (dispatch) {
        const pos = azione === 'prima' ? da : a;
        const tr = stato.tr.insert(pos, N['paragrafo'].create());
        tr.setSelection(TextSelection.create(tr.doc, pos + 1));
        dispatch(tr.scrollIntoView());
      }
      return true;
    }
    const vicino = segmenti[indice + (azione === 'su' ? -1 : 1)];
    if (!vicino) return false;
    if (dispatch) {
      const altro = stato.doc.slice(vicino.da, vicino.a).content;
      const su = azione === 'su';
      const tr = stato.tr.replaceWith(
        su ? vicino.da : da,
        su ? a : vicino.a,
        su ? Fragment.from(nodo).append(altro) : altro.append(Fragment.from(nodo)),
      );
      const inizio = su ? vicino.da : da + altro.size;
      tr.setSelection(Selection.near(tr.doc.resolve(inizio + 1)));
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

export function comandoEnfasi(attributo: AttributoEnfasi): Command {
  // Come in Word: se una parte della selezione non ha l'enfasi, la riceve
  // tutta; la si toglie solo quando ce l'ha gia' tutta.
  return toggleMark(M[attributo], null, { removeWhenPresent: false });
}

/**
 * Il menu Stile su ogni blocco di testo della selezione (T059, T076): cambia
 * cio' che il blocco e', tenendone il testo e l'enfasi.
 */
export function comandoStile(voce: VoceStile): Command {
  return (stato, dispatch) => {
    const blocchi = blocchiSelezionati(stato).filter(({ nodo }) => testuale(nodo));
    if (!blocchi.length) return false;
    if (voce.marcatore) return comandoElenco(voce.marcatore, true)(stato, dispatch);
    if (dispatch) {
      const tr = stato.tr;
      for (const { nodo, pos } of blocchi) {
        const attrs = nodo.attrs as AttributiTesto;
        const base = { id: attrs.id, extra: attrs.extra };
        switch (voce.tipo) {
          case 'TITOLO':
            tr.setNodeMarkup(pos, N['titolo'], {
              ...base,
              allineamento: nodo.type === N['titolo'] ? attrs.allineamento : 'CENTRO',
              posizionamento: 'BODY',
            });
            break;
          case 'FIRMA':
            tr.setNodeMarkup(pos, N['firma'], {
              ...base,
              allineamento: null,
              posizionamento: 'BOTTOM_RIGHT',
            });
            break;
          default:
            tr.setNodeMarkup(pos, N['paragrafo'], {
              ...base,
              allineamento:
                nodo.type === N['titolo'] || nodo.type === N['firma'] ? null : attrs.allineamento,
              posizionamento: 'BODY',
              stile: voce.stile ?? null,
            });
        }
      }
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

/**
 * I pulsanti `1.`, `•`, `a)`. Se i blocchi sono gia' tutti voci con quel
 * marcatore, tornano capoversi (come in Word); altrimenti diventano voci,
 * agganciate all'elenco che li precede se c'e'. `forza` e' il menu Stile, che
 * non toglie mai l'elenco.
 */
export function comandoElenco(marcatore: TipoMarcatore, forza = false): Command {
  return (stato, dispatch) => {
    const selezionati = blocchiSelezionati(stato).filter(({ nodo }) => testuale(nodo));
    if (!selezionati.length) return false;
    const giaElenco = selezionati.every(
      ({ nodo }) => nodo.type === N['voce'] && radiceDi(nodo) === marcatore,
    );
    if (!dispatch) return true;
    const tr = stato.tr;
    if (giaElenco && !forza) {
      for (const { nodo, pos } of selezionati) {
        tr.setNodeMarkup(pos, N['paragrafo'], {
          id: null,
          allineamento: nodo.attrs['allineamento'] as string | null,
          posizionamento: 'BODY',
          stile: null,
          extra: nodo.attrs['extra'],
        });
      }
      dispatch(tr.scrollIntoView());
      return true;
    }
    // Un marcatore nuovo vale per tutto l'elenco col cursore, come in Word.
    const blocchi = elencoIntero(stato, selezionati);
    const primo = blocchi[0];
    const $primo = stato.doc.resolve(primo.pos);
    const precedente = $primo.nodeBefore;
    const id =
      primo.nodo.type === N['voce']
        ? (primo.nodo.attrs['id'] as string)
        : precedente?.type === N['voce']
          ? (precedente.attrs['id'] as string)
          : (primo.nodo.attrs['id'] as string | null);
    for (const { nodo, pos } of blocchi) {
      const livello = nodo.type === N['voce'] ? (nodo.attrs['livello'] as 0 | 1) : 0;
      tr.setNodeMarkup(pos, N['voce'], {
        id,
        allineamento:
          nodo.type === N['titolo'] ? null : (nodo.attrs['allineamento'] as string | null),
        posizionamento: 'BODY',
        stile: null,
        extra: nodo.attrs['extra'],
        livello,
        marcatore: livello === 0 ? marcatore : sottoMarcatore(marcatore),
      });
    }
    dispatch(tr.scrollIntoView());
    return true;
  };
}

/** Tab e Maiusc+Tab sulle voci della selezione; `null` alterna. */
export function comandoLivello(livello: 0 | 1 | null): Command {
  return (stato, dispatch) => {
    const voci = blocchiSelezionati(stato).filter(({ nodo }) => nodo.type === N['voce']);
    if (!voci.length) return false;
    if (dispatch) {
      const tr = stato.tr;
      for (const { nodo, pos } of voci) {
        const nuovo = livello ?? (nodo.attrs['livello'] === 1 ? 0 : 1);
        // La prima voce di un elenco non puo' stare al secondo livello: non
        // avrebbe una voce sopra a cui appartenere.
        const $pos = stato.doc.resolve(pos);
        const sopra = $pos.nodeBefore;
        if (nuovo === 1 && sopra?.type !== N['voce']) continue;
        const radice = radiceDi(nodo);
        tr.setNodeMarkup(pos, undefined, {
          ...nodo.attrs,
          livello: nuovo,
          marcatore: nuovo === 1 ? sottoMarcatore(radice) : radice,
        });
      }
      dispatch(tr);
    }
    return true;
  };
}

export function comandoAllineamento(allineamento: Allineamento): Command {
  return (stato, dispatch) => {
    const blocchi = blocchiSelezionati(stato).filter(({ nodo }) => testuale(nodo));
    if (!blocchi.length) return false;
    if (dispatch) {
      const tr = stato.tr;
      for (const { nodo, pos } of blocchi) {
        tr.setNodeMarkup(pos, undefined, { ...nodo.attrs, allineamento });
      }
      dispatch(tr);
    }
    return true;
  };
}

/**
 * Un'interruzione di pagina al cursore, come in Word (FR-012, T060): su una
 * riga vuota va prima della riga, che resta pronta sulla pagina nuova;
 * altrimenti va dopo il blocco, seguita da una riga vuota col cursore.
 */
export const comandoInterruzione: Command = (stato, dispatch) => {
  const { nodo, pos } = blocchiSelezionati(stato).at(-1)!;
  if (dispatch) {
    const tr = stato.tr;
    const interruzione = N['interruzione'].create();
    if (testuale(nodo) && nodo.content.size === 0) {
      tr.insert(pos, interruzione);
      tr.setSelection(TextSelection.create(tr.doc, pos + interruzione.nodeSize + 1));
    } else {
      const dopo = pos + nodo.nodeSize;
      tr.insert(dopo, [interruzione, N['paragrafo'].create()]);
      tr.setSelection(TextSelection.create(tr.doc, dopo + interruzione.nodeSize + 1));
    }
    dispatch(tr.scrollIntoView());
  }
  return true;
};

// --- Tabella (014) ------------------------------------------------------------

/** Dove sta il cursore dentro una tabella: tabella, riga e colonna, con le posizioni. */
export type PosizioneTabella = {
  tabella: NodoPm;
  posTabella: number;
  riga: number;
  colonna: number;
  ripetiPer: string | null;
  intestazione: boolean;
};

export function posizioneInTabella(stato: EditorState): PosizioneTabella | null {
  const { $from } = stato.selection;
  for (let profondita = $from.depth; profondita > 0; profondita -= 1) {
    if ($from.node(profondita).type !== N['tabella']) continue;
    if ($from.depth < profondita + 2) return null;
    const riga = $from.index(profondita);
    const nodoRiga = $from.node(profondita + 1);
    return {
      tabella: $from.node(profondita),
      posTabella: $from.before(profondita),
      riga,
      colonna: $from.index(profondita + 1),
      ripetiPer: riga === 0 ? null : ((nodoRiga.attrs['ripeti_per'] as string | null) ?? null),
      intestazione: riga === 0,
    };
  }
  return null;
}

function nuovaRiga(colonne: number, ripetiPer: string | null = null): NodoPm {
  return N['riga'].create(
    { ripeti_per: ripetiPer },
    Array.from({ length: colonne }, () => N['cella'].create()),
  );
}

/** Ricostruisce la tabella col cursore e lo rimette nella cella indicata. */
function sostituisciTabella(
  stato: EditorState,
  dispatch: ((tr: ReturnType<EditorState['tr']['scrollIntoView']>) => void) | undefined,
  posizione: PosizioneTabella,
  righe: NodoPm[],
  cursore: { riga: number; colonna: number },
): boolean {
  if (dispatch) {
    const nuova = N['tabella'].create(posizione.tabella.attrs, righe);
    const tr = stato.tr.replaceWith(
      posizione.posTabella,
      posizione.posTabella + posizione.tabella.nodeSize,
      nuova,
    );
    tr.setSelection(
      TextSelection.create(tr.doc, posizioneCella(nuova, posizione.posTabella, cursore)),
    );
    dispatch(tr.scrollIntoView());
  }
  return true;
}

function posizioneCella(
  tabella: NodoPm,
  posTabella: number,
  cella: { riga: number; colonna: number },
): number {
  let pos = posTabella + 1;
  const riga = Math.min(cella.riga, tabella.childCount - 1);
  for (let i = 0; i < riga; i += 1) pos += tabella.child(i).nodeSize;
  const nodoRiga = tabella.child(riga);
  pos += 1;
  const colonna = Math.min(cella.colonna, nodoRiga.childCount - 1);
  for (let i = 0; i < colonna; i += 1) pos += nodoRiga.child(i).nodeSize;
  return pos + 1;
}

/** Una tabella dopo il blocco col cursore: intestazione e una riga vuota. */
/**
 * Una tabella nuova. Con `ripetiPer` (017 FR-008, bando multiplo) la riga
 * sotto l'intestazione nasce gia' ripetuta per ogni bando figlio.
 */
export function comandoInserisciTabella(colonne = 3, ripetiPer: string | null = null): Command {
  return (stato, dispatch) => {
    if (posizioneInTabella(stato) || (ripetiPer && sottosezioneAlCursore(stato))) return false;
    const { nodo, pos } = blocchiSelezionati(stato).at(-1)!;
    if (dispatch) {
      const tabella = N['tabella'].create(null, [
        N['riga_intestazione'].create(
          null,
          Array.from({ length: colonne }, (_, i) =>
            N['cella_intestazione'].create(null, schema.text(`Colonna ${i + 1}`)),
          ),
        ),
        nuovaRiga(colonne, ripetiPer),
      ]);
      const vuoto = testuale(nodo) && nodo.content.size === 0;
      const dove = vuoto ? pos : pos + nodo.nodeSize;
      const tr = vuoto
        ? stato.tr.replaceWith(pos, pos + nodo.nodeSize, [tabella, N['paragrafo'].create()])
        : stato.tr.insert(dove, [tabella, N['paragrafo'].create()]);
      tr.setSelection(
        TextSelection.create(tr.doc, posizioneCella(tabella, dove, { riga: 0, colonna: 0 })),
      );
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

/** Una riga sotto quella col cursore (sotto l'intestazione, se il cursore e' li'). */
export const comandoAggiungiRiga: Command = (stato, dispatch) => {
  const posizione = posizioneInTabella(stato);
  if (!posizione) return false;
  const righe: NodoPm[] = [];
  posizione.tabella.forEach((riga) => righe.push(riga));
  righe.splice(posizione.riga + 1, 0, nuovaRiga(posizione.tabella.firstChild!.childCount));
  return sostituisciTabella(stato, dispatch, posizione, righe, {
    riga: posizione.riga + 1,
    colonna: 0,
  });
};

/** Toglie la riga col cursore; l'intestazione e l'ultima riga restano. */
export const comandoTogliRiga: Command = (stato, dispatch) => {
  const posizione = posizioneInTabella(stato);
  if (!posizione || posizione.intestazione || posizione.tabella.childCount <= 2) return false;
  const righe: NodoPm[] = [];
  posizione.tabella.forEach((riga, _pos, i) => {
    if (i !== posizione.riga) righe.push(riga);
  });
  return sostituisciTabella(stato, dispatch, posizione, righe, {
    riga: Math.min(posizione.riga, righe.length - 1),
    colonna: posizione.colonna,
  });
};

/** Una colonna a destra di quella col cursore, in tutte le righe. */
export const comandoAggiungiColonna: Command = (stato, dispatch) => {
  const posizione = posizioneInTabella(stato);
  if (!posizione) return false;
  const righe: NodoPm[] = [];
  posizione.tabella.forEach((riga, _pos, i) => {
    const celle: NodoPm[] = [];
    riga.forEach((cella) => celle.push(cella));
    celle.splice(
      posizione.colonna + 1,
      0,
      i === 0 ? N['cella_intestazione'].create(null, schema.text('Colonna')) : N['cella'].create(),
    );
    righe.push(riga.type.create(riga.attrs, celle));
  });
  return sostituisciTabella(stato, dispatch, posizione, righe, {
    riga: posizione.riga,
    colonna: posizione.colonna + 1,
  });
};

/** Toglie la colonna col cursore da tutte le righe; l'ultima resta. */
export const comandoTogliColonna: Command = (stato, dispatch) => {
  const posizione = posizioneInTabella(stato);
  if (!posizione || posizione.tabella.firstChild!.childCount <= 1) return false;
  const righe: NodoPm[] = [];
  posizione.tabella.forEach((riga) => {
    const celle: NodoPm[] = [];
    riga.forEach((cella, _pos, i) => {
      if (i !== posizione.colonna) celle.push(cella);
    });
    righe.push(riga.type.create(riga.attrs, celle));
  });
  return sostituisciTabella(stato, dispatch, posizione, righe, {
    riga: posizione.riga,
    colonna: Math.max(0, posizione.colonna - 1),
  });
};

/**
 * La riga col cursore si ripete per ogni elemento di `campo` (FR-016), o torna
 * fissa con `null`. Non sull'intestazione, che esce una volta sola.
 */
export function comandoRipetiRiga(campo: string | null): Command {
  return (stato, dispatch) => {
    const posizione = posizioneInTabella(stato);
    if (!posizione || posizione.intestazione || (campo && sottosezioneAlCursore(stato)))
      return false;
    if (dispatch) {
      let pos = posizione.posTabella + 1;
      for (let i = 0; i < posizione.riga; i += 1) pos += posizione.tabella.child(i).nodeSize;
      dispatch(stato.tr.setNodeMarkup(pos, undefined, { ripeti_per: campo }));
    }
    return true;
  };
}

/** Toglie la tabella col cursore, lasciando un capoverso al suo posto. */
export const comandoEliminaTabella: Command = (stato, dispatch) => {
  const posizione = posizioneInTabella(stato);
  if (!posizione) return false;
  if (dispatch) {
    const tr = stato.tr.replaceWith(
      posizione.posTabella,
      posizione.posTabella + posizione.tabella.nodeSize,
      N['paragrafo'].create(),
    );
    tr.setSelection(TextSelection.create(tr.doc, posizione.posTabella + 1));
    dispatch(tr.scrollIntoView());
  }
  return true;
};

/** Invio in una cella va a capo nella cella: dividerla romperebbe le colonne. */
const invioInCella: Command = (stato, dispatch) => {
  const genitore = stato.selection.$from.parent.type;
  if (genitore === N['cella_intestazione']) return true;
  if (genitore !== N['cella']) return false;
  return aCapo(stato, dispatch);
};

/** Tab e Maiusc+Tab passano di cella in cella, come in Word. */
function spostaCella(verso: 1 | -1): Command {
  return (stato, dispatch) => {
    const posizione = posizioneInTabella(stato);
    if (!posizione) return false;
    const colonne = posizione.tabella.firstChild!.childCount;
    const indice = posizione.riga * colonne + posizione.colonna + verso;
    if (indice < 0 || indice >= posizione.tabella.childCount * colonne) return true;
    if (dispatch) {
      const cella = { riga: Math.floor(indice / colonne), colonna: indice % colonne };
      const pos = posizioneCella(posizione.tabella, posizione.posTabella, cella);
      dispatch(stato.tr.setSelection(TextSelection.create(stato.doc, pos)));
    }
    return true;
  };
}

/**
 * Ricompone in capoversi le righe selezionate di un testo spezzato dalla
 * pagina: un visto che occupa tre righe torna un capoverso solo, e il
 * giustificato lo allarga per intero (riscontro del 2026-10-02). La regola e'
 * quella dell'incolla da PDF (`gruppiDiRighe`); l'enfasi resta dov'era. Una
 * voce d'elenco apre sempre un capoverso: le righe che la seguono sono il suo
 * seguito.
 */
export const comandoUnisciRighe: Command = (stato, dispatch) => {
  if (stato.selection.empty) return false;
  const blocchi = blocchiSelezionati(stato);
  const inizi = new Set(
    blocchi.flatMap(({ nodo }, i) => (i > 0 && nodo.type === N['voce'] ? [i] : [])),
  );
  const gruppi = gruppiDiRighe(
    blocchi.map(({ nodo }) => (testuale(nodo) ? nodo.textContent : '')),
    inizi,
  ).filter((gruppo) => gruppo.length > 1);
  if (!gruppi.length) return false;
  if (dispatch) {
    const tr = stato.tr;
    // Dall'ultima giuntura alla prima: le posizioni prima restano valide.
    for (const gruppo of [...gruppi].reverse()) {
      for (let k = gruppo.length - 1; k > 0; k -= 1) {
        const prima = blocchi[gruppo[k - 1]].nodo;
        const dopo = blocchi[gruppo[k]].nodo;
        const confine = blocchi[gruppo[k]].pos;
        if (parolaSpezzata(prima.textContent, dopo.textContent)) {
          tr.delete(confine - 2, confine - 1);
          tr.join(confine - 1);
        } else {
          tr.insertText(' ', confine - 1);
          tr.join(confine + 1);
        }
      }
    }
    dispatch(tr.scrollIntoView());
  }
  return true;
};

/** Il testo dato al posto della selezione, con l'enfasi di cio' che lo precede (FR-005). */
export function comandoTesto(testo: string, da?: number, a?: number): Command {
  return (stato, dispatch) => {
    if (dispatch) {
      const inizio = da ?? stato.selection.from;
      const fine = a ?? stato.selection.to;
      const marchi =
        da === undefined && stato.storedMarks
          ? stato.storedMarks
          : stato.doc
              .resolve(inizio)
              .marks()
              .filter((marchio) => marchio.type !== M['collegamento']);
      const tr = stato.tr.replaceWith(inizio, fine, schema.text(testo, marchi));
      tr.setSelection(TextSelection.create(tr.doc, inizio + testo.length));
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

/** Il collegamento sulla porzione `[da, a)`; `null` lo toglie. */
export function comandoCollegamento(da: number, a: number, href: string | null): Command {
  return (stato, dispatch) => {
    if (a <= da) return false;
    if (dispatch) {
      const tr = stato.tr.removeMark(da, a, M['collegamento']);
      if (href) tr.addMark(da, a, M['collegamento'].create({ href }));
      tr.setSelection(TextSelection.create(tr.doc, da, a));
      dispatch(tr);
    }
    return true;
  };
}

/** L'indirizzo di un collegamento gia' presente nella porzione, se c'e'. */
export function collegamentoIn(stato: EditorState, da: number, a: number): string | null {
  let trovato: string | null = null;
  stato.doc.nodesBetween(da, a, (nodo) => {
    const marchio = M['collegamento'].isInSet(nodo.marks);
    if (marchio && !trovato) trovato = marchio.attrs['href'] as string;
  });
  return trovato;
}

/** Il cursore in una voce, all'inizio del suo testo. */
function voceAlCursore(stato: EditorState): { nodo: NodoPm; pos: number } | null {
  const { $from, empty } = stato.selection;
  if (!empty || !$from.depth) return null;
  const nodo = $from.parent;
  return nodo.type === N['voce'] ? { nodo, pos: $from.before() } : null;
}

/**
 * Invio su una voce vuota: al secondo livello risale al primo, al primo esce
 * dall'elenco e diventa un capoverso, come in Word.
 */
const invioSuVoceVuota: Command = (stato, dispatch) => {
  const voce = voceAlCursore(stato);
  if (!voce || voce.nodo.content.size > 0) return false;
  return esciDaVoce(voce)(stato, dispatch);
};

/** Backspace all'inizio di una voce: toglie il marcatore, non unisce il testo. */
const backspaceInizioVoce: Command = (stato, dispatch) => {
  const voce = voceAlCursore(stato);
  if (!voce || stato.selection.$from.parentOffset > 0) return false;
  return esciDaVoce(voce)(stato, dispatch);
};

function esciDaVoce(voce: { nodo: NodoPm; pos: number }): Command {
  return (stato, dispatch) => {
    if (dispatch) {
      const attrs = voce.nodo.attrs;
      if (attrs['livello'] === 1) {
        const radice = radiceDi(voce.nodo);
        dispatch(
          stato.tr.setNodeMarkup(voce.pos, undefined, { ...attrs, livello: 0, marcatore: radice }),
        );
      } else {
        dispatch(
          stato.tr.setNodeMarkup(voce.pos, N['paragrafo'], {
            id: null,
            allineamento: attrs['allineamento'] as string | null,
            posizionamento: 'BODY',
            stile: null,
            extra: attrs['extra'],
          }),
        );
      }
    }
    return true;
  };
}

/** Maiusc+Invio: a capo dentro lo stesso capoverso. */
const aCapo: Command = (stato, dispatch) => {
  if (dispatch) {
    const marchi = stato.storedMarks ?? stato.selection.$from.marks();
    dispatch(
      stato.tr.replaceSelectionWith(N['a_capo'].create(null, null, marchi)).scrollIntoView(),
    );
  }
  return true;
};

/** Invio in una voce: la voce si divide, e la parte dopo e' una voce uguale. */
const dividiVoce: Command = (stato, dispatch) => {
  const { $from } = stato.selection;
  if ($from.parent.type !== N['voce']) return false;
  if (dispatch) {
    const tr = stato.tr;
    if (!stato.selection.empty) tr.deleteSelection();
    // La parte dopo prosegue la numerazione (021 FR-007).
    tr.split(tr.selection.from, 1, [
      { type: N['voce'], attrs: { ...$from.parent.attrs, ricomincia: false } },
    ]);
    dispatch(tr.scrollIntoView());
  }
  return true;
};

/**
 * Invio in un capoverso: a fine riga il capoverso nuovo ne tiene
 * l'allineamento ma non lo stile di titolo; dopo un titolo d'articolo o una
 * firma si torna a scrivere corpo del testo.
 */
const dividiCapoverso = splitBlockAs((nodo, allaFine) =>
  nodo.type === N['paragrafo']
    ? {
        type: N['paragrafo'],
        attrs: { ...nodo.attrs, id: null, stile: allaFine ? null : nodo.attrs['stile'] },
      }
    : null,
);

/** La cronologia e' del builder intero, non della singola sezione. */
export type Cronologia = { annulla: () => void; ripeti: () => void };

export function tastiera(cronologia: Cronologia): Plugin[] {
  const annulla: Command = () => {
    cronologia.annulla();
    return true;
  };
  const ripeti: Command = () => {
    cronologia.ripeti();
    return true;
  };
  return [
    keymap({
      'Mod-z': annulla,
      'Mod-Shift-z': ripeti,
      'Mod-y': ripeti,
      'Mod-b': comandoEnfasi('grassetto'),
      'Mod-i': comandoEnfasi('corsivo'),
      'Mod-u': comandoEnfasi('sottolineato'),
      // Anche Ctrl su Mac, come il vecchio editor: chi arriva da Windows lo usa.
      'Ctrl-z': annulla,
      'Ctrl-Shift-z': ripeti,
      'Ctrl-y': ripeti,
      'Ctrl-b': comandoEnfasi('grassetto'),
      'Ctrl-i': comandoEnfasi('corsivo'),
      'Ctrl-u': comandoEnfasi('sottolineato'),
      Enter: chainCommands(invioInCella, invioSuVoceVuota, dividiVoce, dividiCapoverso),
      'Shift-Enter': aCapo,
      Backspace: backspaceInizioVoce,
      // Tab non deve mai portare il fuoco fuori dal testo.
      Tab: (stato, dispatch) => {
        if (spostaCella(1)(stato, dispatch)) return true;
        comandoLivello(1)(stato, dispatch);
        return true;
      },
      'Shift-Tab': (stato, dispatch) => {
        if (spostaCella(-1)(stato, dispatch)) return true;
        comandoLivello(0)(stato, dispatch);
        return true;
      },
    }),
    keymap(baseKeymap),
  ];
}

// --- Incolla ----------------------------------------------------------------

/**
 * Cio' che `convertiAppunti` ha riconosciuto, come porzione da incollare. La
 * porzione e' aperta ai due capi: il primo capoverso continua quello col
 * cursore e l'ultimo si salda al testo che segue, come in Word.
 */
export function porzioneDaIncollare(incollati: BloccoIncollato[], aperta = true): Slice {
  const nodi: NodoPm[] = [];
  for (const incollato of incollati) {
    if (incollato.tipo === 'ELENCO') {
      for (const elemento of incollato.elementi) {
        nodi.push(
          N['voce'].create(
            { livello: elemento.livello, marcatore: elemento.marcatore },
            inlineDaFrammenti(elemento.frammenti),
          ),
        );
      }
    } else {
      nodi.push(N['paragrafo'].create(null, inlineDaFrammenti(incollato.frammenti)));
    }
  }
  return new Slice(Fragment.from(nodi), aperta ? 1 : 0, aperta ? 1 : 0);
}

// --- Stato ------------------------------------------------------------------

export function creaStato(
  blocchi: BloccoDocumento[],
  prefisso: () => string,
  cronologia: Cronologia,
  altri: Plugin[] = [],
): EditorState {
  return EditorState.create({
    doc: documentoDaBlocchi(blocchi),
    plugins: [
      ...altri,
      ...tastiera(cronologia),
      pluginId(prefisso),
      pluginMarcatori,
      pluginSpaziEtichette,
    ],
  });
}

/** La selezione rimessa su un documento, dentro i suoi limiti. */
export function selezioneSicura(documento: NodoPm, da: number, a: number): Selection {
  const massimo = documento.content.size;
  const inizio = Math.max(0, Math.min(da, massimo));
  const fine = Math.max(0, Math.min(a, massimo));
  return TextSelection.between(documento.resolve(inizio), documento.resolve(fine));
}
