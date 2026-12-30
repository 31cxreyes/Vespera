"""Pestanas de Instancias: Mis instancias y Catalogo de modpacks en la misma vista."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
JS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted((RAIZ / "ui" / "js").glob("*.js"))
)


class InstanciasTabs(unittest.TestCase):
    def test_tablist_con_dos_pestanas_y_paneles(self):
        self.assertIn('id="instancias-tabs"', HTML)
        self.assertIn('role="tablist"', HTML)
        for tab, panel in (("mis", "panel-instancias-mis"), ("catalogo", "panel-instancias-catalogo")):
            self.assertRegex(
                HTML,
                rf'id="itab-{tab}"[^>]*role="tab"[^>]*aria-selected="(?:true|false)"[^>]*aria-controls="{panel}"',
            )
            self.assertRegex(HTML, rf'id="{panel}"[^>]*role="tabpanel"')
        self.assertIn('aria-labelledby="itab-mis"', HTML)
        self.assertIn('aria-labelledby="itab-catalogo"', HTML)

    def test_ids_originales_siguen_en_su_panel(self):
        mis = re.search(r'id="panel-instancias-mis".*?id="panel-instancias-catalogo"', HTML, flags=re.S)
        cat = re.search(r'id="panel-instancias-catalogo".*?</section>', HTML, flags=re.S)
        self.assertIsNotNone(mis)
        self.assertIsNotNone(cat)
        for x in ("pack-importar", "archivo-pack", "nueva"):
            self.assertIn(f'id="{x}"', HTML, x)
        for x in ("lista-instancias", "buscar", "pack-pista", "pack-zip-campos", "pack-mc",
                  "pack-cargador", "pack-confirmar"):
            self.assertIn(f'id="{x}"', mis.group(0), x)
        for x in ("form-pack-buscar", "pack-q", "pack-busca-mc", "pack-busca-cargador",
                  "pack-buscar", "pack-busca-estado", "lista-packs-catalogo", "pack-catalogo-pista"):
            self.assertIn(f'id="{x}"', cat.group(0), x)

    def test_js_cambia_pestanas_con_aria_y_teclado(self):
        self.assertIn("function mostrarTabInstancias(tab, enfocar = false)", JS)
        self.assertIn('b.setAttribute("aria-selected", activo ? "true" : "false")', JS)
        self.assertIn("b.tabIndex = activo ? 0 : -1", JS)
        self.assertIn('e.key === "ArrowRight"', JS)
        self.assertIn('e.key === "ArrowLeft"', JS)
        self.assertIn('e.key === "Home"', JS)
        self.assertIn('e.key === "End"', JS)
        self.assertIn('mostrarTabInstancias("mis")', JS)
        self.assertIn('instanciasTab: "mis"', JS)

    def test_estilos_de_pestanas_y_pista_del_catalogo(self):
        self.assertIn(".vista-tabs {", CSS)
        self.assertIn(".itab-panel {", CSS)
        self.assertIn('$("pack-catalogo-pista")', JS)


if __name__ == "__main__":
    unittest.main()
