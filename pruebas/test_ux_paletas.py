"""Paleta de color de acento por interfaz y color personalizado."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
PALETAS = (MODULOS / "06f-paletas.js").read_text(encoding="utf-8")
INTERFACES_JS = (MODULOS / "06e-interfaces.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")
NUCLEO = (RAIZ / "nucleo" / "instancias.py").read_text(encoding="utf-8")
MOCK = (RAIZ / "pruebas" / "mock_ui.py").read_text(encoding="utf-8")
CAPTURAS = (RAIZ / "pruebas" / "capturas_ui.mjs").read_text(encoding="utf-8")
VISUAL = (RAIZ / "pruebas" / "test_visual.py").read_text(encoding="utf-8")
NOMBRES = ("interfaz", "ambar", "rosa-hielo", "turquesa", "esmeralda", "brasa", "lavanda", "personalizada")


class PaletasEnInterfaz(unittest.TestCase):
    def test_script_en_orden(self):
        scripts = re.findall(r'<script src="js/([^"]+)"', HTML)
        self.assertIn("06f-paletas.js", scripts)
        self.assertEqual(scripts, sorted(scripts))
        self.assertLess(scripts.index("06e-interfaces.js"), scripts.index("06f-paletas.js"))
        self.assertLess(scripts.index("06f-paletas.js"), scripts.index("06g-badges.js"))

    def test_modal_accesible_y_dialogo_en_apariencia(self):
        self.assertRegex(
            HTML,
            r'<div class="paleta-overlay" id="modal-personalizar" role="dialog" aria-modal="true" '
            r'aria-labelledby="personalizar-titulo" hidden>',
        )
        for ident in (
            "personalizar-titulo", "personalizar-cerrar", "personalizar-interfaz",
            "paleta-color-a", "paleta-color-b", "personalizar-estado", "paleta-actual",
        ):
            self.assertIn(f'id="{ident}"', HTML)
        self.assertIn('id="abrir-personalizar"', HTML)
        radios = re.findall(r'name="ajuste-paleta" value="([^"]+)"', HTML)
        self.assertEqual(radios, list(NOMBRES))
        self.assertRegex(HTML, r'<fieldset class="paleta-tonos" role="radiogroup" aria-label="Paleta de color">')

    def test_css_por_paleta_y_muestras(self):
        for nombre in NOMBRES[1:-1]:
            self.assertRegex(CSS, rf'body\[data-paleta="{nombre}"\]\s*\{{[^}}]*--acento:')
            self.assertRegex(CSS, rf"\.paleta-muestra--{nombre}\s*\{{[^}}]*linear-gradient")
        self.assertIn(".paleta-muestra--personal", CSS)
        self.assertIn(".paleta-tono:has(input:checked)", CSS)
        self.assertIn(".paleta-tono:focus-within", CSS)
        self.assertIn(".paleta-actual {", CSS)
        self.assertIn(".personalizar-caja { max-width: 560px; }", CSS)
        for color in ("#6366f1", "#818cf8", "#4f46e5", "#3b82f6", "#2563eb", "#8b5cf6", "#a855f7", "#c084fc", "#ec4899"):
            self.assertNotIn(color, CSS.lower())

    def test_js_normaliza_y_aplica(self):
        for aguja in (
            "const PALETAS_INFO = Object.freeze({",
            "const PALETA_COLOR_DEF = Object.freeze({ a: \"#f06cb4\", b: \"#a5e6ff\" });",
            "const PALETA_HEX = /^#[0-9a-f]{6}$/i;",
            "function normalizarPaleta(valor)",
            "cuerpo.dataset.paletaInterfaz = interfaz;",
            "cuerpo.dataset.paleta = \"personalizada\";",
            "estilo.setProperty(\"--acento\", a);",
            "estilo.setProperty(\"--acento-2\", b);",
            "PALETA_PROPIO.forEach((prop) => estilo.removeProperty(prop));",
            "function trampaFocoPersonalizar(evento)",
            "if (evento.key !== \"Tab\") return false;",
            "function conectarPaletas()",
            "modal.addEventListener(\"click\", (e) => {",
        ):
            self.assertIn(aguja, PALETAS)
        self.assertNotIn("innerHTML", PALETAS)
        self.assertIn("if (typeof aplicarPaleta === \"function\") aplicarPaleta();", INTERFACES_JS)
        self.assertLess(
            INTERFACES_JS.index("document.body.dataset.interfaz = interfaz;"),
            INTERFACES_JS.index("aplicarPaleta()"),
        )

    def test_enganches_de_eventos(self):
        self.assertIn("conectarPaletas();", EVENTOS)
        self.assertIn("if (trampaFocoPersonalizar(e)) return;", EVENTOS)
        self.assertIn("personalizarAbierto()", EVENTOS)

    def test_captura_nueva_en_motor_visual(self):
        self.assertIn('nombre: "paleta-color"', CAPTURAS)
        self.assertIn('"paleta-color"', VISUAL)
        self.assertIn('S.ajustes.paleta = "interfaz";', CAPTURAS)


class PaletasEnNucleo(unittest.TestCase):
    def test_lista_blanca_y_defectos(self):
        from nucleo import instancias
        self.assertEqual(instancias.PALETAS, NOMBRES)
        self.assertEqual(instancias._AJUSTES_BASE["paleta"], "interfaz")
        self.assertEqual(instancias._AJUSTES_BASE["paleta_a"], "#f06cb4")
        self.assertEqual(instancias._AJUSTES_BASE["paleta_b"], "#a5e6ff")
        self.assertIn('"paleta" in cambios and str(cambios["paleta"]) in PALETAS', NUCLEO)
        self.assertIn("def _hex_color(valor, respaldo: str) -> str:", NUCLEO)

    def test_guarda_rechaza_desconocidos_y_hex_invalidos(self):
        from nucleo.instancias import Instancias
        with tempfile.TemporaryDirectory() as temporal:
            datos = Path(temporal)
            inst = Instancias(datos)
            self.assertEqual(inst.ajustes["paleta"], "interfaz")
            for nombre in NOMBRES:
                inst.cambiar_ajustes({"paleta": nombre})
                self.assertEqual(Instancias(datos).ajustes["paleta"], nombre)
            inst.cambiar_ajustes({"paleta": "neon"})
            self.assertEqual(inst.ajustes["paleta"], NOMBRES[-1])
            inst.cambiar_ajustes({"paleta_a": "#AbCdEf", "paleta_b": "#112233"})
            self.assertEqual(Instancias(datos).ajustes["paleta_a"], "#abcdef")
            self.assertEqual(inst.ajustes["paleta_b"], "#112233")
            inst.cambiar_ajustes({"paleta_a": "rojo", "paleta_b": "#12345"})
            self.assertEqual(inst.ajustes["paleta_a"], "#f06cb4")
            self.assertEqual(inst.ajustes["paleta_b"], "#a5e6ff")
            self.assertNotIn("rojo", json.dumps(inst.ajustes))

    def test_archivo_viejo_recibe_paleta_base(self):
        from nucleo.instancias import Instancias
        with tempfile.TemporaryDirectory() as temporal:
            datos = Path(temporal)
            ruta = datos / "instancias.json"
            ruta.write_text(json.dumps({"ajustes": {"modo": "experto"}, "instancias": {}}), encoding="utf-8")
            aj = Instancias(datos).ajustes
            self.assertEqual((aj["paleta"], aj["paleta_a"], aj["paleta_b"]), ("interfaz", "#f06cb4", "#a5e6ff"))
            ruta.write_text(
                json.dumps({"ajustes": {"paleta": "x", "paleta_a": "y", "paleta_b": None}, "instancias": {}}),
                encoding="utf-8",
            )
            aj = Instancias(datos).ajustes
            self.assertEqual((aj["paleta"], aj["paleta_a"], aj["paleta_b"]), ("interfaz", "#f06cb4", "#a5e6ff"))

    def test_mock_replica_la_lista_blanca(self):
        self.assertIn("PALETAS = (", MOCK)
        self.assertIn('"paleta": "interfaz", "paleta_a": "#f06cb4", "paleta_b": "#a5e6ff"', MOCK)
        self.assertIn('if "paleta" in cuerpo and str(cuerpo["paleta"]) in PALETAS:', MOCK)


if __name__ == "__main__":
    unittest.main()
