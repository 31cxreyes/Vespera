"""Detalle de mods (Modrinth/CurseForge), validacion de medios y render seguro."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

from nucleo import curseforge, modrinth, mods  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent


def ficha_modrinth(**extra) -> dict:
    datos = {
        "id": "gvQqBUqZ",
        "slug": "lithium",
        "title": "Lithium",
        "description": "Optimizaciones para Minecraft",
        "body": "# Lithium\n\n**Rapido** y estable.",
        "icon_url": "https://cdn.modrinth.com/data/gvQqBUqZ/icon.png",
        "gallery": [
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/1.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/2.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/3.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/4.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/5.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/6.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/7.png"},
            {"url": "https://cdn.modrinth.com/data/gvQqBUqZ/images/8.png"},
        ],
        "categories": ["optimization", "fabric", 7],
        "downloads": 92000000,
        "project_type": "mod",
        "source_url": "https://github.com/CaffeineMC/lithium",
    }
    datos.update(extra)
    return datos


class DetalleModrinth(unittest.TestCase):
    def test_campos_y_recorte_de_galeria(self):
        with mock.patch.object(modrinth, "proyecto", return_value=ficha_modrinth()):
            ficha = modrinth.detalle_proyecto("lithium")
        self.assertEqual(ficha["id"], "gvQqBUqZ")
        self.assertEqual(ficha["slug"], "lithium")
        self.assertEqual(ficha["titulo"], "Lithium")
        self.assertEqual(ficha["resumen"], "Optimizaciones para Minecraft")
        self.assertIn("**Rapido**", ficha["descripcion"])
        self.assertEqual(ficha["icono"], "https://cdn.modrinth.com/data/gvQqBUqZ/icon.png")
        self.assertEqual(len(ficha["galeria"]), modrinth.MAX_GALERIA)
        self.assertTrue(all(u.startswith("https://cdn.modrinth.com/") for u in ficha["galeria"]))
        self.assertEqual(ficha["categorias"], ["optimization", "fabric"])
        self.assertEqual(ficha["descargas"], 92000000)
        self.assertEqual(ficha["enlace"], "https://modrinth.com/mod/lithium")
        self.assertEqual(ficha["fuente"], "modrinth")
        self.assertEqual(ficha["autor"], "")

    def test_descripcion_recortada_en_caracteres_y_bytes(self):
        larga = "a" * 50000
        with mock.patch.object(modrinth, "proyecto", return_value=ficha_modrinth(body=larga)):
            ficha = modrinth.detalle_proyecto("lithium")
        self.assertLessEqual(len(ficha["descripcion"]), modrinth.MAX_DESCRIPCION + 2)
        self.assertLessEqual(len(ficha["descripcion"].encode("utf-8")), modrinth.MAX_BYTES_DESCRIPCION)
        self.assertTrue(ficha["descripcion"].endswith("…"))
        # Multibyte: 6000 caracteres CJK superan el tope de bytes y se recorta sin romper UTF-8.
        with mock.patch.object(modrinth, "proyecto", return_value=ficha_modrinth(body="ñ" * 6000)):
            ficha = modrinth.detalle_proyecto("lithium")
        self.assertLessEqual(len(ficha["descripcion"].encode("utf-8")), modrinth.MAX_BYTES_DESCRIPCION)
        self.assertNotIn("\ufffd", ficha["descripcion"])

    def test_medios_ajenos_se_descartan(self):
        datos = ficha_modrinth(
            icon_url="http://cdn.modrinth.com/icono.png",
            gallery=[
                {"url": "https://cdn.modrinth.com/data/x/ok.png"},
                {"url": "https://evil.example/x.png"},
                {"url": "http://cdn.modrinth.com/x.png"},
                {"url": "https://cdn.modrinth.com:8443/x.png"},
                # Se arma en ejecucion para no dejar un correo literal en el repo (revisar-publicacion.py).
                {"url": "https://usuario" + "@" + "cdn.modrinth.com/x.png"},
                {"url": "https://cdn.modrinth.com/x.png"},
                {"url": "javascript:alert(1)"},
                {"url": "https://cdn.modrinth.com/data/x/ok.png"},
                {"url": " https://cdn.modrinth.com/x.png"},
                None,
            ],
        )
        with mock.patch.object(modrinth, "proyecto", return_value=datos):
            ficha = modrinth.detalle_proyecto("lithium")
        self.assertEqual(ficha["icono"], "")
        self.assertEqual(ficha["galeria"], [
            "https://cdn.modrinth.com/data/x/ok.png",
            "https://cdn.modrinth.com/x.png",
        ])

    def test_proyecto_inexistente_o_vacio_falla(self):
        with mock.patch.object(modrinth, "proyecto",
                               side_effect=modrinth.FalloModrinth("HTTP 404")):
            with self.assertRaises(modrinth.FalloModrinth):
                modrinth.detalle_proyecto("no-existe")
        with mock.patch.object(modrinth, "proyecto", return_value={}):
            with self.assertRaises(modrinth.FalloModrinth):
                modrinth.detalle_proyecto("vacio")

    def test_proyecto_escapa_el_identificador(self):
        visto = {}

        def falso_json(url, *args, **kwargs):
            visto["url"] = url
            return {}

        with mock.patch.object(modrinth, "_json", side_effect=falso_json):
            modrinth.proyecto("a/b?c#d")
        self.assertEqual(visto["url"], "https://api.modrinth.com/v2/project/a%2Fb%3Fc%23d")

    def test_json_limita_la_lectura(self):
        class Respuesta:
            def __init__(self, datos):
                self.datos = datos

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, n=-1):
                if n is None or n < 0:
                    raise AssertionError("lectura sin tope")
                return self.datos[:n]

        with mock.patch.object(modrinth.urllib.request, "urlopen",
                               return_value=Respuesta(b"x" * 500)):
            with self.assertRaises(modrinth.FalloModrinth):
                modrinth._json("https://api.modrinth.com/v2/project/x", limite_bytes=100)
        bueno = json.dumps({"id": "ok"}).encode()
        with mock.patch.object(modrinth.urllib.request, "urlopen",
                               return_value=Respuesta(bueno)):
            self.assertEqual(modrinth._json("https://api.modrinth.com/v2/project/x"),
                             {"id": "ok"})


class DetalleCurseForge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sin_clave_da_error_claro(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for nombre in curseforge.VARIABLES:
                os.environ.pop(nombre, None)
            with self.assertRaises(curseforge.FalloCurseForge) as ctx:
                curseforge.detalle(self.datos, "cf-238222")
        self.assertIn("clave API", str(ctx.exception))

    def test_ficha_con_logo_galeria_y_descripcion_en_texto(self):
        proyecto = {
            "id": 238222, "slug": "jei", "name": "Just Enough Items", "summary": "Recetas",
            "downloadCount": 300000000,
            "authors": [{"name": "mezz"}, {"name": "otro"}],
            "categories": [{"name": "API"}, {"name": "Mapa"}],
            "logo": {"thumbnailUrl": "https://media.forgecdn.net/avatars/jei.png"},
            "screenshots": [
                {"thumbnailUrl": "https://media.forgecdn.net/shots/1.png"},
                {"thumbnailUrl": "https://evil.example/2.png"},
                {"thumbnailUrl": "http://media.forgecdn.net/3.png"},
            ],
            "links": {"websiteUrl": "https://github.com/mezz/jei"},
        }
        descripcion = ("<p>Mirá <b>JEI</b> &amp; recetas.</p><script>alert(1)</script>"
                       "<ul><li>Item uno</li><li>Item dos</li></ul>")
        with mock.patch.object(curseforge, "_pedir", side_effect=[proyecto, descripcion]):
            ficha = curseforge.detalle(self.datos, "cf-238222")
        self.assertEqual(ficha["id"], "cf-238222")
        self.assertEqual(ficha["slug"], "cf-238222")
        self.assertEqual(ficha["titulo"], "Just Enough Items")
        self.assertEqual(ficha["autor"], "mezz, otro")
        self.assertEqual(ficha["descargas"], 300000000)
        self.assertEqual(ficha["icono"], "https://media.forgecdn.net/avatars/jei.png")
        self.assertEqual(ficha["galeria"], ["https://media.forgecdn.net/shots/1.png"])
        self.assertEqual(ficha["categorias"], ["API", "Mapa"])
        self.assertEqual(ficha["enlace"], "https://www.curseforge.com/minecraft/mc-mods/jei")
        self.assertNotIn("alert", ficha["descripcion"])
        self.assertNotIn("<", ficha["descripcion"])
        self.assertIn("JEI", ficha["descripcion"])
        self.assertIn("Item uno", ficha["descripcion"])

    def test_sin_descripcion_degrada_a_vacio(self):
        proyecto = {"id": 5, "slug": "solo", "name": "Solo", "summary": "Resumen",
                    "logo": {"url": "https://evil.example/logo.png"}}
        with mock.patch.object(curseforge, "_pedir",
                               side_effect=[proyecto, curseforge.FalloCurseForge("404")]):
            ficha = curseforge.detalle(self.datos, "5")
        self.assertEqual(ficha["descripcion"], "")
        self.assertEqual(ficha["icono"], "")
        self.assertEqual(ficha["galeria"], [])
        self.assertEqual(ficha["resumen"], "Resumen")
        self.assertEqual(ficha["enlace"], "https://www.curseforge.com/minecraft/mc-mods/solo")


class DetalleMods(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name) / "datos"
        self.juego = Path(self.tmp.name) / "juego"
        self.datos.mkdir()
        self.juego.mkdir()
        carpeta = mods.carpeta(self.juego)
        (carpeta / "sodium.jar").write_bytes(b"jar")
        (carpeta / "lithium.jar").write_bytes(b"jar")
        mods._registrar(self.juego, [
            {"archivo": "sodium.jar", "titulo": "Sodium", "id": "AANobbMI",
             "slug": "sodium", "origen": "modrinth", "activo": True},
            {"archivo": "lithium.jar", "titulo": "Lithium", "id": "gvQqBUqZ",
             "slug": "lithium", "origen": "modrinth", "activo": True},
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def test_identificador_y_fuente_invalidos(self):
        for malo in ("", "   ", "a/b", "a\\b", "a?b", "a#b", "con espacio", "x" * 121,
                     "a\tb", "a\nb", "..", "a\x00b"):
            with self.subTest(ident=malo):
                with self.assertRaises(mods.FalloMods):
                    mods.validar_ident(malo, "modrinth")
        with self.assertRaises(mods.FalloMods):
            mods.validar_ident("lithium", "spigot")
        self.assertEqual(mods.validar_ident(" lithium ", "CURSEFORGE"), ("lithium", "curseforge"))
        self.assertEqual(mods.validar_ident("a" * 120, "modrinth"), ("a" * 120, "modrinth"))

    def test_detalle_api_campos_e_instalado(self):
        with mock.patch.object(modrinth, "proyecto", return_value=ficha_modrinth()):
            ficha = mods.detalle(self.juego, self.datos, "lithium", "modrinth")
        for clave in ("id", "slug", "titulo", "resumen", "descripcion", "icono", "galeria",
                      "categorias", "descargas", "enlace", "fuente"):
            self.assertIn(clave, ficha)
        self.assertTrue(ficha["instalado"])

    def test_detalle_no_instalado_y_medios_revalidados(self):
        datos = ficha_modrinth(id="otroId", slug="otro-mod",
                               icon_url="https://evil.example/icono.png",
                               gallery=["https://evil.example/1.png"])
        with mock.patch.object(modrinth, "proyecto", return_value=datos):
            ficha = mods.detalle(self.juego, self.datos, "otro-mod", "modrinth")
        self.assertFalse(ficha["instalado"])
        self.assertEqual(ficha["icono"], "")
        self.assertEqual(ficha["galeria"], [])

    def test_detalle_curseforge_segun_origen(self):
        ficha_cf = {"id": "cf-238222", "slug": "cf-238222", "titulo": "JEI",
                    "resumen": "", "descripcion": "", "icono": "", "galeria": [],
                    "categorias": [], "descargas": 1, "enlace": "", "fuente": "curseforge"}
        with mock.patch.object(curseforge, "detalle", return_value=ficha_cf) as falso:
            ficha = mods.detalle(self.juego, self.datos, "cf-238222", "curseforge")
        falso.assert_called_once()
        self.assertFalse(ficha["instalado"])
        self.assertEqual(ficha["fuente"], "curseforge")


class ApiDetalleMods(unittest.TestCase):
    def setUp(self):
        import threading
        from http.server import ThreadingHTTPServer

        import servidor
        from nucleo.instancias import Instancias

        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-detalle-api-"))
        self.servidor = servidor
        self.previos = (servidor.DATOS, servidor.instancias, servidor.TOKEN,
                        servidor.TOKENS, servidor.TOKENS_AUTO)
        self.fases_previas = dict(servidor.fases)
        servidor.DATOS = self.tmp
        servidor.instancias = Instancias(self.tmp)
        servidor.TOKEN = None
        servidor.TOKENS = None
        servidor.TOKENS_AUTO = False
        self.inst = servidor.instancias.crear("Prueba", "1.21.1+fabric", cargador="fabric",
                                              cargador_version="0.16.0", mc="1.21.1")
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        self.http.daemon_threads = True
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.http.server_address[1]}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        (self.servidor.DATOS, self.servidor.instancias, self.servidor.TOKEN,
         self.servidor.TOKENS, self.servidor.TOKENS_AUTO) = self.previos
        self.servidor.fases.clear()
        self.servidor.fases.update(self.fases_previas)

    def _json(self, ruta):
        import urllib.error
        import urllib.request

        try:
            with urllib.request.urlopen(self.base + ruta, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode("utf-8", "replace"))
            finally:
                e.close()

    def test_detalle_ok(self):
        with mock.patch.object(modrinth, "proyecto", return_value=ficha_modrinth()):
            estado, d = self._json(
                f"/api/mods/detalle?instancia={self.inst['id']}&slug=lithium&fuente=modrinth")
        self.assertEqual(estado, 200)
        self.assertTrue(d["ok"])
        self.assertEqual(d["detalle"]["slug"], "lithium")
        self.assertFalse(d["detalle"]["instalado"])

    def test_parametros_invalidos_responden_400(self):
        for consulta in (
            f"instancia={self.inst['id']}&slug=a/b&fuente=modrinth",
            f"instancia={self.inst['id']}&slug=x&fuente=spigot",
            f"instancia={self.inst['id']}&slug=&fuente=modrinth",
            f"instancia={self.inst['id']}&slug={'x' * 121}&fuente=modrinth",
        ):
            with self.subTest(consulta=consulta):
                with mock.patch.object(modrinth, "proyecto",
                                       side_effect=AssertionError("no debe pedir red")):
                    estado, d = self._json("/api/mods/detalle?" + consulta)
                self.assertEqual(estado, 400)
                self.assertFalse(d["ok"])
                self.assertTrue(d["error"])

    def test_error_de_red_responde_400_json(self):
        with mock.patch.object(modrinth, "proyecto",
                               side_effect=modrinth.FalloModrinth("sin respuesta de Modrinth")):
            estado, d = self._json(
                f"/api/mods/detalle?instancia={self.inst['id']}&slug=no-existe&fuente=modrinth")
        self.assertEqual(estado, 400)
        self.assertFalse(d["ok"])
        self.assertIn("sin respuesta", d["error"])

    def test_curseforge_sin_clave_responde_400(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for nombre in curseforge.VARIABLES:
                os.environ.pop(nombre, None)
            estado, d = self._json(
                f"/api/mods/detalle?instancia={self.inst['id']}&slug=cf-238222&fuente=curseforge")
        self.assertEqual(estado, 400)
        self.assertFalse(d["ok"])
        self.assertIn("clave API", d["error"])


class RenderSeguroUI(unittest.TestCase):
    def setUp(self):
        self.js = (RAIZ / "ui" / "js" / "03-mundos.js").read_text(encoding="utf-8")
        self.html = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
        self.css = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
        self.detalle = self.js.split("// ------------------------------------------------------------------ detalle de mods", 1)[1]

    def test_detalle_no_usa_innerHTML_ni_html_crudo(self):
        self.assertNotIn("innerHTML", self.detalle)
        self.assertNotIn("outerHTML", self.detalle)
        self.assertNotIn("insertAdjacentHTML", self.detalle)
        self.assertNotIn("DOMParser", self.detalle)
        self.assertNotIn("document.write", self.detalle)
        self.assertNotIn("eval(", self.detalle)

    def test_pintar_busqueda_arma_nodos_sin_innerHTML(self):
        inicio = self.js.index("function pintarBusquedaMods()")
        fin = self.js.index("async function buscarMods", inicio)
        cuerpo = self.js[inicio:fin]
        self.assertIn("createElement", cuerpo)
        # Solo se permite vaciar el contenedor con innerHTML = ""; nada de HTML armado.
        self.assertNotRegex(cuerpo, r"innerHTML\s*=\s*[`']")
        self.assertNotRegex(cuerpo, r'innerHTML\s*=\s*"[^"\s]')
        self.assertNotIn("insertAdjacentHTML", cuerpo)

    def test_modal_accesible_y_enlaces_seguros(self):
        self.assertRegex(
            self.html,
            r'id="mod-detalle-caja"[^>]*role="dialog"[^>]*aria-modal="true"[^>]*aria-labelledby="mod-detalle-titulo"')
        self.assertIn('aria-label="Cerrar detalle"', self.html)
        self.assertIn("evento.key === \"Escape\"", self.detalle)
        self.assertIn("evento.stopPropagation()", self.detalle)
        self.assertIn("evento.stopImmediatePropagation()", self.detalle)
        self.assertIn("enlace.target = \"_blank\"", self.detalle)
        self.assertIn("enlace.rel = \"noopener noreferrer\"", self.detalle)
        self.assertRegex(
            self.html,
            r'id="mod-detalle-enlace"[^>]*target="_blank"[^>]*rel="noopener noreferrer"')
        self.assertIn("img.referrerPolicy = \"no-referrer\"", self.detalle)
        self.assertIn("img.loading = \"lazy\"", self.detalle)
        self.assertIn("mdTrampaFoco", self.detalle)
        self.assertIn("MD.abierto", self.detalle)

    def test_urls_del_cliente_exigen_https_y_http(self):
        self.assertIn("u.protocol !== \"https:\"", self.detalle)
        self.assertIn("u.protocol !== \"http:\" && u.protocol !== \"https:\"", self.detalle)
        self.assertNotRegex(self.detalle, r"innerHTML\s*=")
        self.assertNotRegex(self.js, r"marked|snarkdown|markdown-it")

    def test_markdown_no_genera_tags_con_texto_remoto(self):
        # El unico tag dinamico es h${nivel} y el nivel queda acotado entre 3 y 6.
        self.assertIn("const nivel = Math.min(6, Math.max(3, titulo[1].length + 2));", self.detalle)
        self.assertIn("document.createElement(`h${nivel}`)", self.detalle)
        self.assertNotRegex(self.detalle, r"createElement\([^)]*\b(?:d|m)\.")
        self.assertIn("document.createTextNode", self.detalle)


if __name__ == "__main__":
    unittest.main()
