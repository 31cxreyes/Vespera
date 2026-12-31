"""Badges de actualizaciones de mods y barra fina de nueva version."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
BADGES = (MODULOS / "06g-badges.js").read_text(encoding="utf-8")
MUNDOS = (MODULOS / "03-mundos.js").read_text(encoding="utf-8")
LOTE = (MODULOS / "03b-mods-lote.js").read_text(encoding="utf-8")
INSTANCIAS = (MODULOS / "02-instancias.js").read_text(encoding="utf-8")
ACTUALIZADOR = (MODULOS / "11-actualizador.js").read_text(encoding="utf-8")
ARRANQUE = (MODULOS / "13-arranque.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")


class BadgesYBarraVersion(unittest.TestCase):
    def test_script_en_orden(self):
        scripts = re.findall(r'<script src="js/([^"]+)"', HTML)
        self.assertIn("06g-badges.js", scripts)
        self.assertEqual(scripts, sorted(scripts))

    def test_badge_en_navegacion_y_chip_en_hero(self):
        mods = HTML[HTML.index('data-vista="mods"'):]
        mods = mods[:mods.index("</button>")]
        self.assertIn('class="sb-badge oculto"', mods)
        self.assertIn('aria-hidden="true"', mods)
        self.assertRegex(HTML, r'<p class="hero-chip oculto" id="hero-mods-actualizaciones"></p>')
        self.assertIn('if (typeof pintarBadgesMods === "function") pintarBadgesMods();', INSTANCIAS)
        self.assertIn("if (typeof pintarBadgesMods === \"function\") pintarBadgesMods();", ARRANQUE)

    def test_badge_cuenta_y_etiqueta_dinamica(self):
        self.assertIn('badge.textContent = n > 99 ? "99+" : String(n);', BADGES)
        self.assertIn('badge.classList.toggle("oculto", n === 0);', BADGES)
        self.assertIn('item.classList.toggle("sb-item-con-badge", n > 0);', BADGES)
        self.assertIn('n ? `Mods, ${n} actualizaci', BADGES)
        self.assertIn('chip.classList.toggle("oculto", n === 0);', BADGES)
        self.assertIn("pintarBadgesMods()", MUNDOS)

    def test_revision_silenciosa_con_enfriamiento_y_cache(self):
        self.assertIn("const REV_MODS = { firma: \"\", temporizador: 0, ultima: {}, cache: {} };", MUNDOS)
        self.assertIn("REV_MODS_ESPERA_MS = 5 * 60 * 1000", MUNDOS)
        self.assertIn("REV_MODS.cache[instancia] = {", MUNDOS)
        self.assertIn("const guardadas = REV_MODS.cache[idPedido];", MUNDOS)
        self.assertIn("cargarActualizacionesMods(true)", MUNDOS)
        self.assertIn("if (!silencioso) aviso(", MUNDOS)
        self.assertIn('REV_MODS.firma = "";', MUNDOS)
        self.assertIn("delete REV_MODS.ultima[instancia];", MUNDOS)
        self.assertIn("programarReintentoRevisionMods(instancia);", MUNDOS)

    def test_actualizar_todo_en_la_lista_de_actualizaciones(self):
        self.assertIn('id="mods-actualizar-todo"', HTML)
        self.assertIn('$("mods-actualizar-todo").addEventListener("click", actualizarTodosMods);', EVENTOS)
        self.assertIn("async function actualizarTodosMods()", LOTE)
        self.assertIn("const pendientes = (S.actualizacionesMods || []).slice();", LOTE)
        self.assertIn('{ recargar: false }', LOTE)
        self.assertIn("boton.disabled = true;", LOTE)
        self.assertIn('if (!S.activa || S.activa.id !== idInst) break;', LOTE)
        self.assertIn("else if (hechos) aviso(", LOTE)

    def test_barra_de_nueva_version(self):
        self.assertRegex(
            HTML,
            r'<div class="barra-nueva-version" id="barra-nueva-version" role="region" '
            r'aria-label="Nueva versión de Vespera" hidden>',
        )
        for ident in (
            "barra-nueva-version-texto", "barra-nueva-version-ver", "barra-nueva-version-cerrar",
        ):
            self.assertIn(f'id="{ident}"', HTML)
        self.assertIn('const CLAVE_VERSION_DESCARTADA = "vespera.actualizador.version-descartada";', BADGES)
        self.assertIn("if (normal(nueva) === normal(actual)) return \"\";", BADGES)
        self.assertIn("document.body.classList.toggle(\"con-barra-version\", visible);", BADGES)
        self.assertIn('if (typeof pintarBarraNuevaVersion === "function") pintarBarraNuevaVersion();', ACTUALIZADOR)
        self.assertIn("conectarBarraNuevaVersion();", EVENTOS)

    def test_css_coherente_en_las_cuatro_interfaces(self):
        for regla in (
            r"\.sb-badge\s*\{[^}]*var\(--acento\)",
            r"\.sb-item-con-badge\s*\{[^}]*position:\s*relative",
            r"\.hero-chip\s*\{[^}]*var\(--acento-borde\)",
            r"\.barra-nueva-version\s*\{[^}]*position:\s*fixed",
            r"body\.con-barra-version \.contenido\s*\{[^}]*top:",
            r'body\.con-barra-version\[data-interfaz="aurora"\] \.contenido',
            r'body\.con-barra-version\[data-interfaz="estacion"\] \.contenido',
            r'body\.con-barra-version\[data-interfaz="nocturna"\] \.contenido',
            r'body\[data-interfaz="aurora"\] \.sb-badge\s*\{[^}]*position:\s*static',
        ):
            self.assertRegex(CSS, regla)


if __name__ == "__main__":
    unittest.main()
