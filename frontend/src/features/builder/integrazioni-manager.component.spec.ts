import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { provideDesignAngularKit } from 'design-angular-kit';
import { ProfiloService } from '../../app/auth/profilo.service';
import { profiloFinto } from '../../app/auth/profilo.testing';
import { IntegrazioniManagerComponent } from './integrazioni-manager.component';

const version = {
  id: 'version',
  public_id: 42,
  modello_id: 'model',
  numero_versione: 1,
  stato: 'BOZZA',
  pubblicato_at: null,
};
const model = {
  id: 'model',
  public_id: 1,
  codice: 'MODEL',
  nome: 'Modello CTER',
  codice_tipo_documento: 'BANDO',
  codice_categoria: 'CTER',
  codice_tipologia: 'TD',
  percorso_categorizzazione: ['TD', 'CTER'],
  variante: 'STANDARD',
  lingua: 'IT',
  livello_professionale: 'VI',
  dimensioni: { lingua: 'IT', livello_professionale: 'VI' },
  derivato_da_modello_id: null,
  codice_contesto: 'geban',
  integrazione_id: 'source',
  created_at: '2026-09-18T12:00:00Z',
  creato_da: 'mario.rossi',
  versioni: [version],
};

describe('context models and lifecycle', () => {
  /** Le azioni di riga vivono nel kebab (design 1b): va aperto prima. */
  function apriKebab(fixture: { nativeElement: HTMLElement; detectChanges: () => void }) {
    fixture.nativeElement.querySelector<HTMLButtonElement>('button.kebab')!.click();
    fixture.detectChanges();
  }

  it('shows who created each model', () => {
    const { fixture, http } = setup(['geban']);
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush([model, { ...model, id: 'senza-autore', codice: 'SEED', creato_da: null }]);
    fixture.detectChanges();
    const autori = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('td[data-creato-da]'),
    ).map((cella) => cella.textContent!.trim());
    // Un modello nato senza evento di creazione (seed storico) non ha autore.
    expect(autori.sort()).toEqual(['-', 'mario.rossi']);
    http.verify();
  });

  it('offers the model history in the row menu to administrators only', () => {
    for (const [permessi, atteso] of [
      [['GEMODO_MODELLI_GESTORE', 'GEMODO_ADMIN'], true],
      [['GEMODO_MODELLI_GESTORE'], false],
    ] as const) {
      TestBed.resetTestingModule();
      const { fixture, http } = setup(['geban'], null, null, [...permessi]);
      http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
      fixture.detectChanges();
      apriKebab(fixture);
      const link = fixture.nativeElement.querySelector('.menu-azioni a[data-storico]');
      expect(!!link).toBe(atteso);
      if (link) expect(link.getAttribute('href')).toBe('/modelli/model/storico');
    }
  });

  it('deletes only after confirmation and reloads the list', () => {
    const { fixture, http } = setup(['geban']);
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const dialog = fixture.nativeElement.querySelector(
      'dialog[aria-labelledby="deletion-title"]',
    ) as HTMLDialogElement;
    dialog.showModal = vi.fn();
    dialog.close = vi.fn();
    apriKebab(fixture);
    Array.from(
      fixture.nativeElement.querySelectorAll(
        '.menu-azioni button',
      ) as NodeListOf<HTMLButtonElement>,
    )
      .find((b) => b.textContent?.trim() === 'Elimina')!
      .click();
    fixture.detectChanges();
    expect(dialog.showModal).toHaveBeenCalled();
    http.expectNone((r) => r.method === 'DELETE');
    Array.from(dialog.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === 'Elimina')!
      .click();
    const request = http.expectOne('/api/v1/builder/modelli/model');
    expect(request.request.method).toBe('DELETE');
    request.flush(null);
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([]);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Nessun modello presente');
    http.verify();
  });
  it('018: a refused deletion names the linked editions', () => {
    const { fixture, http } = setup(['geban']);
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const dialog = fixture.nativeElement.querySelector(
      'dialog[aria-labelledby="deletion-title"]',
    ) as HTMLDialogElement;
    dialog.showModal = vi.fn();
    dialog.close = vi.fn();
    apriKebab(fixture);
    Array.from(
      fixture.nativeElement.querySelectorAll(
        '.menu-azioni button',
      ) as NodeListOf<HTMLButtonElement>,
    )
      .find((b) => b.textContent?.trim() === 'Elimina')!
      .click();
    fixture.detectChanges();
    Array.from(dialog.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === 'Elimina')!
      .click();
    http.expectOne('/api/v1/builder/modelli/model').flush(
      {
        codice: 'MODELLO_HA_EDIZIONI_COLLEGATE',
        messaggio:
          'Non eliminabile: 1 edizioni collegate dipendono da questo modello; eliminale prima',
        dettagli: [{ codice: 'MODEL-EN', nome: 'Modello CTER - EN' }],
      },
      { status: 409, statusText: 'Conflict' },
    );
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('eliminale prima: Modello CTER - EN');
    http.verify();
  });
  function setup(
    contexts = ['geban', 'altro'],
    ctxId: string | null = null,
    view: string | null = null,
    permessi: string[] = ['GEMODO_MODELLI_GESTORE'],
  ) {
    TestBed.configureTestingModule({
      providers: [
        { provide: ProfiloService, useValue: profiloFinto(permessi) },
        provideDesignAngularKit(),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        ...(ctxId || view
          ? [
              {
                provide: ActivatedRoute,
                useValue: {
                  snapshot: {
                    paramMap: { get: (name: string) => (name === 'ctxId' ? ctxId : null) },
                    queryParamMap: { get: (name: string) => (name === 'view' ? view : null) },
                  },
                },
              },
            ]
          : []),
      ],
    });
    const fixture = TestBed.createComponent(IntegrazioniManagerComponent);
    const http = TestBed.inject(HttpTestingController);
    http.match('./bootstrap-italia/i18n/it.json').forEach((r) => r.flush({}));
    http.expectOne('/api/v1/builder/contesti').flush(contexts);
    http
      .expectOne('/api/v1/builder/integrazioni')
      .flush([{ id: 'source', codice: 'GEBAN', nome: 'Software', codice_contesto: 'geban' }]);
    flushVoci(http);
    return { fixture, http };
  }
  /** Le voci dei filtri sono lette a ogni cambio contesto (007 FR-028). */
  function flushVoci(http: HttpTestingController, voci: Partial<Record<string, string[]>> = {}) {
    http
      .match((r) => r.url === '/api/v1/builder/modelli/filtri')
      .forEach((r) =>
        r.flush({
          codici_tipo_documento: [],
          codici_tipologia: [],
          codici_categoria: [],
          lingue: [],
          livelli_professionali: [],
          varianti: [],
          ...voci,
        }),
      );
  }
  it('lists the models of the context taken from the /contesti/:ctxId/modelli route', () => {
    const { fixture, http } = setup(['geban', 'altro'], 'altro');
    const first = http.expectOne((r) => r.url === '/api/v1/builder/modelli');
    expect(first.request.params.get('codice_contesto')).toBe('altro');
    first.flush([]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('nav button')).toBeNull();
    expect(fixture.nativeElement.querySelector('a[href="/contesti"]')).not.toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Nessun modello presente');
    http.verify();
  });
  it('shows the model table with the model dimensions for the default context', () => {
    const { fixture, http } = setup();
    const first = http.expectOne((r) => r.url === '/api/v1/builder/modelli');
    expect(first.request.params.get('codice_contesto')).toBe('geban');
    first.flush([model]);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Modello CTER');
    // Le dimensioni si leggono da `dimensioni`, non da lingua/livello: un tipo
    // documento che non le dichiara non deve vedersene attribuire (011 FR-006).
    expect(fixture.nativeElement.textContent).toContain('lingua: IT');
    expect(fixture.nativeElement.textContent).toContain('livello professionale: VI');
    http.verify();
  });
  it('keeps each row compact: no technical code, no repeated document type', () => {
    const { fixture, http } = setup();
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const riga = (fixture.nativeElement as HTMLElement).querySelector('tbody tr')!;
    // Il codice tecnico non e' testo della riga: resta nel suggerimento del nome.
    expect(riga.textContent).not.toContain('MODEL ');
    expect(riga.querySelector('.codice')).toBeNull();
    expect(riga.querySelector('a.nome')!.getAttribute('title')).toContain('(MODEL)');
    // Un solo tipo documento in pagina: non si ripete su ogni riga.
    expect(riga.querySelector('.tipo-documento')).toBeNull();
    expect(riga.querySelector('.cella-categoria')!.textContent!.trim()).toBe('TD › CTER');
    expect(riga.querySelector('.cella-categoria')!.getAttribute('title')).toBe('BANDO / TD / CTER');
    http.verify();
  });

  it('shows the document type on each row when the page mixes types', () => {
    const { fixture, http } = setup();
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush([
        model,
        { ...model, id: 'altro-tipo', codice: 'ALTRO', codice_tipo_documento: 'AVVISO' },
      ]);
    fixture.detectChanges();
    const tipi = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('tbody .tipo-documento'),
    ).map((e) => e.textContent!.trim());
    expect(tipi.sort()).toEqual(['AVVISO', 'BANDO']);
    http.verify();
  });

  it('lists variants under the base model of their categorization', () => {
    const { fixture, http } = setup();
    const variante = {
      ...model,
      id: 'variante',
      public_id: 3,
      codice: 'MODEL-VAR',
      nome: 'Modello CTER variante',
      variante: 'VARIANTE_1',
      nota: 'Senza prova preselettiva',
    };
    const altraCategorizzazione = {
      ...model,
      id: 'altro',
      public_id: 4,
      codice: 'ALTRA-CAT',
      nome: 'Modello Tecnologi',
      percorso_categorizzazione: ['TD', 'TECNOLOGO'],
    };
    // Arrivano in ordine sparso, come li puo' restituire il server.
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush([variante, altraCategorizzazione, model]);
    fixture.detectChanges();

    const righe = Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('tbody tr'));
    const codici = righe.map((riga) => riga.getAttribute('data-codice'));
    // La variante segue la sua base, non il modello di un'altra categorizzazione.
    expect(codici).toEqual(['MODEL', 'MODEL-VAR', 'ALTRA-CAT']);
    expect(righe[1].classList).toContain('riga-variante');
    expect(righe[1].textContent).toContain('Senza prova preselettiva');
    // Sul modello di base non si scrive "variante": non lo e'.
    expect(righe[0].textContent).not.toContain('variante');
    http.verify();
  });

  it('018: keeps single and multiple models apart and marks a derived edition as such', () => {
    // Il caso visto in test il 2026-11-12: un multiplo inglese in bozza e
    // l'edizione inglese, pubblicata, di una variante italiana.
    const { fixture, http } = setup();
    const multiploEn = {
      ...model,
      id: 'multiplo-en',
      codice: 'MULTIPLO-EN',
      nome: 'Tecnologo - EN - bando multiplo',
      multiplo: true,
      lingua: 'EN',
      dimensioni: { lingua: 'EN' },
      derivato_da_modello_id: 'multiplo-it',
    };
    const edizioneVariante = {
      ...model,
      id: 'variante-en',
      codice: 'VARIANTE-EN',
      nome: 'Tecnologo - EN',
      variante: 'VARIANTE_1',
      nota: 'Senza prova preselettiva',
      lingua: 'EN',
      dimensioni: { lingua: 'EN' },
      derivato_da_modello_id: 'variante-it-eliminata',
      versioni: [{ ...version, stato: 'PUBBLICATO' }],
    };
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush([edizioneVariante, multiploEn]);
    fixture.detectChanges();

    const righe = Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('tbody tr'));
    const riga = (codice: string) => righe.find((r) => r.getAttribute('data-codice') === codice)!;
    // Due gruppi distinti: il multiplo non fa da "padre" all'edizione singola.
    expect(riga('MULTIPLO-EN').classList).not.toContain('riga-variante');
    expect(righe.indexOf(riga('VARIANTE-EN'))).toBeLessThan(righe.indexOf(riga('MULTIPLO-EN')));
    expect(riga('VARIANTE-EN').querySelector('[data-edizione-derivata]')?.textContent?.trim()).toBe(
      'edizione EN',
    );
    expect(riga('MULTIPLO-EN').querySelector('[data-edizione-derivata]')?.textContent?.trim()).toBe(
      'edizione EN',
    );
    expect(riga('VARIANTE-EN').textContent).toContain('Senza prova preselettiva');
    http.verify();
  });

  it('refuses a context in the URL that the backend did not authorize, without querying models', () => {
    const { fixture, http } = setup(['geban'], 'estraneo');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role=alert]')?.textContent).toContain(
      'non autorizzato',
    );
    http.verify();
  });
  const altro = {
    ...model,
    id: 'model2',
    public_id: 2,
    codice: 'ALTRO-MODELLO',
    nome: 'Bando tecnologi',
    lingua: 'EN',
    livello_professionale: null,
    dimensioni: { lingua: 'EN' },
    versioni: [{ ...version, id: 'v2', stato: 'PUBBLICATO' }],
  };
  it('summarises the loaded models by the state of their latest version', () => {
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model, altro]);
    fixture.detectChanges();
    const metrics = fixture.nativeElement.querySelector('.metriche') as HTMLElement;
    const values = Array.from(metrics.querySelectorAll('.metrica')).map((cell) => [
      cell.querySelector('.etichetta')!.textContent!.trim(),
      cell.querySelector('.valore')!.textContent!.trim(),
    ]);
    expect(values).toEqual([
      ['Modelli', '2'],
      ['Pubblicati', '1'],
      ['In revisione', '0'],
      ['Bozze', '1'],
    ]);
    http.verify();
  });
  it('sends the search text to the server instead of filtering the page', () => {
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model, altro]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const search = root.querySelector<HTMLInputElement>('input[type=search]')!;
    search.value = 'tecnologi';
    search.dispatchEvent(new Event('input'));
    search.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter' }));
    fixture.detectChanges();
    const richiesta = http.expectOne((r) => r.url === '/api/v1/builder/modelli');
    expect(richiesta.request.params.get('ricerca')).toBe('tecnologi');
    expect(richiesta.request.params.get('offset')).toBe('0');
    richiesta.flush([altro]);
    fixture.detectChanges();
    expect(root.textContent).toContain('Bando tecnologi');
    expect(root.textContent).not.toContain('Modello CTER');
    http.verify();
  });
  it('only offers filter options that the context actually has', () => {
    TestBed.resetTestingModule();
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model, altro]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    // Con voci vuote nessuna tendina derivata compare: meglio nessun filtro
    // che una tendina che restituisce sempre un elenco vuoto.
    expect(root.querySelector('select[aria-label="Filtra per tipologia"]')).toBeNull();
    http.verify();
  });
  // 007 FR-028: i filtri di dimensione sono del server, non del client. L'elenco
  // e' paginato, quindi filtrare la pagina ricevuta darebbe risultati sbagliati
  // dalla seconda pagina in poi. Questi test verificano che la selezione parta
  // come richiesta, non come filtro locale.
  it('sends the state filter to the server and resets to the first page', () => {
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model, altro]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const stato = root.querySelector<HTMLSelectElement>('select[aria-label="Filtra per stato"]')!;
    stato.value = 'BOZZA';
    stato.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    const richiesta = http.expectOne((r) => r.url === '/api/v1/builder/modelli');
    expect(richiesta.request.params.get('stato_versione')).toBe('BOZZA');
    expect(richiesta.request.params.get('offset')).toBe('0');
    richiesta.flush([model]);
    fixture.detectChanges();
    expect(root.textContent).toContain('Modello CTER');
    expect(root.textContent).not.toContain('Bando tecnologi');
    http.verify();
  });
  it('sends the language filter and clears every filter on reset', () => {
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model, altro]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const lingua = root.querySelector<HTMLSelectElement>('select[aria-label="Filtra per lingua"]')!;
    lingua.value = 'EN';
    lingua.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    const filtrata = http.expectOne((r) => r.url === '/api/v1/builder/modelli');
    expect(filtrata.request.params.get('lingua')).toBe('EN');
    filtrata.flush([]);
    fixture.detectChanges();

    root.querySelector<HTMLButtonElement>('button')!;
    const azzera = Array.from(root.querySelectorAll('button')).find(
      (b) => b.textContent?.trim() === 'Azzera filtri',
    )!;
    azzera.click();
    fixture.detectChanges();
    const pulita = http.expectOne((r) => r.url === '/api/v1/builder/modelli');
    expect(pulita.request.params.has('lingua')).toBe(false);
    expect(pulita.request.params.has('stato_versione')).toBe(false);
    pulita.flush([model, altro]);
    http.verify();
  });
  it('shows the grid variant for ?view=grid with the same workflow actions', () => {
    const { fixture, http } = setup(['geban'], 'geban', 'grid');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model, altro]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('table')).toBeNull();
    expect(root.querySelectorAll('article.card-modello').length).toBe(2);
    expect(root.textContent).toContain('Invia in revisione');
    http.verify();
  });
  it('does not offer the English edition here: it belongs to the model screen (1b)', () => {
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).not.toContain('Crea versione inglese');
    expect(root.querySelector(`a[href="/modelli/${model.id}/builder"]`)).not.toBeNull();
    http.verify();
  });

  it('keeps lifecycle and delete in the row kebab, as the 1b design prescribes', () => {
    const { fixture, http } = setup(['geban'], 'geban');
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const kebab = root.querySelector<HTMLButtonElement>('button.kebab')!;
    expect(kebab).toBeTruthy();
    expect(root.querySelector('.menu-azioni')).toBeNull();
    kebab.click();
    fixture.detectChanges();
    const menu = root.querySelector('.menu-azioni')!;
    expect(menu.textContent).toContain('Invia in revisione');
    expect(menu.textContent).toContain('Elimina');
    http.verify();
  });

  it('confirms each transition and displays state only after the backend reload', () => {
    const { fixture, http } = setup(['geban']);
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const dialog = fixture.nativeElement.querySelector('dialog') as HTMLDialogElement;
    dialog.showModal = vi.fn();
    dialog.close = vi.fn();
    apriKebab(fixture);
    const button = Array.from(
      fixture.nativeElement.querySelectorAll(
        '.menu-azioni button',
      ) as NodeListOf<HTMLButtonElement>,
    ).find((b) => b.textContent?.includes('Invia in revisione'))!;
    button.click();
    fixture.detectChanges();
    expect(dialog.showModal).toHaveBeenCalled();
    http.expectNone((r) => r.method === 'POST');
    Array.from(dialog.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('Conferma'))!
      .click();
    const request = http.expectOne(
      '/api/v1/builder/modelli/model/versioni/version/invia-revisione',
    );
    fixture.detectChanges();
    // La colonna Stato mostra ancora BOZZA: la scrittura non e' confermata dal backend.
    const stato = () =>
      (fixture.nativeElement as HTMLElement).querySelector('.badge-stato')!.textContent!.trim();
    expect(stato()).toBe('BOZZA');
    request.flush({ ...version, stato: 'IN_REVISIONE' });
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush([{ ...model, versioni: [{ ...version, stato: 'IN_REVISIONE' }] }]);
    fixture.detectChanges();
    expect(stato()).toBe('IN_REVISIONE');
    http.verify();
  });
  it('distinguishes read failures from an empty registry and permits retry', () => {
    const { fixture, http } = setup(['geban']);
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush({ messaggio: 'Servizio indisponibile' }, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Servizio indisponibile');
    expect(fixture.nativeElement.textContent).not.toContain('Nessun modello presente');
    Array.from(fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>)
      .find((b) => b.textContent?.includes('Riprova'))!
      .click();
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([]);
    http.verify();
  });
  it('shows an explicit empty authorization state without querying models', () => {
    const { fixture, http } = setup([]);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Nessun contesto autorizzato');
    http.verify();
  });
  it('reloads a conflicting transition without retrying the write', () => {
    const { fixture, http } = setup(['geban']);
    http.expectOne((r) => r.url === '/api/v1/builder/modelli').flush([model]);
    fixture.detectChanges();
    const dialog = fixture.nativeElement.querySelector('dialog') as HTMLDialogElement;
    dialog.showModal = vi.fn();
    dialog.close = vi.fn();
    apriKebab(fixture);
    Array.from(
      fixture.nativeElement.querySelectorAll(
        '.menu-azioni button',
      ) as NodeListOf<HTMLButtonElement>,
    )
      .find((b) => b.textContent?.includes('Invia in revisione'))!
      .click();
    fixture.detectChanges();
    Array.from(dialog.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('Conferma'))!
      .click();
    http
      .expectOne('/api/v1/builder/modelli/model/versioni/version/invia-revisione')
      .flush({ messaggio: 'Stato modificato' }, { status: 409, statusText: 'Conflict' });
    http
      .expectOne((r) => r.url === '/api/v1/builder/modelli')
      .flush([{ ...model, versioni: [{ ...version, stato: 'IN_REVISIONE' }] }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Stato modificato');
    http.expectNone((r) => r.method === 'POST');
    http.verify();
  });
});
