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


if __name__ == "__main__":
    unittest.main()
