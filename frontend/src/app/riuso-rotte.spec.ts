import { describe, expect, it } from 'vitest';
import type { ActivatedRouteSnapshot, Route } from '@angular/router';

import { RiusoRotte } from './riuso-rotte';

const builder: Route = {
  path: 'modelli/:modelId/builder',
  data: { nuovaPaginaPerParametri: true },
};
const contesti: Route = { path: 'contesti/:ctxId/modelli' };

function istantanea(routeConfig: Route, params: Record<string, string>): ActivatedRouteSnapshot {
  return { routeConfig, params, data: routeConfig.data ?? {} } as unknown as ActivatedRouteSnapshot;
}

describe('RiusoRotte (018)', () => {
  const strategia = new RiusoRotte();

  it('passando a un altro modello la pagina si ricrea', () => {
    expect(
      strategia.shouldReuseRoute(
        istantanea(builder, { modelId: 'inglese' }),
        istantanea(builder, { modelId: 'italiano' }),
      ),
    ).toBe(false);
  });

  it('sullo stesso modello la pagina si riusa', () => {
    expect(
      strategia.shouldReuseRoute(
        istantanea(builder, { modelId: 'italiano' }),
        istantanea(builder, { modelId: 'italiano' }),
      ),
    ).toBe(true);
  });

  it('le altre rotte si comportano come prima', () => {
    expect(
      strategia.shouldReuseRoute(
        istantanea(contesti, { ctxId: 'altro' }),
        istantanea(contesti, { ctxId: 'geban' }),
      ),
    ).toBe(true);
  });
});
