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
        self.assertEqual(resultado["overrides"], 1)
        with zipfile.ZipFile(destino) as z:
            nombres = set(z.namelist())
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
        self.assertEqual(resultado["overrides"], 2)
        with zipfile.ZipFile(destino) as z:
            self.assertIn("overrides/mods/sodium.jar", z.namelist())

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

    def test_sin_version_de_minecraft_falla(self):
        with self.assertRaises(exportar.FalloExportar):
            exportar.mrpack(self.juego, {"nombre": "x"}, Path(self.tmp.name) / "x.mrpack")


if __name__ == "__main__":
    unittest.main()
