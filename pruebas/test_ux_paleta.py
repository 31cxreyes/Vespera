"""Paleta de comandos (Ctrl+K) y hoja de atajos (?)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
PALETA = (MODULOS / "12c-paleta-atajos.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")
MOCK = (RAIZ / "pruebas" / "mock_ui.py").read_text(encoding="utf-8")
CAPTURAS = (RAIZ / "pruebas" / "capturas_ui.mjs").read_text(encoding="utf-8")


class PaletaYAtajos(unittest.TestCase):
    def test_script_en_orden(self):
        scripts = re.findall(r'<script src="js/([^"]+)"', HTML)
        self.assertIn("12c-paleta-atajos.js", scripts)
        self.assertEqual(scripts, sorted(scripts))

    def test_disparadores_en_barra(self):
        self.assertRegex(
            HTML,
            r'<button type="button" class="barra-accion" id="abrir-paleta" '
            r'aria-label="Paleta de comandos Ctrl K" aria-keyshortcuts="Control\+K Meta\+K"',
        )
        self.assertRegex(
            HTML,
            r'<button type="button" class="barra-accion barra-accion-atajos" id="abrir-atajos" '
            r'aria-label="Atajos de teclado \(\?\)" aria-keyshortcuts="\?"',
        )

    def test_atajos_globales_fluyen_sobre_las_trampas(self):
        bloque = EVENTOS[EVENTOS.index('document.addEventListener("keydown"'):]
        self.assertIn('(e.key === "k" || e.key === "K")', bloque)
        self.assertIn('e.key === "?"', bloque)
        self.assertLess(bloque.index('e.key === "?"'), bloque.index("trampaFocoPaleta(e)"))
        self.assertIn("if (trampaFocoPaleta(e)) return;", bloque)
        self.assertIn("if (trampaFocoDescargas(e)) return;", bloque)
        self.assertIn("if (trampaFocoAtajos(e)) return;", bloque)

    def test_paleta_combobox_accesible(self):
        self.assertRegex(
            HTML,
            r'<input id="paleta-q" class="paleta-q" type="text" role="combobox" aria-expanded="true" '
            r'aria-controls="paleta-lista" aria-autocomplete="list" aria-label="Buscar comando"',
        )
        self.assertIn('<div class="paleta-lista" id="paleta-lista" role="listbox"', HTML)
        self.assertIn('op.setAttribute("role", "option");', PALETA)
        self.assertIn('op.setAttribute("aria-selected", indice === PA.activo ? "true" : "false");', PALETA)
        self.assertIn('input.setAttribute("aria-activedescendant", op.id);', PALETA)
        self.assertIn("moverPaletaActivo(1)", PALETA)
        self.assertIn("moverPaletaActivo(-1)", PALETA)
        self.assertIn("return false;", PALETA)

    def test_comandos_reales_y_tope_con_total(self):
        for aguja in (
            'agregar("Acciones", "Ver descargas"',
            '"Nueva instancia"',
            '"Importar modpack"',
            '"Buscar actualizaciones de mods"',
            '"Comprobar actualización de Vespera"',
            '"Ver atajos de teclado"',
            '"Limpiar historial de descargas"',
        ):
            self.assertIn(aguja, PALETA)
        self.assertIn("const MAX_PALETA_VISIBLES = 80;", PALETA)
        self.assertIn("PA.total = filtrados.length;", PALETA)
        self.assertIn("await jugarMenu();", PALETA)
        self.assertIn('${jugandoAqui ? "Cerrar juego" : "Jugar"} en ${i.nombre}', PALETA)
        self.assertLess(
            PALETA.index('agregar("Acciones", "Ver descargas"'),
            PALETA.index('if (vistaPermitida("ajustes"))'),
        )
        self.assertNotIn("AZ.descarga = null", PALETA)
        self.assertNotIn("innerHTML", PALETA)

    def test_hoja_de_atajos(self):
        self.assertRegex(
            HTML,
            r'<div class="atajos-overlay" id="modal-atajos" role="dialog" aria-modal="true" '
            r'aria-labelledby="atajos-titulo" hidden>',
        )
        for texto in ("Ctrl", "Abrir la paleta de comandos", "Ver esta hoja de atajos", "Shift", "F10"):
            self.assertIn(texto, HTML)
        self.assertIn("atajos-fila", HTML)
        self.assertIn(".atajos-fila", CSS)
        self.assertIn("trampaFocoAtajos", PALETA)

    def test_capturas_y_mock_para_ola5(self):
        for estado in (
            '"instancias-menu"', '"descargas-panel"', '"inicio-badges"',
            '"barra-version"', '"paleta-command"', '"atajos-hoja"',
        ):
            self.assertIn(f"nombre: {estado}", CAPTURAS)
        self.assertIn("reiniciarMenuInstancias()", CAPTURAS[:CAPTURAS.index("const ESTADOS")])
        self.assertIn("reiniciarDescargas()", CAPTURAS[:CAPTURAS.index("const ESTADOS")])
        self.assertIn("reiniciarPaletaAtajos()", CAPTURAS[:CAPTURAS.index("const ESTADOS")])
        self.assertIn("reiniciarBarraNuevaVersion()", CAPTURAS[:CAPTURAS.index("const ESTADOS")])
        self.assertIn('"/api/mods/actualizaciones"', MOCK)
        self.assertIn('"/api/_mock/actualizaciones"', MOCK)
        self.assertIn('"/api/_mock/version"', MOCK)


if __name__ == "__main__":
    unittest.main()
