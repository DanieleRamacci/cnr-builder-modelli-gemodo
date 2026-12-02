import { Component, input, output } from '@angular/core';

export type VoceSegnaposto = {
  codice: string;
  etichetta: string;
  tipo: string;
  /** Nel bando multiplo: "Bando genitore" o "Bando figlio" (017 FR-004). */
  gruppo?: string;
  campoRipetibile?: string;
  /** Quante volte compare gia' nel documento (017 FR-006). */
  usata?: number;
};

/**
 * Il menu dei segnaposto che si apre scrivendo `/` nel testo (012 T064).
 *
 * Solo presentazione: quando aprirlo, come filtrarlo e dove inserire il
 * segnaposto lo decide l'editor, che conosce cursore e testo. Il menu non
 * prende mai il fuoco - `mousedown` senza default - cosi' che il cursore resti
 * nel testo e la tastiera continui a scrivere il filtro.
 */
@Component({
  selector: 'app-menu-segnaposto',
  standalone: true,
  styleUrl: './menu-segnaposto.component.scss',
  template: `
    <div
      class="slash-menu"
      role="listbox"
      aria-label="Segnaposto da inserire"
      data-slash-menu
      [style.left.px]="x()"
      [style.top.px]="y()"
    >
      <div class="slash-head">
        Segnaposto
        @if (filtro()) {
          <span class="slash-filtro">{{ filtro() }}</span>
        }
      </div>
      @for (voce of voci(); track voce.codice; let i = $index) {
        @if (voce.gruppo && voce.gruppo !== voci()[i - 1]?.gruppo) {
          <div class="slash-gruppo" [attr.data-slash-gruppo]="voce.gruppo">{{ voce.gruppo }}</div>
        }
        <div
          class="slash-item"
          role="option"
          [attr.aria-selected]="i === indice()"
          [class.active]="i === indice()"
          [class.usata]="!!voce.usata"
          [attr.data-slash-item]="voce.codice"
          (mousedown)="$event.preventDefault(); scelto.emit(voce.codice)"
        >
          <span class="slash-codice">{{ voce.codice }}</span>
          <span class="slash-etichetta">{{ voce.etichetta }}</span>
          @if (voce.usata) {
            <span class="slash-usata" data-slash-usata>
              ✓ già usata{{ voce.usata > 1 ? ' ' + voce.usata + ' volte' : '' }}
            </span>
          }
        </div>
      } @empty {
        <div class="slash-vuoto">Nessun segnaposto corrisponde. Esc per scrivere una /.</div>
      }
      <div class="slash-aiuto">↑↓ per scegliere · Invio per inserire · Esc per chiudere</div>
    </div>
  `,
})
export class MenuSegnapostoComponent {
  readonly voci = input<VoceSegnaposto[]>([]);
  readonly indice = input(0);
  readonly filtro = input('');
  readonly x = input(0);
  readonly y = input(0);
  readonly scelto = output<string>();
}
