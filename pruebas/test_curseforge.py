"""Pruebas de CurseForge con clave API opcional (V8)."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import curseforge, modpacks, mods


class ClaveCurseForge(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-cf-"))
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        for nombre in curseforge.VARIABLES:
            os.environ.pop(nombre, None)

    def tearDown(self):
        self.env.stop()

    def test_sin_clave_avisa_claro_y_no_pide_red(self):
        self.assertEqual(curseforge.clave(self.tmp), "")
        self.assertFalse(curseforge.estado(self.tmp)["configurada"])
        with mock.patch.object(curseforge, "_pedir") as pedir:
            with self.assertRaises(curseforge.FalloCurseForge) as error:
                curseforge.buscar(self.tmp, "jei", "1.21.1", "fabric")
            with self.assertRaises(curseforge.FalloCurseForge) as error2:
                curseforge.instalar(self.tmp, self.tmp / "juego", "cf-238222",
                                    "1.21.1", "fabric")
        pedir.assert_not_called()
        self.assertIn("clave API", str(error.exception))
        self.assertIn("clave API", str(error2.exception))
        self.assertIn("Ajustes", str(error.exception))

    def test_guardar_borrar_y_entorno(self):
        estado = curseforge.guardar_clave(self.tmp, "clave-de-prueba-123")
        self.assertTrue(estado["configurada"])
        self.assertEqual(estado["origen"], "archivo")
        self.assertEqual(curseforge.clave(self.tmp), "clave-de-prueba-123")
        ruta = self.tmp / curseforge.ARCHIVO_CLAVE
        self.assertTrue(ruta.is_file())
        with self.assertRaises(curseforge.FalloCurseForge):
            curseforge.guardar_clave(self.tmp, "corta")
        with self.assertRaises(curseforge.FalloCurseForge):
            curseforge.guardar_clave(self.tmp, "dos palabras separadas")
        estado = curseforge.guardar_clave(self.tmp, "")
        self.assertFalse(estado["configurada"])
        self.assertFalse(ruta.exists())
        os.environ["VESPERA_CURSEFORGE_KEY"] = "clave-entorno-456"
        estado = curseforge.estado(self.tmp)
        self.assertEqual((estado["configurada"], estado["origen"], estado["variable"]),
                         (True, "entorno", "VESPERA_CURSEFORGE_KEY"))
        self.assertEqual(curseforge.clave(self.tmp), "clave-entorno-456")

    def test_identificadores(self):
        self.assertEqual(curseforge._id_mod("cf-238222"), 238222)
        self.assertEqual(curseforge._id_mod("238222"), 238222)
        for malo in ("", "cf-abc", "../1", "0", "1" * 20):
            with self.assertRaises(curseforge.FalloCurseForge):
                curseforge._id_mod(malo)


class BuscarCurseForge(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-cf-"))
        curseforge.guardar_clave(self.tmp, "clave-de-prueba-123")

    def test_buscar_mapea_resultados_y_filtra_cargador(self):
        respuesta = [
            {"id": 238222, "name": "Just Enough Items", "summary": "VEI",
             "downloadCount": 123, "authors": [{"name": "mezz"}]},
            {"id": 306612, "name": "Fabric API", "summary": "", "downloadCount": 9,
             "authors": []},
        ]
        with mock.patch.object(curseforge, "_pedir", return_value=respuesta) as pedir:
            lista = curseforge.buscar(self.tmp, "jei", "1.21.1", "fabric")
        self.assertEqual(pedir.call_args.args[1], "/mods/search")
        params = pedir.call_args.args[2]
        self.assertEqual(params["gameId"], 432)
        self.assertEqual(params["classId"], 6)
        self.assertEqual(params["modLoaderType"], 4)
        self.assertEqual(params["gameVersion"], "1.21.1")
        self.assertEqual(params["searchFilter"], "jei")
        self.assertEqual(lista[0], {
            "id": "cf-238222", "slug": "cf-238222", "titulo": "Just Enough Items",
            "autor": "mezz", "descargas": 123, "descripcion": "VEI",
            "origen": "curseforge",
        })
        self.assertEqual(lista[1]["autor"], "")

    def test_vanilla_no_busca_y_error_http_401(self):
        with self.assertRaises(curseforge.FalloCurseForge):
            curseforge.buscar(self.tmp, "jei", "1.21.1", "vanilla")
        import urllib.error
        error = urllib.error.HTTPError("https://api.curseforge.com/x", 401, "no", {}, None)
        with (mock.patch.object(curseforge.urllib.request, "urlopen", side_effect=error),
              self.assertRaises(curseforge.FalloCurseForge) as fallo):
            curseforge._pedir(self.tmp, "/mods/1")
        self.assertIn("clave API", str(fallo.exception))


class InstalarCurseForge(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-cf-"))
        self.juego = self.tmp / "juego"
        curseforge.guardar_clave(self.tmp, "clave-de-prueba-123")
        self.jei = b"contenido-jei" * 50
        self.api = b"contenido-api" * 50

    def _mapa(self, sin_url=False):
        proyectos = {
            238222: {"id": 238222, "name": "Just Enough Items"},
            306612: {"id": 306612, "name": "Fabric API"},
        }
        archivos = {
            (238222, "jei"): {
                "id": 111, "fileName": "jei-1.21.1.jar", "releaseType": 1,
                "fileDate": "2026-01-02T00:00:00Z", "isAvailable": True,
                "downloadUrl": "" if sin_url else "https://edge.forgecdn.net/files/jei.jar",
                "hashes": [{"algo": 1, "value": hashlib.sha1(self.jei).hexdigest()},
                           {"algo": 2, "value": hashlib.md5(self.jei).hexdigest()}],
            },
            (306612, "api"): {
                "id": 222, "fileName": "fabric-api-1.21.1.jar", "releaseType": 1,
                "fileDate": "2026-01-01T00:00:00Z", "isAvailable": True,
                "downloadUrl": "https://edge.forgecdn.net/files/api.jar",
                "hashes": [{"algo": 1, "value": hashlib.sha1(self.api).hexdigest()}],
            },
        }

        def pedir(datos, ruta, parametros=None, timeout=25.0):
            if ruta == "/mods/238222":
                return proyectos[238222]
            if ruta == "/mods/306612":
                return proyectos[306612]
            if ruta == "/mods/238222/files":
                return [archivos[(238222, "jei")]]
            if ruta == "/mods/306612/files":
                return [archivos[(306612, "api")]]
            if ruta == "/mods/238222/dependencies":
                return [{"modId": 306612, "relationType": 3},
                        {"modId": 999999, "relationType": 2}]
            if ruta == "/mods/306612/dependencies":
                return []
            if ruta == "/mods/238222/files/111/download-url":
                return "https://edge.forgecdn.net/files/jei-descarga.jar"
            raise AssertionError(f"ruta inesperada {ruta}")

        return pedir

    def _descargar(self, url, destino, esperado=None, limite=120.0):
        self.assertIsNone(esperado)
        self.assertTrue(url.startswith("https://edge.forgecdn.net/"))
        datos = self.jei if "jei" in destino.name else self.api
        Path(destino).write_bytes(datos)

    def test_instala_con_dependencias_y_registra(self):
        with mock.patch.object(curseforge, "_pedir", side_effect=self._mapa()), \
                mock.patch.object(curseforge.modrinth, "descargar", side_effect=self._descargar):
            r = curseforge.instalar(self.tmp, self.juego, "cf-238222", "1.21.1", "fabric")
        archivos = sorted(m["archivo"] for m in r["instalados"])
        self.assertEqual(archivos, ["fabric-api-1.21.1.jar", "jei-1.21.1.jar"])
        self.assertEqual((self.juego / "mods" / "jei-1.21.1.jar").read_bytes(), self.jei)
        registrados = {m["archivo"]: m for m in mods.listar(self.juego)}
        self.assertEqual(set(registrados), {"jei-1.21.1.jar", "fabric-api-1.21.1.jar"})
        self.assertEqual(registrados["jei-1.21.1.jar"]["origen"], "curseforge")
        self.assertEqual(registrados["jei-1.21.1.jar"]["version_id"], "111")
        self.assertEqual(registrados["jei-1.21.1.jar"]["titulo"], "Just Enough Items")

    def test_usa_download_url_si_falta(self):
        with mock.patch.object(curseforge, "_pedir", side_effect=self._mapa(sin_url=True)), \
                mock.patch.object(curseforge.modrinth, "descargar", side_effect=self._descargar):
            r = curseforge.instalar(self.tmp, self.juego, "cf-238222", "1.21.1", "fabric")
        self.assertEqual(len(r["instalados"]), 2)

    def test_hash_distinto_bota_el_archivo(self):
        def descargar(url, destino, esperado=None, limite=120.0):
            Path(destino).write_bytes(b"otra-cosa")

        with (mock.patch.object(curseforge, "_pedir", side_effect=self._mapa()),
              mock.patch.object(curseforge.modrinth, "descargar", side_effect=descargar),
              self.assertRaises(curseforge.FalloCurseForge) as fallo):
            curseforge.instalar(self.tmp, self.juego, "cf-238222", "1.21.1", "fabric")
        self.assertIn("SHA1", str(fallo.exception))
        self.assertFalse((self.juego / "mods" / "jei-1.21.1.jar").exists())

    def test_url_fuera_de_allowlist_se_rechaza(self):
        def pedir(datos, ruta, parametros=None, timeout=25.0):
            if ruta == "/mods/238222":
                return {"id": 238222, "name": "JEI"}
            if ruta == "/mods/238222/files":
                return [{"id": 111, "fileName": "jei.jar", "releaseType": 1,
                         "downloadUrl": "https://evil.example/jei.jar"}]
            raise AssertionError(ruta)

        with (mock.patch.object(curseforge, "_pedir", side_effect=pedir),
              mock.patch.object(curseforge.modrinth, "descargar") as descargar,
              self.assertRaises(curseforge.FalloCurseForge)):
            curseforge.instalar(self.tmp, self.juego, "cf-238222", "1.21.1", "fabric")
        descargar.assert_not_called()

    def test_modpack_manifest_baja_requeridos_y_salta_opcionales(self):
        llamadas = []

        def bajar(datos, juego, proyecto, archivo, decir=None):
            llamadas.append((proyecto, archivo))
            if archivo == 22:
                raise curseforge.FalloCurseForge("no disponible")
            return {"archivo": f"m{archivo}.jar", "id": f"cf-{proyecto}",
                    "slug": f"cf-{proyecto}", "titulo": f"Mod {proyecto}",
                    "version": "1", "version_id": str(archivo), "sha512": "a" * 128,
                    "origen": "curseforge", "activo": True}

        manifiesto = {"files": [
            {"projectID": 1, "fileID": 11, "required": True},
            {"projectID": 2, "fileID": 22, "required": False},
            {"projectID": 3, "fileID": 33, "required": True},
            {"projectID": "malo", "fileID": 44},
        ]}
        with mock.patch.object(curseforge, "instalar_archivo_pack", side_effect=bajar):
            registros = modpacks._bajar_mods_cf(self.tmp, manifiesto, self.juego, lambda *a: None)
        self.assertEqual([x["archivo"] for x in registros], ["m11.jar", "m33.jar"])
        self.assertEqual(llamadas, [(1, 11), (2, 22), (3, 33)])

        manifiesto_malo = {"files": [{"projectID": 2, "fileID": 22, "required": True}]}
        with (mock.patch.object(curseforge, "instalar_archivo_pack", side_effect=bajar),
              self.assertRaises(modpacks.FalloModpack)):
            modpacks._bajar_mods_cf(self.tmp, manifiesto_malo, self.juego, lambda *a: None)


class ApiCurseForge(unittest.TestCase):
    def setUp(self):
        import threading
        from http.server import ThreadingHTTPServer

        import servidor
        from nucleo.instancias import Instancias

        self.threading = threading
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-cf-api-"))
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        for nombre in curseforge.VARIABLES:
            os.environ.pop(nombre, None)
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
        self.env.stop()

    def _json(self, ruta, cuerpo=None):
        import urllib.error
        import urllib.request
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        cabeceras = {} if cuerpo is None else {"Content-Type": "application/json"}
        req = urllib.request.Request(self.base + ruta, data=datos, headers=cabeceras)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8", "replace"))

    def test_clave_buscar_e_instalar_por_api(self):
        estado, d = self._json("/api/curseforge/clave")
        self.assertEqual(estado, 200)
        self.assertFalse(d["configurada"])
        estado, d = self._json(
            f"/api/mods/buscar?instancia={self.inst['id']}&q=jei&fuente=curseforge")
        self.assertEqual(estado, 400)
        self.assertIn("clave API", d["motivo"])
        estado, d = self._json("/api/mods/instalar", {
            "instancia": self.inst["id"], "slug": "cf-238222", "origen": "curseforge"})
        self.assertEqual(estado, 400)
        self.assertIn("clave API", d["motivo"])

        estado, d = self._json("/api/curseforge/clave", {"clave": "clave-de-prueba-123"})
        self.assertEqual(estado, 200)
        self.assertTrue(d["ok"] and d["configurada"])
        self.assertEqual(d["origen"], "archivo")
        estado, d = self._json("/api/curseforge/clave")
        self.assertTrue(d["configurada"])

        with mock.patch.object(curseforge, "buscar", return_value=[{
                "id": "cf-238222", "slug": "cf-238222", "titulo": "JEI",
                "autor": "mezz", "descargas": 1, "descripcion": "",
                "origen": "curseforge"}]) as buscar:
            estado, d = self._json(
                f"/api/mods/buscar?instancia={self.inst['id']}&q=jei&fuente=curseforge")
        self.assertEqual(estado, 200, d)
        self.assertEqual(d["fuente"], "curseforge")
        self.assertEqual(d["resultados"][0]["origen"], "curseforge")
        buscar.assert_called_once()

        with mock.patch.object(curseforge, "instalar", return_value={
                "instalados": [{"titulo": "JEI"}], "mods": []}):
            estado, d = self._json("/api/mods/instalar", {
                "instancia": self.inst["id"], "slug": "cf-238222", "origen": "curseforge"})
            self.assertEqual(estado, 200, d)
            self.assertTrue(d["ok"])
            for _ in range(50):
                if self.servidor.fases.get(f"mods-{self.inst['id']}", {}).get("fase") == "listo":
                    break
                self.threading.Event().wait(0.02)
        fase = self.servidor.fases.get(f"mods-{self.inst['id']}", {})
        self.assertEqual(fase.get("fase"), "listo")
        self.assertEqual(fase.get("detalle"), "JEI")

        estado, d = self._json("/api/curseforge/clave", {"clave": ""})
        self.assertFalse(d["configurada"])


if __name__ == "__main__":
    unittest.main()
