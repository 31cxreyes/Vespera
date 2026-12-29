"""HTTPS autofirmado del modo telefono: certificado real con openssl y socket TLS."""

from __future__ import annotations

import http.client
import ssl
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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
