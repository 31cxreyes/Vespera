"""Mods locales, importacion de packs y modo de desarrollo, sin red."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import desarrollo, exportar, instancias, modpacks, modrinth, mods, shaders


class ModsLocales(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.juego = Path(self.tmp.name) / "juego"
        self.juego.mkdir()
        carpeta = mods.carpeta(self.juego)
        (carpeta / "sodium.jar").write_bytes(b"jar")
        (carpeta / "iris.jar").write_bytes(b"jar")

    def tearDown(self):
        self.tmp.cleanup()

    def test_lista_jars(self):
        lista = mods.listar(self.juego)
        nombres = [m["archivo"] for m in lista]
        self.assertEqual(nombres, ["iris.jar", "sodium.jar"])
        self.assertTrue(all(m["activo"] for m in lista))

    def test_apagar_y_prender(self):
        mods.activar(self.juego, "sodium.jar", False)
        lista = {m["archivo"]: m for m in mods.listar(self.juego)}
        self.assertIn("sodium.jar.disabled", lista)
        self.assertFalse(lista["sodium.jar.disabled"]["activo"])
        mods.activar(self.juego, "sodium.jar.disabled", True)
        self.assertTrue((mods.carpeta(self.juego) / "sodium.jar").is_file())

    def test_quitar(self):
        mods.quitar(self.juego, "iris.jar")
        self.assertEqual([m["archivo"] for m in mods.listar(self.juego)], ["sodium.jar"])

    def test_nombre_invalido(self):
        with self.assertRaises(mods.FalloMods):
            mods.quitar(self.juego, "../fuera.jar")

    def test_vanilla_no_instala(self):
        with self.assertRaises(mods.FalloMods):
            mods.instalar(self.juego, "sodium", "1.20.1", "vanilla")


class Packs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.datos = self.raiz / "datos"
        self.datos.mkdir()
        self.lib = instancias.Instancias(self.datos)

    def tearDown(self):
        self.tmp.cleanup()

    def _mrpack(self) -> Path:
        ruta = self.raiz / "demo.mrpack"
        indice = {
            "formatVersion": 1,
            "game": "minecraft",
            "name": "Pack Demo",
            "dependencies": {"minecraft": "1.20.1", "fabric-loader": "0.16.0"},
            "files": [],
        }
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("modrinth.index.json", json.dumps(indice))
            z.writestr("overrides/mods/hola.jar", b"jar")
            z.writestr("overrides/config/hola.txt", "ok")
        return ruta

    def test_inspecciona_mrpack(self):
        info = modpacks.inspeccionar(self._mrpack())
        self.assertEqual(info["tipo"], "mrpack")
        self.assertEqual(info["mc"], "1.20.1")
        self.assertEqual(info["cargador"], "fabric")

    def test_importa_mrpack_sin_descargas(self):
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            resultado = modpacks.importar(self.datos, self._mrpack(), self.lib)
        inst = resultado["instancia"]
        juego = self.lib.juego(inst["id"])
        self.assertTrue((juego / "mods" / "hola.jar").is_file())
        self.assertEqual((juego / "config" / "hola.txt").read_text(encoding="utf-8"), "ok")
        self.assertEqual(inst["cargador"], "fabric")

    def test_zip_generico_pide_version(self):
        ruta = self.raiz / "suelto.zip"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("mods/uno.jar", b"jar")
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.importar(self.datos, ruta, self.lib)

    def test_zip_generico_con_version(self):
        ruta = self.raiz / "suelto.zip"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("mods/uno.jar", b"jar")
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True), \
                mock.patch.object(modpacks.cargadores, "listar", return_value=[
                    {"id": "fabric", "recomendada": "0.16.0"}
                ]):
            resultado = modpacks.importar(
                self.datos, ruta, self.lib, mc_zip="1.20.1", cargador_zip="fabric")
        juego = self.lib.juego(resultado["instancia"]["id"])
        self.assertTrue((juego / "mods" / "uno.jar").is_file())

    def test_curseforge_sin_jars_se_rechaza(self):
        ruta = self.raiz / "cf.zip"
        manifiesto = {
            "name": "CF",
            "minecraft": {"version": "1.20.1", "modLoaders": [{"id": "forge-47.4.28", "primary": True}]},
            "files": [{"projectID": 1, "fileID": 2}],
        }
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("manifest.json", json.dumps(manifiesto))
        with self.assertRaises(modpacks.FalloModpack) as ctx:
            modpacks.importar(self.datos, ruta, self.lib)
        self.assertIn("clave de API", str(ctx.exception))

    def test_ruta_peligrosa(self):
        ruta = self.raiz / "malo.mrpack"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("modrinth.index.json", json.dumps({
                "name": "x", "dependencies": {"minecraft": "1.20.1"}, "files": [],
            }))
            z.writestr("../fuera.txt", "no")
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.inspeccionar(ruta)


class Desarrollo(unittest.TestCase):
    def test_apagado_por_defecto(self):
        with mock.patch.dict(os.environ, {"VESPERA_DEV": ""}, clear=False):
            self.assertFalse(desarrollo.activo(Path("/no-existe"), argv=["servidor.py"]))

    def test_flag_dev(self):
        self.assertTrue(desarrollo.activo(None, argv=["servidor.py", "--dev"]))

    def test_archivo_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            datos = Path(tmp)
            (datos / "dev.flag").write_text("1", encoding="utf-8")
            with mock.patch.dict(os.environ, {"VESPERA_DEV": ""}, clear=False):
                self.assertTrue(desarrollo.activo(datos, argv=["servidor.py"]))


class ShadersCombinacion(unittest.TestCase):
    def test_vanilla_no_soporta(self):
        info = shaders.requisito("vanilla", "1.21.1")
        self.assertFalse(info["ok"])
        self.assertIn("Vanilla", info["texto"])

    def test_fabric_pide_iris(self):
        info = shaders.requisito("fabric", "1.21.1")
        self.assertTrue(info["ok"])
        self.assertEqual(info["motor"], "iris")
        self.assertEqual(shaders.mods_necesarios("fabric", "1.21.1"), ["iris", "sodium"])

    def test_forge_solo_1201(self):
        self.assertTrue(shaders.requisito("forge", "1.20.1")["ok"])
        self.assertFalse(shaders.requisito("forge", "1.18.2")["ok"])


class Duplicar(unittest.TestCase):
    def test_copia_carpeta_y_ajustes(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = instancias.Instancias(Path(tmp))
            origen = lib.crear("Base", "1.20.1", mc="1.20.1", ram=4096)
            juego = lib.juego(origen["id"])
            (juego / "mods").mkdir(exist_ok=True)
            (juego / "mods" / "a.jar").write_bytes(b"x")
            lib.ajustar(origen["id"], {"jvm_args": "-XX:+UseZGC"})
            copia = lib.duplicar(origen["id"])
            self.assertNotEqual(copia["id"], origen["id"])
            self.assertEqual(copia["ram"], 4096)
            self.assertEqual(copia["jvm_args"], "-XX:+UseZGC")
            self.assertTrue((lib.juego(copia["id"]) / "mods" / "a.jar").is_file())


class ExportarMrpack(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.juego = Path(self.tmp.name) / "juego"
        self.juego.mkdir()
        carpeta = mods.carpeta(self.juego)
        (carpeta / "sodium.jar").write_bytes(b"jar remoto")
        (carpeta / "local.jar").write_bytes(b"jar local")
        (self.juego / "config").mkdir()
        (self.juego / "config" / "sodium.json").write_text("{}", encoding="utf-8")
        (self.juego / "saves" / "Mundo").mkdir(parents=True)
        (self.juego / "saves" / "Mundo" / "level.dat").write_bytes(b"mundo")
        (self.juego / "logs").mkdir()
        (self.juego / "logs" / "latest.log").write_text("log", encoding="utf-8")
        (self.juego / "options.txt").write_text("viejo", encoding="utf-8")
        (self.juego / "servers.dat").write_bytes(b"servidores")
        (self.juego / "resourcepacks").mkdir()
        (self.juego / "resourcepacks" / "pack.zip").write_bytes(b"pack")
        mods._guardar_manifiesto(self.juego, {"mods": [
            {"id": "AANobbMI", "slug": "sodium", "version": "0.6.13",
             "version_id": "abc123", "archivo": "sodium.jar"},
            {"archivo": "local.jar"},
        ]})
        self.version = {
            "id": "abc123", "version_number": "0.6.13",
            "files": [{
                "primary": True, "filename": "sodium-fabric-0.6.13.jar",
                "url": "https://cdn.modrinth.com/data/AANobbMI/versions/abc123/sodium.jar",
                "hashes": {"sha1": "aa11", "sha512": "bb22"},
                "size": 1234,
            }],
        }
        self.inst = {"nombre": "Aventura", "mc": "1.21.1", "cargador": "fabric",
                     "cargador_version": "0.16.9", "version": "1.0"}

    def tearDown(self):
        self.tmp.cleanup()

    def _exportar(self):
        destino = Path(self.tmp.name) / "salida" / "pack.mrpack"
        with mock.patch.object(exportar.modrinth, "version_por_id", return_value=self.version) as vp:
            resultado = exportar.mrpack(self.juego, self.inst, destino)
        return destino, resultado, vp

    def test_indice_valido_y_overrides(self):
        destino, resultado, vp = self._exportar()
        vp.assert_called_once_with("abc123")
        self.assertEqual(resultado["formato"], "mrpack")
        self.assertEqual(resultado["archivos"], 1)
        self.assertEqual(resultado["overrides"], 2)
        with zipfile.ZipFile(destino) as z:
            nombres = set(z.namelist())
            self.assertEqual(len([n for n in nombres if n.startswith("overrides/")]),
                             resultado["overrides"])
            indice = json.loads(z.read("modrinth.index.json"))
            self.assertIn("overrides/config/sodium.json", nombres)
            self.assertIn("overrides/mods/local.jar", nombres)
            self.assertNotIn("overrides/mods/sodium.jar", nombres)
            self.assertNotIn("overrides/saves/Mundo/level.dat", nombres)
            self.assertNotIn("overrides/logs/latest.log", nombres)
            self.assertNotIn("overrides/options.txt", nombres)
            self.assertNotIn("overrides/servers.dat", nombres)
            self.assertNotIn("overrides/resourcepacks/pack.zip", nombres)
        self.assertEqual(indice["formatVersion"], 1)
        self.assertEqual(indice["game"], "minecraft")
        self.assertEqual(indice["dependencies"], {"minecraft": "1.21.1", "fabric-loader": "0.16.9"})
        self.assertEqual(len(indice["files"]), 1)
        archivo = indice["files"][0]
        self.assertEqual(archivo["path"], "mods/sodium-fabric-0.6.13.jar")
        self.assertEqual(archivo["hashes"], {"sha1": "aa11", "sha512": "bb22"})
        self.assertEqual(archivo["downloads"], [self.version["files"][0]["url"]])
        self.assertEqual(archivo["env"], {"client": "required", "server": "required"})
        self.assertEqual(archivo["fileSize"], 1234)

    def test_round_trip_lo_reconoce_inspeccionar(self):
        destino, _, _ = self._exportar()
        info = modpacks.inspeccionar(destino)
        self.assertEqual(info["tipo"], "mrpack")
        self.assertEqual(info["mc"], "1.21.1")
        self.assertEqual(info["cargador"], "fabric")
        self.assertEqual(info["cargador_version"], "0.16.9")
        self.assertEqual(info["archivos"], 1)

    def test_sin_version_id_busca_por_proyecto(self):
        mods._guardar_manifiesto(self.juego, {"mods": [
            {"id": "AANobbMI", "slug": "sodium", "version": "0.6.13", "archivo": "sodium.jar"},
        ]})
        with mock.patch.object(exportar.modrinth, "versiones", return_value=[self.version]) as vs, \
                mock.patch.object(exportar.modrinth, "elegir", return_value=self.version) as el:
            destino = Path(self.tmp.name) / "pack2.mrpack"
            resultado = exportar.mrpack(self.juego, self.inst, destino)
        vs.assert_called_once_with("AANobbMI", "1.21.1", "fabric")
        el.assert_called_once()
        self.assertEqual(resultado["archivos"], 1)

    def test_sin_resolucion_va_como_override_local(self):
        with mock.patch.object(exportar.modrinth, "version_por_id", side_effect=modrinth.FalloModrinth("sin red")):
            destino = Path(self.tmp.name) / "pack3.mrpack"
            resultado = exportar.mrpack(self.juego, self.inst, destino)
        self.assertEqual(resultado["archivos"], 0)
        self.assertEqual(resultado["overrides"], 3)
        with zipfile.ZipFile(destino) as z:
            self.assertIn("overrides/mods/sodium.jar", z.namelist())
            self.assertEqual(len([n for n in z.namelist() if n.startswith("overrides/")]),
                             resultado["overrides"])

    def test_vanilla_no_busca_mods_y_solo_pone_minecraft(self):
        inst = {"nombre": "Vainilla", "mc": "1.21.1", "cargador": "vanilla"}
        with mock.patch.object(exportar.modrinth, "version_por_id") as vp:
            destino = Path(self.tmp.name) / "pack4.mrpack"
            resultado = exportar.mrpack(self.juego, inst, destino)
        vp.assert_not_called()
        self.assertEqual(resultado["archivos"], 0)
        with zipfile.ZipFile(destino) as z:
            indice = json.loads(z.read("modrinth.index.json"))
        self.assertEqual(indice["dependencies"], {"minecraft": "1.21.1"})

    def test_sin_cargador_version_no_inventa_loader(self):
        inst = dict(self.inst, cargador_version="")
        with mock.patch.object(exportar.modrinth, "version_por_id", return_value=self.version):
            destino = Path(self.tmp.name) / "salida" / "sinver.mrpack"
            exportar.mrpack(self.juego, inst, destino)
        with zipfile.ZipFile(destino) as z:
            indice = json.loads(z.read("modrinth.index.json"))
        self.assertEqual(indice["dependencies"], {"minecraft": "1.21.1"})

    def test_sin_version_de_minecraft_falla(self):
        with self.assertRaises(exportar.FalloExportar):
            exportar.mrpack(self.juego, {"nombre": "x"}, Path(self.tmp.name) / "x.mrpack")

    def test_secretos_no_viajan_en_mrpack_ni_zip(self):
        config = self.juego / "config"
        secretos = {
            "api_keys.json": "{}",
            "api_token.json": "{}",
            "cert.pem": "clave",
            "server.env": "A=1",
            "mi_password.txt": "x",
            "credenciales.json": "{}",
            "auth.json": "{}",
        }
        for nombre, contenido in secretos.items():
            (config / nombre).write_text(contenido, encoding="utf-8")
        (self.juego / "secrets").mkdir()
        (self.juego / "secrets" / "datos.json").write_text("{}", encoding="utf-8")
        (self.juego / "config" / "visible.toml").write_text("ok=1", encoding="utf-8")
        destino_mr, _, _ = self._exportar()
        with zipfile.ZipFile(destino_mr) as z:
            nombres = set(z.namelist())
        self.assertIn("overrides/config/sodium.json", nombres)
        self.assertIn("overrides/config/visible.toml", nombres)
        for nombre in secretos:
            self.assertNotIn(f"overrides/config/{nombre}", nombres)
        self.assertNotIn("overrides/secrets/datos.json", nombres)
        destino_zip = Path(self.tmp.name) / "salida" / "pack.zip"
        exportar.instancia(self.juego, destino_zip, {"nombre": "x"})
        with zipfile.ZipFile(destino_zip) as z:
            nombres = set(z.namelist())
        self.assertIn("juego/config/visible.toml", nombres)
        for nombre in secretos:
            self.assertNotIn(f"juego/config/{nombre}", nombres)
        self.assertNotIn("juego/secrets/datos.json", nombres)

    def test_mod_desactivado_sigue_desactivado_al_exportar(self):
        carpeta = mods.carpeta(self.juego)
        (carpeta / "lithium.jar.disabled").write_bytes(b"jar apagado")
        datos = json.loads((carpeta / "vespera-mods.json").read_text(encoding="utf-8"))
        datos["mods"].append({"id": "LITIO1", "slug": "lithium", "version": "1.0",
                              "version_id": "zzz999", "archivo": "lithium.jar"})
        (carpeta / "vespera-mods.json").write_text(json.dumps(datos), encoding="utf-8")
        with mock.patch.object(exportar.modrinth, "version_por_id", return_value=self.version) as vp:
            destino = Path(self.tmp.name) / "salida" / "apagado.mrpack"
            resultado = exportar.mrpack(self.juego, self.inst, destino)
        llamadas = [c.args[0] for c in vp.call_args_list]
        self.assertEqual(llamadas, ["abc123"])
        self.assertEqual(resultado["archivos"], 1)
        with zipfile.ZipFile(destino) as z:
            nombres = set(z.namelist())
            indice = json.loads(z.read("modrinth.index.json"))
        self.assertIn("overrides/mods/lithium.jar.disabled", nombres)
        self.assertNotIn("overrides/mods/lithium.jar", nombres)
        self.assertEqual([f["path"] for f in indice["files"]],
                         ["mods/sodium-fabric-0.6.13.jar"])

    def test_manifiesto_interno_no_viaja_en_el_pack(self):
        (self.juego / "vespera-mods.json").write_text("{}", encoding="utf-8")
        (self.juego / "config" / "vespera-mods.json").write_text("{}", encoding="utf-8")
        destino, resultado, _ = self._exportar()
        with zipfile.ZipFile(destino) as z:
            nombres = set(z.namelist())
            self.assertEqual(len([n for n in nombres if n.startswith("overrides/")]),
                             resultado["overrides"])
        self.assertNotIn("overrides/vespera-mods.json", nombres)
        self.assertNotIn("overrides/mods/vespera-mods.json", nombres)
        self.assertNotIn("overrides/config/vespera-mods.json", nombres)


class PinActualizarRollback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.juego = Path(self.tmp.name) / "juego"
        self.juego.mkdir()
        carpeta = mods.carpeta(self.juego)
        self.viejo = b"jar-v1"
        (carpeta / "sodium.jar").write_bytes(self.viejo)
        self.sha_viejo = modrinth.sha512(carpeta / "sodium.jar")
        mods._guardar_manifiesto(self.juego, {"mods": [{
            "id": "AANobbMI", "slug": "sodium", "titulo": "Sodium",
            "version": "0.5.0", "version_id": "v1", "archivo": "sodium.jar",
            "sha512": self.sha_viejo, "origen": "modrinth", "activo": True,
        }]})
        self.v2 = {
            "id": "v2", "version_number": "0.6.0",
            "files": [{
                "primary": True, "filename": "sodium-0.6.0+mc1.21.1.jar",
                "url": "https://cdn.modrinth.com/data/AANobbMI/versions/v2/sodium.jar",
                "hashes": {"sha512": "b" * 128},
            }],
        }
        self.v1 = {
            "id": "v1", "version_number": "0.5.0",
            "files": [{
                "primary": True, "filename": "sodium-0.5.0.jar",
                "url": "https://cdn.modrinth.com/data/AANobbMI/versions/v1/sodium.jar",
                "hashes": {"sha512": self.sha_viejo},
            }],
        }

    def tearDown(self):
        self.tmp.cleanup()

    def _descargar_falso(self, url, destino, esperado=None, limite=120.0):
        Path(destino).parent.mkdir(parents=True, exist_ok=True)
        if url.endswith("/v2/sodium.jar"):
            Path(destino).write_bytes(b"jar-v2")
        else:
            Path(destino).write_bytes(self.viejo)

    def test_listar_expone_pin_e_historial(self):
        item = mods.listar(self.juego)[0]
        self.assertFalse(item["pin"])
        self.assertEqual(item["historial"], 0)

    def test_buscar_actualizaciones_detecta_y_respeta_pin(self):
        with mock.patch.object(modrinth, "actualizaciones_en_lote", return_value={}), \
                mock.patch.object(modrinth, "versiones", return_value=[self.v2, self.v1]):
            info = mods.buscar_actualizaciones(self.juego, "1.21.1", "fabric")
        self.assertEqual(info["revisados"], 1)
        self.assertEqual(len(info["actualizaciones"]), 1)
        a = info["actualizaciones"][0]
        self.assertEqual(a["version_actual"], "0.5.0")
        self.assertEqual(a["version_nueva"], "0.6.0")
        self.assertEqual(a["version_id_nueva"], "v2")
        self.assertEqual(a["archivo_nuevo"], "sodium-0.6.0+mc1.21.1.jar")
        self.assertEqual(info["fijados"], [])
        mods.fijar(self.juego, "sodium.jar", True)
        with mock.patch.object(modrinth, "actualizaciones_en_lote", return_value={}), \
                mock.patch.object(modrinth, "versiones", return_value=[self.v2, self.v1]):
            info = mods.buscar_actualizaciones(self.juego, "1.21.1", "fabric")
        self.assertEqual(info["actualizaciones"], [])
        self.assertEqual(info["fijados"], ["sodium.jar"])
        with self.assertRaises(mods.FalloMods):
            mods.actualizar(self.juego, "sodium.jar", "1.21.1", "fabric")

    def test_buscar_actualizaciones_usa_lote_sin_pedir_versiones(self):
        with mock.patch.object(modrinth, "actualizaciones_en_lote",
                               return_value={self.sha_viejo: self.v2}) as lote, \
                mock.patch.object(modrinth, "versiones", side_effect=AssertionError("no debe pedir por mod")):
            info = mods.buscar_actualizaciones(self.juego, "1.21.1", "fabric")
        lote.assert_called_once_with([self.sha_viejo], "1.21.1", "fabric")
        self.assertEqual(len(info["actualizaciones"]), 1)
        self.assertEqual(info["actualizaciones"][0]["version_id_nueva"], "v2")

    def test_buscar_actualizaciones_cae_a_por_mod_si_lote_falla(self):
        with mock.patch.object(modrinth, "actualizaciones_en_lote",
                               side_effect=modrinth.FalloModrinth("sin red")), \
                mock.patch.object(modrinth, "versiones", return_value=[self.v2]) as vs:
            info = mods.buscar_actualizaciones(self.juego, "1.21.1", "fabric")
        self.assertTrue(vs.called)
        self.assertEqual(len(info["actualizaciones"]), 1)

    def test_actualizar_y_volver_sin_red(self):
        with mock.patch.object(modrinth, "versiones", return_value=[self.v2]), \
                mock.patch.object(modrinth, "descargar", side_effect=self._descargar_falso) as desc:
            r = mods.actualizar(self.juego, "sodium.jar", "1.21.1", "fabric")
        self.assertTrue(r["actualizado"])
        self.assertEqual(r["version"], "0.6.0")
        self.assertEqual(r["archivo"], "sodium-0.6.0+mc1.21.1.jar")
        desc.assert_called_once()
        juego_mods = mods.carpeta(self.juego)
        self.assertFalse((juego_mods / "sodium.jar").exists())
        self.assertEqual((juego_mods / "sodium-0.6.0+mc1.21.1.jar").read_bytes(), b"jar-v2")
        item = mods.listar(self.juego)[0]
        self.assertEqual(item["version"], "0.6.0")
        self.assertEqual(item["historial"], 1)
        copias = list((juego_mods / mods.CARPETA_ROLLBACK).glob("*.jar"))
        self.assertEqual(len(copias), 1)
        self.assertEqual(copias[0].read_bytes(), self.viejo)
        # mods.listar ignora la carpeta de rollback
        self.assertEqual(len(mods.listar(self.juego)), 1)

        # volver usa la copia local, sin tocar la red
        with mock.patch.object(modrinth, "descargar", side_effect=AssertionError("no debe bajar")), \
                mock.patch.object(modrinth, "version_por_id", side_effect=AssertionError("no debe consultar")):
            r2 = mods.rollback(self.juego, "sodium-0.6.0+mc1.21.1.jar")
        self.assertTrue(r2["restaurado"])
        self.assertEqual(r2["version"], "0.5.0")
        self.assertEqual(r2["archivo"], "sodium.jar")
        self.assertEqual((juego_mods / "sodium.jar").read_bytes(), self.viejo)
        self.assertFalse((juego_mods / "sodium-0.6.0+mc1.21.1.jar").exists())
        self.assertEqual(mods.listar(self.juego)[0]["historial"], 0)

    def test_actualizar_al_dia_no_baja_nada(self):
        with mock.patch.object(modrinth, "versiones", return_value=[self.v1]), \
                mock.patch.object(modrinth, "descargar", side_effect=AssertionError("no debe bajar")):
            r = mods.actualizar(self.juego, "sodium.jar", "1.21.1", "fabric")
        self.assertFalse(r["actualizado"])
        self.assertEqual(mods.listar(self.juego)[0]["historial"], 0)

    def test_rollback_sin_copia_baja_del_cdn(self):
        datos = mods._leer_manifiesto(self.juego)
        datos["mods"][0]["historial"] = [{
            "version": "0.4.0", "version_id": "v0", "archivo": "sodium-0.4.0.jar",
            "sha512": "c" * 128, "copia": "",
        }]
        mods._guardar_manifiesto(self.juego, datos)
        with mock.patch.object(modrinth, "version_por_id", return_value=self.v2), \
                mock.patch.object(modrinth, "descargar", side_effect=self._descargar_falso) as desc:
            r = mods.rollback(self.juego, "sodium.jar")
        self.assertTrue(r["restaurado"])
        self.assertEqual(r["version"], "0.4.0")
        self.assertTrue(desc.called)
        self.assertTrue((mods.carpeta(self.juego) / "sodium-0.4.0.jar").is_file())

    def test_rollback_con_copia_corrupta_se_rechaza(self):
        datos = mods._leer_manifiesto(self.juego)
        rb = mods.carpeta(self.juego) / mods.CARPETA_ROLLBACK
        rb.mkdir(parents=True, exist_ok=True)
        (rb / "sodium__v0.jar").write_bytes(b"alterado")
        datos["mods"][0]["historial"] = [{
            "version": "0.4.0", "version_id": "v0", "archivo": "sodium-0.4.0.jar",
            "sha512": "c" * 128, "copia": "sodium__v0.jar",
        }]
        mods._guardar_manifiesto(self.juego, datos)
        with mock.patch.object(modrinth, "version_por_id", side_effect=modrinth.FalloModrinth("sin red")):
            with self.assertRaises(mods.FalloMods):
                mods.rollback(self.juego, "sodium.jar")


class UrlDescarga(unittest.TestCase):
    def test_permite_cdn_conocidos(self):
        for url in (
            "https://cdn.modrinth.com/data/AANobbMI/versions/abc/sodium.jar",
            "https://raw.githubusercontent.com/x/y/main/mod.jar",
            "https://github.com/x/y/releases/download/v1/mod.jar",
            "https://objects.githubusercontent.com/x/y",
            "https://edge.forgecdn.net/files/1/2/mod.jar",
            "https://mediafilez.forgecdn.net/files/1/2/mod.jar",
            "https://cdn.modrinth.com:443/data/x.jar",
        ):
            self.assertTrue(modrinth.url_permitida(url), url)

    def test_rechaza_esquemas_y_hosts_ajenos(self):
        arroba = chr(64)
        for url in (
            "file:///C:/Windows/System32/calc.exe",
            "ftp://cdn.modrinth.com/x.jar",
            "http://cdn.modrinth.com/x.jar",
            "data:text/plain,hola",
            "https://evil.example/x.jar",
            "https://cdn.modrinth.com.evil.example/x.jar",
            "https://127.0.0.1/x.jar",
            "https://localhost/x.jar",
            "https://cdn.modrinth.com:8443/x.jar",
            "https://cdn.modrinth.com" + arroba + "evil.example/x.jar",
            "https://cdn.modrinth.com/",
            "https://cdn.modrinth.com/x.jar\n",
            " https://cdn.modrinth.com/x.jar",
            "https://cdn.modrinth.com/x y.jar",
            "",
            "no-es-una-url",
        ):
            self.assertFalse(modrinth.url_permitida(url), url)

    def test_redireccion_a_host_ajeno_se_bloquea(self):
        manejador = modrinth._SoloRedireccionSegura()
        with self.assertRaises(modrinth.FalloModrinth):
            manejador.redirect_request(None, None, 302, "Found", {}, "https://127.0.0.1/x.jar")
        with self.assertRaises(modrinth.FalloModrinth):
            manejador.redirect_request(None, None, 302, "Found", {}, "file:///etc/passwd")

    def test_descargar_rechaza_url_antes_de_tocar_disco(self):
        with tempfile.TemporaryDirectory() as caja:
            destino = Path(caja) / "x.jar"
            with self.assertRaises(modrinth.FalloModrinth):
                modrinth.descargar("file:///C:/x.jar", destino)
            self.assertFalse(destino.exists())

    def test_descargar_rechaza_sha512_invalido(self):
        with tempfile.TemporaryDirectory() as caja:
            with self.assertRaises(modrinth.FalloModrinth):
                modrinth.descargar(
                    "https://cdn.modrinth.com/data/x.jar", Path(caja) / "x.jar", "abc")


class MrpackSeguro(unittest.TestCase):
    SHA = "a" * 128

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.datos = self.raiz / "datos"
        self.datos.mkdir()
        self.lib = instancias.Instancias(self.datos)

    def tearDown(self):
        self.tmp.cleanup()

    def _pack(self, archivos: list[dict]) -> Path:
        ruta = self.raiz / "pack.mrpack"
        indice = {
            "formatVersion": 1, "game": "minecraft", "name": "Pack",
            "dependencies": {"minecraft": "1.20.1", "fabric-loader": "0.16.0"},
            "files": archivos,
        }
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("modrinth.index.json", json.dumps(indice))
        return ruta

    def _importar(self, archivos: list[dict]):
        ruta = self._pack(archivos)
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            return modpacks.importar(self.datos, ruta, self.lib)

    def test_rechaza_url_file(self):
        ruta = self._pack([{
            "path": "mods/x.jar", "hashes": {"sha512": self.SHA},
            "downloads": ["file:///C:/evil.jar"],
        }])
        with mock.patch.object(modpacks.modrinth, "descargar") as desc, \
                mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            with self.assertRaises(modpacks.FalloModpack):
                modpacks.importar(self.datos, ruta, self.lib)
        desc.assert_not_called()

    def test_rechaza_sin_sha512(self):
        with self.assertRaises(modpacks.FalloModpack):
            self._importar([{
                "path": "mods/x.jar",
                "downloads": ["https://cdn.modrinth.com/data/x.jar"],
            }])

    def test_rechaza_sha512_invalido(self):
        with self.assertRaises(modpacks.FalloModpack):
            self._importar([{
                "path": "mods/x.jar", "hashes": {"sha512": "abc"},
                "downloads": ["https://cdn.modrinth.com/data/x.jar"],
            }])

    def test_rechaza_host_ajeno(self):
        with self.assertRaises(modpacks.FalloModpack):
            self._importar([{
                "path": "mods/x.jar", "hashes": {"sha512": self.SHA},
                "downloads": ["https://evil.example/x.jar", "https://127.0.0.1/x.jar"],
            }])

    def test_descarga_valida_de_cdn(self):
        llamadas = []

        def falso_descargar(url, destino, esperado):
            llamadas.append((url, esperado))
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(b"jar")

        sha_mayus = self.SHA.upper()
        with mock.patch.object(modpacks.modrinth, "descargar", side_effect=falso_descargar):
            resultado = self._importar([{
                "path": "mods/fabric-api.jar", "hashes": {"sha512": sha_mayus},
                "downloads": [
                    "https://evil.example/x.jar",
                    "https://cdn.modrinth.com/data/fabric-api.jar",
                ],
            }])
        self.assertEqual(llamadas, [("https://cdn.modrinth.com/data/fabric-api.jar", self.SHA)])
        juego = self.lib.juego(resultado["instancia"]["id"])
        self.assertEqual((juego / "mods" / "fabric-api.jar").read_bytes(), b"jar")

    def _pack_crudo(self, indice: dict, extras: dict[str, bytes] | None = None) -> Path:
        ruta = self.raiz / "crudo.mrpack"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("modrinth.index.json", json.dumps(indice))
            for nombre, datos in (extras or {}).items():
                z.writestr(nombre, datos)
        return ruta

    def _base(self) -> dict:
        return {
            "formatVersion": 1, "game": "minecraft", "name": "Pack",
            "dependencies": {"minecraft": "1.20.1", "fabric-loader": "0.16.0"},
            "files": [],
        }

    def test_rechaza_format_version_desconocida(self):
        indice = self._base()
        indice["formatVersion"] = 2
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.inspeccionar(self._pack_crudo(indice))

    def test_rechaza_juego_que_no_es_minecraft(self):
        indice = self._base()
        indice["game"] = "terraria"
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.inspeccionar(self._pack_crudo(indice))

    def test_rechaza_dependencia_desconocida(self):
        indice = self._base()
        indice["dependencies"]["liteloader"] = "1.0"
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.inspeccionar(self._pack_crudo(indice))

    def test_rechaza_dos_cargadores(self):
        indice = self._base()
        indice["dependencies"]["quilt-loader"] = "0.26.0"
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.inspeccionar(self._pack_crudo(indice))

    def test_client_overrides_pisa_overrides(self):
        ruta = self._pack_crudo(self._base(), {
            "overrides/config/opciones.txt": b"base",
            "client-overrides/config/opciones.txt": b"cliente",
            "overrides/mods/a.jar": b"jar",
        })
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            resultado = modpacks.importar(self.datos, ruta, self.lib)
        juego = self.lib.juego(resultado["instancia"]["id"])
        self.assertEqual((juego / "config" / "opciones.txt").read_bytes(), b"cliente")
        self.assertTrue((juego / "mods" / "a.jar").is_file())

    def test_rechaza_duplicados_por_mayusculas(self):
        ruta = self._pack_crudo(self._base(), {
            "overrides/mods/Sodium.jar": b"a",
            "overrides/mods/sodium.jar": b"b",
        })
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            with self.assertRaises(modpacks.FalloModpack):
                modpacks.importar(self.datos, ruta, self.lib)

    def test_rechaza_duplicados_en_files(self):
        def falso_descargar(url, destino, esperado):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(b"jar")

        with mock.patch.object(modpacks.modrinth, "descargar", side_effect=falso_descargar):
            with self.assertRaises(modpacks.FalloModpack):
                self._importar([
                    {"path": "mods/X.jar", "hashes": {"sha512": self.SHA},
                     "downloads": ["https://cdn.modrinth.com/data/x.jar"]},
                    {"path": "mods/x.jar", "hashes": {"sha512": self.SHA},
                     "downloads": ["https://cdn.modrinth.com/data/x.jar"]},
                ])

    def test_opcional_se_instala_desactivado(self):
        def falso_descargar(url, destino, esperado):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(b"jar")

        with mock.patch.object(modpacks.modrinth, "descargar", side_effect=falso_descargar):
            resultado = self._importar([{
                "path": "mods/opcional.jar", "hashes": {"sha512": self.SHA},
                "downloads": ["https://cdn.modrinth.com/data/opcional.jar"],
                "env": {"client": "optional", "server": "optional"},
            }, {
                "path": "mods/servidor.jar", "hashes": {"sha512": self.SHA},
                "downloads": ["https://cdn.modrinth.com/data/servidor.jar"],
                "env": {"client": "unsupported", "server": "required"},
            }])
        juego = self.lib.juego(resultado["instancia"]["id"])
        self.assertTrue((juego / "mods" / "opcional.jar.disabled").is_file())
        self.assertFalse((juego / "mods" / "opcional.jar").exists())
        self.assertFalse((juego / "mods" / "servidor.jar").exists())

    def test_instalar_desde_catalogo_modrinth(self):
        plantilla = self._pack([]).read_bytes()
        version = {
            "id": "v1", "version_number": "2.0.0", "version_type": "release",
            "loaders": ["fabric"], "game_versions": ["1.20.1"],
            "files": [{
                "filename": "pack.mrpack", "primary": True,
                "url": "https://cdn.modrinth.com/data/abc/versions/v1/pack.mrpack",
                "hashes": {"sha512": self.SHA},
            }],
        }

        def descargar_falso(url, destino, esperado=None, limite=120.0):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(plantilla)

        with mock.patch.object(modpacks.modrinth, "versiones_para", return_value=[version]) as vp, \
                mock.patch.object(modpacks.modrinth, "descargar", side_effect=descargar_falso), \
                mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            r = modpacks.instalar_modrinth(
                self.datos, "fabulously-optimized", self.lib,
                mc="1.20.1", cargador="fabric")
        vp.assert_called_once_with("fabulously-optimized", "1.20.1")
        self.assertEqual(r["version"], "2.0.0")
        self.assertEqual(r["instancia"]["mc"], "1.20.1")
        self.assertEqual(list((self.datos / "cache").glob("*.mrpack")), [])

    def test_catalogo_rechaza_cargador_sin_version(self):
        version = {"id": "v1", "version_number": "1.0", "version_type": "release",
                   "loaders": ["forge"], "game_versions": ["1.20.1"],
                   "files": [{"filename": "pack.mrpack", "primary": True,
                              "url": "https://cdn.modrinth.com/data/abc/versions/v1/pack.mrpack",
                              "hashes": {"sha512": self.SHA}}]}
        with mock.patch.object(modpacks.modrinth, "versiones_para", return_value=[version]):
            with self.assertRaises(modpacks.FalloModpack):
                modpacks.instalar_modrinth(self.datos, "abc", self.lib,
                                           mc="1.20.1", cargador="fabric")

    def test_catalogo_rechaza_version_sin_mrpack(self):
        version = {"id": "v1", "version_number": "1.0", "version_type": "release",
                   "loaders": ["fabric"], "game_versions": ["1.20.1"],
                   "files": [{"filename": "pack.jar", "primary": True,
                              "url": "https://cdn.modrinth.com/data/abc/versions/v1/pack.jar",
                              "hashes": {"sha512": self.SHA}}]}
        with mock.patch.object(modpacks.modrinth, "versiones_para", return_value=[version]):
            with self.assertRaises(modpacks.FalloModpack):
                modpacks.instalar_modrinth(self.datos, "abc", self.lib,
                                           mc="1.20.1", cargador="fabric")

    def test_catalogo_rechaza_slug_invalido(self):
        for malo in ("", "../evil", "a/b", "abc?x=1"):
            with self.assertRaises(modpacks.FalloModpack, msg=malo):
                modpacks.instalar_modrinth(self.datos, malo, self.lib)

    def test_catalogo_exige_sha512_valido(self):
        version = {"id": "v1", "version_number": "1.0", "version_type": "release",
                   "loaders": ["fabric"], "game_versions": ["1.20.1"],
                   "files": [{"filename": "pack.mrpack", "primary": True,
                              "url": "https://cdn.modrinth.com/data/abc/versions/v1/pack.mrpack",
                              "hashes": {"sha512": "corta"}}]}
        with mock.patch.object(modpacks.modrinth, "versiones_para", return_value=[version]):
            with self.assertRaises(modpacks.FalloModpack):
                modpacks.instalar_modrinth(self.datos, "abc", self.lib,
                                           mc="1.20.1", cargador="fabric")

    def test_rutas_ads_y_reservadas_se_rechazan(self):
        for malo in ("overrides/config/a.txt:ads", "overrides/CON", "overrides/aux.jar",
                     "overrides/config/trailing.", "overrides/config/trailing ",
                     "overrides/config/a|b.txt"):
            ruta = self._pack([])
            with zipfile.ZipFile(ruta, "a") as z:
                z.writestr(malo, "x")
            with self.assertRaises(modpacks.FalloModpack, msg=malo):
                modpacks.inspeccionar(ruta)


class ActualizacionesEnLote(unittest.TestCase):
    def test_post_agrupa_hashes_y_filtra_respuesta(self):
        h1 = "a" * 128
        visto = {}

        class Respuesta:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({h1: {"id": "v2", "version_number": "2.0"}, "x": "no"}).encode()

        def falso_urlopen(peticion, timeout=0):
            visto["url"] = peticion.full_url
            visto["metodo"] = peticion.get_method()
            visto["cuerpo"] = json.loads(peticion.data.decode())
            return Respuesta()

        with mock.patch.object(modrinth.urllib.request, "urlopen", side_effect=falso_urlopen):
            res = modrinth.actualizaciones_en_lote([h1.upper(), "corta", h1], "1.21.1", "fabric")
        self.assertEqual(visto["url"], f"{modrinth.API}/version_files/update")
        self.assertEqual(visto["metodo"], "POST")
        self.assertEqual(visto["cuerpo"]["hashes"], [h1])
        self.assertEqual(visto["cuerpo"]["algorithm"], "sha512")
        self.assertEqual(visto["cuerpo"]["loaders"], ["fabric"])
        self.assertEqual(visto["cuerpo"]["game_versions"], ["1.21.1"])
        self.assertEqual(visto["cuerpo"]["version_types"], ["release"])
        self.assertEqual(list(res), [h1])
        self.assertEqual(res[h1]["id"], "v2")

    def test_sin_hashes_validos_no_pide_red(self):
        with mock.patch.object(modrinth.urllib.request, "urlopen",
                               side_effect=AssertionError("no debe pedir red")):
            self.assertEqual(modrinth.actualizaciones_en_lote([], "1.21.1", "fabric"), {})
            self.assertEqual(modrinth.actualizaciones_en_lote(["x"], "1.21.1", "fabric"), {})


if __name__ == "__main__":
    unittest.main()
