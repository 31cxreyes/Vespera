"""Sitio publico: secciones clave, capturas reales y comparativa honesta."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
HTML = (WEB / "index.html").read_text(encoding="utf-8")
CSS = (WEB / "estilo.css").read_text(encoding="utf-8")


def clases_html(texto: str) -> set[str]:
    clases: set[str] = set()
    for m in re.finditer(r'class="([^"]*)"', texto):
        clases.update(x for x in m.group(1).split() if re.fullmatch(r"[A-Za-z_][\w-]*", x))
    return clases


def clases_css(texto: str) -> set[str]:
    sin = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
    return set(re.findall(r"\.([A-Za-z_][\w-]*)", sin))


class SitioWeb(unittest.TestCase):
    def test_secciones_clave(self):
        for ident in ("inicio", "capacidades", "capturas", "comparativa",
                      "descargar", "preguntas", "cambios"):
            self.assertIn(f'id="{ident}"', HTML, ident)
        for ancla in ('href="#capturas"', 'href="#comparativa"', 'href="#preguntas"'):
            self.assertIn(ancla, HTML)
        self.assertIn('data-descargar', HTML)
        self.assertIn("app.js", HTML)

    def test_capturas_reales_existen(self):
        fuentes = re.findall(r'<img[^>]+src="([^"]+)"', HTML)
        self.assertGreaterEqual(len(fuentes), 4)
        for nombre in ("servidor-local.png", "respaldos.png", "instancias.png", "ventana.png"):
            self.assertIn(nombre, fuentes)
        for nombre in fuentes:
            if nombre.startswith("http"):
                continue
            archivo = WEB / nombre
            self.assertTrue(archivo.is_file(), nombre)
            self.assertGreater(archivo.stat().st_size, 20_000, nombre)

    def test_comparativa_honesta(self):
        inicio = HTML.index('id="comparativa"')
        fin = HTML.index('id="descargar"')
        tabla = HTML[inicio:fin]
        self.assertIn("<table", tabla)
        self.assertGreaterEqual(tabla.count('class="marca-no"'), 4)
        for tema in ("Microsoft", "CurseForge", "Linux", "firmado"):
            self.assertIn(tema, tabla)

    def test_requisitos_y_smartscreen(self):
        self.assertIn('class="requisitos"', HTML)
        self.assertIn('class="aviso-smartscreen"', HTML)
        for palabra in ("Windows 10", "Java", "Python", "SmartScreen", "SHA-256"):
            self.assertIn(palabra, HTML)

    def test_preguntas_frecuentes(self):
        inicio = HTML.index('id="preguntas"')
        fin = HTML.index('id="cambios"')
        faq = HTML[inicio:fin]
        self.assertGreaterEqual(faq.count("<details"), 6)
        self.assertGreaterEqual(faq.count("<summary>"), 6)
        for tema in ("cuenta de Microsoft", "Java o Python", "Linux", "SmartScreen",
                     "telemetr", "oficial de Minecraft"):
            self.assertIn(tema, faq)

    def test_clases_del_html_tienen_regla(self):
        usadas = clases_html(HTML)
        definidas = clases_css(CSS)
        faltan = sorted(c for c in usadas if c not in definidas)
        self.assertEqual(faltan, [])

    def test_acentos_bien_codificados(self):
        self.assertNotIn("\ufffd", HTML)
        self.assertIn("versión", HTML)


if __name__ == "__main__":
    unittest.main()
