import { Component, input, output } from '@angular/core';

/**
 * Nel bando multiplo, la scelta fra tabella fissa e tabella con la riga
 * ripetuta per ogni bando figlio (017 FR-008).
 *
 * Solo presentazione: quando aprirlo e cosa inserire lo decide la pagina del
 * builder. Le voci non prendono il fuoco - `mousedown` senza default - cosi'
 * che il cursore resti nel testo dove la tabella va inserita.
 */
@Component({
  selector: 'app-menu-tabella',
  standalone: true,
  styleUrl: './menu-tabella.component.scss',
  template: `
    <span class="menu-tabella" role="menu" data-menu-tabella>
      <button
        type="button"
        role="menuitem"
        data-tabella-fissa
        (mousedown)="$event.preventDefault()"
        (click)="scelta.emit(null)"
      >
        <strong>Tabella fissa</strong>
        <small>Esce com'è, una volta: dati del bando genitore.</small>
      </button>
      @for (gruppo of gruppi(); track gruppo.codice) {
        <button
          type="button"
          role="menuitem"
          [attr.data-tabella-ripetuta]="gruppo.codice"
          (mousedown)="$event.preventDefault()"
          (click)="scelta.emit(gruppo.codice)"
        >
          <strong>Tabella con riga ripetuta per ogni bando figlio</strong>
          <small>
            La riga sotto l'intestazione esce una volta per ogni sottobando ({{
              gruppo.etichetta
            }}).
          </small>
        </button>
      }
    </span>
  `,
})
export class MenuTabellaComponent {
  readonly gruppi = input<{ codice: string; etichetta: string }[]>([]);
  /** Il campo su cui si ripete la riga, o `null` per la tabella fissa. */
  readonly scelta = output<string | null>();
}
