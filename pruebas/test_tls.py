"""HTTPS autofirmado del modo telefono: certificado real con openssl y socket TLS."""

from __future__ import annotations

import http.client
import os
import socket
import ssl
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

from nucleo import remoto, tls


class _Saludo(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        cuerpo = b"hola-https"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, formato, *args):
        return


class CertificadoTls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name) / "datos"
        self.datos.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_sin_certificado_no_hay_contexto(self):
        self.assertFalse(tls.vigente(self.datos))
        self.assertIsNone(tls.contexto(self.datos))
        estado = tls.estado(self.datos)
        self.assertIn("disponible", estado)
        self.assertFalse(estado["listo"])

    def test_sin_openssl_avisa_y_no_revienta(self):
        with mock.patch.object(tls, "buscar_openssl", return_value=None):
            r = tls.crear(self.datos)
            self.assertFalse(r["ok"])
            self.assertIn("openssl", r["motivo"])
            self.assertIsNone(tls.contexto(self.datos))
            self.assertFalse(tls.estado(self.datos)["disponible"])

    @unittest.skipUnless(tls.buscar_openssl(), "openssl no disponible en esta PC")
    def test_openssl_genera_certificado_vigente(self):
        r = tls.asegurar(self.datos)
        self.assertTrue(r["ok"], r.get("motivo"))
        self.assertTrue(r["creado"])
        cert, clave = tls.rutas(self.datos)
        self.assertTrue(cert.is_file() and clave.is_file())
        self.assertEqual(cert.parent, self.datos / tls.CARPETA)
        self.assertTrue(tls.vigente(self.datos))
        ctx = tls.contexto(self.datos)
        self.assertIsNotNone(ctx)
        # segundo intento: no regenera
        r2 = tls.asegurar(self.datos)
        self.assertTrue(r2["ok"])
        self.assertFalse(r2["creado"])
        estado = tls.estado(self.datos)
        self.assertTrue(estado["disponible"])
        self.assertTrue(estado["listo"])

    @unittest.skipUnless(tls.buscar_openssl(), "openssl no disponible en esta PC")
    def test_socket_envuelto_responde_https(self):
        self.assertTrue(tls.asegurar(self.datos)["ok"])
        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Saludo)
        self.addCleanup(srv.server_close)
        self.assertIsNotNone(tls.activar(srv, self.datos))
        puerto = srv.server_address[1]
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        self.addCleanup(srv.shutdown)
        contexto = ssl._create_unverified_context()
        conn = http.client.HTTPSConnection("127.0.0.1", puerto, context=contexto, timeout=10)
        try:
            conn.request("GET", "/")
            resp = conn.getresponse()
            cuerpo = resp.read()
        finally:
            conn.close()
        self.assertEqual(resp.status, 200)
        self.assertEqual(cuerpo, b"hola-https")

    @unittest.skipUnless(tls.buscar_openssl(), "openssl no disponible en esta PC")
    def test_par_que_no_casa_se_regenera(self):
        self.assertTrue(tls.asegurar(self.datos)["ok"])
        cert, clave = tls.rutas(self.datos)
        clave.write_text("clave-basura", encoding="utf-8")
        self.assertFalse(tls.vigente(self.datos))
        self.assertIsNone(tls.contexto(self.datos))
        self.assertFalse(tls.estado(self.datos)["listo"])
        r = tls.asegurar(self.datos)
        self.assertTrue(r["ok"], r.get("motivo"))
        self.assertTrue(r["creado"])
        self.assertTrue(tls.vigente(self.datos))
        self.assertIsNotNone(tls.contexto(self.datos))

    @unittest.skipUnless(tls.buscar_openssl(), "openssl no disponible en esta PC")
    def test_socket_mudo_no_congela_el_servidor(self):
        from http.server import ThreadingHTTPServer as _Srv
        import servidor as srv_mod

        class Hola(srv_mod.Manejador):
            def do_GET(self):  # noqa: N802
                cuerpo = b"ok"
                self.send_response(200)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

        self.assertTrue(tls.asegurar(self.datos)["ok"])
        srv = _Srv(("127.0.0.1", 0), Hola)
        self.addCleanup(srv.server_close)
        self.assertIsNotNone(tls.activar(srv, self.datos))
        puerto = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        mudo = socket.create_connection(("127.0.0.1", puerto), timeout=5)
        try:
            time.sleep(0.2)
            contexto = ssl._create_unverified_context()
            conn = http.client.HTTPSConnection("127.0.0.1", puerto, context=contexto, timeout=4)
            inicio = time.monotonic()
            conn.request("GET", "/")
            resp = conn.getresponse()
            cuerpo = resp.read()
            conn.close()
            self.assertEqual(resp.status, 200)
            self.assertEqual(cuerpo, b"ok")
            self.assertLess(time.monotonic() - inicio, 3.0)
        finally:
            mudo.close()

    def test_cookie_secure_en_https(self):
        sin = remoto.cookie_para("tok")
        con = remoto.cookie_para("tok", secure=True)
        self.assertNotIn("Secure", sin)
        self.assertIn("Secure", con)
        self.assertIn("HttpOnly", con)

    def test_enlace_https_y_aviso(self):
        with mock.patch.object(remoto, "ip_local", return_value="192.168.0.128"):
            self.assertEqual(
                remoto.direccion_telefono("0.0.0.0", 8765, "tok", "https"),
                "https://192.168.0.128:8765/?token=tok",
            )
        self.assertEqual(remoto.direccion_telefono("127.0.0.1", 8765, "tok", "https"), "")
        self.assertIn("HTTPS", remoto.aviso_red(True))
        self.assertIn("sin HTTPS", remoto.aviso_red(False))


if __name__ == "__main__":
    unittest.main()
