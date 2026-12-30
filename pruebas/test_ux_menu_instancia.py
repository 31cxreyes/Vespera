"""Menu contextual por instancia: clic derecho, teclado y acciones reales."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
MENU = (MODULOS / "02c-menu-instancia.js").read_text(encoding="utf-8")
INSTANCIAS = (MODULOS / "02-instancias.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")


class MenuContextualInstancia(unittest.TestCase):
    def test_script_cargado_en_orden(self):
        scripts = re.findall(r'<script src="js/([^"]+)"', HTML)
        self.assertIn("02c-menu-instancia.js", scripts)
        self.assertEqual(scripts, sorted(scripts))

    def test_contenedor_semantico_oculto(self):
        self.assertRegex(HTML, r'<div class="menu-contextual" id="menu-instancia" role="menu"[^>]*hidden>')
        self.assertIn(".menu-contextual[hidden] { display: none; }", CSS)

    def test_acciones_del_menu(self):
        for accion, texto in (
            ("jugar", "Jugar"),
            ("carpeta", "Abrir carpeta"),
            ("ajustes", "Ajustes de la instancia"),
            ("duplicar", "Duplicar instancia"),
            ("exportar", "Exportar .mrpack"),
            ("eliminar", "Eliminar instancia"),
        ):
            self.assertIn(f'agregar("{accion}", "{texto}"', MENU)
        self.assertIn('"Quitar de favoritas"', MENU)
        self.assertIn('"Marcar como favorita"', MENU)
        self.assertIn('b.className = `menu-item${peligro ? " menu-item-peligro" : ""}`;', MENU)

    def test_teclado_y_roles(self):
        self.assertIn('b.setAttribute("role", "menuitem");', MENU)
        self.assertIn('sep.setAttribute("role", "separator");', MENU)
        for tecla in ("Escape", "Tab", "ArrowDown", "ArrowUp", "Home", "End"):
            self.assertIn(f'evento.key === "{tecla}"', MENU)
        self.assertIn("trampaFocoMenuInstancia(e)", EVENTOS)
        self.assertIn("trampaFocoMenuInstancia", MENU)

    def test_apertura_por_raton_y_teclado(self):
        self.assertIn('tarjeta.addEventListener("contextmenu"', INSTANCIAS)
        self.assertIn('(e.shiftKey && e.key === "F10")', INSTANCIAS)
        self.assertIn('e.key === "ContextMenu"', INSTANCIAS)
        self.assertIn("abrirMenuInstancia(", INSTANCIAS)
        self.assertIn("e.preventDefault();", INSTANCIAS)

    def test_css_del_menu_usa_tokens(self):
        bloque = CSS[CSS.index(".menu-contextual {"):]
        bloque = bloque[:bloque.index(".dl-overlay")]
        self.assertIn("position: fixed", bloque)
        self.assertIn("z-index: var(--z-menu)", bloque)
        self.assertIn("background: var(--panel-solido)", bloque)
        self.assertIn("box-shadow: var(--sombra-alta)", bloque)
        self.assertIn(".menu-item:hover, .menu-item:focus-visible", bloque)
        self.assertIn(".menu-item-peligro", bloque)
        self.assertIn(".menu-sep", bloque)

    def test_sin_html_dinamico_ni_reintento_ciego(self):
        self.assertNotIn("innerHTML", MENU)
        self.assertIn("await seleccionar(idReal)", MENU)
        self.assertIn("return esActiva();", MENU)
        self.assertIn('await enviar("/api/abrir", { instancia: idReal, que: "juego" })', MENU)
        self.assertIn("await jugarMenu();", MENU)
        self.assertNotIn("await jugar();", MENU)
        self.assertIn("await borrarInstancia(idReal);", MENU)


if __name__ == "__main__":
    unittest.main()
