import { Routes } from '@angular/router';

import { adminGuard } from './auth/admin.guard';

export const routes: Routes = [
  {
    path: 'builder/:id',
    loadComponent: () =>
      import('../features/builder/modello-crea.component').then((m) => m.ModelloCreaComponent),
  },
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./home.component').then((m) => m.HomeComponent),
  },
  {
    path: 'documentazione',
    loadComponent: () =>
      import('../features/documentazione/documentazione.component').then(
        (m) => m.DocumentazioneComponent,
      ),
  },
  {
    path: 'documentazione/:pagina',
    loadComponent: () =>
      import('../features/documentazione/documentazione.component').then(
        (m) => m.DocumentazioneComponent,
      ),
  },
  {
    path: 'profilo',
    loadComponent: () => import('./profile.component').then((m) => m.ProfileComponent),
  },
  {
    path: 'contesti',
    pathMatch: 'full',
    loadComponent: () =>
      import('../features/builder/contesti-lista.component').then((m) => m.ContestiListaComponent),
  },
  {
    path: 'contesti/:ctxId/impostazioni',
    loadComponent: () =>
      import('../features/builder/impostazioni-modelli.component').then(
        (m) => m.ImpostazioniModelliComponent,
      ),
  },
  {
    path: 'contesti/:ctxId/impostazioni/:integrazioneId/:codice',
    loadComponent: () =>
      import('../features/builder/cornice-tipo.component').then((m) => m.CorniceTipoComponent),
  },
  {
    path: 'contesti/:ctxId/modelli',
    loadComponent: () =>
      import('../features/builder/integrazioni-manager.component').then(
        (m) => m.IntegrazioniManagerComponent,
      ),
  },
  { path: 'builder', pathMatch: 'full', redirectTo: 'contesti' },
  {
    path: 'modelli/:modelId/storico',
    data: { nuovaPaginaPerParametri: true },
    canActivate: [adminGuard],
    loadComponent: () =>
      import('../features/builder/storico-modello.component').then(
        (m) => m.StoricoModelloComponent,
      ),
  },
  {
    path: 'modelli/:modelId/builder',
    data: { nuovaPaginaPerParametri: true },
    loadComponent: () =>
      import('../features/builder/modello-anteprima.component').then(
        (m) => m.ModelloAnteprimaComponent,
      ),
  },
  {
    path: 'configurazione',
    canActivate: [adminGuard],
    children: [
      {
        path: '',
        loadComponent: () =>
          import('../features/configurazione/integrazioni-lista.component').then(
            (m) => m.IntegrazioniListaComponent,
          ),
      },
      {
        path: 'nuova',
        loadComponent: () =>
          import('../features/configurazione/integrazione-crea.component').then(
            (m) => m.IntegrazioneCreaComponent,
          ),
      },
      {
        path: 'contesti/nuovo',
        loadComponent: () =>
          import('../features/configurazione/integrazione-crea.component').then(
            (m) => m.IntegrazioneCreaComponent,
          ),
      },
      {
        path: 'contesti/:id/integrazione',
        loadComponent: () =>
          import('../features/configurazione/integrazione-configura.component').then(
            (m) => m.IntegrazioneConfiguraComponent,
          ),
      },
      {
        path: 'contesti/:id/accessi',
        loadComponent: () =>
          import('../features/configurazione/integrazione-accessi.component').then(
            (m) => m.IntegrazioneAccessiComponent,
          ),
      },
      {
        path: 'contesti/:id/struttura-json',
        loadComponent: () =>
          import('../features/configurazione/integrazione-struttura-json.component').then(
            (m) => m.IntegrazioneStrutturaJsonComponent,
          ),
      },
      {
        path: 'tipi-documento',
        loadComponent: () =>
          import('../features/configurazione/tipi-documento-lista.component').then(
            (m) => m.TipiDocumentoListaComponent,
          ),
      },
      {
        path: 'tipi-documento/nuovo',
        pathMatch: 'full',
        redirectTo: 'tipi-documento',
      },
      {
        path: 'tipi-documento/:codice/cornice',
        loadComponent: () =>
          import('../features/builder/cornice-tipo.component').then((m) => m.CorniceTipoComponent),
      },
      {
        path: 'tipi-documento/:codice/dimensioni',
        loadComponent: () =>
          import('../features/configurazione/dimensioni.component').then(
            (m) => m.DimensioniComponent,
          ),
      },
      {
        path: 'tipi-documento/:codice',
        loadComponent: () =>
          import('../features/configurazione/tipo-documento-struttura.component').then(
            (m) => m.TipoDocumentoStrutturaComponent,
          ),
      },
      {
        path: 'attivita',
        loadComponent: () =>
          import('../features/configurazione/registro-attivita.component').then(
            (m) => m.RegistroAttivitaComponent,
          ),
      },
      {
        path: ':id',
        loadComponent: () =>
          import('../features/configurazione/integrazione-configura.component').then(
            (m) => m.IntegrazioneConfiguraComponent,
          ),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
