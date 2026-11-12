import { Injectable } from '@angular/core';
import { BaseRouteReuseStrategy, type ActivatedRouteSnapshot } from '@angular/router';

/**
 * Le pagine di un modello leggono l'id una volta, all'apertura. Angular, di
 * suo, riusa la pagina quando cambia solo un parametro del percorso: andando
 * da un modello a un altro (la variante appena creata, l'edizione inglese)
 * l'indirizzo cambiava ma il contenuto restava quello di prima (018).
 *
 * Le rotte con `data.nuovaPaginaPerParametri` si ricreano quando cambiano i
 * parametri; tutte le altre si comportano come prima.
 */
@Injectable()
export class RiusoRotte extends BaseRouteReuseStrategy {
  override shouldReuseRoute(
    futura: ActivatedRouteSnapshot,
    attuale: ActivatedRouteSnapshot,
  ): boolean {
    if (futura.routeConfig !== attuale.routeConfig) return false;
    if (!futura.data['nuovaPaginaPerParametri']) return true;
    return JSON.stringify(futura.params) === JSON.stringify(attuale.params);
  }
}
