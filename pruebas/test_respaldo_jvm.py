"""Historial de respaldos con restaurar y presets JVM."""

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
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

from nucleo import jvm, respaldo  # noqa: E402


class PresetsJvm(unittest.TestCase):
    def test_version_vieja_sin_zgc(self):
        ids = [p["id"] for p in jvm.presets("1.8.9")]
        self.assertIn("equilibrado", ids)
        self.assertIn("ligero", ids)
        self.assertNotIn("zgc", ids)
        self.assertEqual(ids[0], "equilibrado")
        self.assertTrue(jvm.presets("1.8.9")[0]["recomendado"])

    def test_version_moderna_con_zgc(self):
        lista = jvm.presets("1.21.1")
        ids = [p["id"] for p in lista]
        self.assertIn("zgc", ids)
        zgc = next(p for p in lista if p["id"] == "zgc")
        self.assertIn("-XX:+UseZGC", zgc["texto"])
        self.assertIn("Java 21", zgc["descripcion"])

    def test_equilibrado_trae_g1(self):
        eq = jvm.presets("1.20.1")[0]
        self.assertIn("-XX:+UseG1GC", eq["texto"])
        self.assertIn("-XX:MaxGCPauseMillis=200", eq["texto"])
        for p in jvm.presets("1.20.1"):
            self.assertTrue(p["nombre"])
            self.assertTrue(p["descripcion"])
            self.assertTrue(p["texto"])

    def test_version_vacia_no_revienta(self):
        lista = jvm.presets("")
        self.assertGreaterEqual(len(lista), 2)


class JvmArgsSeguros(unittest.TestCase):
    def test_presets_pasan_intactos(self):
        for mc in ("1.8.9", "1.20.1", "1.21.1"):
            for preset in jvm.presets(mc):
                self.assertEqual(jvm.limpiar_args(preset["texto"]), preset["texto"], preset["id"])

    def test_conserva_flags_legitimos(self):
        texto = ("-Xmx4G -Xms1G -XX:+UseG1GC -XX:MaxGCPauseMillis=50 "
                 "-XX:+UseStringDeduplication -Dfile.encoding=UTF-8")
        self.assertEqual(jvm.limpiar_args(texto), texto)
        self.assertEqual(jvm.limpiar_args(""), "")
        self.assertEqual(jvm.limpiar_args(None), "")

    def test_bloquea_ejecucion_e_inyeccion(self):
        malos = [
            "-javaagent:C:\\evil.jar",
            "-agentpath:C:\\evil.dll",
            "-agentlib:jdwp=transport=dt_socket,server=y,suspend=n",
            "-Xrunjdwp:transport=dt_socket,server=y",
            "-Xbootclasspath/a:C:\\evil.jar",
            "-cp",
            "-classpath",
            "-jar",
            "@args.txt",
            "-XX:OnError=calc.exe",
            "-XX:OnOutOfMemoryError=cmd /c calc",
            "-XX:CompileCommand=exec,C::x",
            "-XX:+UnlockDiagnosticVMOptions",
            "-XX:Flags=C:\\flags.txt",
            "-XX:VMOptionsFile=C:\\opts.txt",
            "-XX:ErrorFile=C:\\x.log",
            "-Djava.library.path=C:\\evil",
            "-Djava.home=C:\\fake",
            "-Djava.system.class.loader=Evil",
            "-Djava.rmi.server.codebase=http://evil.example/x.jar",
            "calc.exe",
            "-Xlog:gc",
        ]
        for malo in malos:
            self.assertEqual(jvm.args_seguros(malo), [], malo)

    def test_mezcla_solo_conserva_lo_seguro(self):
        mezcla = ("-Xmx4G -javaagent:C:\\evil.jar -XX:+UseG1GC "
                  "-XX:OnError=calc.exe -Dfile.encoding=UTF-8 -cp evil.jar")
        self.assertEqual(
            jvm.limpiar_args(mezcla),
            "-Xmx4G -XX:+UseG1GC -Dfile.encoding=UTF-8",
        )

    def test_ajustar_instancia_guarda_solo_args_seguros(self):
        from nucleo import instancias

        with tempfile.TemporaryDirectory() as caja:
            lib = instancias.Instancias(Path(caja))
            inst = lib.crear("Segura", "1.21.1", mc="1.21.1")
            guardada = lib.ajustar(inst["id"], {
                "jvm_args": "-Xmx4G -javaagent:C:\\evil.jar -XX:OnError=calc.exe -XX:+UseG1GC",
            })
            self.assertEqual(guardada["jvm_args"], "-Xmx4G -XX:+UseG1GC")


class RespaldoListarYRestaurar(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-resp-"))
        self.juego = self.tmp / "juego"
        self.carpeta = self.tmp / "respaldos"
        (self.juego / "saves" / "Mundo").mkdir(parents=True)
        (self.juego / "config").mkdir(parents=True)
        (self.juego / "saves" / "Mundo" / "level.dat").write_bytes(b"version-1" * 20)
        (self.juego / "config" / "a.toml").write_text("uno=1", encoding="utf-8")
        (self.juego / "options.txt").write_text("fov:0.0", encoding="utf-8")

    def test_listar_vacio(self):
        self.assertEqual(respaldo.listar(self.carpeta, "vespera"), [])
        self.assertEqual(respaldo.listar(self.tmp / "no-existe", "vespera"), [])

    def test_listar_orden_y_campos(self):
        a = respaldo.respaldar(self.juego, self.carpeta, "vespera")
        time.sleep(0.05)
        (self.juego / "config" / "a.toml").write_text("dos=2", encoding="utf-8")
        b = respaldo.respaldar(self.juego, self.carpeta, "vespera")
        lista = respaldo.listar(self.carpeta, "vespera")
        self.assertEqual(len(lista), 2)
        self.assertEqual(lista[0]["nombre"], b["nombre"])
        self.assertEqual(lista[1]["nombre"], a["nombre"])
        for item in lista:
            self.assertIn("bytes", item)
            self.assertIn("mb", item)
            self.assertIn("fecha", item)
            self.assertNotIn("mtime", item)

    def test_no_mezcla_respaldos_de_otra_instancia(self):
        respaldo.respaldar(self.juego, self.carpeta, "vespera")
        respaldo.respaldar(self.juego, self.carpeta, "otra")
        self.assertEqual(len(respaldo.listar(self.carpeta, "vespera")), 1)
        self.assertEqual(len(respaldo.listar(self.carpeta, "otra")), 1)

    def test_restaurar_devuelve_contenido_viejo(self):
        r = respaldo.respaldar(self.juego, self.carpeta, "vespera")
        (self.juego / "saves" / "Mundo" / "level.dat").write_bytes(b"version-2")
        (self.juego / "config" / "a.toml").write_text("cambiada", encoding="utf-8")
        (self.juego / "options.txt").unlink()
        res = respaldo.restaurar(self.juego, self.carpeta, "vespera", r["nombre"])
        self.assertEqual(res["archivos"], 3)
        self.assertEqual((self.juego / "saves" / "Mundo" / "level.dat").read_bytes(), b"version-1" * 20)
        self.assertEqual((self.juego / "config" / "a.toml").read_text(encoding="utf-8"), "uno=1")
        self.assertEqual((self.juego / "options.txt").read_text(encoding="utf-8"), "fov:0.0")

    def test_restaurar_no_toca_archivos_ajenos(self):
        r = respaldo.respaldar(self.juego, self.carpeta, "vespera")
        (self.juego / "mods").mkdir()
        (self.juego / "mods" / "mod.jar").write_bytes(b"jar")
        respaldo.restaurar(self.juego, self.carpeta, "vespera", r["nombre"])
        self.assertEqual((self.juego / "mods" / "mod.jar").read_bytes(), b"jar")

    def test_nombres_invalidos_o_de_otra_instancia(self):
        respaldo.respaldar(self.juego, self.carpeta, "vespera")
        otra = respaldo.respaldar(self.juego, self.carpeta, "otra")
        for nombre in ("", "../x.zip", "vespera-*.zip", otra["nombre"], "no-existe.zip"):
            with self.subTest(nombre=nombre):
                with self.assertRaises(respaldo.FalloRespaldo):
                    respaldo.restaurar(self.juego, self.carpeta, "vespera", nombre)

    def test_respaldos_de_mc_y_mc_2_no_se_mezclan(self):
        r_corto = respaldo.respaldar(self.juego, self.carpeta, "mc-2")
        r_largo = respaldo.respaldar(self.juego, self.carpeta, "mc")
        self.assertEqual([x["nombre"] for x in respaldo.listar(self.carpeta, "mc")],
                         [r_largo["nombre"]])
        self.assertEqual([x["nombre"] for x in respaldo.listar(self.carpeta, "mc-2")],
                         [r_corto["nombre"]])
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.ruta_respaldo(self.carpeta, "mc", r_corto["nombre"])
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.restaurar(self.juego, self.carpeta, "mc", r_corto["nombre"])
        for _ in range(4):
            respaldo.respaldar(self.juego, self.carpeta, "mc")
        self.assertTrue((self.carpeta / r_corto["nombre"]).is_file())

    def test_restaurar_no_poda_el_respaldo_elegido(self):
        elegido = respaldo.respaldar(self.juego, self.carpeta, "vespera")
        time.sleep(0.02)
        respaldo.respaldar(self.juego, self.carpeta, "vespera")
        time.sleep(0.02)
        respaldo.respaldar(self.juego, self.carpeta, "vespera")
        # el endpoint conserva MAX+1 antes de restaurar: el elegido debe seguir vivo
        respaldo.respaldar(self.juego, self.carpeta, "vespera",
                            conservar=respaldo.MAX_RESPALDOS + 1)
        self.assertTrue((self.carpeta / elegido["nombre"]).is_file())
        resultado = respaldo.restaurar(self.juego, self.carpeta, "vespera", elegido["nombre"])
        self.assertTrue(resultado["ok"])

    def test_zip_con_ruta_maliciosa_se_rechaza(self):
        carpeta = self.tmp / "malos"
        carpeta.mkdir()
        malo = carpeta / "vespera-20260101-000000.zip"
        with zipfile.ZipFile(malo, "w") as z:
            z.writestr("../../fuera.txt", "mal")
            z.writestr("options.txt", "ok")
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.restaurar(self.juego, carpeta, "vespera", malo.name)
        self.assertFalse((self.tmp / "fuera.txt").exists())

    def test_restaurar_zip_corrupto(self):
        carpeta = self.tmp / "rotos"
        carpeta.mkdir()
        roto = carpeta / "vespera-20260101-000000.zip"
        roto.write_bytes(b"no es un zip")
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.restaurar(self.juego, carpeta, "vespera", roto.name)

    def test_restaurar_sin_juego(self):
        r = respaldo.respaldar(self.juego, self.carpeta, "vespera")
        with self.assertRaises(respaldo.FalloRespaldo):
            respaldo.restaurar(self.tmp / "no-existe", self.carpeta, "vespera", r["nombre"])


class ApiRespaldosYJvm(unittest.TestCase):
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

    def test_presets_por_instancia(self):
        nueva = self.servidor.instancias.crear("Prueba jvm", "1.21.1", mc="1.21.1")
        try:
            d = self._json(f"/api/jvm/presets?instancia={nueva['id']}")
            self.assertEqual(d["mc"], "1.21.1")
            self.assertIn("zgc", [p["id"] for p in d["presets"]])
        finally:
            self.servidor.instancias.borrar(nueva["id"])
        d2 = self._json("/api/jvm/presets?mc=1.8.9")
        self.assertNotIn("zgc", [p["id"] for p in d2["presets"]])

    def test_exportar_mrpack_por_api(self):
        from nucleo import exportar as exp

        nueva = self.servidor.instancias.crear("Prueba mrpack", "1.21.1", mc="1.21.1",
                                                 cargador="fabric", cargador_version="0.16.9")
        try:
            juego = self.servidor.instancias.juego(nueva["id"])
            mods_dir = juego / "mods"
            mods_dir.mkdir(parents=True, exist_ok=True)
            (mods_dir / "local.jar").write_bytes(b"jar")
            (juego / "config").mkdir(exist_ok=True)
            (juego / "config" / "a.toml").write_text("x=1", encoding="utf-8")
            with mock.patch.object(exp.modrinth, "version_por_id") as vp:
                d = self._json("/api/instancias/exportar", {"id": nueva["id"], "formato": "mrpack"})
            vp.assert_not_called()
            self.assertTrue(d["ok"])
            self.assertEqual(d["formato"], "mrpack")
            self.assertTrue(d["archivo"].endswith(".mrpack"))
            self.assertTrue(Path(d["archivo"]).is_file())
            self.assertEqual(d["overrides"], 2)
            import zipfile
            with zipfile.ZipFile(d["archivo"]) as z:
                nombres = z.namelist()
                self.assertIn("modrinth.index.json", nombres)
                self.assertIn("overrides/mods/local.jar", nombres)
                self.assertIn("overrides/config/a.toml", nombres)
                indice = json.loads(z.read("modrinth.index.json"))
                self.assertEqual(indice["dependencies"]["fabric-loader"], "0.16.9")
            d2 = self._json("/api/instancias/exportar", {"id": nueva["id"]})
            self.assertEqual(d2["formato"] if "formato" in d2 else "zip", "zip")
            self.assertTrue(d2["archivo"].endswith(".zip"))
        finally:
            for ruta in (self.servidor.DATOS / "exportados").glob(f"{nueva['id']}.*"):
                ruta.unlink(missing_ok=True)
            self.servidor.instancias.borrar(nueva["id"])

    def test_historial_respaldo_y_restaurar_por_api(self):
        nueva = self.servidor.instancias.crear("Prueba historial", "1.20.1", mc="1.20.1")
        ident = nueva["id"]
        try:
            carpeta_resp = self.servidor.DATOS / "respaldos" / "instancias"
            for viejo in carpeta_resp.glob(f"{ident}-*.zip"):
                viejo.unlink()
            juego = self.servidor.instancias.juego(ident)
            (juego / "saves" / "Mundo").mkdir(parents=True)
            (juego / "saves" / "Mundo" / "level.dat").write_bytes(b"viejo" * 50)
            (juego / "options.txt").write_text("fov:0.0", encoding="utf-8")
            r = self._json("/api/instancias/respaldo", {"id": ident})
            self.assertTrue(r["ok"])

            lista = self._json(f"/api/instancias/respaldos?id={ident}")
            self.assertTrue(lista["ok"])
            self.assertEqual(len(lista["respaldos"]), 1)
            nombre = lista["respaldos"][0]["nombre"]

            (juego / "saves" / "Mundo" / "level.dat").write_bytes(b"nuevo")
            res = self._json("/api/instancias/restaurar", {"id": ident, "nombre": nombre})
            self.assertTrue(res["ok"])
            self.assertEqual(res["archivos"], 2)
            self.assertEqual((juego / "saves" / "Mundo" / "level.dat").read_bytes(), b"viejo" * 50)
            # antes de restaurar se guardo una copia de seguridad de lo actual (max 3 en total)
            self.assertEqual(len(res["respaldos"]), 2)
            self.assertTrue(any(p.name == nombre for p in (self.servidor.DATOS / "respaldos" / "instancias").glob(f"{ident}-*.zip")))
        finally:
            self.servidor.instancias.borrar(ident)

    def test_restaurar_el_respaldo_mas_viejo_con_tres_no_lo_borra(self):
        nueva = self.servidor.instancias.crear("Prueba viejo", "1.20.1", mc="1.20.1")
        ident = nueva["id"]
        try:
            carpeta_resp = self.servidor.DATOS / "respaldos" / "instancias"
            for viejo in carpeta_resp.glob(f"{ident}-*.zip"):
                viejo.unlink()
            juego = self.servidor.instancias.juego(ident)
            (juego / "saves" / "Mundo").mkdir(parents=True)
            level = juego / "saves" / "Mundo" / "level.dat"
            for marca in (b"v0", b"v1", b"v2"):
                level.write_bytes(marca)
                self.assertTrue(self._json("/api/instancias/respaldo", {"id": ident})["ok"])
                time.sleep(0.05)
            lista = self._json(f"/api/instancias/respaldos?id={ident}")["respaldos"]
            self.assertEqual(len(lista), 3)
            viejo = lista[-1]["nombre"]
            level.write_bytes(b"v3")
            res = self._json("/api/instancias/restaurar", {"id": ident, "nombre": viejo})
            self.assertTrue(res["ok"], res)
            self.assertTrue((carpeta_resp / viejo).is_file())
            self.assertEqual(level.read_bytes(), b"v0")
            self.assertIn(viejo, [r["nombre"] for r in res["respaldos"]])
        finally:
            self.servidor.instancias.borrar(ident)

    def test_mods_pin_actualizar_rollback_por_api(self):
        from nucleo import mods as modulos_mods, modrinth

        nueva = self.servidor.instancias.crear("Prueba mods", "1.21.1", mc="1.21.1",
                                                 cargador="fabric", cargador_version="0.16.9")
        ident = nueva["id"]
        try:
            juego = self.servidor.instancias.juego(ident)
            carpeta = modulos_mods.carpeta(juego)
            (carpeta / "sodium.jar").write_bytes(b"jar-v1")
            sha_v1 = modrinth.sha512(carpeta / "sodium.jar")
            modulos_mods._guardar_manifiesto(juego, {"mods": [{
                "id": "AANobbMI", "slug": "sodium", "titulo": "Sodium",
                "version": "0.5.0", "version_id": "v1", "archivo": "sodium.jar",
                "sha512": sha_v1, "origen": "modrinth", "activo": True,
            }]})
            v2 = {"id": "v2", "version_number": "0.6.0", "files": [{
                "primary": True, "filename": "sodium-0.6.0.jar",
                "url": "https://cdn.modrinth.com/data/AANobbMI/versions/v2/sodium.jar",
                "hashes": {"sha512": "b" * 128},
            }]}

            def descargar_falso(url, destino, esperado=None, limite=120.0):
                Path(destino).parent.mkdir(parents=True, exist_ok=True)
                Path(destino).write_bytes(b"jar-v2")

            with mock.patch.object(modrinth, "versiones", return_value=[v2]):
                d = self._json(f"/api/mods/actualizaciones?instancia={ident}")
            self.assertTrue(d["ok"])
            self.assertEqual(len(d["actualizaciones"]), 1)
            self.assertEqual(d["actualizaciones"][0]["version_nueva"], "0.6.0")

            r = self._json("/api/mods/fijar", {"instancia": ident, "archivo": "sodium.jar", "fijado": True})
            self.assertTrue(r["pin"])
            with mock.patch.object(modrinth, "versiones", return_value=[v2]):
                d = self._json(f"/api/mods/actualizaciones?instancia={ident}")
            self.assertEqual(d["actualizaciones"], [])
            self.assertEqual(d["fijados"], ["sodium.jar"])

            self._json("/api/mods/fijar", {"instancia": ident, "archivo": "sodium.jar", "fijado": False})
            parche_vid = mock.patch.object(modrinth, "version_por_id", return_value=v2)
            parche_desc = mock.patch.object(modrinth, "descargar", side_effect=descargar_falso)
            parche_vid.start()
            parche_desc.start()
            try:
                r = self._json("/api/mods/actualizar", {
                    "instancia": ident, "archivo": "sodium.jar", "version_id": "v2"})
                self.assertTrue(r["ok"])
                actual = None
                limite = time.time() + 20
                while time.time() < limite:
                    mods_ahora = self._json(f"/api/mods?instancia={ident}")["mods"]
                    # Mientras se reemplaza el jar la lista puede quedar vacia un instante.
                    if mods_ahora:
                        actual = mods_ahora[0]
                        if actual["version"] == "0.6.0":
                            break
                    time.sleep(0.05)
            finally:
                parche_vid.stop()
                parche_desc.stop()
            self.assertIsNotNone(actual)
            self.assertEqual(actual["version"], "0.6.0")
            self.assertEqual(actual["historial"], 1)
            self.assertTrue((carpeta / "sodium-0.6.0.jar").is_file())

            r = self._json("/api/mods/rollback", {"instancia": ident, "archivo": "sodium-0.6.0.jar"})
            self.assertTrue(r["ok"])
            limite = time.time() + 10
            while time.time() < limite:
                actual = self._json(f"/api/mods?instancia={ident}")["mods"][0]
                if actual["version"] == "0.5.0":
                    break
                time.sleep(0.05)
            self.assertEqual(actual["version"], "0.5.0")
            self.assertEqual(actual["archivo"], "sodium.jar")
            self.assertEqual((carpeta / "sodium.jar").read_bytes(), b"jar-v1")
            self.assertFalse((carpeta / "sodium-0.6.0.jar").exists())
        finally:
            self.servidor.instancias.borrar(ident)

    def test_log_incluye_diagnostico_de_crash(self):
        nueva = self.servidor.instancias.crear("Prueba crash", "1.20.1", mc="1.20.1")
        ident = nueva["id"]
        try:
            logs = self.servidor.instancias.juego(ident) / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            (logs / "latest.log").write_text(
                "[12:00:00] [Render thread/ERROR]: java.lang.OutOfMemoryError: Java heap space\n",
                encoding="utf-8")
            d = self._json(f"/api/log?instancia={ident}&fuente=juego&lineas=50")
            self.assertTrue(d["ok"])
            self.assertEqual(d["diagnostico"]["causa_probable"]["id"], "oom_heap")
            self.assertIn("Memoria heap", d["causa"])
        finally:
            self.servidor.instancias.borrar(ident)

    def test_catalogo_de_modpacks_por_api(self):
        with mock.patch.object(self.servidor.modrinth, "buscar",
                               return_value=[{"slug": "fabulously-optimized", "titulo": "Fabulously Optimized"}]):
            d = self._json("/api/modpacks/buscar?q=fabuloso&mc=1.21.1&cargador=fabric")
        self.assertTrue(d["ok"])
        self.assertEqual(len(d["resultados"]), 1)
        self.assertEqual(d["resultados"][0]["slug"], "fabulously-optimized")

        nueva = self.servidor.instancias.crear("Pack API", "1.21.1", mc="1.21.1")
        ident = nueva["id"]
        try:
            falso = {"instancia": nueva, "pack": {"tipo": "mrpack"}, "version": "2.0.0"}
            with mock.patch.object(self.servidor.modpacks, "instalar_modrinth",
                                   return_value=falso) as instalar:
                r = self._json("/api/modpacks/instalar",
                               {"slug": "fabulously-optimized", "mc": "1.21.1", "cargador": "fabric"})
            self.assertTrue(r["ok"])
            self.assertEqual(r["version"], "2.0.0")
            instalar.assert_called_once()
        finally:
            self.servidor.instancias.borrar(ident)

    def test_recursos_por_api(self):
        import zipfile
        nueva = self.servidor.instancias.crear("Prueba recursos", "1.21.1", mc="1.21.1")
        ident = nueva["id"]
        try:
            juego = self.servidor.instancias.juego(ident)
            paquetes = juego / "resourcepacks"
            paquetes.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(paquetes / "bonito.zip", "w") as z:
                z.writestr("pack.mcmeta", '{"pack":{"pack_format":34,"description":"x"}}')
            d = self._json(f"/api/recursos?instancia={ident}")
            self.assertTrue(d["ok"])
            self.assertEqual([p["archivo"] for p in d["packs"]], ["bonito.zip"])
            self.assertFalse(d["packs"][0]["activo"])

            r = self._json("/api/recursos/activar",
                           {"instancia": ident, "archivo": "bonito.zip", "activo": True})
            self.assertTrue(r["ok"])
            self.assertEqual(r["activos"], ["bonito.zip"])
            r = self._json("/api/recursos/activar",
                           {"instancia": ident, "archivo": "bonito.zip", "activo": False})
            self.assertEqual(r["activos"], [])

            with mock.patch.object(self.servidor.recursos, "instalar",
                                   return_value={"archivo": "otro.zip", "packs": [], "activos": []}) as inst:
                r = self._json("/api/recursos/instalar",
                               {"instancia": ident, "slug": "otro-pack", "tipo": "resourcepack"})
            self.assertTrue(r["ok"])
            inst.assert_called_once()

            def post_400(ruta, cuerpo):
                datos = json.dumps(cuerpo).encode("utf-8")
                req = urllib.request.Request(self.api + ruta, data=datos,
                                             headers={"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError) as caja:
                    urllib.request.urlopen(req, timeout=30)
                self.assertEqual(caja.exception.code, 400)
                return json.loads(caja.exception.read().decode("utf-8"))

            with mock.patch.object(self.servidor.shaders, "requisito",
                                   return_value={"ok": True, "texto": "listo"}), \
                    mock.patch.object(self.servidor.shaders, "instalar_modrinth",
                                      side_effect=self.servidor.shaders.FalloShaders("shader roto")):
                err = post_400("/api/recursos/instalar",
                               {"instancia": ident, "slug": "roto", "tipo": "shader"})
            self.assertFalse(err["ok"])
            self.assertIn("shader roto", err["motivo"])
            with mock.patch.object(self.servidor.shaders, "requisito",
                                   return_value={"ok": True, "texto": "listo"}), \
                    mock.patch.object(self.servidor.shaders, "asegurar_motor", return_value=[]):
                err = post_400("/api/shaders", {"instancia": ident, "pack": "no-existe.zip"})
            self.assertFalse(err["ok"])
            self.assertIn("no esta instalado", err["motivo"].lower())
        finally:
            self.servidor.instancias.borrar(ident)

    def test_restaurar_nombre_invalido_da_error(self):
        nueva = self.servidor.instancias.crear("Prueba mala", "1.20.1", mc="1.20.1")
        try:
            d = self._json("/api/instancias/restaurar", {"id": nueva["id"], "nombre": "../x.zip"})
            self.assertFalse(d["ok"])
            self.assertIn("invalido", d["motivo"])
        finally:
            self.servidor.instancias.borrar(nueva["id"])


if __name__ == "__main__":
    unittest.main()
