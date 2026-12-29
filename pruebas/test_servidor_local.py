"""Servidor local: alta, ajustes, consola, arranque/parada simulados y API."""

from __future__ import annotations

import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

from nucleo import respaldo, servidor_local  # noqa: E402


def puerto_libre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


FAKE_SERVER = r'''
import sys
print("[12:00:00] [Server thread/INFO]: Starting minecraft server version 1.21.1", flush=True)
print("[12:00:01] [Server thread/INFO]: Done (0.104s)! For help, type \"help\"", flush=True)
print("[12:00:10] [Server thread/INFO]: Vespera joined the game", flush=True)
for linea in sys.stdin:
    comando = linea.strip()
    print(f"[12:00:11] [Server thread/INFO]: recibido: {comando}", flush=True)
    if comando == "stop":
        print("[12:00:12] [Server thread/INFO]: Stopping server", flush=True)
        break
'''


class ServidorLocalBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-srv-"))
        self.srv = servidor_local.ServidoresLocales(self.tmp / "datos")
        self._puertos = []

    def tearDown(self):
        self.srv.detener_todos()
        for p in list(self.srv._procesos.values()):
            try:
                p.kill()
            except OSError:
                pass

    def _puerto(self):
        p = puerto_libre()
        self._puertos.append(p)
        return p

    def _crear(self, nombre="Cueva", **extra):
        datos = dict(nombre=nombre, mc="1.21.1", cargador="vanilla", ram=4096,
                     puerto=self._puerto(), max_jugadores=8)
        datos.update(extra)
        return self.srv.crear(**datos)


class CrudServidorLocal(ServidorLocalBase):
    def test_crear_deja_carpeta_eula_y_propiedades(self):
        s = self._crear()
        self.assertEqual(s["nombre"], "Cueva")
        self.assertEqual(s["estado"], "sin-instalar")
        self.assertFalse(s["instalado"])
        carpeta = self.srv.carpeta(s["id"])
        self.assertTrue((carpeta / "eula.txt").is_file())
        self.assertIn("eula=true", (carpeta / "eula.txt").read_text(encoding="utf-8"))
        props = servidor_local._leer_propiedades(carpeta / "server.properties")
        self.assertEqual(props["motd"], "Cueva")
        self.assertEqual(props["server-port"], str(s["puerto"]))
        self.assertEqual(props["online-mode"], "false")
        self.assertEqual(props["max-players"], "8")
        self.assertEqual(props["difficulty"], "normal")
        self.assertEqual(self.srv.obtener(s["id"])["direccion"], f"127.0.0.1:{s['puerto']}")

    def test_matar_arbol_mata_hijos_de_cmd_bat(self):
        if os.name != "nt":
            self.skipTest("solo Windows")
        import subprocess

        caja = self.tmp / "arbol"
        caja.mkdir()
        pidfile = caja / "hijo.pid"
        (caja / "hijo.py").write_text(
            "import os, sys, time\n"
            "open(sys.argv[1], 'w').write(str(os.getpid()))\n"
            "time.sleep(120)\n",
            encoding="utf-8",
        )
        (caja / "run.bat").write_text(
            f'@echo off\r\n"{sys.executable}" hijo.py "{pidfile}"\r\n', encoding="utf-8")
        proc = subprocess.Popen(
            ["cmd", "/c", str(caja / "run.bat")], cwd=str(caja),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=servidor_local._sin_ventana(),
        )
        try:
            limite = time.time() + 15
            while time.time() < limite:
                if pidfile.is_file() and pidfile.read_text().strip().isdigit():
                    break
                time.sleep(0.1)
            self.assertTrue(pidfile.is_file(), "el hijo no arranco")
            pid_hijo = int(pidfile.read_text().strip())
            servidor_local._matar_arbol(proc)
            proc.wait(timeout=10)
            limite = time.time() + 10
            vivo = True
            while time.time() < limite:
                salida = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {pid_hijo}", "/NH"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    creationflags=servidor_local._sin_ventana(),
                )
                vivo = str(pid_hijo) in (salida.stdout or "")
                if not vivo:
                    break
                time.sleep(0.2)
            self.assertFalse(vivo, "el hijo del .bat quedo huerfano")
        finally:
            if proc.poll() is None:
                proc.kill()

    def test_ids_unicos_con_mismo_nombre(self):
        a = self._crear("Cueva")
        b = self._crear("Cueva")
        self.assertEqual(a["id"], "cueva")
        self.assertEqual(b["id"], "cueva-2")
        self.assertEqual(len(self.srv.listar()), 2)

    def test_nombre_invalido(self):
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("")
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("x" * 41)

    def test_puerto_duplicado_o_fuera_de_rango(self):
        s = self._crear("Uno")
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Dos", puerto=s["puerto"])
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Tres", puerto=80)
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Cuatro", puerto="abc")

    def test_puerto_ocupado_por_otro_programa(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ocupado:
            ocupado.bind(("0.0.0.0", 0))
            ocupado.listen(1)
            puerto = ocupado.getsockname()[1]
            if puerto < 1024:
                self.skipTest("puerto efimero bajo 1024")
            with self.assertRaises(servidor_local.FalloServidor):
                self._crear("Ocupado", puerto=puerto)

    def test_ram_invalida_y_redondeo(self):
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Poca", ram=128)
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Muxa", ram=999999)
        s = self._crear("Media", ram=3000)
        self.assertEqual(s["ram"], 3072)

    def test_cargador_necesita_version(self):
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Fabrica", cargador="fabric", cargador_version="")
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("Raro", cargador="paper", cargador_version="1")

    def test_ajustar_actualiza_registro_y_propiedades(self):
        s = self._crear("Ajustes")
        cambio = self.srv.ajustar(s["id"], {
            "ram": 6144, "puerto": self._puerto(), "max_jugadores": 16,
            "difficulty": "hard", "online_mode": True, "jvm_args": "-XX:+UseZGC",
        })
        self.assertEqual(cambio["ram"], 6144)
        self.assertEqual(cambio["max_jugadores"], 16)
        self.assertEqual(cambio["difficulty"], "hard")
        self.assertTrue(cambio["online_mode"])
        self.assertEqual(cambio["jvm_args"], "-XX:+UseZGC")
        props = servidor_local._leer_propiedades(self.srv.carpeta(s["id"]) / "server.properties")
        self.assertEqual(props["server-port"], str(cambio["puerto"]))
        self.assertEqual(props["online-mode"], "true")
        self.assertEqual(props["max-players"], "16")
        self.assertEqual(props["difficulty"], "hard")

    def test_saltos_de_linea_no_inyectan_propiedades(self):
        with self.assertRaises(servidor_local.FalloServidor):
            self._crear("T\nenable-rcon=true\nrcon.password=x")
        s = self._crear("Inyeccion")
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.ajustar(s["id"], {"motd": "Hola\nenable-rcon=true\nrcon.password=hack"})
        archivo = self.srv.base / s["id"] / "server.properties"
        if archivo.is_file():
            texto = archivo.read_text(encoding="utf-8")
            self.assertNotIn("enable-rcon=true\n", texto)
            self.assertNotIn("\nrcon.password", texto)
        for malo in ({"pvp": "quizas"}, {"view-distance": "999"}, {"view-distance": "abc"},
                     {"simulation-distance": "0"}, {"allow-flight": "maybe\nenable-rcon=true"}):
            with self.assertRaises(servidor_local.FalloServidor, msg=str(malo)):
                self.srv.ajustar(s["id"], malo)
        cambio = self.srv.ajustar(s["id"], {"pvp": "false", "view-distance": "8"})
        self.assertEqual(cambio["puerto"], s["puerto"])
        self.assertEqual(cambio["nombre"], s["nombre"])
        props = servidor_local._leer_propiedades(self.srv.base / s["id"] / "server.properties")
        self.assertEqual(props["pvp"], "false")
        self.assertEqual(props["view-distance"], "8")

    def test_ajustar_limpia_jvm_peligroso(self):
        s = self._crear("Jvm sucio")
        cambio = self.srv.ajustar(s["id"], {
            "jvm_args": "-Xmx2G -javaagent:C:\\evil.jar -XX:OnError=calc.exe -XX:+UseG1GC",
        })
        self.assertEqual(cambio["jvm_args"], "-Xmx2G -XX:+UseG1GC")

    def test_ajustar_rechaza_dificultad_y_max_malos(self):
        s = self._crear("Malos")
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.ajustar(s["id"], {"difficulty": "imposible"})
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.ajustar(s["id"], {"max_jugadores": 0})
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.ajustar(s["id"], {"puerto": 70000})

    def test_ajustar_dos_al_mismo_puerto_falla(self):
        a = self._crear("A")
        b = self._crear("B")
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.ajustar(b["id"], {"puerto": a["puerto"]})

    def test_borrar_a_papelera(self):
        s = self._crear("Borrable")
        carpeta = self.srv.carpeta(s["id"])
        self.assertTrue(carpeta.is_dir())
        r = self.srv.borrar(s["id"])
        self.assertTrue(r["ok"])
        self.assertFalse(carpeta.exists())
        self.assertEqual(self.srv.listar(), [])
        papelera = self.tmp / "datos" / "papelera" / "servidores-locales"
        self.assertTrue(any(papelera.iterdir()))

    def test_guardar_sin_propiedades_previas(self):
        s = self._crear("Sin props")
        (self.srv.carpeta(s["id"]) / "server.properties").unlink()
        cambio = self.srv.ajustar(s["id"], {"max_jugadores": 4})
        self.assertEqual(cambio["max_jugadores"], 4)
        self.assertTrue((self.srv.carpeta(s["id"]) / "server.properties").is_file())

    def test_registro_corrupto_se_aparta(self):
        self.srv.registry.parent.mkdir(parents=True, exist_ok=True)
        self.srv.registry.write_text("{roto", encoding="utf-8")
        self.assertEqual(self.srv.listar(), [])
        self.assertTrue(list(self.srv.registry.parent.glob("servidores-locales.json.corrupto-*")))

    def test_comando_sin_correr_falla(self):
        s = self._crear("Apagado")
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.enviar_comando(s["id"], "say hola")
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.enviar_comando(s["id"], "")
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.enviar_comando(s["id"], "say hola\nstop")

    def test_iniciar_sin_instalar_no_lanza_sin_fondo(self):
        s = self._crear("Sin instalar")
        self.srv._instalar = lambda ident, decir=None: (_ for _ in ()).throw(
            servidor_local.FalloServidor("instalacion simulada fallida"))
        with self.assertRaises(servidor_local.FalloServidor):
            self.srv.iniciar(s["id"], en_fondo=False)
        self.assertFalse(self.srv._vivo(s["id"]))

    def test_log_sin_archivo_devuelve_vacio(self):
        s = self._crear("Sin log")
        d = self.srv.log(s["id"])
        self.assertTrue(d["ok"])
        self.assertEqual(d["log"], "")


class ProcesoSimulado(ServidorLocalBase):
    def _preparar_simulado(self, nombre="Simulado"):
        s = self._crear(nombre)
        carpeta = self.srv.carpeta(s["id"])
        (carpeta / "fake_server.py").write_text(FAKE_SERVER, encoding="utf-8")
        datos = self.srv._cargar()
        for item in datos["servidores"]:
            if item["id"] == s["id"]:
                item["instalado"] = True
        self.srv._guardar(datos)
        self.srv._datos_lanzamiento = lambda ident, item: (
            [sys.executable, "-u", str(carpeta / "fake_server.py")], carpeta)
        return s

    def test_arrancar_consola_y_detener(self):
        s = self._preparar_simulado()
        self.srv._arrancar_proceso(s["id"])
        for _ in range(60):
            estado = self.srv.obtener(s["id"])
            if estado["estado"] == "corriendo" and estado["jugadores"]["online"] >= 1:
                break
            time.sleep(0.1)
        estado = self.srv.obtener(s["id"])
        self.assertEqual(estado["estado"], "corriendo", estado)
        self.assertEqual(estado["jugadores"]["online"], 1)

        r = self.srv.enviar_comando(s["id"], "say hola")
        self.assertTrue(r["ok"])
        for _ in range(30):
            log = self.srv.log(s["id"])["log"]
            if "recibido: say hola" in log:
                break
            time.sleep(0.1)
        log = self.srv.log(s["id"])["log"]
        self.assertIn("Done (0.104s)", log)
        self.assertIn("recibido: say hola", log)
        self.assertIn("Vespera joined the game", log)

        self.srv.detener(s["id"], forzar=True)
        for _ in range(30):
            if self.srv.obtener(s["id"])["estado"] == "detenido":
                break
            time.sleep(0.1)
        self.assertEqual(self.srv.obtener(s["id"])["estado"], "detenido")

    def test_comando_stop_por_consola(self):
        s = self._preparar_simulado("Stop")
        self.srv._arrancar_proceso(s["id"])
        time.sleep(0.5)
        self.srv.enviar_comando(s["id"], "stop")
        for _ in range(40):
            if self.srv.obtener(s["id"])["estado"] == "detenido":
                break
            time.sleep(0.1)
        self.assertEqual(self.srv.obtener(s["id"])["estado"], "detenido")

    def test_detener_forzado_libera_y_para(self):
        s = self._preparar_simulado("Forzado")
        self.srv._arrancar_proceso(s["id"])
        time.sleep(0.4)
        self.srv.detener(s["id"], forzar=True)
        self.assertEqual(self.srv.obtener(s["id"])["estado"], "detenido")
        self.assertTrue(self.srv._puerto_libre(s["puerto"]))


class ApiServidorLocal(unittest.TestCase):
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
        cls.creados = []

    @classmethod
    def tearDownClass(cls):
        for ident in cls.creados:
            try:
                cls.servidor.servidores_locales.borrar(ident)
            except KeyError:
                pass
        cls.http.shutdown()
        cls.http.server_close()
        cls.servidor.TOKEN = cls.token_anterior

    def _json(self, ruta, cuerpo=None):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        req = urllib.request.Request(self.api + ruta, data=datos,
                                     headers={"Content-Type": "application/json"} if datos else {})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def _error(self, ruta, cuerpo):
        try:
            self._json(ruta, cuerpo)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        self.fail("debio fallar")

    def test_listar_y_crear_por_api(self):
        puerto = puerto_libre()
        d = self._json("/api/servidores-locales/crear", {
            "nombre": "Api Cueva", "mc": "1.21.1", "cargador": "vanilla",
            "ram": 3072, "puerto": puerto, "max_jugadores": 6, "difficulty": "easy",
        })
        self.assertTrue(d["ok"])
        ident = d["servidor"]["id"]
        self.creados.append(ident)
        self.assertEqual(d["servidor"]["estado"], "sin-instalar")
        lista = self._json("/api/servidores-locales")
        self.assertIn(ident, [s["id"] for s in lista["servidores"]])

        ajuste = self._json("/api/servidores-locales/ajustar", {"id": ident, "max_jugadores": 10})
        self.assertEqual(ajuste["servidor"]["max_jugadores"], 10)

        props = self._json(f"/api/servidores-locales/propiedades?id={ident}")
        self.assertEqual(props["propiedades"]["max-players"], "10")

        log = self._json(f"/api/servidores-locales/log?id={ident}")
        self.assertTrue(log["ok"])
        self.assertEqual(log["log"], "")

        borrado = self._json("/api/servidores-locales/borrar", {"id": ident})
        self.assertTrue(borrado["ok"])
        self.creados.remove(ident)

    def test_crear_invalido_por_api_da_400(self):
        codigo, texto = self._error("/api/servidores-locales/crear", {"nombre": "", "mc": "1.21.1"})
        self.assertEqual(codigo, 400)
        self.assertIn("ok", texto)

    def test_comando_sin_correr_por_api_da_400(self):
        puerto = puerto_libre()
        ident = self._json("/api/servidores-locales/crear", {
            "nombre": "Api Apagado", "mc": "1.21.1", "puerto": puerto,
        })["servidor"]["id"]
        self.creados.append(ident)
        codigo, texto = self._error("/api/servidores-locales/comando", {"id": ident, "comando": "say hola"})
        self.assertEqual(codigo, 400)
        self.assertIn("no esta corriendo", texto)

    def test_servidor_inexistente_da_400_o_404(self):
        codigo, _ = self._error("/api/servidores-locales/ajustar", {"id": "no-existe", "ram": 2048})
        self.assertIn(codigo, (400, 404))


if __name__ == "__main__":
    unittest.main()
