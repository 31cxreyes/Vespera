"""Pestanas de Musica accesibles: tablist, aria-selected, roving tabindex y flechas."""

from __future__ import annotations

import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
JS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted((RAIZ / "ui" / "js").glob("*.js"))
)


class InstanciasFavoritasAccesibles(unittest.TestCase):
    def test_orden_con_etiqueta_y_estrella_con_aria_pressed(self):
        self.assertRegex(HTML, r'<select id="instancias-orden"[^>]*aria-label="Ordenar instancias"')
        self.assertIn('estrella.setAttribute("aria-label", "Favorita");', JS)
        self.assertIn('estrella.setAttribute("aria-pressed", favorita ? "true" : "false");', JS)
        self.assertIn('const estrella = document.createElement("button");', JS)
        self.assertIn("estrella.type = \"button\";", JS)
        self.assertIn('const tarjeta = document.createElement("div");', JS)
        self.assertIn("tarjeta.append(principal, estrella);", JS)
        self.assertIn("deNuevo.focus({ preventScroll: true });", JS)

    def test_estrella_y_orden_con_foco_visible_y_objetivo_tactil(self):
        self.assertRegex(CSS, r"\.item-fav:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)")
        self.assertRegex(CSS, r"\.instancias-orden:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)")
        self.assertRegex(CSS, r"\.item-fav\s*\{[^}]*min-width:\s*36px")
        self.assertRegex(CSS, r"\.item-fav\s*\{[^}]*min-height:\s*36px")
        self.assertRegex(CSS, r"\.item-instancia-principal:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)")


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


class PestanasDeAjustesAccesibles(unittest.TestCase):
    def test_cinco_pestanas_con_telefono_visible_en_basico(self):
        self.assertRegex(
            HTML,
            r'<button[^>]*id="ajustes-tab-telefono"[^>]*role="tab"[^>]*aria-controls="ajustes-panel-telefono"',
        )
        self.assertNotRegex(
            HTML,
            r'<button[^>]*id="ajustes-tab-telefono"[^>]*solo-experto',
        )
        self.assertRegex(
            HTML,
            r'<button[^>]*solo-experto[^>]*id="ajustes-tab-avanzado"[^>]*data-solo-experto="1"',
        )
        self.assertRegex(
            HTML,
            r'<div class="aj-panel" id="ajustes-panel-telefono" role="tabpanel" aria-labelledby="ajustes-tab-telefono">',
        )
        orden = [
            "cuenta", "apariencia", "instancia", "telefono", "avanzado",
        ]
        posiciones = [HTML.index(f'id="ajustes-tab-{s}"') for s in orden]
        self.assertEqual(posiciones, sorted(posiciones))

    def test_roving_tabs_generico_para_cinco(self):
        self.assertIn("function ajustesTabsVisibles()", JS)
        self.assertIn("b.tabIndex = esActivo ? 0 : -1;", JS)
        self.assertIn("tabs[(i + 1) % tabs.length]", JS)
        self.assertIn("tabs[(i - 1 + tabs.length) % tabs.length]", JS)
        self.assertIn("destino = tabs[0]", JS)
        self.assertIn("destino = tabs[tabs.length - 1]", JS)
        self.assertIn("mostrarSeccionAjustes(destino.dataset.ajustesSeccion, true)", JS)

    def test_telefono_sin_solo_experto_y_pasos_semanticos(self):
        self.assertRegex(HTML, r'<ol class="telefono-pasos" aria-label="[^"]+"')
        self.assertRegex(HTML, r'<label for="telefono-nombre">[^<]+</label>')
        self.assertIn('id="telefono-copiado" role="status" aria-live="polite"', HTML)
        self.assertRegex(HTML, r'<div class="telefono-qr-lienzo" id="telefono-qr-lienzo" role="img" aria-label="[^"]+"')
        self.assertNotRegex(HTML, r'id="telefono-enlace"[^>]*aria-label')


class InterfazAccesible(unittest.TestCase):
    def test_selector_con_radiogroup_y_radios_nativos(self):
        self.assertIn('role="radiogroup" aria-label="Estilo de interfaz"', HTML)
        for valor, etiqueta in (
            ("vespera", "Vespera"), ("aurora", "Aurora"),
            ("estacion", "Estación"), ("nocturna", "Nocturna"),
        ):
            self.assertRegex(
                HTML,
                rf'<input type="radio" name="ajuste-interfaz" value="{valor}" aria-label="{etiqueta}"',
            )
        self.assertEqual(HTML.count('<label class="interfaz-opcion">'), 4)

    def test_foco_visible_y_pista_de_guardado(self):
        self.assertRegex(CSS, r"\.interfaz-opcion:focus-within\s*\{[^}]*outline:\s*2px solid var\(--acento\)")
        self.assertRegex(HTML, r'<p class="pista aj-guardado" id="ajuste-interfaz-estado" role="status" aria-live="polite">')

    def test_navegacion_conserva_nombres_accesibles(self):
        for vista, etiqueta in (
            ("inicio", "Inicio"), ("instancias", "Instancias"), ("mundos", "Mundos"),
            ("servidores", "Servidores"), ("ajustes", "Ajustes"),
        ):
            self.assertRegex(HTML, rf'<button type="button" class="sb-item[^"]*" data-vista="{vista}" aria-label="{etiqueta}">')


if __name__ == "__main__":
    unittest.main()
