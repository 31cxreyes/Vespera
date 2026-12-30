"""Pestanas de Musica accesibles: tablist, aria-selected, roving tabindex y flechas."""

from __future__ import annotations

import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
JS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted((RAIZ / "ui" / "js").glob("*.js"))
)


class MusicaTabsAccesibles(unittest.TestCase):
    def test_tablist_musica_con_aria_y_paneles(self):
        self.assertIn('id="musica-tabs" role="tablist" aria-label="Música"', HTML)
        for tab in ("buscar", "cola", "favoritos", "listas", "spotify"):
            self.assertIn(f'id="mtab-{tab}"', HTML)
            self.assertIn(f'aria-controls="musica-panel-{tab}"', HTML)
            self.assertIn(f'id="musica-panel-{tab}" role="tabpanel" aria-labelledby="mtab-{tab}"', HTML)

    def test_js_roving_tabindex_y_teclado(self):
        self.assertIn("function seleccionarTabMusica(tab, enfocar = false)", JS)
        self.assertIn('b.setAttribute("aria-selected", activo ? "true" : "false")', JS)
        self.assertIn("b.tabIndex = activo ? 0 : -1", JS)
        self.assertIn("if (activo && enfocar) b.focus({ preventScroll: true })", JS)
        self.assertIn('const tabsMusica = $("musica-tabs")', JS)
        self.assertIn('document.querySelectorAll("#musica-tabs [data-mtab]")', JS)
        self.assertIn('e.key === "ArrowRight"', JS)
        self.assertIn('e.key === "ArrowLeft"', JS)
        self.assertIn('e.key === "Home"', JS)
        self.assertIn('e.key === "End"', JS)


if __name__ == "__main__":
    unittest.main()
