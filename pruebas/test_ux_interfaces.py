"""Cuatro interfaces intercambiables: selector, aplicacion, persistencia y capturas."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
JS = "\n".join(p.read_text(encoding="utf-8") for p in sorted(MODULOS.glob("*.js")))
NUCLEO = (MODULOS / "01-nucleo.js").read_text(encoding="utf-8")
FONDO = (MODULOS / "06-ajustes-fondo.js").read_text(encoding="utf-8")
INTERFACES_JS = (MODULOS / "06e-interfaces.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")
ARRANQUE = (MODULOS / "13-arranque.js").read_text(encoding="utf-8")
CAPTURAS = (RAIZ / "pruebas" / "capturas_ui.mjs").read_text(encoding="utf-8")
VISUAL = (RAIZ / "pruebas" / "test_visual.py").read_text(encoding="utf-8")
MOCK = (RAIZ / "pruebas" / "mock_ui.py").read_text(encoding="utf-8")

VARIANTES = ("vespera", "aurora", "estacion", "nocturna")
TEXTOS = {
    "Vespera": "Barra lateral con etiquetas: la vista clásica.",
    "Aurora": "Navegación superior despejada, más ancho para jugar.",
    "Estación": "Riel mínimo de iconos y menos aire: modo concentración.",
    "Nocturna": "Dock inferior con accesos grandes y directos.",
}
_INICIO = HTML.index('id="vista-ajustes"')
VISTA_AJUSTES = HTML[_INICIO:HTML.index("</section>", _INICIO)]
_AP = VISTA_AJUSTES.index('id="ajustes-panel-apariencia"')
PANEL_APARIENCIA = VISTA_AJUSTES[_AP:]


def radios_interfaz() -> list[str]:
    return re.findall(r'<input\b[^>]*name="ajuste-interfaz"[^>]*>', PANEL_APARIENCIA)


class SelectorDeInterfaz(unittest.TestCase):
    def test_body_arranca_en_vespera(self):
        self.assertRegex(HTML, r'<body\b[^>]*data-interfaz="vespera"')

    def test_cuatro_radios_nativos_en_apariencia(self):
        radios = radios_interfaz()
        self.assertEqual(len(radios), 4)
        valores = [re.search(r'value="([^"]+)"', r).group(1) for r in radios]
        self.assertEqual(tuple(valores), VARIANTES)
        for radio in radios:
            self.assertIn('type="radio"', radio)
        marcados = [r for r in radios if re.search(r"\bchecked\b", r)]
        self.assertEqual(len(marcados), 1)
        self.assertIn('value="vespera"', marcados[0])

    def test_radiogroup_con_etiqueta_y_nombres_accesibles(self):
        self.assertIn('<div class="interfaz-opciones" role="radiogroup" aria-label="Estilo de interfaz">', PANEL_APARIENCIA)
        for nombre in TEXTOS:
            self.assertIn(f'aria-label="{nombre}"', PANEL_APARIENCIA)
        self.assertEqual(HTML.count('class="interfaz-opcion"'), 4)
        self.assertEqual(HTML.count('<label class="interfaz-opcion">'), 4)

    def test_textos_aprobados(self):
        self.assertIn(
            "Elegí cómo querés ver Vespera: probá las cuatro y quedate con la que más te guste.",
            PANEL_APARIENCIA,
        )
        for nombre, desc in TEXTOS.items():
            self.assertIn(f'<span class="interfaz-nombre">{nombre}</span>', PANEL_APARIENCIA)
            self.assertIn(f'<span class="interfaz-desc">{desc}</span>', PANEL_APARIENCIA)

    def test_cada_opcion_tiene_muestra_de_color(self):
        for variante in VARIANTES:
            self.assertIn(f'class="interfaz-muestra interfaz-muestra--{variante}"', PANEL_APARIENCIA)

    def test_bloque_aparece_solo_en_apariencia_y_antes_del_fondo(self):
        self.assertEqual(HTML.count('name="ajuste-interfaz"'), 4)
        self.assertNotIn('name="ajuste-interfaz"', VISTA_AJUSTES[:_AP])
        self.assertLess(PANEL_APARIENCIA.index("interfaz-opciones"), PANEL_APARIENCIA.index("Fondo de pantalla"))

    def test_pista_de_guardado_accesible(self):
        m = re.search(r'<p\b[^>]*id="ajuste-interfaz-estado"[^>]*>', PANEL_APARIENCIA)
        self.assertIsNotNone(m)
        tag = m.group(0)
        self.assertIn('class="pista aj-guardado"', tag)
        self.assertIn('role="status"', tag)
        self.assertIn('aria-live="polite"', tag)

    def test_modulo_cargado_en_orden(self):
        scripts = re.findall(r'<script src="js/([^"]+)"></script>', HTML)
        self.assertIn("06e-interfaces.js", scripts)
        self.assertEqual(scripts, sorted(scripts))
        self.assertEqual(scripts[-1], "13-arranque.js")

    def test_navegacion_y_vistas_basicas_intactas(self):
        self.assertEqual(HTML.count('class="sb-item'), 9)
        self.assertRegex(JS, r"VISTAS_BASICAS = new Set\(\[[^\]]*\"inicio\"[^\]]*\"instancias\"[^\]]*\]\)")
        for vista in ("inicio", "instancias", "mundos", "servidores", "local", "mods", "registro", "musica", "ajustes"):
            self.assertIn(f'data-vista="{vista}"', HTML)


class LogicaDeInterfaces(unittest.TestCase):
    def test_mapa_constante_y_normalizacion(self):
        self.assertIn("const INTERFACES_INFO = Object.freeze({", INTERFACES_JS)
        for variante in VARIANTES:
            self.assertRegex(INTERFACES_JS, rf"{variante}: \{{ nombre: \"")
        self.assertIn('return Object.prototype.hasOwnProperty.call(INTERFACES_INFO, valor) ? valor : "vespera";', INTERFACES_JS)

    def test_aplicar_interfaz_usa_dataset_y_no_html_crudo(self):
        self.assertIn("function aplicarInterfaz(nombre)", INTERFACES_JS)
        self.assertIn("S.interfaz = interfaz;", INTERFACES_JS)
        self.assertIn("document.body.dataset.interfaz = interfaz;", INTERFACES_JS)
        self.assertIn('input[name="ajuste-interfaz"]', INTERFACES_JS)
        self.assertIn("radio.checked = radio.value === interfaz;", INTERFACES_JS)
        self.assertNotIn("innerHTML", INTERFACES_JS)
        self.assertNotIn("insertAdjacentHTML", INTERFACES_JS)
        self.assertNotIn("outerHTML", INTERFACES_JS)
        self.assertNotIn("setAttribute(\"data-interfaz\"", INTERFACES_JS)

    def test_acceso_activo_se_mantiene_visible_al_cambiar_de_vista(self):
        self.assertIn("function mostrarAccesoActivo()", INTERFACES_JS)
        self.assertIn('document.querySelector("#sb .sb-item.activo")', INTERFACES_JS)
        self.assertIn('scrollIntoView({ block: "nearest", inline: "nearest" })', INTERFACES_JS)
        self.assertIn("mostrarAccesoActivo();", INTERFACES_JS)
        self.assertIn('if (typeof mostrarAccesoActivo === "function") mostrarAccesoActivo();', NUCLEO)

    def test_estado_inicial_y_arranque(self):
        self.assertIn('interfaz: "vespera",', NUCLEO)
        self.assertIn('if (typeof aplicarInterfaz === "function") aplicarInterfaz(S.ajustes.interfaz);', ARRANQUE)
        self.assertLess(
            ARRANQUE.index("aplicarInterfaz(S.ajustes.interfaz)"),
            ARRANQUE.index("pintarAjustesGlobales();"),
        )
        self.assertIn('if (typeof aplicarInterfaz === "function") aplicarInterfaz(S.ajustes.interfaz);', FONDO)
        self.assertLess(
            FONDO.index("aplicarInterfaz(S.ajustes.interfaz)"),
            FONDO.index("aplicarOscuridadFondo(S.ajustes.oscurecer_fondo || 0);"),
        )

    def test_selector_escucha_change_delegado(self):
        self.assertIn("conectarSelectorInterfaz();", EVENTOS)
        self.assertIn('document.querySelector(".interfaz-opciones")', INTERFACES_JS)
        self.assertIn('caja.addEventListener("change", (e) => {', INTERFACES_JS)
        self.assertIn('e.target.name === "ajuste-interfaz"', INTERFACES_JS)
        self.assertIn("programarGuardadoInterfaz(radio.value);", INTERFACES_JS)

    def test_autoguardado_con_debounce_token_y_rollback(self):
        self.assertRegex(INTERFACES_JS, r"setTimeout\(\(\) => guardarInterfaz\(elegida\), 180\)")
        self.assertIn('pistaAjusteGlobal("ajuste-interfaz-estado", "Guardando…");', INTERFACES_JS)
        self.assertIn('enviar("/api/ajustes", { interfaz: elegida })', INTERFACES_JS)
        self.assertIn("AUTO_AJUSTES.tokens.interfaz", INTERFACES_JS)
        self.assertIn("AUTO_AJUSTES.confirmado.interfaz", INTERFACES_JS)
        self.assertIn('pistaAjusteGlobal("ajuste-interfaz-estado", "Guardado", false, 2600);', INTERFACES_JS)
        self.assertIn('pistaAjusteGlobal("ajuste-interfaz-estado", "No se pudo guardar", true);', INTERFACES_JS)
        inicio = INTERFACES_JS.index("async function guardarInterfaz(nombre)")
        cuerpo = INTERFACES_JS[inicio:]
        self.assertIn("aplicarInterfaz(anterior);", cuerpo)
        self.assertIn('aviso(String(e.message), true);', cuerpo)
        self.assertNotIn("innerHTML", cuerpo)

    def test_no_duplica_declaraciones_de_ajustes(self):
        for nombre in ("function aplicarInterfaz", "function guardarInterfaz"):
            self.assertEqual(JS.count(f"{nombre}("), 1, nombre)
        self.assertEqual(JS.count("function aplicarInterfaz(nombre)"), 1)
        self.assertEqual(JS.count("async function guardarInterfaz(nombre)"), 1)


class EstilosDeVariantes(unittest.TestCase):
    def test_variables_de_layout_en_root_y_base(self):
        for var in (
            "--barra-alto", "--barra-pad-izq", "--nav-alto", "--riel-ancho",
            "--tira-alto", "--tira-pad-izq", "--contenido-pad-y", "--contenido-bottom-extra",
            "--player-left", "--player-bottom", "--toasts-right", "--toasts-bottom",
        ):
            self.assertIn(f"{var}:", CSS, var)
        self.assertRegex(CSS, r"\.sb \{[^}]*top: var\(--barra-alto\)[^}]*width: var\(--riel-ancho\)")
        self.assertRegex(CSS, r"\.contenido \{[^}]*top: calc\(var\(--barra-alto\) \+ var\(--nav-alto\)\)[^}]*left: var\(--riel-ancho\)")

    def test_tres_variantes_con_tokens_propios(self):
        acentos = {"aurora": "#3fd0dd", "estacion": "#3ecf95", "nocturna": "#f06cb4"}
        for variante, acento in acentos.items():
            bloque = re.search(rf'body\[data-interfaz="{variante}"\] \{{(.*?)\n\}}', CSS, re.S)
            self.assertIsNotNone(bloque, variante)
            cuerpo = bloque.group(1)
            self.assertIn(f"--acento: {acento};", cuerpo)
            self.assertRegex(cuerpo, r"--panel: rgba\([^)]*, 0\.\d+\);")
            self.assertIn(f'body[data-interfaz="{variante}"]:not(.fondo-propio) #fondo', CSS)

    def test_vespera_no_tiene_overrides_de_layout(self):
        self.assertNotIn('body[data-interfaz="vespera"]', CSS)

    def test_aurora_nav_superior_y_ajustes_segmentados(self):
        self.assertIn('body[data-interfaz="aurora"] .sb {', CSS)
        bloque = CSS[CSS.index('body[data-interfaz="aurora"] .sb {'):]
        bloque = bloque[:bloque.index("}")]
        self.assertIn("flex-direction: row", bloque)
        self.assertIn('body[data-interfaz="aurora"] .aj-tabs {', CSS)
        self.assertIn("--serif: var(--ui);", CSS)

    def test_estacion_riel_iconos_y_ajustes_en_lista(self):
        bloque = CSS[CSS.index('body[data-interfaz="estacion"] {'):]
        bloque = bloque[:bloque.index("\n}")]
        self.assertIn("--riel-ancho: 114px;", bloque)
        self.assertIn("--player-left: 126px;", bloque)
        self.assertIn("--serif: var(--mono);", bloque)
        self.assertIn('body[data-interfaz="estacion"] .sb-nombre { font-size: 10px; line-height: 1.15; text-align: center; }', CSS)
        self.assertNotIn("content: attr(aria-label);", CSS)
        self.assertIn('body[data-interfaz="estacion"] .contenido { top: 56px; left: 112px;', CSS)
        self.assertRegex(CSS, r'@media \(max-width: 760px\) \{[\s\S]*?body\[data-interfaz="estacion"\] \.sb-nombre \{ display: none; \}')
        self.assertIn('body[data-interfaz="estacion"] #vista-ajustes.activa {', CSS)
        self.assertIn("grid-template-columns: 196px minmax(0, 1fr);", CSS)

    def test_nocturna_dock_flotante_y_tarjetas(self):
        bloque = CSS[CSS.index('body[data-interfaz="nocturna"] {'):]
        bloque = bloque[:bloque.index("\n}")]
        self.assertIn("--radio: 24px;", bloque)
        self.assertIn("--contenido-bottom-extra: 92px;", bloque)
        self.assertIn("--player-bottom: 116px;", bloque)
        self.assertIn("--toasts-bottom: 190px;", bloque)
        self.assertIn("max-width: 1120px;", CSS)
        self.assertNotIn("counter-reset: aj;", CSS)
        self.assertNotIn('content: "0" counter(aj);', CSS)
        pestanas = CSS[CSS.index('body[data-interfaz="nocturna"] .aj-tab {'):]
        pestanas = pestanas[:pestanas.index("}")]
        self.assertIn("border-radius: 999px;", pestanas)
        self.assertIn("min-height: 34px;", pestanas)
        self.assertIn("font-size: 13px;", pestanas)
        self.assertIn('body[data-interfaz="nocturna"] .aj-tabs { display: flex; flex-wrap: wrap;', CSS)
        self.assertRegex(CSS, r'body\[data-interfaz="nocturna"\] \.barra-superior,\s*body\[data-interfaz="nocturna"\] \.estado-tira \{ border-radius: 0; \}')
        self.assertIn('body[data-interfaz="nocturna"] .barra-superior { border-left: 0; border-right: 0; border-top: 0; }', CSS)
        self.assertIn('body[data-interfaz="nocturna"] .aj-tab.activa {', CSS)
        self.assertIn("background: linear-gradient(135deg, var(--acento), var(--acento-2));", CSS)

    def test_dock_y_toasts_no_se_solapan(self):
        nocturna = CSS[CSS.index('body[data-interfaz="nocturna"] .sb {'):]
        nocturna = nocturna[:nocturna.index("}")]
        self.assertIn("bottom: 44px", nocturna)
        self.assertIn("height: 58px", nocturna)
        self.assertIn("z-index: 7", CSS[CSS.index(".sb {"):CSS.index(".sb {") + 260])
        # dock ocupa 44..102px; player arranca en 116px y toasts en 190px
        self.assertGreaterEqual(116, 44 + 58 + 8)
        self.assertGreaterEqual(190, 44 + 58 + 8)
        self.assertRegex(CSS, r"\.toasts \{[^}]*right: var\(--toasts-right\); bottom: var\(--toasts-bottom\);")

    def test_responsive_propio_por_variante(self):
        bloque = CSS[CSS.index("@media (max-width: 980px)", CSS.index('body[data-interfaz="nocturna"] .jugar-flecha')):]
        self.assertIn('body[data-interfaz="estacion"] #vista-ajustes.activa', bloque)
        self.assertIn('body[data-interfaz="nocturna"] .sb {', bloque)
        self.assertIn('body[data-interfaz="nocturna"] .sb-nombre { display: none; }', bloque)
        self.assertNotIn("body[data-interfaz=\"nocturna\"] .aj-tab { min-height: 72px;", bloque)

    def test_selector_con_reglas_y_sin_colores_prohibidos(self):
        for clase in (
            ".interfaz-campo", ".interfaz-leyenda", ".interfaz-opciones", ".interfaz-opcion",
            ".interfaz-muestra", ".interfaz-nombre", ".interfaz-desc",
        ):
            self.assertIn(clase, CSS)
        self.assertRegex(CSS, r"\.interfaz-opciones \{[^}]*display: grid;[^}]*grid-template-columns: repeat\(auto-fit, minmax\(190px, 1fr\)\)")
        self.assertIn(".interfaz-opcion:focus-within { outline: 2px solid var(--acento); outline-offset: 2px; }", CSS)
        self.assertRegex(CSS.lower(), r"\.interfaz-muestra--vespera[^\n]*#120e18")
        for color in ("#6366f1", "#818cf8", "#4f46e5", "#3b82f6", "#2563eb", "#8b5cf6", "#a855f7", "#c084fc", "#ec4899"):
            self.assertNotIn(color, CSS.lower())
        self.assertNotRegex(CSS.lower(), r"indigo|purple|magenta|violet-\d{3}")

    def test_cristal_sigue_activo_en_todas(self):
        self.assertIn("body.cristal .sb,", CSS)
        self.assertIn("backdrop-filter: blur(18px) saturate(1.15);", CSS)
        self.assertNotRegex(CSS, r'body\[data-interfaz="[^"]+"\] \.sb \{[^}]*backdrop-filter')


class PersistenciaEnNucleo(unittest.TestCase):
    def test_constante_y_base(self):
        from nucleo import instancias
        self.assertEqual(instancias.INTERFACES, VARIANTES)
        self.assertEqual(instancias._AJUSTES_BASE["interfaz"], "vespera")

    def test_guarda_permite_y_descarta_desconocidos(self):
        from nucleo.instancias import Instancias
        with tempfile.TemporaryDirectory() as temporal:
            datos = Path(temporal)
            inst = Instancias(datos)
            self.assertEqual(inst.ajustes["interfaz"], "vespera")
            for variante in ("aurora", "estacion", "nocturna", "vespera"):
                inst.cambiar_ajustes({"interfaz": variante})
                self.assertEqual(Instancias(datos).ajustes["interfaz"], variante)
            inst.cambiar_ajustes({"interfaz": "aurora"})
            inst.cambiar_ajustes({"interfaz": "neon"})
            self.assertEqual(inst.ajustes["interfaz"], "aurora")
            inst.cambiar_ajustes({"interfaz": ["estacion"]})
            self.assertEqual(inst.ajustes["interfaz"], "aurora")
            self.assertNotIn("neon", json.dumps(inst.ajustes))

    def test_archivo_viejo_o_invalido_cae_a_vespera(self):
        from nucleo.instancias import Instancias
        with tempfile.TemporaryDirectory() as temporal:
            datos = Path(temporal)
            ruta = datos / "instancias.json"
            ruta.write_text(json.dumps({"ajustes": {"modo": "experto", "jugador": "Ana"}, "instancias": {}}), encoding="utf-8")
            self.assertEqual(Instancias(datos).ajustes["interfaz"], "vespera")
            ruta.write_text(json.dumps({"ajustes": {"interfaz": "neon"}, "instancias": {}}), encoding="utf-8")
            self.assertEqual(Instancias(datos).ajustes["interfaz"], "vespera")
            ruta.write_text(json.dumps({"ajustes": {"interfaz": "nocturna"}, "instancias": {}}), encoding="utf-8")
            self.assertEqual(Instancias(datos).ajustes["interfaz"], "nocturna")


class MockPersistente(unittest.TestCase):
    def setUp(self):
        from pruebas.mock_ui import iniciar
        self.servidor, self.url = iniciar()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    def _json(self, ruta, cuerpo=None):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        req = urllib.request.Request(
            self.url + ruta, data=datos,
            headers={"Content-Type": "application/json"} if datos else {},
            method="POST" if datos is not None else "GET",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_inicio_por_defecto_vespera(self):
        self.assertEqual(self._json("/api/inicio")["ajustes"]["interfaz"], "vespera")

    def test_post_guarda_y_ecoa_interfaz(self):
        self.assertEqual(self._json("/api/ajustes", {"interfaz": "aurora"})["ajustes"]["interfaz"], "aurora")
        self.assertEqual(self._json("/api/inicio")["ajustes"]["interfaz"], "aurora")
        self.assertEqual(self._json("/api/ajustes", {"interfaz": "estacion"})["ajustes"]["interfaz"], "estacion")
        self.assertEqual(self._json("/api/inicio")["ajustes"]["interfaz"], "estacion")
        self.assertEqual(self._json("/api/ajustes", {"interfaz": "nocturna"})["ajustes"]["interfaz"], "nocturna")
        self.assertEqual(self._json("/api/inicio")["ajustes"]["interfaz"], "nocturna")

    def test_post_invalido_no_pisa_el_valor(self):
        self._json("/api/ajustes", {"interfaz": "aurora"})
        self.assertEqual(self._json("/api/ajustes", {"interfaz": "neon"})["ajustes"]["interfaz"], "aurora")
        self.assertEqual(self._json("/api/inicio")["ajustes"]["interfaz"], "aurora")


class CapturasYGateVisual(unittest.TestCase):
    def test_base_vuelve_a_vespera(self):
        base = CAPTURAS[CAPTURAS.index("const BASE = `"):CAPTURAS.index("const ESTADOS = [")]
        self.assertIn('aplicarInterfaz("vespera")', base)
        self.assertLess(base.index('aplicarInterfaz("vespera")'), base.index('mostrarDrawer("inicio")'))

    def test_seis_estados_nuevos_y_variante_en_reporte(self):
        for variante in ("aurora", "estacion", "nocturna"):
            self.assertIn(f"interfaz-{variante}", CAPTURAS)
            self.assertIn(f"interfaz-{variante}-ajustes", CAPTURAS)
        self.assertIn("variante: estado.variante || \"vespera\"", CAPTURAS)
        self.assertIn('mostrarSeccionAjustes("apariencia")', CAPTURAS[CAPTURAS.index("function estadosInterfaz()"):])
        self.assertIn("data-interfaz", CAPTURAS)
        self.assertIn('document.getElementById("ajuste-interfaz-estado")', CAPTURAS)
        self.assertIn("location.reload()", CAPTURAS)

    def test_estados_clave_y_timeout(self):
        for variante in ("aurora", "estacion", "nocturna"):
            self.assertIn(f'"interfaz-{variante}"', VISUAL)
            self.assertIn(f'"interfaz-{variante}-ajustes"', VISUAL)
        self.assertIn("timeout=420", VISUAL)
        self.assertNotIn("timeout=300", VISUAL)

    def test_una_sola_invocacion_del_harness(self):
        self.assertEqual(VISUAL.count("subprocess.run("), 1)
        self.assertIn("for intento in range(2):", VISUAL)


if __name__ == "__main__":
    unittest.main()
