"""Pruebas del acceso desde el telefono: token, cookie y puerta del backend."""

from __future__ import annotations

import json
import os
import sys
import tempfile

if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import remoto


class TokenYOrigen(unittest.TestCase):
    def test_es_local(self):
        for host in ("127.0.0.1", "localhost", "::1", "127.0.0.5", "LOCALHOST"):
            self.assertTrue(remoto.es_local(host), host)
        for host in ("0.0.0.0", "192.168.0.128", "10.0.0.2", ""):
            self.assertFalse(remoto.es_local(host), host)

    def test_loopback_sin_clave(self):
        with tempfile.TemporaryDirectory() as caja:
            self.assertIsNone(remoto.preparar_token(Path(caja), "127.0.0.1"))
            self.assertFalse((Path(caja) / remoto.ARCHIVO_TOKEN).exists())

    def test_loopback_con_clave_explicita(self):
        self.assertEqual(remoto.preparar_token(Path("x"), "127.0.0.1", " miapikey "), "miapikey")

    def test_red_genera_y_reutiliza_token(self):
        with tempfile.TemporaryDirectory() as caja:
            primero = remoto.preparar_token(Path(caja), "0.0.0.0")
            self.assertTrue(primero and len(primero) >= 24)
            guardado = (Path(caja) / remoto.ARCHIVO_TOKEN).read_text(encoding="utf-8").strip()
            self.assertEqual(guardado, primero)
            self.assertEqual(remoto.preparar_token(Path(caja), "0.0.0.0"), primero)

    def test_entorno_y_pedido_mandan(self):
        with tempfile.TemporaryDirectory() as caja:
            self.assertEqual(
                remoto.preparar_token(Path(caja), "0.0.0.0", entorno="desde-entorno"),
                "desde-entorno",
            )
            self.assertEqual(
                remoto.preparar_token(Path(caja), "0.0.0.0", "pedido", "entorno"),
                "pedido",
            )

    def test_cookie_ida_y_vuelta(self):
        cabecera = remoto.cookie_para("clave-segura_123")
        self.assertIn("HttpOnly", cabecera)
        self.assertIn("SameSite=Lax", cabecera)
        self.assertTrue(remoto.autorizado(cabecera.split(";", 1)[0], {}, "", "clave-segura_123"))
        self.assertFalse(remoto.autorizado(cabecera, {}, "", "otra-clave"))
        self.assertFalse(remoto.autorizado("", {}, "", "clave-segura_123"))
        self.assertFalse(remoto.autorizado("cookie-rota", {}, "", "clave-segura_123"))

    def test_cabecera_query_y_sin_clave(self):
        self.assertTrue(remoto.autorizado("", {}, "  clave  ", "clave"))
        self.assertTrue(remoto.autorizado("", {"token": ["clave"]}, "", "clave"))
        self.assertTrue(remoto.autorizado("", {}, "", None))

    def test_direccion_telefono(self):
        with mock.patch.object(remoto, "ip_local", return_value="192.168.0.128"):
            self.assertEqual(
                remoto.direccion_telefono("0.0.0.0", 8765, "tok"),
                "http://192.168.0.128:8765/?token=tok",
            )
        self.assertEqual(remoto.direccion_telefono("127.0.0.1", 8765, "tok"), "")
        self.assertEqual(remoto.direccion_telefono("0.0.0.0", 8765, None), "")

    def test_host_permitido_solo_este_equipo(self):
        for host in ("127.0.0.1", "127.0.0.1:8765", "localhost:8765", "[::1]:8765",
                     "LOCALHOST", "localhost."):
            self.assertTrue(remoto.host_permitido(host), host)
        for host in ("evil.example", "evil.example:8765", "192.168.0.128:8765",
                     "127.0.0.1#evil.example", "localhost:99999", "localhost:abc",
                     "localhost/evil", "localhost\\evil", "", "   ", "127.0.0.1:1:2",
                     "[::1]evil", "[::1"):
            self.assertFalse(remoto.host_permitido(host), host)
        with mock.patch.object(remoto, "ip_local", return_value="192.168.0.128"):
            self.assertTrue(remoto.host_permitido("192.168.0.128:8765", con_token=True))
            self.assertFalse(remoto.host_permitido("192.168.0.128:8765", con_token=False))
            self.assertFalse(remoto.host_permitido("192.168.0.99:8765", con_token=True))
            self.assertFalse(remoto.host_permitido("evil.example", con_token=True))

    def test_prioriza_red_local_sobre_vpn(self):
        self.assertEqual(
            remoto._elegir_ip(["10.2.0.2", "192.168.0.128", "127.0.0.1"]),
            "192.168.0.128",
        )
        self.assertEqual(remoto._elegir_ip(["10.2.0.2", "172.20.1.4"]), "10.2.0.2")
        self.assertEqual(remoto._elegir_ip(["127.0.0.1", "169.254.1.1", "basura"]), "")


class DispositivosTelefono(unittest.TestCase):
    def setUp(self):
        self.caja = tempfile.TemporaryDirectory()
        self.datos = Path(self.caja.name)

    def tearDown(self):
        self.caja.cleanup()

    def test_crear_listar_sin_exponer_token(self):
        d = remoto.crear_dispositivo(self.datos, "  Pixel de Verse  ")
        self.assertEqual(d["nombre"], "Pixel de Verse")
        self.assertGreaterEqual(len(d["token"]), 24)
        self.assertEqual(len(d["id"]), 8)
        self.assertTrue(d["creado"].endswith("Z"))
        lista = remoto.listar_dispositivos(self.datos)
        self.assertEqual(len(lista), 1)
        self.assertNotIn("token", lista[0])
        self.assertEqual(lista[0]["id"], d["id"])
        self.assertEqual(remoto.tokens_dispositivos(self.datos), [d["token"]])

    def test_nombre_limpio_y_limite(self):
        self.assertEqual(remoto.nombre_dispositivo("a\nb\tc\x00"), "a b c")
        self.assertEqual(remoto.nombre_dispositivo("   "), "Telefono")
        self.assertEqual(len(remoto.nombre_dispositivo("x" * 90)), remoto.LARGO_NOMBRE)
        for i in range(remoto.MAX_DISPOSITIVOS):
            remoto.crear_dispositivo(self.datos, f"T{i}")
        with self.assertRaises(ValueError):
            remoto.crear_dispositivo(self.datos, "sobra")

    def test_rotar_invalida_la_clave_anterior(self):
        d = remoto.crear_dispositivo(self.datos, "Uno")
        r = remoto.rotar_dispositivo(self.datos, d["id"])
        self.assertEqual(r["id"], d["id"])
        self.assertNotEqual(r["token"], d["token"])
        self.assertEqual(remoto.tokens_dispositivos(self.datos), [r["token"]])
        r2 = remoto.rotar_dispositivo(self.datos, d["id"], "Renombrado")
        self.assertEqual(r2["nombre"], "Renombrado")
        with self.assertRaises(KeyError):
            remoto.rotar_dispositivo(self.datos, "no-existe")

    def test_revocar_quita_el_token(self):
        d = remoto.crear_dispositivo(self.datos, "Dos")
        self.assertTrue(remoto.revocar_dispositivo(self.datos, d["id"]))
        self.assertFalse(remoto.revocar_dispositivo(self.datos, d["id"]))
        self.assertEqual(remoto.tokens_dispositivos(self.datos), [])
        self.assertEqual(remoto.listar_dispositivos(self.datos), [])

    def test_archivo_corrupto_no_rompe(self):
        (self.datos / remoto.ARCHIVO_DISPOSITIVOS).write_text("{no json", encoding="utf-8")
        self.assertEqual(remoto.listar_dispositivos(self.datos), [])
        d = remoto.crear_dispositivo(self.datos, "Nuevo")
        self.assertEqual(remoto.listar_dispositivos(self.datos)[0]["id"], d["id"])

    def test_tokens_vigentes_incluye_principal_y_dispositivos(self):
        principal = remoto.token_guardado(self.datos)
        d = remoto.crear_dispositivo(self.datos, "Uno")
        self.assertEqual(remoto.tokens_vigentes(self.datos, [], auto=True),
                         [principal, d["token"]])
        self.assertEqual(remoto.tokens_vigentes(self.datos, ["fija"], auto=False),
                         ["fija", d["token"]])
        nuevo = remoto.rotar_token(self.datos)
        self.assertNotEqual(nuevo, principal)
        self.assertEqual(remoto.tokens_vigentes(self.datos, [], auto=True)[0], nuevo)
        self.assertNotIn(principal, remoto.tokens_vigentes(self.datos, [], auto=True))

    def test_autorizado_acepta_lista_de_claves(self):
        claves = ["uno", "dos"]
        self.assertTrue(remoto.autorizado("", {}, "dos", claves))
        self.assertTrue(remoto.autorizado("", {"token": ["uno"]}, "", claves))
        self.assertFalse(remoto.autorizado("", {}, "tres", claves))
        self.assertFalse(remoto.autorizado("", {}, "", claves))
        self.assertFalse(remoto.autorizado("", {}, "", []))
        self.assertTrue(remoto.autorizado("", {}, "", None))
        self.assertFalse(remoto.autorizado("", {}, "clave-\u00f1", "clave"))

    def test_modo_token_y_aviso(self):
        self.assertEqual(remoto.modo_token("127.0.0.1"), "local")
        self.assertEqual(remoto.modo_token("127.0.0.1", "fija"), "fijo")
        self.assertEqual(remoto.modo_token("0.0.0.0"), "auto")
        self.assertEqual(remoto.modo_token("0.0.0.0", "", "entorno"), "fijo")
        self.assertIn("confianza", remoto.aviso_red())

    def test_telefono_no_ve_la_clave_en_listar(self):
        d = remoto.crear_dispositivo(self.datos, "Secreto")
        volcado = json.dumps(remoto.listar_dispositivos(self.datos))
        self.assertNotIn(d["token"], volcado)


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PuertaBackend(unittest.TestCase):
    """Levanta el Manejador real en un puerto libre y prueba la cookie."""

    @classmethod
    def setUpClass(cls):
        import servidor

        cls.servidor = servidor
        cls.anterior = servidor.TOKEN
        servidor.TOKEN = "clave-de-prueba"
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.http.daemon_threads = True
        cls.hilo = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.hilo.start()
        cls.base = f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.servidor.TOKEN = cls.anterior

    def abrir(self, ruta, datos=None, cabeceras=None):
        peticion = urllib.request.Request(self.base + ruta, data=datos, headers=cabeceras or {})
        abridor = urllib.request.build_opener(_SinRedireccion)
        try:
            with abridor.open(peticion, timeout=5) as respuesta:
                return respuesta.status, dict(respuesta.headers), respuesta.read()
        except urllib.error.HTTPError as fallo:
            try:
                return fallo.code, dict(fallo.headers), fallo.read()
            finally:
                fallo.close()

    def test_sin_clave_no_pasa(self):
        estado, _, cuerpo = self.abrir("/")
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/estilo.css")
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/api/no-existe", datos=b"{}",
                                  cabeceras={"Content-Type": "application/json"})
        self.assertEqual(estado, 401)
        self.assertIn(b"clave requerida", cuerpo)

    def test_enlace_deja_cookie_y_carga_la_ui(self):
        estado, cabeceras, _ = self.abrir("/?token=clave-de-prueba")
        self.assertEqual(estado, 302)
        self.assertEqual(cabeceras.get("Location"), "/")
        cookie = cabeceras.get("Set-Cookie", "")
        self.assertIn(remoto.COOKIE, cookie)
        estado, _, cuerpo = self.abrir("/", cabeceras={"Cookie": cookie.split(";", 1)[0]})
        self.assertEqual(estado, 200)
        self.assertIn(b"Vespera", cuerpo)

    def test_post_con_cookie_llega_al_router(self):
        estado, _, cuerpo = self.abrir(
            "/api/no-existe",
            datos=json.dumps({}).encode("utf-8"),
            cabeceras={"Content-Type": "application/json", "X-Vespera-Token": "clave-de-prueba"},
        )
        self.assertEqual(estado, 200)
        self.assertEqual(json.loads(cuerpo)["motivo"], "ruta desconocida")

    def test_token_malo_no_entra(self):
        estado, cabeceras, _ = self.abrir("/?token=otra")
        self.assertEqual(estado, 401)
        self.assertNotIn("Set-Cookie", cabeceras)

    def _crudo(self, metodo, ruta, host, cuerpo=b"", cabeceras=None):
        import http.client

        con = http.client.HTTPConnection("127.0.0.1", self.http.server_address[1], timeout=5)
        try:
            cabeceras = dict(cabeceras or {})
            cabeceras["Host"] = host
            con.request(metodo, ruta, body=cuerpo, headers=cabeceras)
            resp = con.getresponse()
            return resp.status, resp.read()
        finally:
            con.close()

    def _post_origin(self, origin, host=None, ruta="/api/no-existe"):
        puerto = self.http.server_address[1]
        return self._crudo(
            "POST", ruta, host or f"127.0.0.1:{puerto}",
            cuerpo=json.dumps({}).encode("utf-8"),
            cabeceras={
                "Content-Type": "application/json",
                "X-Vespera-Token": "clave-de-prueba",
                "Origin": origin,
            },
        )

    def test_origin_propio_pasa(self):
        puerto = self.http.server_address[1]
        estado, cuerpo = self._post_origin(f"http://127.0.0.1:{puerto}")
        self.assertEqual(estado, 200)
        self.assertEqual(json.loads(cuerpo)["motivo"], "ruta desconocida")
        estado, cuerpo = self._post_origin(
            f"http://localhost:{puerto}", host=f"localhost:{puerto}")
        self.assertEqual(estado, 200)

    def test_get_con_origin_o_sitio_ajeno_bloquea(self):
        puerto = self.http.server_address[1]
        cabeceras = {"X-Vespera-Token": "clave-de-prueba", "Origin": "http://evil.example"}
        estado, cuerpo = self._crudo("GET", "/api/inicio", f"127.0.0.1:{puerto}",
                                     cabeceras=cabeceras)
        self.assertEqual(estado, 403, cuerpo)
        cabeceras = {"X-Vespera-Token": "clave-de-prueba", "Sec-Fetch-Site": "cross-site"}
        estado, cuerpo = self._crudo("GET", "/api/inicio", f"127.0.0.1:{puerto}",
                                     cabeceras=cabeceras)
        self.assertEqual(estado, 403, cuerpo)
        estado, _ = self._crudo("GET", "/api/inicio", f"127.0.0.1:{puerto}",
                                cabeceras={"X-Vespera-Token": "clave-de-prueba",
                                           "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(estado, 200)
        # la portada se puede abrir sin Origin (navegacion normal)
        estado, _ = self._crudo("GET", "/", f"127.0.0.1:{puerto}",
                                cabeceras={"Sec-Fetch-Site": "cross-site"})
        self.assertIn(estado, (200, 302, 401))

    def test_origin_de_otro_puerto_local_o_ajeno_bloquea(self):
        puerto = self.http.server_address[1]
        for origin in (
            f"http://127.0.0.1:{puerto + 1}",
            f"http://localhost:{puerto}",
            f"http://evil.example:{puerto}",
            "http://127.0.0.1",
            "https://127.0.0.1:1",
            "null",
            "http://127.0.0.1:" + str(puerto) + "/otro",
        ):
            estado, cuerpo = self._post_origin(origin)
            self.assertEqual(estado, 403, origin)
            self.assertIn(b"origen no permitido", cuerpo, origin)

    def test_host_ajeno_bloquea_get_y_post(self):
        estado, cuerpo = self._crudo("GET", "/api/inicio", "evil.example")
        self.assertEqual(estado, 403)
        self.assertIn(b"host no permitido", cuerpo)
        estado, cuerpo = self._crudo(
            "POST", "/api/no-existe", "evil.example:8765",
            cuerpo=json.dumps({}).encode("utf-8"),
            cabeceras={"Content-Type": "application/json", "X-Vespera-Token": "clave-de-prueba"},
        )
        self.assertEqual(estado, 403)
        self.assertIn(b"host no permitido", cuerpo)
        estado, cuerpo = self._crudo("GET", "/?token=clave-de-prueba", "evil.example")
        self.assertEqual(estado, 403)
        estado, _ = self._crudo("GET", "/api/inicio", "localhost:%d" % self.http.server_address[1],
                                cabeceras={"X-Vespera-Token": "clave-de-prueba"})
        self.assertEqual(estado, 200)


class PuertaSinToken(unittest.TestCase):
    """En loopback sin clave el Host ajeno tambien se rechaza."""

    def test_dns_rebinding_sin_token(self):
        import http.client
        import servidor

        anterior = servidor.TOKEN
        servidor.TOKEN = None
        srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        srv.daemon_threads = True
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            con = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
            try:
                con.request("GET", "/api/inicio", headers={"Host": "ataque.example"})
                resp = con.getresponse()
                cuerpo = resp.read()
                self.assertEqual(resp.status, 403)
                self.assertIn(b"host no permitido", cuerpo)
            finally:
                con.close()
            peticion = urllib.request.Request(
                f"http://127.0.0.1:{srv.server_address[1]}/api/inicio")
            with urllib.request.urlopen(peticion, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
            puerto = srv.server_address[1]
            for origin, esperado in (
                (f"http://127.0.0.1:{puerto}", 200),
                (f"http://127.0.0.1:{puerto + 1}", 403),
                (f"http://127.0.0.1:{puerto}/x", 403),
                ("http://evil.example", 403),
            ):
                con = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
                try:
                    con.request(
                        "POST", "/api/no-existe", body=b"{}",
                        headers={"Host": f"127.0.0.1:{puerto}",
                                 "Content-Type": "application/json",
                                 "Origin": origin},
                    )
                    resp = con.getresponse()
                    cuerpo = resp.read()
                    self.assertEqual(resp.status, esperado, origin)
                    if esperado == 403:
                        self.assertIn(b"origen no permitido", cuerpo, origin)
                finally:
                    con.close()
        finally:
            srv.shutdown()
            srv.server_close()
            servidor.TOKEN = anterior


class TelefonoPorApi(unittest.TestCase):
    """Red local con token automatico: alta, rotacion y revocacion por dispositivo."""

    @classmethod
    def setUpClass(cls):
        import servidor

        cls.servidor = servidor
        cls.caja = tempfile.TemporaryDirectory()
        cls.datos = Path(cls.caja.name)
        cls.previos = (servidor.DATOS, servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO)
        servidor.DATOS = cls.datos
        servidor.TOKEN = remoto.token_guardado(cls.datos)
        servidor.TOKENS = []
        servidor.TOKENS_AUTO = True
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.http.daemon_threads = True
        cls.hilo = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.hilo.start()
        cls.base = f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        (cls.servidor.DATOS, cls.servidor.TOKEN,
         cls.servidor.TOKENS, cls.servidor.TOKENS_AUTO) = cls.previos
        cls.caja.cleanup()

    def setUp(self):
        for nombre in (remoto.ARCHIVO_DISPOSITIVOS, remoto.ARCHIVO_TOKEN):
            (self.datos / nombre).unlink(missing_ok=True)
        remoto.token_guardado(self.datos)

    def abrir(self, ruta, datos=None, token="", cookie="", metodo=None):
        cabeceras = {}
        if token:
            cabeceras["X-Vespera-Token"] = token
        if cookie:
            cabeceras["Cookie"] = cookie
        if datos is not None:
            datos = json.dumps(datos).encode("utf-8")
            cabeceras["Content-Type"] = "application/json"
        peticion = urllib.request.Request(self.base + ruta, data=datos, headers=cabeceras,
                                          method=metodo)
        abridor = urllib.request.build_opener(_SinRedireccion)
        try:
            with abridor.open(peticion, timeout=5) as respuesta:
                return respuesta.status, dict(respuesta.headers), respuesta.read()
        except urllib.error.HTTPError as fallo:
            try:
                return fallo.code, dict(fallo.headers), fallo.read()
            finally:
                fallo.close()

    def test_alta_uso_rotacion_y_revocacion(self):
        principal = remoto.token_guardado(self.datos)
        estado, _, _ = self.abrir("/")
        self.assertEqual(estado, 401)

        estado, _, cuerpo = self.abrir("/api/telefono/dispositivos",
                                       {"nombre": "Pixel de Verse"}, token=principal)
        self.assertEqual(estado, 200, cuerpo)
        alta = json.loads(cuerpo)["dispositivo"]
        self.assertEqual(alta["nombre"], "Pixel de Verse")
        self.assertTrue(alta["enlace"].endswith("/?token=" + alta["token"]))
        token = alta["token"]

        estado, _, cuerpo = self.abrir("/api/telefono", token=principal)
        self.assertEqual(estado, 200)
        info = json.loads(cuerpo)
        self.assertTrue(info["ok"] and info["modo_red"] and info["auto"])
        self.assertEqual([d["id"] for d in info["dispositivos"]], [alta["id"]])
        self.assertNotIn("token", info["dispositivos"][0])
        self.assertNotIn(token, cuerpo.decode("utf-8"))

        # El telefono no administra telefonos ni claves.
        estado, _, _ = self.abrir("/api/telefono", token=token)
        self.assertEqual(estado, 403)
        estado, _, _ = self.abrir("/api/telefono/dispositivos", {"nombre": "Otro"},
                                  token=token)
        self.assertEqual(estado, 403)
        estado, _, _ = self.abrir("/api/telefono/principal/rotar", {}, token=token)
        self.assertEqual(estado, 403)
        estado, _, _ = self.abrir("/api/estado", token=token)
        self.assertEqual(estado, 200)

        estado, cabeceras, _ = self.abrir("/?token=" + token)
        self.assertEqual(estado, 302)
        cookie = cabeceras.get("Set-Cookie", "").split(";", 1)[0]
        estado, _, _ = self.abrir("/", cookie=cookie)
        self.assertEqual(estado, 200)

        estado, _, cuerpo = self.abrir("/api/telefono/dispositivos/rotar",
                                       {"id": alta["id"]}, token=principal)
        self.assertEqual(estado, 200)
        rotado = json.loads(cuerpo)["dispositivo"]
        self.assertNotEqual(rotado["token"], token)
        estado, _, _ = self.abrir("/api/estado", token=token)
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/api/estado", cookie=cookie)
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/api/estado", token=rotado["token"])
        self.assertEqual(estado, 200)

        estado, _, cuerpo = self.abrir("/api/telefono/dispositivos/revocar",
                                       {"id": alta["id"]}, token=principal)
        self.assertEqual(estado, 200)
        self.assertTrue(json.loads(cuerpo)["revocado"])
        estado, _, _ = self.abrir("/api/estado", token=rotado["token"])
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/api/telefono", token=principal)
        self.assertEqual(estado, 200)

    def test_rotar_principal_invalida_el_token_anterior(self):
        principal = remoto.token_guardado(self.datos)
        estado, _, cuerpo = self.abrir("/api/telefono/principal/rotar", {}, token=principal)
        self.assertEqual(estado, 200)
        respuesta = json.loads(cuerpo)
        self.assertTrue(respuesta["ok"])
        nuevo = respuesta["enlace"].split("?token=", 1)[1]
        self.assertNotEqual(nuevo, principal)
        estado, _, _ = self.abrir("/api/telefono", token=principal)
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/api/telefono", token=nuevo)
        self.assertEqual(estado, 200)

    def test_rotar_principal_rechaza_token_fijo(self):
        previo_auto, previos_tokens = self.servidor.TOKENS_AUTO, self.servidor.TOKENS
        try:
            self.servidor.TOKENS_AUTO = False
            self.servidor.TOKENS = ["clave-fija"]
            estado, _, cuerpo = self.abrir("/api/telefono/principal/rotar", {},
                                           token="clave-fija")
            self.assertEqual(estado, 200)
            self.assertFalse(json.loads(cuerpo)["ok"])
        finally:
            self.servidor.TOKENS_AUTO, self.servidor.TOKENS = previo_auto, previos_tokens

    def test_alta_sin_nombre_usa_telefono(self):
        principal = remoto.token_guardado(self.datos)
        estado, _, cuerpo = self.abrir("/api/telefono/dispositivos", {}, token=principal)
        self.assertEqual(estado, 200)
        self.assertEqual(json.loads(cuerpo)["dispositivo"]["nombre"], "Telefono")


class TelefonoSinToken(unittest.TestCase):
    def test_listar_en_loopback_sin_clave(self):
        import http.client
        import servidor

        with tempfile.TemporaryDirectory() as caja:
            previos = (servidor.DATOS, servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO)
            srv = None
            try:
                servidor.DATOS = Path(caja)
                servidor.TOKEN = None
                servidor.TOKENS = None
                servidor.TOKENS_AUTO = False
                srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
                srv.daemon_threads = True
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                con = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
                try:
                    con.request("GET", "/api/telefono")
                    resp = con.getresponse()
                    cuerpo = resp.read()
                    self.assertEqual(resp.status, 200)
                finally:
                    con.close()
                info = json.loads(cuerpo)
                self.assertFalse(info["modo_red"])
                self.assertEqual(info["dispositivos"], [])
            finally:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
                (servidor.DATOS, servidor.TOKEN,
                 servidor.TOKENS, servidor.TOKENS_AUTO) = previos

    def test_clave_ilegible_cierra_el_acceso(self):
        import http.client
        import servidor

        with tempfile.TemporaryDirectory() as caja:
            datos = Path(caja)
            (datos / remoto.ARCHIVO_TOKEN).mkdir()
            previos = (servidor.DATOS, servidor.TOKEN, servidor.TOKENS, servidor.TOKENS_AUTO)
            srv = None
            try:
                servidor.DATOS = datos
                servidor.TOKEN = None
                servidor.TOKENS = []
                servidor.TOKENS_AUTO = True
                self.assertEqual(remoto.tokens_vigentes(datos, [], True), [])
                self.assertFalse(remoto.autorizado("", {}, "", remoto.tokens_vigentes(datos, [], True)))
                srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
                srv.daemon_threads = True
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                con = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
                try:
                    con.request("GET", "/api/telefono")
                    resp = con.getresponse()
                    resp.read()
                    self.assertEqual(resp.status, 401)
                finally:
                    con.close()
            finally:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
                (servidor.DATOS, servidor.TOKEN,
                 servidor.TOKENS, servidor.TOKENS_AUTO) = previos


if __name__ == "__main__":
    unittest.main()
