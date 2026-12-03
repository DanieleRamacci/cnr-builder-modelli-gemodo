import {
  type AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  ViewEncapsulation,
  afterNextRender,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import type { Node as NodoPm, Slice } from 'prosemirror-model';
import { ReplaceStep } from 'prosemirror-transform';
import { TextSelection, type Command, type EditorState, type Transaction } from 'prosemirror-state';
import { Decoration, DecorationSet, EditorView, type NodeView } from 'prosemirror-view';

import { MenuSegnapostoComponent, type VoceSegnaposto } from './menu-segnaposto.component';
import { convertiAppunti } from './frammenti';
import {
  blocchiDaDocumento,
  comandoAggiungiSottosezione,
  comandoSelezioneInSottosezione,
  selezionePerSottosezione,
  selezionePerNuovaSezione,
  dividiInNuovaSezione,
  comandoRicomincia,
  voceNumerata,
  comandoSottosezione,
  comandoTesto,
  creaStato,
  pluginEtichette,
  documentoDaBlocchi,
  impronta,
  porzioneDaIncollare,
  selezioneSicura,
  statoSelezione,
  sottosezioneAlCursore,
  posizioneInTabella,
  type BloccoDocumento,
  type PartiSezione,
  type StatoSelezione,
} from './documento-editor';

/** Una porzione del documento della sezione, come posizioni ProseMirror. */
export type Intervallo = { da: number; a: number };

/**
 * Dove comincia una pagina dentro questa sezione, come lo misura il renderer
 * (012 T080): il blocco (la voce, se e' un elenco) e quante sue righe restano
 * sulla pagina prima; e lo spazio fra i due fogli, in mm del PDF (T083).
 */
export type InizioPaginaSezione = {
  pagina: number;
  blocco: string | null;
  voce: number | null;
  riga: number;
  spazio_libero_mm: number;
  margine_basso_mm: number;
  margine_alto_mm: number;
};

/** Lo stacco fra due fogli, in pixel: non e' nel PDF, separa i fogli a schermo. */
export const STACCO_FOGLI = 24;

export type ModificaSezione = {
  blocchi: BloccoDocumento[];
  /** Una battuta di testo: la cronologia la raggruppa con le vicine. */
  digitazione: boolean;
  /** Dov'era la selezione prima della modifica: annullando si torna li'. */
  prima: Intervallo;
};

const SINCRONIZZAZIONE = 'gemodo-sincronizzazione';
const COMANDO = 'gemodo-comando';

/**
 * Il testo di una sezione: una sola area di scrittura per tutti i suoi
 * blocchi, su ProseMirror (012 T075).
 *
 * L'editor non salva e non conosce le altre sezioni: riceve i blocchi, ne
 * restituisce di nuovi a ogni modifica, e la toolbar del builder gli manda i
 * comandi. La cronologia (annulla, ripeti) e' del builder, che la tiene per
 * tutto il documento; qui si segnala solo che e' stata chiesta.
 */
@Component({
  selector: 'app-editor-sezione',
  standalone: true,
  imports: [MenuSegnapostoComponent],
  // Il DOM del testo lo crea ProseMirror, non Angular: gli stili incapsulati
  // non lo raggiungerebbero. Sono tutti sotto `.testo-sezione`.
  encapsulation: ViewEncapsulation.None,
  styleUrl: './editor-sezione.component.scss',
  host: {
    // Il menu `/` e' fisso rispetto alla finestra: se il foglio scorre non
    // starebbe piu' sotto il cursore, quindi si chiude.
    '(window:scroll)': 'chiudiMenuSlash()',
    '(window:resize)': 'chiudiMenuSlash(); posizionaPiu()',
    '(document:mouseup)': 'fineTrascinamento()',
    '(document:mousedown)': 'chiudiMenuTasto($event)',
  },
  template: `
    <div #area></div>
    @if (menuTasto(); as menu) {
      <div
        class="menu-selezione"
        data-azioni-sottosezione
        data-menu-tasto
        [style.top.px]="menu.y"
        [style.left.px]="menu.x"
        (focusout)="uscito.emit($event)"
      >
        @if (menu.sposta) {
          <button
            type="button"
            data-menu-sposta
            (click)="spostaInNuovaSezione()"
            (keydown.escape)="annullaMenuTasto()"
          >
            Sposta testo evidenziato in una nuova sezione
          </button>
        }
        @if (menu.figlio) {
          @for (gruppo of gruppi(); track gruppo.codice) {
            <button
              type="button"
              [attr.data-menu-figlio]="gruppo.codice"
              (click)="
                menu.conTesto
                  ? selezioneInSottosezione(gruppo.codice)
                  : aggiungiSottosezione(gruppo.codice)
              "
              (keydown.escape)="annullaMenuTasto()"
            >
              {{ menu.conTesto ? 'Inserisci in sezione figlio' : 'Aggiungi sezione figlio vuota'
              }}{{ gruppi().length > 1 ? ' · ' + gruppo.etichetta : '' }}
            </button>
          }
        }
        @if (menu.voce; as voce) {
          <button
            type="button"
            data-menu-ricomincia
            (click)="ricomincia()"
            (keydown.escape)="annullaMenuTasto()"
          >
            {{
              voce.ricomincia
                ? 'Continua la numerazione'
                : voce.marcatore === 'ALFABETICO'
                  ? 'Ricomincia elenco da a'
                  : 'Ricomincia elenco da 1'
            }}
          </button>
        }
      </div>
    } @else if (menuSelezione(); as menu) {
      <div
        class="menu-selezione"
        data-azioni-sottosezione
        data-menu-selezione
        [style.top.px]="menu.y"
        [style.left.px]="menu.x"
        (mousedown)="$event.preventDefault()"
      >
        @if (menu.sposta) {
          <button type="button" data-selezione-sposta (click)="spostaInNuovaSezione()">
            Sposta testo evidenziato in una nuova sezione
          </button>
        }
        @if (menu.figlio) {
          @for (gruppo of gruppi(); track gruppo.codice) {
            <button
              type="button"
              [attr.data-selezione-figlio]="gruppo.codice"
              (click)="selezioneInSottosezione(gruppo.codice)"
            >
              + Inserisci in sezione figlio{{ gruppi().length > 1 ? ' · ' + gruppo.etichetta : '' }}
            </button>
          }
        }
      </div>
    } @else if (gruppi().length && !nelRiquadro()) {
      <!-- mousedown senza default: il cursore resta dove va la sottosezione. -->
      <div
        class="piu-figlio"
        data-azioni-sottosezione
        [style.top.px]="piuY()"
        (mousedown)="$event.preventDefault()"
        (focusout)="uscito.emit($event)"
      >
        <button
          type="button"
          class="piu"
          aria-label="Aggiungi sezione figlio vuota nel punto del cursore"
          data-piu-figlio
          [attr.aria-expanded]="gruppi().length > 1 ? sceltaLista() : null"
          (click)="premiPiu()"
          (keydown.escape)="sceltaLista.set(false)"
        >
          +
        </button>
        @if (sceltaLista() && gruppi().length > 1) {
          <span class="scelta-lista">
            @for (gruppo of gruppi(); track gruppo.codice) {
              <button
                type="button"
                [attr.data-aggiungi-sottosezione]="gruppo.codice"
                (click)="aggiungiSottosezione(gruppo.codice)"
                (keydown.escape)="sceltaLista.set(false)"
              >
                Bando figlio · {{ gruppo.etichetta }}
              </button>
            }
          </span>
        } @else {
          <span class="suggerimento" aria-hidden="true">Aggiungi sezione figlio vuota qui</span>
        }
      </div>
    }
    @if (erroreRipetizione()) {
      <p class="text-danger small" role="alert">{{ erroreRipetizione() }}</p>
    }
    @if (menuSlash(); as menu) {
      <app-menu-segnaposto
        [voci]="vociSlash()"
        [indice]="menu.indice"
        [filtro]="menu.filtro"
        [x]="menu.x"
        [y]="menu.y"
        (scelto)="inserisciDaSlash($event)"
      />
    }
  `,
})
export class EditorSezioneComponent implements AfterViewInit {
  readonly codice = input.required<string>();
  readonly blocchi = input.required<BloccoDocumento[]>();
  /** I segnaposto che il menu `/` propone: i campi della versione. */
  readonly campi = input<VoceSegnaposto[]>([]);
  /**
   * I segnaposti ammessi nella versione (016 FR-005): un'etichetta ben scritta
   * che non e' fra questi si segna in rosso. Nullo finche' non si conoscono.
   */
  readonly ammessi = input<ReadonlySet<string> | null>(null);

  /** Le liste di bandi figli del modello multiplo; vuoto nel singolo (020). */
  readonly gruppi = input<{ codice: string; etichetta: string }[]>([]);

  readonly modificato = output<ModificaSezione>();
  readonly attivato = output<void>();
  readonly uscito = output<FocusEvent>();
  readonly selezione = output<StatoSelezione>();
  readonly cronologia = output<'annulla' | 'ripeti'>();
  /** Il testo evidenziato va in una sezione nuova (021): il builder dispone le parti. */
  readonly nuovaSezione = output<PartiSezione>();

  private readonly area = viewChild.required<ElementRef<HTMLElement>>('area');
  private vista: EditorView | null = null;
  /** I blocchi che l'editor contiene, nella forma confrontabile. */
  private improntaCorrente = '';
  /** Il cursore e' mai stato nella sezione? Se no, un segnaposto va in fondo. */
  private toccato = false;
  private slashDa: number | null = null;
  /** Lo spazio fra due fogli, nel testo dove il PDF va a pagina nuova (T083). */
  private salti = DecorationSet.empty;
  private readonly ripetizioneAttiva = signal<string | null>(null);
  /** Il "+" (020 FR-001): all'altezza del cursore, o in fondo se non si sa dove sia. */
  protected readonly piuY = signal<number | null>(null);
  protected readonly nelRiquadro = signal(false);
  protected readonly sceltaLista = signal(false);
  /** Il menu sul testo evidenziato (020 FR-007), e dove disegnarlo nella sezione. */
  protected readonly menuSelezione = signal<{
    x: number;
    y: number;
    sposta: boolean;
    figlio: boolean;
  } | null>(null);
  private readonly injector = inject(Injector);
  private trascinando = false;
  /** Il menu del tasto destro (020 FR-011): sul testo evidenziato o nel punto del clic. */
  protected readonly menuTasto = signal<{
    x: number;
    y: number;
    conTesto: boolean;
    sposta: boolean;
    figlio: boolean;
    voce: { marcatore: string; ricomincia: boolean } | null;
  } | null>(null);
  /** Cio' che era evidenziato quando si e' premuto il tasto destro. */
  private primaDelTasto: Intervallo | null = null;
  protected readonly erroreRipetizione = signal<string | null>(null);

  /**
   * Il menu dei segnaposto aperto da `/` (012 T064): dove sta la `/`, cosa e'
   * stato scritto dopo e dove disegnarlo.
   */
  protected readonly menuSlash = signal<{
    inizio: number;
    filtro: string;
    indice: number;
    x: number;
    y: number;
  } | null>(null);
  protected readonly vociSlash = computed<VoceSegnaposto[]>(() => {
    const filtro = this.menuSlash()?.filtro.toLocaleLowerCase() ?? '';
    const contesto = this.ripetizioneAttiva();
    return this.campi()
      .filter((campo) => (campo.campoRipetibile ?? null) === contesto)
      .filter((campo) => `${campo.codice} ${campo.etichetta}`.toLocaleLowerCase().includes(filtro))
      .slice(0, 8);
  });

  constructor() {
    // I blocchi che arrivano da fuori (annulla, un salvataggio, una sezione
    // rinominata) entrano nell'editor solo se sono davvero diversi da quelli
    // che contiene: riscrivere a ogni battuta sposterebbe il cursore.
    effect(() => {
      const blocchi = this.blocchi();
      if (this.vista) this.sincronizza(blocchi);
    });
    // Le sottolineature dipendono anche dai campi ammessi, che arrivano dopo.
    effect(() => {
      this.ammessi();
      this.vista?.setProps({});
    });
    inject(DestroyRef).onDestroy(() => this.vista?.destroy());
  }

  ngAfterViewInit(): void {
    const blocchi = this.blocchi();
    this.improntaCorrente = impronta(blocchi);
    this.vista = new EditorView(this.area().nativeElement, {
      state: creaStato(
        blocchi,
        () => this.codice(),
        {
          annulla: () => this.cronologia.emit('annulla'),
          ripeti: () => this.cronologia.emit('ripeti'),
        },
        [
          pluginEtichette(
            () => this.ammessi(),
            (campo) =>
              this.ammessi() &&
              new Set(
                this.campi()
                  .filter((voce) => voce.campoRipetibile === campo)
                  .map((voce) => voce.codice),
              ),
          ),
        ],
      ),
      attributes: (stato) => ({
        class: `testo-sezione${vuoto(stato) ? ' vuoto' : ''}`,
        role: 'textbox',
        'aria-multiline': 'true',
        'aria-label': `Testo della sezione ${this.codice()}`,
        spellcheck: 'true',
        'data-section-text': this.codice(),
      }),
      dispatchTransaction: (tr) => this.applica(tr),
      decorations: () => this.salti,
      nodeViews: { sottosezione: (nodo, _vista, pos) => this.riquadroFiglio(nodo, pos) },
      handleTextInput: (vista, da, _a, testo) => {
        this.slashDa =
          testo === '/' &&
          !intestazioneNellaSottosezione(vista.state) &&
          apreComando(vista.state, da)
            ? da
            : null;
        return false;
      },
      handleKeyDown: (_vista, evento) => this.tastoMenuSlash(evento),
      handlePaste: (vista, evento, porzione) => this.incolla(vista, evento, porzione),
      handleDrop: (vista, evento, porzione) => this.rilascia(vista, evento, porzione),
      handleDOMEvents: {
        focus: () => {
          this.toccato = true;
          this.attivato.emit();
          this.notificaSelezione(this.vista!.state);
          return false;
        },
        mousedown: (_vista, evento) => {
          // Il menu contestuale puo' trattenere il mouseup.
          if (evento.button !== 0 || evento.ctrlKey) {
            // Su Mac il tasto destro seleziona la parola: vale cio' che c'era prima.
            this.primaDelTasto = this.intervallo();
            return false;
          }
          // Mentre si evidenzia il menu starebbe sotto il puntatore.
          this.trascinando = true;
          this.menuSelezione.set(null);
          return false;
        },
        contextmenu: (vista, evento) => this.apriMenuTasto(vista, evento),
        blur: (_vista, evento) => {
          this.chiudiMenuSlash();
          this.menuSelezione.set(null);
          this.uscito.emit(evento);
          return false;
        },
      },
    });
    this.posizionaPiu();
  }

  /**
   * Mette fra il testo lo spazio che separa due fogli del PDF (012 T083): il
   * vuoto in fondo al foglio che finisce, il suo pie' di pagina, lo stacco e
   * l'intestazione del foglio dopo. Va all'inizio della riga annotata dal
   * renderer, nel blocco che la contiene: il foglio dell'editor ha le misure
   * del PDF (012 T078), quindi la riga N del blocco qui e' la riga N li'. Le
   * righe si contano senza gli spazi della misura prima, che si tolgono e si
   * rimettono nello stesso giro, prima che il browser disegni. Se il blocco
   * non c'e' piu' lo spazio aspetta la misura successiva.
   */
  impagina(inizi: readonly InizioPaginaSezione[]): void {
    const vista = this.vista;
    if (!vista) return;
    this.salti = DecorationSet.empty;
    vista.setProps({});
    const blocchi = new Map<string, { pos: number; elemento: HTMLElement }[]>();
    vista.state.doc.descendants((nodo, pos) => {
      if (nodo.type.name === 'sottosezione') return true;
      const elemento = vista.nodeDOM(pos);
      const id = elemento instanceof HTMLElement ? elemento.getAttribute('data-block-id') : null;
      if (id && elemento instanceof HTMLElement) {
        const candidati = blocchi.get(id) ?? [];
        candidati.push({ pos, elemento });
        blocchi.set(id, candidati);
      }
      return false;
    });
    const salti: Decoration[] = [];
    for (const inizio of inizi) {
      const trovato = blocchi.get(inizio.blocco ?? '')?.[inizio.voce ?? 0];
      if (!trovato) continue;
      const dove = this.posizioneSalto(vista, trovato.pos, trovato.elemento, inizio.riga);
      if (!dove) continue;
      salti.push(
        Decoration.widget(dove.pos, () => spazioFraFogli(inizio, dove.inRiga), {
          side: -1,
          marks: [],
          ignoreSelection: true,
          key: `salto-${inizio.pagina}-${altezzaFraFogli(inizio)}-${dove.inRiga}`,
        }),
      );
    }
    this.salti = DecorationSet.create(vista.state.doc, salti);
    vista.setProps({});
    this.posizionaPiu();
  }

  /**
   * La posizione del testo dove comincia la pagina: prima del blocco se ci
   * comincia intero, dopo un'interruzione di pagina, altrimenti all'inizio
   * della riga `riga` del blocco.
   */
  private posizioneSalto(
    vista: EditorView,
    inizioNodo: number,
    elemento: HTMLElement,
    riga: number,
  ): { pos: number; inRiga: boolean } | null {
    const { doc } = vista.state;
    const nodo = doc.nodeAt(inizioNodo);
    if (!nodo) return null;
    if (!nodo.isTextblock) return { pos: inizioNodo + nodo.nodeSize, inRiga: false };
    if (riga === 0) return { pos: inizioNodo, inRiga: false };
    const box = elemento.getBoundingClientRect();
    const interlinea = parseFloat(getComputedStyle(elemento).lineHeight) || 0;
    const rientro = parseFloat(getComputedStyle(elemento).paddingLeft) || 0;
    let trovata: { pos: number } | null = null;
    try {
      trovata = vista.posAtCoords({
        left: box.left + rientro + 1,
        top: box.top + (riga + 0.5) * interlinea,
      });
    } catch {
      // Senza impaginazione del browser (i test unitari) non si misura.
    }
    const pos = trovata?.pos;
    if (pos === undefined || pos <= inizioNodo + 1 || pos >= inizioNodo + nodo.nodeSize - 1) {
      return { pos: inizioNodo, inRiga: false };
    }
    return { pos, inRiga: true };
  }

  /** Lo stato dell'editor, per chi deve leggerlo (un collegamento gia' presente). */
  get stato(): EditorState | null {
    return this.vista?.state ?? null;
  }

  /** Esegue un comando della toolbar sulla selezione, e rimette il fuoco nel testo. */
  esegui(comando: Command): boolean {
    const vista = this.vista;
    if (!vista) return false;
    vista.focus();
    return comando(vista.state, (tr) => vista.dispatch(tr.setMeta(COMANDO, true)), vista);
  }

  intervallo(): Intervallo {
    const selezione = this.vista?.state.selection;
    return { da: selezione?.from ?? 0, a: selezione?.to ?? 0 };
  }

  /** La selezione rimessa dov'era, e il fuoco nel testo. */
  seleziona(intervallo: Intervallo): void {
    const vista = this.vista;
    if (!vista) return;
    const selezione = selezioneSicura(vista.state.doc, intervallo.da, intervallo.a);
    vista.dispatch(vista.state.tr.setSelection(selezione).setMeta(SINCRONIZZAZIONE, true));
    vista.focus();
  }

  /** Il cursore alla fine del testo (una sezione appena aggiunta). */
  scriviInFondo(): void {
    const fine = this.vista?.state.doc.content.size ?? 0;
    this.seleziona({ da: fine, a: fine });
  }

  /**
   * Un testo (un segnaposto dal pannello) al cursore, o in fondo se nella
   * sezione non si e' ancora scritto.
   */
  inserisciSegnaposto(codice: string): void {
    if (!this.toccato) this.scriviInFondo();
    if (
      this.vista &&
      !intestazioneNellaSottosezione(this.vista.state) &&
      this.campoNelContesto(codice, this.ripetizioneAttiva())
    ) {
      this.esegui(comandoTesto(`{{${codice}}}`));
    }
  }

  // --- Sottosezione bando figlio (020) ----------------------------------------

  protected premiPiu(): void {
    const gruppi = this.gruppi();
    if (gruppi.length === 1) this.aggiungiSottosezione(gruppi[0].codice);
    else this.sceltaLista.update((aperta) => !aperta);
  }

  protected aggiungiSottosezione(campo: string): void {
    this.sceltaLista.set(false);
    if (!this.toccato) this.scriviInFondo();
    this.esegui(comandoAggiungiSottosezione(campo));
  }

  protected posizionaPiu(): void {
    const vista = this.vista;
    if (!vista) return;
    const { doc, selection } = vista.state;
    const nelRiquadro = this.toccato && !!sottosezioneAlCursore(vista.state);
    this.nelRiquadro.set(nelRiquadro);
    this.menuSelezione.set(null);
    if (nelRiquadro) return;
    if (!this.trascinando && vista.hasFocus()) {
      // 021 FR-001: «Sposta in una nuova sezione» vale in ogni modello.
      const sposta = selezionePerNuovaSezione(vista.state);
      const figlio = !!this.gruppi().length && selezionePerSottosezione(vista.state);
      if (sposta || figlio) {
        this.menuSelezione.set({ ...this.sottoLaSelezione(vista), sposta, figlio });
        return;
      }
    }
    if (!this.gruppi().length) return;
    try {
      const { top, bottom } = vista.coordsAtPos(this.toccato ? selection.to : doc.content.size);
      const contenitore = this.area().nativeElement.getBoundingClientRect();
      this.piuY.set((top + bottom) / 2 - contenitore.top);
    } catch {
      this.piuY.set(null);
    }
  }

  /**
   * Il tasto destro nel testo (020 FR-011, 021): sposta in una nuova sezione,
   * sezione figlio nel testo comune di un multiplo, ricomincia l'elenco su una
   * voce numerata. Senza comandi da offrire, e con Maiusc, resta il menu del
   * browser.
   */
  private apriMenuTasto(vista: EditorView, evento: MouseEvent): boolean {
    const prima = this.primaDelTasto;
    this.primaDelTasto = null;
    if (evento.shiftKey) return false;
    const { doc } = vista.state;
    // Senza un clic (tasto menu della tastiera) vale il cursore.
    const punto = prima && vista.posAtCoords({ left: evento.clientX, top: evento.clientY });
    const pos = punto ? punto.pos : vista.state.selection.to;
    const { da, a } = prima ?? this.intervallo();
    let selezione = selezioneSicura(doc, pos, pos);
    if (da !== a && pos >= da && pos <= a) selezione = selezioneSicura(doc, da, a);
    const stato = vista.state.apply(vista.state.tr.setSelection(selezione));
    const conTesto = selezionePerSottosezione(stato);
    const sposta = selezionePerNuovaSezione(stato);
    const figlio = !!this.gruppi().length && !sottosezioneAlCursore(stato, pos);
    const voce = voceNumerata(stato);
    if (!sposta && !figlio && !voce) return false;
    evento.preventDefault();
    this.toccato = true;
    this.trascinando = false;
    vista.dispatch(vista.state.tr.setSelection(selezione).setMeta(SINCRONIZZAZIONE, true));
    const riquadro = this.area().nativeElement.getBoundingClientRect();
    const x = prima ? evento.clientX - riquadro.left : this.sottoLaSelezione(vista).x;
    const y = prima ? evento.clientY - riquadro.top : this.sottoLaSelezione(vista).y;
    this.menuTasto.set({
      x: Math.max(0, Math.min(x, riquadro.width - 290)),
      y,
      conTesto,
      sposta,
      figlio,
      voce,
    });
    // Col fuoco sul comando il menu si usa anche da tastiera.
    afterNextRender(
      () =>
        this.area()
          .nativeElement.parentElement?.querySelector<HTMLElement>('[data-menu-tasto] button')
          ?.focus(),
      { injector: this.injector },
    );
    return true;
  }

  protected annullaMenuTasto(): void {
    this.menuTasto.set(null);
    this.vista?.focus();
  }

  protected chiudiMenuTasto(evento: MouseEvent): void {
    if (!this.menuTasto()) return;
    const dove = evento.target;
    if (dove instanceof Element && dove.closest('[data-menu-tasto]')) return;
    this.menuTasto.set(null);
  }

  private sottoLaSelezione(vista: EditorView): { x: number; y: number } {
    try {
      const contenitore = this.area().nativeElement.getBoundingClientRect();
      const { left, bottom } = vista.coordsAtPos(vista.state.selection.to, -1);
      const x = Math.max(0, Math.min(left - contenitore.left, contenitore.width - 290));
      return { x, y: bottom - contenitore.top + 6 };
    } catch {
      return { x: 0, y: 0 };
    }
  }

  protected fineTrascinamento(): void {
    if (!this.trascinando) return;
    this.trascinando = false;
    // ProseMirror legge la selezione del browser dopo il mouseup.
    setTimeout(() => this.posizionaPiu());
  }

  protected selezioneInSottosezione(campo: string): void {
    if (!this.esegui(comandoSelezioneInSottosezione(campo))) {
      this.erroreRipetizione.set(
        'Non si può inserire questo testo in una sezione figlio. Se comprende una riga di tabella ripetuta, rendila fissa; altrimenti evidenzia almeno una riga.',
      );
    }
  }

  /**
   * Il testo evidenziato in una sezione nuova (021 FR-002). L'editor divide,
   * il builder crea le sezioni: qui il documento non cambia.
   */
  protected spostaInNuovaSezione(): void {
    this.menuTasto.set(null);
    this.menuSelezione.set(null);
    const stato = this.vista?.state;
    const parti = stato && dividiInNuovaSezione(stato);
    if (!parti?.spostati.length) {
      this.erroreRipetizione.set(
        'Evidenzia del testo della sezione, fuori dai riquadri bando figlio, per spostarlo in una nuova sezione.',
      );
      return;
    }
    if (!parti.prima.length && !parti.dopo.length) {
      this.erroreRipetizione.set('Il testo evidenziato è già tutta la sezione.');
      return;
    }
    this.erroreRipetizione.set(null);
    this.nuovaSezione.emit(parti);
  }

  /** La voce col cursore ricomincia da 1 (o da a), o torna a proseguire (021 FR-006). */
  protected ricomincia(): void {
    this.menuTasto.set(null);
    this.esegui(comandoRicomincia());
  }

  /** Il riquadro della sottosezione, con i comandi che agiscono su di essa (FR-004). */
  private riquadroFiglio(nodo: NodoPm, pos: () => number | undefined): NodeView {
    const dom = document.createElement('section');
    dom.setAttribute('data-sottosezione', nodo.attrs['ripetiPer'] as string);
    const titolo = document.createElement('div');
    titolo.className = 'sottosezione-titolo';
    titolo.contentEditable = 'false';
    titolo.setAttribute('data-azioni-sottosezione', '');
    const etichetta = document.createElement('span');
    const gruppi = this.gruppi();
    const lista = gruppi.find(({ codice }) => codice === nodo.attrs['ripetiPer'])?.etichetta;
    etichetta.textContent =
      'Bando figlio' +
      (gruppi.length > 1 && lista ? ` · ${lista}` : '') +
      ' · Si ripete per ogni bando figlio';
    titolo.append(etichetta);
    for (const [azione, attributo, testo, nome] of AZIONI_RIQUADRO) {
      const pulsante = document.createElement('button');
      pulsante.type = 'button';
      pulsante.textContent = testo;
      pulsante.title = nome;
      pulsante.setAttribute('aria-label', nome);
      pulsante.setAttribute(attributo, '');
      pulsante.addEventListener('mousedown', (evento) => evento.preventDefault());
      pulsante.addEventListener('click', () => {
        const dove = pos();
        if (dove !== undefined) this.esegui(comandoSottosezione(azione, dove));
      });
      titolo.append(pulsante);
    }
    const contentDOM = document.createElement('div');
    contentDOM.className = 'sottosezione-testo';
    dom.append(titolo, contentDOM);
    const aggiorna = (nuovo: NodoPm) => {
      if (nuovo.attrs['id']) dom.setAttribute('data-block-id', nuovo.attrs['id'] as string);
    };
    aggiorna(nodo);
    return {
      dom,
      contentDOM,
      update: (nuovo) => {
        if (nuovo.type !== nodo.type || nuovo.attrs['ripetiPer'] !== nodo.attrs['ripetiPer']) {
          return false;
        }
        aggiorna(nuovo);
        return true;
      },
      // I tasti e i clic sui comandi non sono scrittura nel testo.
      stopEvent: (evento) => titolo.contains(evento.target as Node),
      ignoreMutation: (mutazione) => !contentDOM.contains(mutazione.target),
    };
  }

  private campoNelContesto(codice: string, campoRipetibile: string | null): boolean {
    return this.campi().some(
      (voce) => voce.codice === codice && (voce.campoRipetibile ?? null) === campoRipetibile,
    );
  }

  private notificaSelezione(stato: EditorState): void {
    const selezione = statoSelezione(stato);
    this.ripetizioneAttiva.set(selezione.sottosezione ?? selezione.tabella?.ripetiPer ?? null);
    this.selezione.emit(selezione);
    this.posizionaPiu();
  }

  /** Riporta l'editor ai blocchi dati, se sono diversi da quelli che ha. */
  sincronizza(blocchi: BloccoDocumento[] = this.blocchi()): void {
    const vista = this.vista;
    const nuova = impronta(blocchi);
    if (!vista || nuova === this.improntaCorrente) return;
    this.improntaCorrente = nuova;
    const { doc } = vista.state;
    const tr = vista.state.tr
      .replaceWith(0, doc.content.size, documentoDaBlocchi(blocchi).content)
      .setMeta(SINCRONIZZAZIONE, true);
    vista.dispatch(tr);
  }

  private applica(tr: Transaction): void {
    const vista = this.vista!;
    this.menuTasto.set(null);
    const prima = vista.state;
    const { state: dopo, transactions } = prima.applyTransaction(tr);
    // Lo spazio fra i fogli segue il testo finche' non arriva la misura nuova.
    for (const fatta of transactions) this.salti = this.salti.map(fatta.mapping, fatta.doc);
    vista.updateState(dopo);
    this.notificaSelezione(dopo);
    if (this.slashDa !== null && dopo.doc.textBetween(this.slashDa, this.slashDa + 1) === '/') {
      this.apriMenuSlash(this.slashDa);
    }
    this.slashDa = null;
    this.seguiMenuSlash(dopo);
    if (dopo.doc.eq(prima.doc) || tr.getMeta(SINCRONIZZAZIONE)) {
      // Una sincronizzazione puo' aver dato id nuovi a blocchi duplicati:
      // l'impronta segue cio' che l'editor contiene davvero.
      if (!dopo.doc.eq(prima.doc)) {
        this.improntaCorrente = impronta(blocchiDaDocumento(dopo.doc, this.codice()));
      }
      return;
    }
    this.erroreRipetizione.set(null);
    const blocchi = blocchiDaDocumento(dopo.doc, this.codice());
    this.improntaCorrente = impronta(blocchi);
    this.modificato.emit({
      blocchi,
      digitazione: digitazione(transactions, prima, dopo),
      prima: { da: prima.selection.from, a: prima.selection.to },
    });
  }

  // --- Menu `/` ---------------------------------------------------------------

  private apriMenuSlash(inizio: number): void {
    const { x, y } = this.coordinate(inizio);
    this.menuSlash.set({ inizio, filtro: '', indice: 0, x, y });
  }

  /**
   * Cio' che si scrive dopo la `/` filtra l'elenco; uno spazio, una
   * selezione, o il cursore che torna prima della `/`, chiude il menu
   * lasciando il testo com'e'.
   */
  private seguiMenuSlash(stato: EditorState): void {
    const menu = this.menuSlash();
    if (!menu) return;
    const { empty, head } = stato.selection;
    const fine = stato.doc.content.size;
    if (
      !empty ||
      head <= menu.inizio ||
      menu.inizio >= fine ||
      stato.doc.textBetween(menu.inizio, menu.inizio + 1) !== '/'
    ) {
      this.chiudiMenuSlash();
      return;
    }
    const filtro = stato.doc.textBetween(menu.inizio + 1, head);
    if (/\s/.test(filtro)) this.chiudiMenuSlash();
    else if (filtro !== menu.filtro) this.menuSlash.set({ ...menu, filtro, indice: 0 });
  }

  protected chiudiMenuSlash(): void {
    if (this.menuSlash()) this.menuSlash.set(null);
  }

  /** Sostituisce `/filtro` con il segnaposto scelto, con l'enfasi del testo intorno. */
  protected inserisciDaSlash(codice: string): void {
    const menu = this.menuSlash();
    this.chiudiMenuSlash();
    if (!menu || !this.campoNelContesto(codice, this.ripetizioneAttiva())) return;
    this.esegui(comandoTesto(`{{${codice}}}`, menu.inizio, menu.inizio + 1 + menu.filtro.length));
  }

  /** I tasti che il menu `/` usa per se'; `true` se il tasto e' stato consumato. */
  private tastoMenuSlash(evento: KeyboardEvent): boolean {
    const menu = this.menuSlash();
    if (!menu) return false;
    const voci = this.vociSlash();
    switch (evento.key) {
      case 'ArrowDown':
      case 'ArrowUp': {
        const passo = evento.key === 'ArrowDown' ? 1 : -1;
        const totale = Math.max(voci.length, 1);
        this.menuSlash.set({ ...menu, indice: (menu.indice + passo + totale) % totale });
        return true;
      }
      case 'Enter':
      case 'Tab':
        if (!voci.length) return false;
        this.inserisciDaSlash(voci[menu.indice]?.codice ?? voci[0].codice);
        return true;
      case 'Escape':
        // Chiude e basta: la `/` resta nel testo, era forse una barra vera.
        this.chiudiMenuSlash();
        return true;
      case 'ArrowLeft':
      case 'ArrowRight':
        this.chiudiMenuSlash();
        return false;
      default:
        return false;
    }
  }

  /** Dove disegnare il menu: sotto il cursore, o sotto l'editor se il browser non lo sa dire. */
  private coordinate(pos: number): { x: number; y: number } {
    const vista = this.vista!;
    let base: { left: number; bottom: number };
    try {
      base = vista.coordsAtPos(pos);
    } catch {
      base = vista.dom.getBoundingClientRect();
    }
    const larghezza = vista.dom.ownerDocument.defaultView?.innerWidth ?? 1024;
    return { x: Math.max(8, Math.min(base.left, larghezza - 316)), y: base.bottom + 4 };
  }

  // --- Incolla e trascina -----------------------------------------------------

  /**
   * Incolla da un elaboratore di testi (FR-017). L'HTML degli appunti viene
   * convertito da `convertiAppunti` e non arriva mai al servizio. Cio' che si
   * copia da questo stesso editor, invece, ProseMirror lo riconosce e lo
   * rimette con la sua struttura.
   */
  private incolla(vista: EditorView, evento: ClipboardEvent, porzione: Slice): boolean {
    const appunti = evento.clipboardData;
    if (!appunti) return false;
    const html = appunti.getData('text/html');
    if (html.includes('data-pm-slice')) {
      return this.bloccaRipetizioneAnnidata(vista, porzione, vista.state.selection.from);
    }
    const incollati = convertiAppunti(html, appunti.getData('text/plain'));
    if (incollati.length) {
      const { selection, tr } = vista.state;
      const { $from } = selection;
      const nellaSottosezione =
        !!sottosezioneAlCursore(vista.state) && !posizioneInTabella(vista.state);
      if (
        nellaSottosezione &&
        selection.empty &&
        $from.parent.type.name === 'paragrafo' &&
        !$from.parent.content.size
      ) {
        const inizio = $from.before();
        const porzione = porzioneDaIncollare(incollati, false);
        tr.replaceWith(inizio, $from.after(), porzione.content);
        tr.setSelection(TextSelection.near(tr.doc.resolve(inizio + porzione.size), -1));
      } else {
        // Per un estratto strutturato, conserva anche la prima e l'ultima voce.
        // Una porzione aperta le salderebbe al capoverso in cui si incolla.
        const blocchiInteri =
          nellaSottosezione && (incollati.length > 1 || incollati[0].tipo === 'ELENCO');
        tr.replaceSelection(porzioneDaIncollare(incollati, !blocchiInteri));
      }
      vista.dispatch(tr.setMeta('uiEvent', 'paste').scrollIntoView());
    }
    return true;
  }

  /** Un segnaposto trascinato dal pannello cade dove lo si lascia. */
  private rilascia(vista: EditorView, evento: DragEvent, porzione: Slice): boolean {
    const codice = evento.dataTransfer?.getData('application/x-gemodo-placeholder');
    const punto = vista.posAtCoords({ left: evento.clientX, top: evento.clientY });
    const pos = punto?.pos ?? vista.state.selection.from;
    if (!codice) return this.bloccaRipetizioneAnnidata(vista, porzione, pos);
    evento.preventDefault();
    vista.dispatch(vista.state.tr.setSelection(TextSelection.near(vista.state.doc.resolve(pos))));
    const contesto =
      sottosezioneAlCursore(vista.state) ?? posizioneInTabella(vista.state)?.ripetiPer ?? null;
    if (!intestazioneNellaSottosezione(vista.state) && this.campoNelContesto(codice, contesto)) {
      this.esegui(comandoTesto(`{{${codice}}}`));
    }
    return true;
  }

  private bloccaRipetizioneAnnidata(vista: EditorView, porzione: Slice, pos: number): boolean {
    if (!sottosezioneAlCursore(vista.state, pos)) return false;
    let ripetuta = false;
    porzione.content.descendants((nodo) => {
      if (
        nodo.type.name === 'sottosezione' ||
        (nodo.type.name === 'riga' && nodo.attrs['ripeti_per'])
      ) {
        ripetuta = true;
      }
      return !ripetuta;
    });
    if (ripetuta) {
      this.erroreRipetizione.set(
        'All’interno della sottosezione puoi inserire tabelle con righe fisse.',
      );
    }
    return ripetuta;
  }
}

/** I comandi del riquadro: azione, attributo, testo del pulsante e nome per esteso. */
const AZIONI_RIQUADRO = [
  ['su', 'data-sottosezione-su', '↑', 'Sposta la sottosezione su'],
  ['giu', 'data-sottosezione-giu', '↓', 'Sposta la sottosezione giù'],
  ['prima', 'data-testo-prima', '+ testo prima', 'Aggiungi testo comune prima'],
  ['dopo', 'data-testo-dopo', '+ testo dopo', 'Aggiungi testo comune dopo'],
  ['rimuovi', 'data-rimuovi-sottosezione', 'Rimuovi', 'Rimuovi la sottosezione'],
] as const;

function intestazioneNellaSottosezione(stato: EditorState): boolean {
  return !!sottosezioneAlCursore(stato) && !!posizioneInTabella(stato)?.intestazione;
}

/** La sezione ha solo una riga vuota: si mostra l'invito a scrivere. */
function vuoto(stato: EditorState): boolean {
  const { doc } = stato;
  return doc.childCount === 1 && doc.firstChild!.isTextblock && doc.firstChild!.content.size === 0;
}

/**
 * La `/` apre il menu solo se comincia una parola: "e/o" o "01/10" sono
 * testo, non un comando.
 */
function apreComando(stato: EditorState, da: number): boolean {
  const $da = stato.doc.resolve(da);
  if (!$da.parent.isTextblock) return false;
  const prima = $da.parentOffset > 0 ? stato.doc.textBetween(da - 1, da, '\n', '\n') : '';
  return !prima || /[\s(«"“'’]/.test(prima);
}

/**
 * Una battuta di testo, da raggruppare con le vicine nella cronologia: solo
 * sostituzioni di testo nello stesso capoverso, senza blocchi nuovi.
 */
function digitazione(
  transazioni: readonly Transaction[],
  prima: EditorState,
  dopo: EditorState,
): boolean {
  if (prima.doc.childCount !== dopo.doc.childCount) return false;
  return transazioni.every(
    (tr) =>
      !tr.getMeta(COMANDO) &&
      !tr.getMeta('uiEvent') &&
      tr.steps.every((passo) => passo instanceof ReplaceStep),
  );
}

/** Quanto e' alto lo spazio fra due fogli, come espressione CSS sul foglio. */
function altezzaFraFogli(inizio: InizioPaginaSezione): string {
  const mm = inizio.spazio_libero_mm + inizio.margine_basso_mm + inizio.margine_alto_mm;
  return `calc(var(--foglio-mm) * ${mm.toFixed(2)} + ${STACCO_FOGLI}px)`;
}

/**
 * Lo spazio fra due fogli: vuoto, alto quanto quello del PDF. Il foglio ci
 * disegna sopra pie' di pagina e intestazione. Dentro un capoverso e' un
 * blocco in linea largo quanto la riga: la riga prima resta giustificata.
 */
function spazioFraFogli(inizio: InizioPaginaSezione, inRiga: boolean): HTMLElement {
  const spazio = document.createElement(inRiga ? 'span' : 'div');
  spazio.className = inRiga ? 'salto-foglio in-riga' : 'salto-foglio';
  spazio.contentEditable = 'false';
  spazio.setAttribute('aria-hidden', 'true');
  spazio.setAttribute('data-salto-pagina', String(inizio.pagina));
  spazio.style.height = altezzaFraFogli(inizio);
  return spazio;
}
