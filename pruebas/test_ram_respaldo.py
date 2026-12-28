"""RAM recomendada por version/cargador, respaldo liviano y sus endpoints."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

from nucleo import instancias as modulo_instancias, respaldo  # noqa: E402


class RamRecomendada(unittest.TestCase):
    def test_por_generacion_sin_cargador(self):
        casos = {
            "1.8.9": 2048,
            "1.12.2": 2048,
            "1.16.5": 2048,
            "1.17.1": 3072,
            "1.19.4": 3072,
            "1.20.1": 4096,
            "1.21.4": 4096,
            "26.3": 6144,
        }
        for mc, esperado in casos.items():
            with self.subTest(mc=mc):
                d = modulo_instancias.ram_recomendada(mc, "vanilla")
                self.assertEqual(d["mb"], esperado)
                self.assertEqual(d["texto"], f"{esperado / 1024:.1f} GB")

    def test_cargadores_suman_margen(self):
        self.assertEqual(modulo_instancias.ram_recomendada("1.20.1", "forge")["mb"], 6144)
        self.assertEqual(modulo_instancias.ram_recomendada("1.20.1", "neoforge")["mb"], 6144)
        self.assertEqual(modulo_instancias.ram_recomendada("1.20.1", "fabric")["mb"], 5120)
        self.assertEqual(modulo_instancias.ram_recomendada("1.20.1", "quilt")["mb"], 5120)
        self.assertEqual(modulo_instancias.ram_recomendada("1.8.9", "forge")["mb"], 3072)
        self.assertEqual(modulo_instancias.ram_recomendada("26.3", "forge")["mb"], 8192)
        self.assertIn("Forge", modulo_instancias.ram_recomendada("1.20.1", "forge")["etiqueta"])
        self.assertIn("suma", modulo_instancias.ram_recomendada("1.20.1", "forge")["detalle"])

    def test_tope_y_multiplos_de_512(self):
        for mc in ("1.7.10", "1.8.9", "1.20.1", "26.3", "desconocida", ""):
            for cargador in ("vanilla", "forge", "neoforge", "fabric", "quilt", "raro"):
                with self.subTest(mc=mc, cargador=cargador):
                    d = modulo_instancias.ram_recomendada(mc, cargador)
                    self.assertEqual(d["mb"] % 512, 0)
                    self.assertGreaterEqual(d["mb"], modulo_instancias.RAM_MIN)
                    self.assertLessEqual(d["mb"], modulo_instancias.RAM_RECOMENDADA_MAX)
                    self.assertIn(d["cargador"], ("vanilla", "forge", "neoforge", "fabric", "quilt"))

    def test_cargador_desconocido_cae_a_vanilla(self):
        d = modulo_instancias.ram_recomendada("1.20.1", "inventado")
        self.assertEqual(d["cargador"], "vanilla")
        self.assertEqual(d["mb"], 4096)

    def test_texto_raro_no_explota(self):
        d = modulo_instancias.ram_recomendada("", "")
        self.assertEqual(d["mb"], 4096)
        self.assertEqual(d["cargador"], "vanilla")


class RespaldoLiviano(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-respaldo-"))
        self.juego = self.tmp / "juego"
        (self.juego / "saves" / "Mundo uno").mkdir(parents=True)
        (self.juego / "saves" / "Mundo uno" / "level.dat").write_bytes(b"nivel" * 50)
        (self.juego / "config").mkdir()
        (self.juego / "config" / "create.toml").write_text("x = 1", encoding="utf-8")
        (self.juego / "mods").mkdir()
        (self.juego / "mods" / "gigante.jar").write_bytes(b"x" * 100_000)
        (self.juego / "logs").mkdir()
        (self.juego / "logs" / "latest.log").write_text("ruido", encoding="utf-8")
        (self.juego / "servers.dat").write_bytes(b"servidores")
        self.carpeta = self.tmp / "respaldos"

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_guarda_mundos_configs_y_servers(self):
        r = respaldo.respaldar(self.juego, self.carpeta, "mi instancia")
        self.assertTrue(Path(r["archivo"]).is_file())
        self.assertTrue(r["nombre"].startswith("mi-instancia-"))
        self.assertEqual(r["archivos"], 3)
        with zipfile.ZipFile(r["archivo"]) as z:
            nombres = set(z.namelist())
        self.assertIn("saves/Mundo uno/level.dat", nombres)
        self.assertIn("config/create.toml", nombres)
        self.assertIn("servers.dat", nombres)
        self.assertNotIn("mods/gigante.jar", nombres)
        self.assertNotIn("logs/latest.log", nombres)
        self.assertFalse(Path(r["archivo"] + ".tmp").exists())

    def test_poda_a_tres_respaldos(self):
        creados = []
        for i in range(5):
            r = respaldo.respaldar(self.juego, self.carpeta, "vespera", conservar=3)
            creados.append(Path(r["archivo"]))
            viejo = time.time() - (10 - i) * 100
            os.utime(creados[-1], (viejo, viejo))
        quedan = sorted(self.carpeta.glob("vespera-*.zip"))
        self.assertEqual(len(quedan), 3)
        self.assertNotIn(creados[0].name, [p.name for p in quedan])
        self.assertNotIn(creados[1].name, [p.name for p in quedan])

    def test_sin_nada_que_respaldar_falla(self):
        vacio = self.tmp / "vacio"
        vacio.mkdir()
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.respaldar(vacio, self.carpeta, "x")

    def test_carpeta_inexistente_falla(self):
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.respaldar(self.tmp / "no-existe", self.carpeta, "x")

    def test_ident_raro_no_sale_de_la_carpeta(self):
        r = respaldo.respaldar(self.juego, self.carpeta, "../../otro\\raro:id")
        self.assertEqual(Path(r["archivo"]).parent.resolve(), self.carpeta.resolve())


class ApiRamYRespaldo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import servidor

        cls.servidor = servidor
        cls.token_anterior = servidor.TOKEN
        servidor.TOKEN = None
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.http.daemon_threads = True
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.api = f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.servidor.TOKEN = cls.token_anterior

    def _json(self, ruta, cuerpo=None):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        req = urllib.request.Request(self.api + ruta, data=datos,
                                     headers={"Content-Type": "application/json"} if datos else {})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_ram_recomendada_por_get(self):
        d = self._json("/api/ram-recomendada?mc=1.20.1&cargador=forge")
        self.assertTrue(d["ok"])
        self.assertEqual(d["mb"], 6144)
        self.assertEqual(d["cargador"], "forge")
        d2 = self._json("/api/ram-recomendada?mc=1.8.9")
        self.assertEqual(d2["mb"], 2048)
        self.assertEqual(d2["cargador"], "vanilla")

    def test_respaldo_de_instancia_por_post(self):
        nueva = self.servidor.instancias.crear("Prueba respaldo api", "1.20.1", mc="1.20.1")
        ident = nueva["id"]
        try:
            juego = self.servidor.instancias.juego(ident)
            (juego / "saves" / "Mundo").mkdir(parents=True)
            (juego / "saves" / "Mundo" / "level.dat").write_bytes(b"mundo" * 100)
            (juego / "options.txt").write_text("fov:0.0", encoding="utf-8")
            r = self._json("/api/instancias/respaldo", {"id": ident})
            self.assertTrue(r["ok"])
            self.assertGreater(r["bytes"], 0)
            self.assertTrue(Path(r["archivo"]).is_file())
            self.assertTrue(r["archivo"].replace("\\", "/").endswith(".zip"))
            with zipfile.ZipFile(r["archivo"]) as z:
                self.assertIn("saves/Mundo/level.dat", z.namelist())
                self.assertIn("options.txt", z.namelist())
        finally:
            self.servidor.instancias.borrar(ident)

    def test_instancia_inexistente_da_error(self):
        try:
            self._json("/api/instancias/respaldo", {"id": "no-existe-esta"})
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (400, 404, 500))
        else:
            self.fail("debio fallar")


if __name__ == "__main__":
    unittest.main()
