"""Il testo dei valori come lo stampa il PDF, e i caratteri che non sa stampare (016).

I valori arrivano dal sistema esterno. Il suo editor puo' salvare gli spazi
come `&nbsp;` e i simboli come `&amp;` o `&agrave;`: si traducono (FR-001).
Un carattere che il font del PDF non ha, invece, fpdf2 lo **toglie** con un
avviso nel log, e il documento esce con lettere mancanti senza che nessuno lo
sappia: quei caratteri si rifiutano in validazione (FR-007).
"""

from __future__ import annotations

import html
import re
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont

CARTELLA_FONT = Path(__file__).parent / "fonts"
FILE_FONT = (
    "TitilliumWeb-Regular.ttf",
    "TitilliumWeb-Bold.ttf",
    "TitilliumWeb-Italic.ttf",
    "TitilliumWeb-BoldItalic.ttf",
)

# Come il formato documentale rifiuta il markup nel testo del modello
# (`quality/document_model.py`): un tag non si interpreta, uscirebbe com'e'.
_TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(\s[^<>]*)?/?\s*>")
_A_CAPO = {"\n"}


def testo_da_valore(valore: object) -> str:
    """Il valore ricevuto come testo da stampare, con i codici HTML tradotti.

    Lo spazio indivisibile diventa uno spazio normale: l'editor del sistema
    esterno lo mette al posto di ogni spazio, e tenerlo impedirebbe di andare a
    capo dentro il valore. La tabulazione, che il font non disegna, e' uno
    spazio; `\\r\\n` e `\\r` sono un a capo.
    """
    if valore is None:
        return ""
    testo = html.unescape(str(valore))
    return testo.replace(" ", " ").replace("\t", " ").replace("\r\n", "\n").replace("\r", "\n")


@lru_cache(maxsize=1)
def caratteri_stampabili() -> frozenset[int]:
    """I caratteri che tutte e quattro le varianti del font sanno disegnare."""
    insiemi = [set(TTFont(CARTELLA_FONT / nome).getBestCmap()) for nome in FILE_FONT]
    return frozenset(set.intersection(*insiemi))


def problemi_del_testo(valore: str) -> list[str]:
    """Perche' il valore non si puo' stampare com'e', in parole; vuoto se si puo'."""
    testo = testo_da_valore(valore)
    problemi: list[str] = []
    stampabili = caratteri_stampabili()
    estranei: list[str] = []
    for carattere in testo:
        if carattere in _A_CAPO or ord(carattere) in stampabili:
            continue
        if carattere not in estranei:
            estranei.append(carattere)
    if estranei:
        descritti = ", ".join(_descrivi(carattere) for carattere in estranei)
        problemi.append(f"contiene caratteri che il documento non sa stampare: {descritti}")
    if tag := _TAG.search(testo):
        problemi.append(f"contiene il tag HTML {tag.group(0)}, che non viene interpretato: inviare testo semplice")
    return problemi


def _descrivi(carattere: str) -> str:
    codice = f"U+{ord(carattere):04X}"
    if ord(carattere) < 32 or 0x7F <= ord(carattere) <= 0x9F:
        return f"carattere di controllo {codice}"
    return f"'{carattere}' ({codice})"
