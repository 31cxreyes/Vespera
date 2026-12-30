"""Pestanas de Instancias: Mis instancias y Catalogo de modpacks en la misma vista."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
JS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted(MODULOS.glob("*.js"))
)
INSTANCIAS = (MODULOS / "02-instancias.js").read_text(encoding="utf-8")
PREFERENCIAS = (MODULOS / "02b-instancias-preferencias.js").read_text(encoding="utf-8")
ARRANQUE = (MODULOS / "13-arranque.js").read_text(encoding="utf-8")
JUEGO = (MODULOS / "05-jugar.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")
CAPTURAS = (RAIZ / "pruebas" / "capturas_ui.mjs").read_text(encoding="utf-8")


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


class OrdenYFavoritas(unittest.TestCase):
    def test_select_de_orden_en_la_cabecera_sobre_las_pestanas(self):
        self.assertRegex(HTML, r'<select id="instancias-orden"[^>]*aria-label="Ordenar instancias"')
        orden = HTML.index('id="instancias-orden"')
        self.assertLess(HTML.index('id="vista-instancias"'), orden)
        self.assertLess(HTML.index('class="vista-botones"'), orden)
        self.assertLess(orden, HTML.index('id="pack-importar"'))
        self.assertLess(orden, HTML.index('id="nueva"'))
        self.assertLess(orden, HTML.index('id="instancias-tabs"'))
        self.assertLess(HTML.index('id="instancias-tabs"'), HTML.index('id="panel-instancias-mis"'))
        bloque = HTML[HTML.index('<select id="instancias-orden"'):]
        bloque = bloque[:bloque.index("</select>")]
        opciones = re.findall(r'<option value="([^"]+)">([^<]+)</option>', bloque)
        self.assertEqual(opciones, [("recientes", "Recientes"), ("nombre", "Nombre"), ("version", "Versión")])
        self.assertNotIn("solo-experto", bloque)
        self.assertNotIn("oculto", bloque)
        self.assertIn('<script src="js/02b-instancias-preferencias.js"></script>', HTML)

    def test_orden_por_defecto_y_por_modo(self):
        self.assertIn('instanciasOrden: "recientes"', JS)
        self.assertIn('const ORDENES_INSTANCIAS = ["recientes", "nombre", "version"];', PREFERENCIAS)
        self.assertIn('selector.value = orden;', PREFERENCIAS)
        self.assertIn('S.instanciasOrden = ORDENES_INSTANCIAS.includes(selector.value) ? selector.value : "recientes";', PREFERENCIAS)
        self.assertIn('conectarPreferenciasInstancias();', EVENTOS)
        self.assertIn('sincronizarControlOrden();', INSTANCIAS)
        # el selector se oculta solo cuando la pestaña activa es el catálogo
        self.assertIn('orden.classList.toggle("oculto", clave !== "mis");', INSTANCIAS)
        self.assertIn('orden.hidden = clave !== "mis";', INSTANCIAS)

    def test_ordenar_es_pura_y_no_muta_instancias(self):
        self.assertIn("function ordenarInstancias(lista, favoritas, recientes, modo)", PREFERENCIAS)
        inicio = PREFERENCIAS.index("function ordenarInstancias(")
        fin = PREFERENCIAS.index("function conectarPreferenciasInstancias()")
        cuerpo = PREFERENCIAS[inicio:fin]
        self.assertIn(".map((instancia, indice) =>", cuerpo)
        self.assertIn(".sort((a, b) =>", cuerpo)
        self.assertIn("return d || a.indice - b.indice;", cuerpo)
        self.assertIn("favoritas", cuerpo)
        self.assertIn("criterio === \"nombre\"", cuerpo)
        self.assertIn("criterio === \"version\"", cuerpo)
        self.assertNotIn("S.instancias.sort", JS.replace(" ", ""))
        self.assertNotIn("S.instancias.reverse", JS.replace(" ", ""))
        # en pintarRail se ordena la copia filtrada, sin tocar S.instancias ni S.filtro
        rail = INSTANCIAS[INSTANCIAS.index("function pintarRail()"):INSTANCIAS.index("// ------------------------------------------------------------------ hero")]
        self.assertIn("const filtradas = todas.filter(", rail)
        self.assertIn("const visibles = ordenarInstancias(filtradas, S.favoritas, S.recientes, S.instanciasOrden);", rail)
        self.assertNotIn("S.instancias =", rail)
        self.assertNotIn("S.filtro =", rail)
        self.assertIn("if (!visibles.length)", rail)

    def test_favoritas_primero_en_los_tres_modos(self):
        inicio = PREFERENCIAS.index("function ordenarInstancias(")
        fin = PREFERENCIAS.index("function conectarPreferenciasInstancias()")
        cuerpo = PREFERENCIAS[inicio:fin]
        self.assertLess(cuerpo.index("const fa = favs.has(a.clave) ? 0 : 1;"), cuerpo.index("if (criterio === \"nombre\")"))
        self.assertIn("if (fa !== fb) return fa - fb;", cuerpo)
        self.assertIn("compararVersionesInstancia(vb, va)", cuerpo)
        self.assertIn("(Number(rec[b.clave]) || 0) - (Number(rec[a.clave]) || 0)", cuerpo)
        self.assertIn("const porNombre = (a, b) =>", cuerpo)

    def test_estrella_hermana_valida_con_aria_pressed_y_foco(self):
        inicio = INSTANCIAS.index("function tarjetaInstancia(")
        fin = INSTANCIAS.index("function mostrarTabInstancias(")
        cuerpo = INSTANCIAS[inicio:fin]
        self.assertIn('const tarjeta = document.createElement("div");', cuerpo)
        self.assertIn('tarjeta.className = `item-instancia${S.activa && i.id === S.activa.id ? " activo" : ""}`;', cuerpo)
        self.assertIn("tarjeta.dataset.id = clave;", cuerpo)
        self.assertIn('const principal = document.createElement("button");', cuerpo)
        self.assertIn('principal.className = "item-instancia-principal";', cuerpo)
        self.assertIn('const estrella = document.createElement("button");', cuerpo)
        self.assertIn('estrella.className = "item-fav";', cuerpo)
        self.assertIn('estrella.setAttribute("aria-label", "Favorita");', cuerpo)
        self.assertIn('estrella.setAttribute("aria-pressed", favorita ? "true" : "false");', cuerpo)
        self.assertIn("tarjeta.append(principal, estrella);", cuerpo)
        self.assertIn("e.stopPropagation();", cuerpo)
        self.assertIn("if (e.target instanceof Element && e.target.closest(\".item-fav\")) return;", cuerpo)
        self.assertIn("alternarFavoritaInstancia(clave);", cuerpo)
        self.assertIn("deNuevo.focus({ preventScroll: true });", cuerpo)
        self.assertNotIn("b.appendChild(estrella)", cuerpo)
        self.assertNotIn("principal.appendChild(estrella)", cuerpo)
        self.assertIn('tarjeta.addEventListener("click"', cuerpo)
        # Enter/Space los dispara el <button> nativo
        self.assertNotIn("tabindex", cuerpo.lower())
        self.assertNotIn("onkeydown", cuerpo.lower())

    def test_persistencia_namespaced_defensiva_con_id_estable(self):
        for clave in (
            '"vespera.instancias.favoritas"',
            '"vespera.instancias.recientes"',
            '"vespera.instancias.orden"',
        ):
            self.assertIn(clave, PREFERENCIAS)
        self.assertIn("function claveInstanciaSegura(id)", PREFERENCIAS)
        self.assertIn("function leerAlmacenInstancias(clave)", PREFERENCIAS)
        self.assertIn("function escribirAlmacenInstancias(clave, valor)", PREFERENCIAS)
        self.assertRegex(PREFERENCIAS, r"try\s*\{[^}]*localStorage\.getItem")
        self.assertRegex(PREFERENCIAS, r"try\s*\{[^}]*localStorage\.setItem")
        self.assertIn("JSON.parse(crudoFavoritas)", PREFERENCIAS)
        self.assertIn("if (Array.isArray(lista))", PREFERENCIAS)
        self.assertIn("if (datos && typeof datos === \"object\" && !Array.isArray(datos))", PREFERENCIAS)
        self.assertIn("claveInstanciaSegura(i.id)", INSTANCIAS)
        self.assertNotIn("claveInstanciaSegura(i.nombre)", PREFERENCIAS)
        self.assertNotIn("i.name", PREFERENCIAS)
        self.assertNotIn("Guardando", PREFERENCIAS)
        # S.favoritas / S.recientes viven en memoria aunque falle localStorage
        self.assertIn('S.favoritas = favoritas;', PREFERENCIAS)
        self.assertIn('S.recientes = recientes;', PREFERENCIAS)
        self.assertNotIn("localStorage.setItem", INSTANCIAS)

    def test_purga_ids_ausentes_al_recargar_y_pintar(self):
        self.assertIn("function purgarPreferenciasInstancias()", PREFERENCIAS)
        self.assertIn("if (!S.instanciasCargadas) return;", PREFERENCIAS)
        self.assertIn("const validas = new Set((S.instancias || []).map((i) => claveInstanciaSegura(i.id)).filter(Boolean));", PREFERENCIAS)
        self.assertIn(".filter((id) => validas.has(id));", PREFERENCIAS)
        self.assertIn("if (validas.has(id)) recientes[id] = previos[id];", PREFERENCIAS)
        self.assertIn("cargarPreferenciasInstancias();\n  purgarPreferenciasInstancias();", INSTANCIAS)
        self.assertIn("S.instanciasCargadas = true;", ARRANQUE)
        self.assertIn("S.instanciasCargadas = true;", JUEGO)
        # pintarRail no marca recientes: solo seleccionar y jugar
        rail = INSTANCIAS[INSTANCIAS.index("function pintarRail()"):INSTANCIAS.index("// ------------------------------------------------------------------ hero")]
        self.assertNotIn("marcarRecienteInstancia", rail)
        seleccionar = INSTANCIAS[INSTANCIAS.index("async function seleccionar(id)"):INSTANCIAS.index("async function cargarMundos()")]
        self.assertEqual(seleccionar.count("marcarRecienteInstancia("), 1)
        self.assertIn("marcarRecienteInstancia(i.id);", seleccionar)
        jugar = JUEGO[JUEGO.index("async function jugar()"):JUEGO.index("// El botón Jugar siempre abre")]
        self.assertEqual(jugar.count("marcarRecienteInstancia("), 1)
        self.assertIn("marcarRecienteInstancia(S.activa.id);", jugar)
        self.assertIn("function marcarRecienteInstancia(id)", PREFERENCIAS)
        self.assertIn("const MAX_RECIENTES_INSTANCIAS = 40;", PREFERENCIAS)
        self.assertIn(".slice(0, MAX_RECIENTES_INSTANCIAS);", PREFERENCIAS)

    def test_estilos_premium_de_orden_estrella_y_foco(self):
        for regla in (
            r"\.item-instancia-principal\s*\{",
            r"\.item-instancia-principal:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)",
            r"\.item-fav\s*\{[^}]*width:\s*36px[^}]*height:\s*36px",
            r"\.item-fav:hover\s*\{",
            r'\.item-fav\[aria-pressed="true"\]\s*\{',
            r"\.item-fav:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)",
            r"\.instancias-orden\s*\{",
            r"\.instancias-orden:hover\s*\{",
            r"\.instancias-orden:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)",
        ):
            self.assertRegex(CSS, regla)
        self.assertNotIn("modo-basico .item-fav", CSS)
        self.assertNotIn("modo-basico .instancias-orden", CSS)
        # la estrella táctil mide al menos 24 px y el item conserva su aspecto
        fav = CSS[CSS.index(".item-fav {"):]
        fav = fav[:fav.index("}")]
        self.assertRegex(fav, r"min-width:\s*36px")
        self.assertRegex(fav, r"min-height:\s*36px")
        self.assertIn(".item-instancia {", CSS)
        self.assertIn(".item-instancia.activo {", CSS)

    def test_captura_visual_de_instancias_prueba_orden_favoritas_y_persistencia(self):
        self.assertIn('nombre: "instancias-favoritos"', CAPTURAS)
        bloque = CAPTURAS[CAPTURAS.index('nombre: "instancias-favoritos"'):]
        bloque = bloque[:bloque.index('nombre: "instancias-catalogo"')]
        for aguja in (
            "instancias-orden", "porNombre", "aria-pressed", "localStorage.getItem",
            "vespera.instancias.favoritas", "vespera.instancias.recientes",
            "marcarRecienteInstancia", "seleccionar(\"aventura\")", "data-fav-id",
            "reiniciarPreferenciasInstancias",
        ):
            self.assertIn(aguja, bloque)
        self.assertIn("reiniciarPreferenciasInstancias()", CAPTURAS[:CAPTURAS.index("const ESTADOS")])


if __name__ == "__main__":
    unittest.main()
