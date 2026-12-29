"""Pruebas de compartir servidor local por LAN (V17)."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import compartir, mods, servidor_local


def _sha(datos: bytes) -> str:
    return hashlib.sha512(datos).hexdigest()


def _servidor_falso(archivos: dict[str, bytes]):
    """Mini backend HTTP que sirve un manifiesto y sus archivos por indice."""
    estado = {"id": "", "clave": "", "manifiesto": None, "archivos": archivos,
              "corromper": set(), "pedidos": []}

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            parsed = urlparse(self.path)
            consulta = parse_qs(parsed.query)
            if self.headers.get("X-Vespera-Compartir") != estado["clave"]:
                self.send_response(404)
                self.end_headers()
                return
            if parse_qs(parsed.query).get("id", [""])[0] != estado["id"]:
                self.send_response(404)
                self.end_headers()
                return
            if parsed.path == "/api/compartir/manifiesto":
                cuerpo = json.dumps({"ok": True, "manifiesto": estado["manifiesto"]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)
                return
            if parsed.path == "/api/compartir/archivo":
                indice = consulta.get("indice", ["-1"])[0]
                estado["pedidos"].append(indice)
                mapa = estado["archivos"]
                if indice not in mapa:
                    self.send_response(404)
                    self.end_headers()
                    return
                datos = mapa[indice]
                if indice in estado["corromper"]:
                    datos = b"corrupto"
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)
                return
            self.send_response(404)
            self.end_headers()

    http = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    http.daemon_threads = True
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return http, estado


class CompartirBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-compartir-"))
        self.host_datos = self.tmp / "host-datos"
        self.host_datos.mkdir()
        self.carpeta_srv = self.host_datos / "servidores-locales" / "srv-1"
        (self.carpeta_srv / "mods").mkdir(parents=True)
        (self.carpeta_srv / "config").mkdir(parents=True)
        self.mod_bytes = b"jar-de-prueba" * 100
        (self.carpeta_srv / "mods" / "ejemplo.jar").write_bytes(self.mod_bytes)
        (self.carpeta_srv / "mods" / "viejo.jar.disabled").write_bytes(b"off")
        (self.carpeta_srv / "config" / "ajustes.toml").write_text("x = 1\n", encoding="utf-8")
        (self.carpeta_srv / "config" / "secretos.env").write_text("TOKEN=no\n", encoding="utf-8")
        mods._registrar(self.carpeta_srv, [{
            "archivo": "ejemplo.jar", "titulo": "Ejemplo", "slug": "ejemplo",
            "id": "abc", "version_id": "ver1", "version": "1.0", "activo": True,
            "sha512": _sha(self.mod_bytes),
        }])
        self.info = {
            "nombre": "Cueva LAN", "mc": "1.21.1", "cargador": "fabric",
            "cargador_version": "0.16.0", "puerto": 25565, "online_mode": False,
            "difficulty": "normal", "max_jugadores": 6,
        }
        self.http = None
        self.estado = None
        self._previos = None

    def tearDown(self):
        if self.http is not None:
            self.http.shutdown()
            self.http.server_close()


class ManifiestoYcodigo(CompartirBase):
    def test_manifiesto_incluye_mods_y_configs_sin_secretos(self):
        manifiesto = compartir.crear_manifiesto(self.carpeta_srv, self.info)
        rutas = [a["ruta"] for a in manifiesto["archivos"]]
        self.assertIn("mods/ejemplo.jar", rutas)
        self.assertIn("mods/viejo.jar.disabled", rutas)
        self.assertIn("config/ajustes.toml", rutas)
        self.assertNotIn("config/secretos.env", rutas)
        self.assertEqual(manifiesto["cargador"], "fabric")
        self.assertEqual(manifiesto["cargador_version"], "0.16.0")
        self.assertEqual(manifiesto["servidor"]["puerto"], 25565)
        self.assertEqual(manifiesto["mods"][0]["version_id"], "ver1")
        for archivo in manifiesto["archivos"]:
            if archivo["origen"] == "lan":
                self.assertNotIn("url", archivo)

    def test_modrinth_solo_si_el_hash_del_cdn_coincide(self):
        version = {
            "id": "ver1", "version_number": "1.0", "version_type": "release",
            "loaders": ["fabric"], "game_versions": ["1.21.1"],
            "files": [{"filename": "ejemplo.jar", "primary": True,
                       "url": "https://cdn.modrinth.com/data/abc/versions/ver1/ejemplo.jar",
                       "hashes": {"sha512": _sha(self.mod_bytes)}}],
        }
        with mock.patch.object(compartir.modrinth, "version_por_id", return_value=version):
            manifiesto = compartir.crear_manifiesto(self.carpeta_srv, self.info)
        entrada = next(a for a in manifiesto["archivos"] if a["ruta"] == "mods/ejemplo.jar")
        self.assertEqual(entrada["origen"], "modrinth")
        self.assertTrue(entrada["url"].startswith("https://cdn.modrinth.com/"))

        version["files"][0]["hashes"]["sha512"] = "a" * 128
        with mock.patch.object(compartir.modrinth, "version_por_id", return_value=version):
            manifiesto = compartir.crear_manifiesto(self.carpeta_srv, self.info)
        entrada = next(a for a in manifiesto["archivos"] if a["ruta"] == "mods/ejemplo.jar")
        self.assertEqual(entrada["origen"], "lan")
        self.assertNotIn("url", entrada)

        version["files"][0]["hashes"]["sha512"] = _sha(self.mod_bytes)
        version["files"][0]["url"] = "https://evil.example/ejemplo.jar"
        with mock.patch.object(compartir.modrinth, "version_por_id", return_value=version):
            manifiesto = compartir.crear_manifiesto(self.carpeta_srv, self.info)
        entrada = next(a for a in manifiesto["archivos"] if a["ruta"] == "mods/ejemplo.jar")
        self.assertEqual(entrada["origen"], "lan")

    def test_validar_rechaza_traversal_url_ajena_y_hash_roto(self):
        base = compartir.crear_manifiesto(self.carpeta_srv, self.info)
        malo = json.loads(json.dumps(base))
        malo["archivos"][0]["ruta"] = "../fuera.jar"
        with self.assertRaises(compartir.FalloCompartir):
            compartir.validar_manifiesto(malo)

        malo = json.loads(json.dumps(base))
        malo["archivos"][0]["origen"] = "modrinth"
        malo["archivos"][0]["url"] = "https://evil.example/x.jar"
        with self.assertRaises(compartir.FalloCompartir):
            compartir.validar_manifiesto(malo)

        malo = json.loads(json.dumps(base))
        malo["mods"][0]["sha512"] = "0" * 128
        with self.assertRaises(compartir.FalloCompartir):
            compartir.validar_manifiesto(malo)

        malo = json.loads(json.dumps(base))
        malo["cargador"] = "raro"
        with self.assertRaises(compartir.FalloCompartir):
            compartir.validar_manifiesto(malo)

    def test_codigo_ida_y_vuelta_y_rechazos(self):
        codigo = compartir.crear_codigo("abc12345", "192.168.1.20", 8765, "k" * 24)
        self.assertTrue(codigo.startswith("VSP1-"))
        leido = compartir.leer_codigo(codigo)
        self.assertEqual((leido["id"], leido["host"], leido["puerto"], leido["clave"]),
                         ("abc12345", "192.168.1.20", 8765, "k" * 24))
        self.assertEqual(leido["base"], "http://192.168.1.20:8765")
        with self.assertRaises(compartir.FalloCompartir):
            compartir.crear_codigo("abc12345", "8.8.8.8", 8765, "k" * 24)
        with self.assertRaises(compartir.FalloCompartir):
            compartir.leer_codigo(codigo[:-4] + "AAAA")
        with self.assertRaises(compartir.FalloCompartir):
            compartir.leer_codigo("VSP1-" + base64.urlsafe_b64encode(b"x" * 2000).decode())

    def test_host_publico_loopback_sin_ip_lan(self):
        with mock.patch.object(compartir.remoto, "ip_local", return_value=""):
            self.assertEqual(compartir.host_publico("127.0.0.1"), "127.0.0.1")
            self.assertEqual(compartir.host_publico("0.0.0.0"), "127.0.0.1")
        with mock.patch.object(compartir.remoto, "ip_local", return_value="192.168.0.9"):
            self.assertEqual(compartir.host_publico("0.0.0.0"), "192.168.0.9")
            # En loopback el codigo apunta a loopback aunque haya IP de LAN.
            self.assertEqual(compartir.host_publico("127.0.0.1"), "127.0.0.1")
            self.assertEqual(compartir.host_publico("localhost"), "127.0.0.1")


class InvitacionLAN(CompartirBase):
    def _crear(self, codigo_de_prueba=False):
        manifiesto = compartir.crear_manifiesto(self.carpeta_srv, self.info)
        archivos = {}
        for i, entrada in enumerate(manifiesto["archivos"]):
            archivos[str(i)] = (self.carpeta_srv / Path(*entrada["ruta"].split("/"))).read_bytes()
        self.http, self.estado = _servidor_falso(archivos)
        puerto = self.http.server_address[1]
        with mock.patch.object(compartir, "host_publico", return_value="127.0.0.1"):
            inv = compartir.crear_invitacion(
                self.host_datos, "srv-1", self.carpeta_srv, self.info,
                "0.0.0.0", puerto)
        self.estado["id"] = inv["id"]
        self.estado["manifiesto"] = inv["manifiesto"]
        self.estado["clave"] = compartir.leer_codigo(inv["codigo"])["clave"]
        return inv, manifiesto

    def test_invitacion_guarda_hash_de_clave_y_requiere_clave(self):
        inv, _ = self._crear()
        registro = json.loads((self.host_datos / "compartidos" / f"{inv['id']}.json").read_text(encoding="utf-8"))
        self.assertNotIn("clave", registro)
        self.assertEqual(len(registro["clave_hash"]), 64)
        with self.assertRaises(compartir.FalloCompartir):
            compartir.cargar_recurso(self.host_datos, inv["id"], "clave-mala-12345678")

    def test_sincronizar_aplica_archivos_y_registra_mods(self):
        _, _ = self._crear()
        codigo = compartir.crear_codigo(self.estado["id"], "127.0.0.1",
                                        self.http.server_address[1], self.estado["clave"])
        conexion, manifiesto = compartir.leer_invitacion(self.tmp / "cliente", codigo)
        juego = self.tmp / "cliente" / "instancias" / "nueva" / "juego"
        resumen = compartir.sincronizar(juego, manifiesto, conexion)
        self.assertEqual(resumen["mods"], 2)
        self.assertEqual(resumen["configs"], 1)
        self.assertEqual((juego / "mods" / "ejemplo.jar").read_bytes(), self.mod_bytes)
        self.assertTrue((juego / "mods" / "viejo.jar.disabled").is_file())
        self.assertEqual((juego / "config" / "ajustes.toml").read_text(encoding="utf-8"), "x = 1\n")
        self.assertFalse((juego / "config" / "secretos.env").exists())
        registrados = {m["archivo"]: m for m in mods.listar(juego)}
        self.assertEqual(registrados["ejemplo.jar"]["origen"], "compartido")
        self.assertEqual(registrados["ejemplo.jar"]["version_id"], "ver1")
        # Segunda vez reutiliza todo sin volver a pedir archivos.
        pedidos = len(self.estado["pedidos"])
        otra = compartir.sincronizar(juego, manifiesto, conexion)
        self.assertEqual(otra["descargados"], 0)
        self.assertEqual(otra["reusados"], 3)
        self.assertEqual(len(self.estado["pedidos"]), pedidos)

    def test_hash_corrupto_no_deja_archivo(self):
        inv, manifiesto = self._crear()
        self.estado["corromper"].add("0")
        conexion = compartir.leer_codigo(inv["codigo"])
        juego = self.tmp / "cliente-roto"
        with self.assertRaises(compartir.FalloCompartir):
            compartir.sincronizar(juego, manifiesto, conexion)
        self.assertFalse((juego / "mods" / "ejemplo.jar").exists())
        self.assertEqual(list((juego / "mods").glob("*.part")), [])

    def test_api_unirse_crea_instancia_y_servidor(self):
        import servidor
        from nucleo.instancias import Instancias

        inv, _ = self._crear()
        cliente = self.tmp / "cliente-api"
        previos = (servidor.DATOS, servidor.instancias, servidor.servidores_locales,
                   servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO)
        http = None
        try:
            servidor.DATOS = cliente
            servidor.instancias = Instancias(cliente)
            servidor.servidores_locales = servidor_local.ServidoresLocales(cliente)
            servidor.TOKEN = None
            servidor.TOKENS = None
            servidor.TOKENS_AUTO = False
            http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
            http.daemon_threads = True
            threading.Thread(target=http.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{http.server_address[1]}"

            def post(ruta, cuerpo):
                datos = json.dumps(cuerpo).encode()
                req = urllib.request.Request(base + ruta, data=datos,
                                             headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return r.status, json.loads(r.read().decode())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read().decode("utf-8", "replace"))

            with mock.patch.object(servidor.catalogo, "existe", return_value=True), \
                    mock.patch.object(servidor, "_instalar_cargador_en_fondo") as fondo:
                estado, d = post("/api/servidores-locales/unirse", {"codigo": inv["codigo"]})
            self.assertEqual(estado, 200, d)
            self.assertTrue(d["ok"])
            self.assertEqual(d["instancia"]["cargador"], "fabric")
            self.assertEqual(d["instancia"]["mc"], "1.21.1")
            self.assertEqual(d["resumen"]["mods"], 2)
            self.assertEqual(d["servidor"]["direccion"],
                             f"127.0.0.1:{self.info['puerto']}")
            self.assertEqual(len(list(servidor.instancias.lista())), 1)
            fondo.assert_called_once()
            ident = d["instancia"]["id"]
            juego = servidor.instancias.juego(ident)
            self.assertEqual((juego / "mods" / "ejemplo.jar").read_bytes(), self.mod_bytes)
            from nucleo import servidores
            self.assertEqual([s["ip"] for s in servidores.leer(juego)],
                             [f"127.0.0.1:{self.info['puerto']}"])

            estado, error = post("/api/servidores-locales/unirse", {"codigo": "VSP1-malo"})
            self.assertEqual(estado, 400)
            self.assertFalse(error["ok"])
        finally:
            if http is not None:
                http.shutdown()
                http.server_close()
            (servidor.DATOS, servidor.instancias, servidor.servidores_locales,
             servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO) = previos

    def test_api_unirse_revierte_si_falla_un_archivo(self):
        import servidor
        from nucleo.instancias import Instancias

        inv, _ = self._crear()
        self.estado["corromper"].add("1")
        cliente = self.tmp / "cliente-rollback"
        previos = (servidor.DATOS, servidor.instancias, servidor.servidores_locales,
                   servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO)
        http = None
        try:
            servidor.DATOS = cliente
            servidor.instancias = Instancias(cliente)
            servidor.servidores_locales = servidor_local.ServidoresLocales(cliente)
            servidor.TOKEN = None
            servidor.TOKENS = None
            servidor.TOKENS_AUTO = False
            http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
            http.daemon_threads = True
            threading.Thread(target=http.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{http.server_address[1]}"
            datos = json.dumps({"codigo": inv["codigo"]}).encode()
            req = urllib.request.Request(base + "/api/servidores-locales/unirse", data=datos,
                                         headers={"Content-Type": "application/json"})
            with mock.patch.object(servidor.catalogo, "existe", return_value=True):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(req, timeout=30)
                self.assertEqual(error.exception.code, 400)
            self.assertEqual(list(servidor.instancias.lista()), [])
            ruta = cliente / "instancias"
            self.assertEqual(list(ruta.iterdir()) if ruta.exists() else [], [])
        finally:
            if http is not None:
                http.shutdown()
                http.server_close()
            (servidor.DATOS, servidor.instancias, servidor.servidores_locales,
             servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO) = previos


class EndpointsAnfitrion(CompartirBase):
    def test_get_compartir_sirve_manifiesto_y_archivo_con_clave(self):
        import servidor

        inv = compartir.crear_invitacion(
            self.host_datos, "srv-1", self.carpeta_srv, self.info, "127.0.0.1", 8765)
        previos = (servidor.DATOS, servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO,
                   servidor.servidores_locales)
        falso_local = mock.Mock()
        falso_local.obtener.return_value = self.info
        falso_local.carpeta.return_value = self.carpeta_srv
        http = None
        try:
            servidor.DATOS = self.host_datos
            servidor.servidores_locales = falso_local
            servidor.TOKEN = None
            servidor.TOKENS = None
            servidor.TOKENS_AUTO = False
            http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
            http.daemon_threads = True
            threading.Thread(target=http.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{http.server_address[1]}"
            clave = compartir.leer_codigo(inv["codigo"])["clave"]

            def get(ruta, con_clave=True):
                cabeceras = {"X-Vespera-Compartir": clave} if con_clave else {}
                req = urllib.request.Request(base + ruta, headers=cabeceras)
                try:
                    with urllib.request.urlopen(req, timeout=20) as r:
                        return r.status, r.read()
                except urllib.error.HTTPError as e:
                    return e.code, e.read()

            estado, crudo = get(f"/api/compartir/manifiesto?id={inv['id']}", con_clave=False)
            self.assertEqual(estado, 404)
            estado, crudo = get(f"/api/compartir/manifiesto?id={inv['id']}")
            self.assertEqual(estado, 200)
            cuerpo = json.loads(crudo.decode())
            self.assertEqual(cuerpo["manifiesto"]["nombre"], "Cueva LAN")
            estado, crudo = get(f"/api/compartir/archivo?id={inv['id']}&indice=0")
            self.assertEqual(estado, 200)
            self.assertEqual(crudo, self.mod_bytes)
            estado, _ = get(f"/api/compartir/archivo?id={inv['id']}&indice=99")
            self.assertEqual(estado, 404)
            estado, _ = get("/api/compartir/archivo?id=otro&indice=0")
            self.assertEqual(estado, 404)

            # La PC anfitriona genera la invitacion por su API normal.
            req = urllib.request.Request(
                base + "/api/servidores-locales/compartir",
                data=json.dumps({"id": "srv-1"}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                dato = json.loads(r.read().decode())
            self.assertTrue(dato["ok"])
            self.assertTrue(dato["codigo"].startswith("VSP1-"))
            self.assertEqual(dato["resumen"]["mods"], 2)
            self.assertEqual(dato["resumen"]["configs"], 1)
            self.assertIn("solo en tu PC", dato["aviso"])
            self.assertFalse(dato["en_red"])
        finally:
            if http is not None:
                http.shutdown()
                http.server_close()
            (servidor.DATOS, servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO,
             servidor.servidores_locales) = previos


if __name__ == "__main__":
    unittest.main()
