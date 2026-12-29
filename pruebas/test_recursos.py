"""Pruebas del gestor de resource packs (V16)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import comprimir, recursos, shaders


def _zip_pack(ruta: Path, con_meta: bool = True, extra: dict | None = None) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ruta, "w") as z:
        if con_meta:
            z.writestr("pack.mcmeta", json.dumps({"pack": {"pack_format": 34, "description": "x"}}))
        z.writestr("assets/minecraft/lang/es_es.json", "{}")
        for nombre, datos in (extra or {}).items():
            z.writestr(nombre, datos)
    return ruta


class Recursos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.juego = self.raiz / "juego"
        self.juego.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_listar_vacio(self):
        d = recursos.listar(self.juego)
        self.assertEqual(d["packs"], [])
        self.assertEqual(d["activos"], [])

    def test_importar_zip_y_activar(self):
        options = self.juego / "options.txt"
        options.write_text("renderDistance:12\nresourcePacks:[\"vanilla\"]\nincompatibleResourcePacks:[\"file/viejo.zip\"]\nfov:0.5\n", encoding="utf-8")
        origen = _zip_pack(self.raiz / "Bonito Pack.zip")
        r = recursos.importar(self.juego, origen)
        self.assertEqual(r["archivo"], "Bonito Pack.zip")
        self.assertEqual(r["packs"][0]["activo"], False)
        recursos.activar(self.juego, "Bonito Pack.zip", True)
        texto = options.read_text(encoding="utf-8")
        self.assertIn('resourcePacks:["vanilla","file/Bonito Pack.zip"]', texto)
        self.assertIn("renderDistance:12", texto)
        self.assertIn("fov:0.5", texto)
        self.assertIn("incompatibleResourcePacks:[]", texto)
        self.assertTrue(recursos.listar(self.juego)["packs"][0]["activo"])
        recursos.activar(self.juego, "Bonito Pack.zip", False)
        self.assertEqual(recursos.activos(self.juego), ["vanilla"])

    def test_activar_crea_options_si_no_existe(self):
        _zip_pack(self.juego / "resourcepacks" / "base.zip")
        recursos.activar(self.juego, "base.zip", True)
        self.assertEqual(recursos.activos(self.juego), ["base.zip"])
        self.assertIn('resourcePacks:["file/base.zip"]', (self.juego / "options.txt").read_text(encoding="utf-8"))

    def test_importar_activa_al_vuelo(self):
        origen = _zip_pack(self.raiz / "auto.zip")
        r = recursos.importar(self.juego, origen, activar_ahora=True)
        self.assertEqual(r["activos"], ["auto.zip"])

    def test_rechaza_zip_sin_pack_mcmeta(self):
        origen = _zip_pack(self.raiz / "malo.zip", con_meta=False)
        with self.assertRaises(recursos.FalloRecursos):
            recursos.importar(self.juego, origen)

    def test_rechaza_zip_con_ruta_peligrosa(self):
        origen = self.raiz / "evil.zip"
        with zipfile.ZipFile(origen, "w") as z:
            z.writestr("pack.mcmeta", "{}")
            z.writestr("../fuera.txt", "x")
        with self.assertRaises(recursos.FalloRecursos):
            recursos.importar(self.juego, origen)

    def test_rechaza_nombres_invalidos_al_activar(self):
        _zip_pack(self.juego / "resourcepacks" / "ok.zip")
        for malo in ("", "../ok.zip", "..\\ok.zip", "no-existe.zip", "a/b.zip"):
            with self.assertRaises(recursos.FalloRecursos, msg=malo):
                recursos.activar(self.juego, malo, True)

    def test_importar_no_pisa_nombre_existente(self):
        r1 = recursos.importar(self.juego, _zip_pack(self.raiz / "pack.zip"))
        r2 = recursos.importar(self.juego, _zip_pack(self.raiz / "copia" / "pack.zip"))
        self.assertEqual(r1["archivo"], "pack.zip")
        self.assertEqual(r2["archivo"], "pack-2.zip")

    def test_instalar_desde_modrinth(self):
        zip_bytes = (self.raiz / "base.zip")
        _zip_pack(zip_bytes)
        contenido = zip_bytes.read_bytes()
        version = {
            "id": "v1", "version_number": "1.2", "version_type": "release",
            "loaders": ["minecraft"], "game_versions": ["1.21.1"],
            "files": [{"filename": "MiPack.zip", "primary": True,
                       "url": "https://cdn.modrinth.com/data/x/versions/v1/MiPack.zip",
                       "hashes": {"sha512": "a" * 128}}],
        }

        def descargar_falso(url, destino, esperado=None, limite=120.0):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(contenido)

        with mock.patch.object(recursos.modrinth, "versiones_para", return_value=[version]), \
                mock.patch.object(recursos.modrinth, "descargar", side_effect=descargar_falso):
            r = recursos.instalar(self.juego, "mipack", mc="1.21.1")
        self.assertEqual(r["archivo"], "MiPack.zip")
        self.assertEqual(r["version"], "1.2")
        self.assertTrue((self.juego / "resourcepacks" / "MiPack.zip").is_file())

    def test_instalar_rechaza_zip_invalido_y_no_deja_basura(self):
        version = {
            "id": "v1", "version_number": "1.0", "version_type": "release",
            "loaders": ["minecraft"], "game_versions": ["1.21.1"],
            "files": [{"filename": "malo.zip", "primary": True,
                       "url": "https://cdn.modrinth.com/data/x/versions/v1/malo.zip",
                       "hashes": {"sha512": "b" * 128}}],
        }

        def descargar_falso(url, destino, esperado=None, limite=120.0):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(b"no es un zip")

        with mock.patch.object(recursos.modrinth, "versiones_para", return_value=[version]), \
                mock.patch.object(recursos.modrinth, "descargar", side_effect=descargar_falso):
            with self.assertRaises(recursos.FalloRecursos):
                recursos.instalar(self.juego, "malo", mc="1.21.1")
        self.assertEqual(list((self.juego / "resourcepacks").glob("*.zip")), [])

    def test_shaders_instalar_modrinth(self):
        ruta_shader = self.raiz / "shader.zip"
        with zipfile.ZipFile(ruta_shader, "w") as z:
            z.writestr("MiShader/shaders/composite.fsh", "void main() {}")
        contenido = ruta_shader.read_bytes()
        version = {
            "id": "v1", "version_number": "3.0", "version_type": "release",
            "loaders": ["iris"], "game_versions": ["1.21.1"],
            "files": [{"filename": "Shader.zip", "primary": True,
                       "url": "https://cdn.modrinth.com/data/s/versions/v1/Shader.zip",
                       "hashes": {"sha512": "c" * 128}}],
        }

        def descargar_falso(url, destino, esperado=None, limite=120.0):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(contenido)

        with mock.patch.object(shaders.modrinth, "versiones_para", return_value=[version]), \
                mock.patch.object(shaders.modrinth, "descargar", side_effect=descargar_falso):
            r = shaders.instalar_modrinth(self.juego, "shader-pro", mc="1.21.1", activar_ahora=True)
        self.assertEqual(r["pack"], "Shader.zip")
        self.assertTrue(r["activo"])
        self.assertEqual(r["disponibles"], ["Shader.zip"])

    def test_shaders_rechaza_zip_sin_shaders(self):
        version = {
            "id": "v1", "version_number": "1.0", "version_type": "release",
            "loaders": ["iris"], "game_versions": ["1.21.1"],
            "files": [{"filename": "Malo.zip", "primary": True,
                       "url": "https://cdn.modrinth.com/data/s/versions/v1/Malo.zip",
                       "hashes": {"sha512": "d" * 128}}],
        }
        malo = _zip_pack(self.raiz / "malo-shader.zip").read_bytes()

        def descargar_falso(url, destino, esperado=None, limite=120.0):
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(malo)

        with mock.patch.object(shaders.modrinth, "versiones_para", return_value=[version]), \
                mock.patch.object(shaders.modrinth, "descargar", side_effect=descargar_falso):
            with self.assertRaises(shaders.FalloShaders):
                shaders.instalar_modrinth(self.juego, "malo", mc="1.21.1")
        self.assertEqual(list((self.juego / "shaderpacks").glob("*.zip")), [])


class ZipBomba(unittest.TestCase):
    """El limite se revisa con lo declarado antes de descomprimir nada."""

    class _Falso:
        class _Info:
            def __init__(self, tamano):
                self.is_dir = lambda: False
                self.file_size = tamano
                self.filename = "x.bin"

        def __init__(self):
            self.abierto = False

        def infolist(self):
            return [self._Info(10), self._Info(1000)]

        def open(self, info):
            self.abierto = True
            raise AssertionError("no debio abrir la entrada")

    def test_rechaza_antes_de_leer(self):
        falso = self._Falso()
        with self.assertRaises(recursos.FalloRecursos):
            comprimir.verificar(falso, 500, 600, recursos.FalloRecursos)
        self.assertFalse(falso.abierto)


if __name__ == "__main__":
    unittest.main()
