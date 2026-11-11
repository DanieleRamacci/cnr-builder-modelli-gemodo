import { expect, test } from '@playwright/test';

import {
  accedi,
  creaUtenteUsaEGetta,
  tokenDellaSessione,
  type UtenteUsaEGetta,
} from './support/keycloak';

/**
 * 013 T015, la meta' "gli altri no": il registro attivita' e' solo degli
 * amministratori. Un utente del contesto senza GEMODO_ADMIN non vede la voce
 * nel menu, non entra nella pagina scrivendone l'indirizzo e, soprattutto, il
 * servizio gli rifiuta le API (il confine vero e' il backend, non il menu).
 */
let utente: UtenteUsaEGetta;

test.beforeAll(async () => {
  utente = await creaUtenteUsaEGetta({ prefisso: 'nonadmin', contesto: 'geban', admin: false });
});

test.afterAll(async () => {
  await utente?.rimuovi();
});

test('un utente non amministratore non vede ne legge il registro attivita', async ({ page }) => {
  await accedi(page, utente);
  await expect(page.getByRole('link', { name: 'Registro attività' })).toHaveCount(0);

  await page.goto('/configurazione/attivita');
  await expect(page).not.toHaveURL(/\/configurazione\/attivita/);
  await expect(page.locator('[data-evento]')).toHaveCount(0);

  const token = await tokenDellaSessione(page);
  for (const percorso of ['/api/v1/admin/attivita', '/api/v1/admin/attivita.csv']) {
    const risposta = await page.request.get(percorso, {
      headers: { Authorization: `Bearer ${token}` },
    });
    expect(risposta.status(), percorso).toBe(403);
  }
});
