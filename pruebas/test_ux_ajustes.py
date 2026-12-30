"""Ajustes por secciones: pestañas accesibles y autoguardado de preferencias globales."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
JS = "\n".join(p.read_text(encoding="utf-8") for p in sorted(MODULOS.glob("*.js")))
NUCLEO = (MODULOS / "01-nucleo.js").read_text(encoding="utf-8")
FONDO = (MODULOS / "06-ajustes-fondo.js").read_text(encoding="utf-8")
TELEFONO = (MODULOS / "06d-telefono.js").read_text(encoding="utf-8")
SECCIONES = (MODULOS / "06c-ajustes-secciones.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")
CAPTURAS = (RAIZ / "pruebas" / "capturas_ui.mjs").read_text(encoding="utf-8")

SECCIONES_IDS = ("cuenta", "apariencia", "instancia", "telefono", "avanzado")
_INICIO = HTML.index('id="vista-ajustes"')
VISTA_AJUSTES = HTML[_INICIO:HTML.index("</section>", _INICIO)]
TABS = re.findall(r"<button\b[^>]*\brole=\"tab\"[^>]*>", VISTA_AJUSTES)
PANELES = re.findall(r'<div\b[^>]*\brole="tabpanel"[^>]*>', VISTA_AJUSTES)


def atributos(etiqueta: str) -> dict[str, str]:
    return dict(re.findall(r'([\w-]+)="([^"]*)"', etiqueta))


def panel_html(seccion: str) -> str:
    marca = f'id="ajustes-panel-{seccion}"'
    i = VISTA_AJUSTES.index(marca)
    siguiente_panel = VISTA_AJUSTES.find('<div class="aj-panel', i + len(marca))
    return VISTA_AJUSTES[i:siguiente_panel if siguiente_panel != -1 else len(VISTA_AJUSTES)]


class PestanasDeAjustes(unittest.TestCase):
    def test_barra_de_pestanas_con_roles_y_aria(self):
        self.assertRegex(HTML, r'id="ajustes-tabs"[^>]*role="tablist"')
        self.assertEqual(len(TABS), 5, "se esperan cinco pestañas en Ajustes")
        etiquetas = []
        for i, (seccion, etiqueta) in enumerate(zip(SECCIONES_IDS, ("Cuenta", "Apariencia", "Instancia", "Teléfono", "Avanzado"))):
            tag = TABS[i]
            attrs = atributos(tag)
            etiquetas.append(re.sub(r"<[^>]+>", "", HTML.split(tag, 1)[1].split("</button>", 1)[0]).strip())
            self.assertEqual(attrs.get("role"), "tab")
            self.assertEqual(attrs.get("id"), f"ajustes-tab-{seccion}")
            self.assertEqual(attrs.get("aria-controls"), f"ajustes-panel-{seccion}")
            self.assertEqual(attrs.get("data-ajustes-seccion"), seccion)
            if i == 0:
                self.assertEqual(attrs.get("aria-selected"), "true")
                self.assertEqual(attrs.get("tabindex"), "0")
                self.assertIn("activa", attrs.get("class", "").split())
            else:
                self.assertEqual(attrs.get("aria-selected"), "false")
                self.assertEqual(attrs.get("tabindex"), "-1")
                self.assertNotIn("activa", attrs.get("class", "").split())
        self.assertEqual(etiquetas, ["Cuenta", "Apariencia", "Instancia", "Teléfono", "Avanzado"])
        telefono = atributos(TABS[3])
        self.assertNotIn("solo-experto", telefono.get("class", "").split())
        self.assertNotIn("data-solo-experto", telefono)
        telefono_clases = telefono.get("class", "").split()
        self.assertNotIn("oculto", telefono_clases)
        avanzado = atributos(TABS[4])
        self.assertIn("solo-experto", avanzado.get("class", "").split())
        self.assertEqual(avanzado.get("data-solo-experto"), "1")

    def test_paneles_tabpanel_corresponden_a_las_pestanas(self):
        self.assertEqual(len(PANELES), 5)
        for i, (seccion, tag) in enumerate(zip(SECCIONES_IDS, PANELES)):
            attrs = atributos(tag)
            self.assertEqual(attrs.get("id"), f"ajustes-panel-{seccion}")
            self.assertEqual(attrs.get("aria-labelledby"), f"ajustes-tab-{seccion}")
            clases = attrs.get("class", "").split()
            self.assertIn("aj-panel", clases)
            if i == 0:
                self.assertIn("activa", clases)
            else:
                self.assertNotIn("activa", clases)

    def test_agrupacion_de_bloques_en_cada_seccion(self):
        cuenta = panel_html("cuenta")
        for ident in ("cuenta-modo", "cuenta-entrar", "actualizador-bloque", "actualizador-buscar"):
            self.assertIn(f'id="{ident}"', cuenta)
        self.assertNotIn('id="ajuste-modo-interfaz"', cuenta)

        apariencia = panel_html("apariencia")
        for ident in (
            "ajuste-modo-interfaz", "ajuste-modo-estado", "reabrir-asistente",
            "fondo-elegir", "fondo-oscuro-mando", "ajuste-cristal", "ajuste-cristal-estado",
        ):
            self.assertIn(f'id="{ident}"', apariencia)
        self.assertNotIn('id="actualizador-bloque"', apariencia)

        instancia = panel_html("instancia")
        for ident in (
            "ajuste-nombre", "ajuste-version", "ajuste-ram", "ajuste-gpu", "ajuste-jvm",
            "ajuste-shaders", "shaders-pack", "cf-clave", "lista-recursos",
            "ajuste-guardar", "ajuste-respaldo", "ajuste-borrar", "respaldo-lista",
        ):
            self.assertIn(f'id="{ident}"', instancia)

        telefono = panel_html("telefono")
        for ident in (
            "telefono-bloque", "telefono-estado", "telefono-estado-detalle", "telefono-aviso",
            "telefono-nombre", "telefono-crear", "lista-telefonos", "telefono-enlace-caja",
            "telefono-enlace", "telefono-copiar", "telefono-copiado", "telefono-qr",
            "telefono-qr-lienzo", "telefono-paso-1-texto",
        ):
            self.assertIn(f'id="{ident}"', telefono)
        self.assertNotIn("solo-experto", telefono)
        self.assertRegex(telefono, r'<label for="telefono-nombre">')
        for paso in ("01", "02", "03"):
            self.assertIn(f">{paso}</span>", telefono)
        self.assertIn('class="telefono-pasos"', telefono)

        avanzado = panel_html("avanzado")
        self.assertNotIn('id="telefono-bloque"', avanzado)
        self.assertNotIn("solo-experto", avanzado)

        self.assertIn('<script src="vendor/qrcode.min.js"></script>', HTML)
        self.assertLess(
            HTML.index('<script src="vendor/qrcode.min.js"></script>'),
            HTML.index('<script src="js/01-nucleo.js"></script>'),
        )

    def test_js_controla_pestanas_teclado_y_memoria_de_sesion(self):
        self.assertIn("ajustesSeccion: null", NUCLEO)
        self.assertIn('if (vista === "ajustes")', NUCLEO)
        self.assertIn("actualizarSeccionesAjustes();", NUCLEO[NUCLEO.index('if (vista === "ajustes")'):])
        self.assertIn("conectarAjustesSecciones();", EVENTOS)
        self.assertIn("function mostrarSeccionAjustes(id, enfocar = false)", SECCIONES)
        self.assertIn("function actualizarSeccionesAjustes()", SECCIONES)
        self.assertIn("S.ajustesSeccion = activo.dataset.ajustesSeccion", SECCIONES)
        self.assertIn("const visible = b.dataset.soloExperto !== \"1\" || experto;", SECCIONES)
        self.assertIn('b.setAttribute("aria-selected", esActivo ? "true" : "false")', SECCIONES)
        self.assertIn("b.tabIndex = esActivo ? 0 : -1", SECCIONES)
        self.assertIn("activo.focus()", SECCIONES)
        for tecla in ("ArrowRight", "ArrowLeft", "Home", "End"):
            self.assertIn(f'e.key === "{tecla}"', SECCIONES)
        # cambiar a modo básico recuerda la sección pero cae a la primera disponible
        self.assertIn("mostrarSeccionAjustes(S.ajustesSeccion)", SECCIONES)
        self.assertIn("if (!activo) activo = tabs[0]", SECCIONES)
        self.assertIn("actualizarSeccionesAjustes();", FONDO[FONDO.index("function aplicarModoInterfaz()"):FONDO.index("function aplicarCristal")])

    def test_estilos_de_pestanas_paneles_y_foco_visible(self):
        for regla in (
            r"\.aj-tabs\s*\{[^}]*display:\s*flex",
            r"\.aj-tab\s*\{",
            r"\.aj-tab:hover\s*\{[^}]*color:",
            r"\.aj-tab\.activa\s*\{",
            r"\.aj-tab:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)",
            r"\.aj-panel\s*\{[^}]*display:\s*none",
            r"\.aj-panel\.activa\s*\{[^}]*display:\s*block",
            r"\.aj-guardado\s*\{",
        ):
            self.assertRegex(CSS, regla)

    def test_capturas_visuales_activan_la_seccion_correcta(self):
        self.assertIn("S.ajustesSeccion = null;", CAPTURAS)
        for nombre in (
            "ajustes", "ajustes-apariencia", "ajustes-shaders", "ajustes-actualizacion",
            "ajustes-descarga", "ajustes-actualizador-error", "ajustes-respaldos", "ajustes-basico",
            "ajustes-telefono",
        ):
            self.assertIn(f'nombre: "{nombre}"', CAPTURAS)
        for estado, seccion in (
            ("ajustes-shaders", "instancia"),
            ("ajustes-respaldos", "instancia"),
            ("ajustes-actualizacion", "cuenta"),
            ("ajustes-descarga", "cuenta"),
            ("ajustes-actualizador-error", "cuenta"),
            ("ajustes-apariencia", "apariencia"),
            ("ajustes-telefono", "telefono"),
        ):
            bloque = CAPTURAS[CAPTURAS.index(f'nombre: "{estado}"'):]
            bloque = bloque[:bloque.index("nombre: ", 10)] if "nombre: " in bloque[10:] else bloque
            self.assertIn(f'mostrarSeccionAjustes("{seccion}")', bloque, estado)
        bloque_basico = CAPTURAS[CAPTURAS.index('nombre: "ajustes-basico"'):]
        self.assertIn('mostrarDrawer("ajustes")', bloque_basico)
        self.assertNotIn('mostrarSeccionAjustes("avanzado")', bloque_basico)


class AutoguardadoDePreferencias(unittest.TestCase):
    def test_select_de_modo_autoguarda_al_cambiar(self):
        self.assertIn('$("ajuste-modo-interfaz").addEventListener("change", () => guardarModoInterfaz());', EVENTOS)
        inicio = SECCIONES.index("async function guardarModoInterfaz()")
        cuerpo = SECCIONES[inicio:SECCIONES.index("function programarGuardadoCristal()")]
        self.assertIn('enviar("/api/ajustes", { modo: elegido })', cuerpo)
        self.assertIn('"Guardado"', cuerpo)
        self.assertNotIn('aviso("modo guardado")', cuerpo)
        self.assertNotIn("ajuste-modo-guardar", cuerpo)

    def test_cristal_autoguarda_con_debounce_y_pista(self):
        self.assertIn('$("ajuste-cristal").addEventListener("change", programarGuardadoCristal);', EVENTOS)
        self.assertRegex(SECCIONES, r"setTimeout\(\(\) => guardarCristal\(valor\), 180\)")
        self.assertIn('enviar("/api/ajustes", { cristal: Boolean(valor) })', SECCIONES)
        self.assertNotIn("guardarAjustesGlobales", JS)
        self.assertNotIn('aviso("ajustes guardados")', JS)

    def test_pistas_discretas_de_guardado_en_html(self):
        for ident in ("ajuste-modo-estado", "ajuste-cristal-estado"):
            m = re.search(rf'<p\b[^>]*id="{ident}"[^>]*>', HTML)
            self.assertIsNotNone(m, ident)
            tag = m.group(0)
            self.assertIn('class="pista aj-guardado"', tag)
            self.assertIn('role="status"', tag)
            self.assertIn('aria-live="polite"', tag)
        self.assertIn('pistaAjusteGlobal("ajuste-modo-estado", "Guardado"', SECCIONES)
        self.assertIn('pistaAjusteGlobal("ajuste-cristal-estado", "Guardado"', SECCIONES)
        self.assertIn('pista.classList.toggle("pista-error", Boolean(malo))', SECCIONES)

    def test_guardado_de_instancia_sigue_siendo_explicito(self):
        self.assertIn('id="ajuste-guardar">Guardar</button>', HTML)
        self.assertIn('$("ajuste-guardar").addEventListener("click", guardarAjustes);', EVENTOS)
        self.assertIn('enviar("/api/instancias/ajustar", {', FONDO)
        self.assertIn('aviso("guardado")', FONDO)

    def test_fondo_oscuro_conserva_su_autoguardado(self):
        self.assertIn('$("fondo-oscuro-mando").addEventListener("input"', EVENTOS)
        self.assertIn("setTimeout(guardarOscuridadFondo, 350)", EVENTOS)
        self.assertIn('enviar("/api/ajustes", { oscurecer_fondo: valor })', FONDO)

    def test_pintar_ajustes_globales_no_pisa_el_select_con_botones_viejos(self):
        self.assertIn("function pintarAjustesGlobales()", FONDO)
        self.assertNotIn("function guardarModoInterfaz", FONDO)
        self.assertNotIn("function guardarAjustesGlobales", FONDO)
        self.assertIn("function guardarModoInterfaz()", SECCIONES)
        self.assertIn("function programarGuardadoCristal()", SECCIONES)
        self.assertIn("function guardarCristal(valor)", SECCIONES)


class ReferenciasDeIDs(unittest.TestCase):
    def test_no_quedan_referencias_a_botones_eliminados(self):
        for ident in ("ajuste-modo-guardar", "global-guardar"):
            self.assertNotIn(ident, HTML, ident)
            self.assertNotIn(ident, JS, ident)
            self.assertNotIn(ident, CSS, ident)
        for texto in ("Guardar ajustes generales", "modo guardado", "ajustes guardados"):
            self.assertNotIn(texto, HTML)
            self.assertNotIn(texto, JS)

    def test_todos_los_ids_que_usa_el_js_existen_en_html(self):
        ids = set(re.findall(r'\$\(\s*"([^"]+)"\s*\)', JS))
        self.assertGreater(len(ids), 80)
        faltan = sorted(i for i in ids if f'id="{i}"' not in HTML)
        self.assertFalse(faltan, f"IDs usados en JS que no existen en index.html: {faltan}")
        for ident in ("ajuste-modo-estado", "ajuste-cristal-estado", "ajustes-tabs"):
            self.assertIn(f'id="{ident}"', HTML)

    def test_selectores_aria_apuntan_a_ids_reales(self):
        for tag in TABS:
            attrs = atributos(tag)
            self.assertIn(f'id="{attrs["aria-controls"]}"', HTML)
            self.assertIn(f'id="{attrs["id"]}"', HTML)
        for tag in PANELES:
            attrs = atributos(tag)
            self.assertIn(f'id="{attrs["aria-labelledby"]}"', HTML)


class TelefonoEnAjustes(unittest.TestCase):
    @property
    def telefono_js(self) -> str:
        return TELEFONO

    def test_pestana_telefono_visible_en_basico_y_experto(self):
        self.assertEqual(SECCIONES_IDS.index("telefono"), SECCIONES_IDS.index("instancia") + 1)
        tag = [t for t in TABS if 'data-ajustes-seccion="telefono"' in t][0]
        attrs = atributos(tag)
        self.assertNotIn("solo-experto", attrs.get("class", "").split())
        self.assertNotIn("data-solo-experto", attrs)
        self.assertNotIn("oculto", attrs.get("class", "").split())
        self.assertIn('const visible = b.dataset.soloExperto !== "1" || experto;', SECCIONES)
        self.assertIn('id="ajustes-panel-telefono" role="tabpanel" aria-labelledby="ajustes-tab-telefono"', HTML)

    def test_estado_honesto_y_pasos(self):
        panel = panel_html("telefono")
        for texto in (
            "Solo en esta PC", "Red local activa", "Solo con la clave principal",
            "127.0.0.1", "--host 0.0.0.0", "Red local activa (HTTPS)",
        ):
            self.assertIn(texto, self.telefono_js)
        self.assertIn("info.modo_red", self.telefono_js)
        self.assertIn("info.aviso", self.telefono_js)
        self.assertIn("esquema = info.https ? \"https\" : \"http\"", self.telefono_js)
        for ident in (
            "telefono-paso-1", "telefono-paso-2", "telefono-paso-3", "telefono-estado-caja",
            "telefono-estado-punto", "telefono-estado-detalle", "telefono-cuenta",
        ):
            self.assertIn(f'id="{ident}"', panel)
        self.assertRegex(panel, r'<label for="telefono-nombre">')
        self.assertIn('aria-live="polite"', panel)

    def test_carga_al_abrir_seccion_y_tras_cambios(self):
        self.assertIn('if (S.ajustesSeccion === "telefono"', SECCIONES)
        self.assertIn("cargarTelefonos()", SECCIONES)
        self.assertEqual(self.telefono_js.count("await cargarTelefonos()"), 3)
        self.assertIn('if (vista === "ajustes")', NUCLEO)
        self.assertIn("cargarTelefonos();", FONDO)

    def test_copiar_con_fallback_y_sin_guardar_el_enlace(self):
        self.assertIn("navigator.clipboard.writeText(campo.value)", self.telefono_js)
        self.assertIn('document.execCommand("copy")', self.telefono_js)
        self.assertIn('copiado.textContent = ok ? "Copiado"', self.telefono_js)
        self.assertIn('boton.textContent = ok ? "Copiado"', self.telefono_js)
        self.assertIn("campo.select()", self.telefono_js)
        for prohibido in ("localStorage", "sessionStorage", "console.log", "aviso(campo", "aviso(enlace"):
            self.assertNotIn(prohibido, self.telefono_js)

    def test_el_enlace_y_el_qr_se_limpian_al_ocultar(self):
        self.assertIn("function ocultarEnlaceTelefono()", self.telefono_js)
        self.assertIn("campo.value = \"\"", self.telefono_js)
        self.assertIn("caja.classList.add(\"oculto\")", self.telefono_js)
        self.assertIn("limpiarQrTelefono()", self.telefono_js)
        self.assertIn("ocultarEnlaceTelefono();", SECCIONES)
        self.assertIn('if (vista !== "ajustes" && typeof ocultarEnlaceTelefono === "function")', NUCLEO)
        self.assertIn("ocultarEnlaceTelefono();", self.telefono_js)
        self.assertIn("lienzo.textContent = \"\"", self.telefono_js)
        self.assertNotIn("innerHTML", self.telefono_js)

    def test_qr_offline_vendorizado_sin_red(self):
        vendor = RAIZ / "ui" / "vendor" / "qrcode.min.js"
        licencia = RAIZ / "ui" / "vendor" / "qrcode.LICENSE"
        self.assertTrue(vendor.is_file())
        self.assertTrue(licencia.is_file())
        codigo = vendor.read_text(encoding="utf-8")
        self.assertIn("qrcode-svg v1.1.0", codigo)
        self.assertIn("module.exports=QRCode", codigo)
        self.assertIn("https://github.com/papnkukn/qrcode-svg", codigo)
        self.assertNotIn("http://", codigo.replace("http://www.w3.org/2000/svg", ""))
        self.assertIn('<script src="vendor/qrcode.min.js"></script>', HTML)
        self.assertLess(HTML.index("vendor/qrcode.min.js"), HTML.index("js/06d-telefono.js"))
        self.assertIn("new QRCode({", self.telefono_js)
        self.assertIn('new DOMParser().parseFromString(qr.svg(), "image/svg+xml")', self.telefono_js)
        self.assertIn("document.importNode(raiz, true)", self.telefono_js)
        self.assertIn("pintarQrTelefono(texto)", self.telefono_js)
        self.assertIn("limpiarQrTelefono()", self.telefono_js)

    def test_servidor_del_telefono_sin_referer_ni_log_de_query(self):
        servidor = (RAIZ / "servidor.py").read_text(encoding="utf-8")
        self.assertIn('self.send_header("Referrer-Policy", "no-referrer")', servidor)
        self.assertRegex(servidor, r"def log_message\(self, formato: str, \*args\) -> None:\s+#[^\n]*\n\s+pass")


if __name__ == "__main__":
    unittest.main()
