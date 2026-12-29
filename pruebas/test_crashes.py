"""Pruebas del analizador de crashes/logs (reglas clean-room)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import crashes


class Analizar(unittest.TestCase):
    def _ids(self, texto):
        return [h["id"] for h in crashes.analizar(texto)["hallazgos"]]

    def test_log_sano_sin_hallazgos(self):
        texto = (
            "[12:00:00] [main/INFO]: Mod Launcher running: args [--gameDir, .]\n"
            "[12:00:01] [main/INFO]: Loading 42 mods: sodium, lithium, fabric-api\n"
            "[12:00:05] [Render thread/INFO]: Sound engine started\n"
            "[12:00:09] [Render thread/INFO]: Created: 1024x512x4 minecraft:textures/atlas/blocks.png\n"
        )
        d = crashes.analizar(texto)
        self.assertEqual(d["total"], 0)
        self.assertIsNone(d["causa_probable"])
        self.assertIn("sin problemas", crashes.resumen(d).lower())

    def test_oom_heap(self):
        d = crashes.analizar("java.lang.OutOfMemoryError: Java heap space\n\tat net.minecraft.client.Main.run(Main.java:1)")
        self.assertEqual(d["causa_probable"]["id"], "oom_heap")

    def test_oom_metaspace_tiene_prioridad(self):
        texto = "java.lang.OutOfMemoryError: Java heap space\njava.lang.OutOfMemoryError: Metaspace"
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "oom_metaspace")
        self.assertEqual({h["id"] for h in d["hallazgos"]}, {"oom_metaspace"})

    def test_mods_duplicados(self):
        texto = (
            "Found duplicate mods:\n"
            "\tcreate-fabric-0.5.1.jar : create-0.5.1.jar\n"
            "\tsodium-fabric-0.5.11.jar : sodium (1).jar\n"
        )
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "duplicate_mods")
        self.assertIn("create-fabric-0.5.1.jar", d["causa_probable"]["detalle"])
        self.assertIn("sodium-fabric-0.5.11.jar", d["causa_probable"]["detalle"])

    def test_mixin_redirect_conflict(self):
        texto = (
            "Mixin apply failed modid.mixins.json:MixinFoo -> net.minecraft.class_1: "
            "@Redirect conflict. Skipping modid.mixins.json:MixinFoo from mod modid with priority 1000, "
            "already redirected by sodium-extra.mixins.json:MixinBar from mod sodium-extra with priority 1000\n"
            "Mixin apply failed modid.mixins.json:MixinFoo -> net.minecraft.class_1\n"
        )
        ids = self._ids(texto)
        self.assertIn("mixin_redirect_conflict", ids)
        self.assertIn("mixin_apply_failed", ids)
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "mixin_redirect_conflict")

    def test_dependencia_faltante_fabric(self):
        texto = "Mod 'sodium' (sodium-fabric.jar) requires version 0.92.0 of 'fabric-api', which is missing!"
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "missing_dependency")
        self.assertIn("fabric-api", d["causa_probable"]["detalle"])

    def test_dependencia_faltante_forge(self):
        texto = (
            "Mod ID: 'jei', Requested by: 'create', Expected range: '[15.2,)', "
            "Actual version: 'null'"
        )
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "missing_dependency")
        self.assertIn("jei", d["causa_probable"]["detalle"])

    def test_java_equivocado(self):
        texto = (
            "java.lang.UnsupportedClassVersionError: net/modid/Foo has been compiled by a more recent "
            "version of the Java Runtime (class file version 65.0), this version of the Java Runtime "
            "only recognizes class file versions up to 61.0\n"
        )
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "java_version")
        self.assertIn("Java 21", d["causa_probable"]["detalle"])
        self.assertIn("Java 17", d["causa_probable"]["detalle"])
        self.assertIn("Java 21", d["causa_probable"]["sugerencia"])

    def test_modulos_exportan_mismo_paquete(self):
        texto = "Modules mod.a and mod.b export package com.example.shared to mod.c"
        self.assertIn("module_export_conflict", self._ids(texto))

    def test_jar_corrupto(self):
        texto = "java.util.zip.ZipException: zip END header not found\n\tat java.base/java.util.zip.ZipFile$Source.zerror(ZipFile.java:1)"
        self.assertEqual(crashes.analizar(texto)["causa_probable"]["id"], "corrupted_jar")

    def test_hs_err_con_driver_gpu(self):
        texto = (
            "# A fatal error has been detected by the Java Runtime Environment:\n"
            "#  EXCEPTION_ACCESS_VIOLATION (0xc0000005) at pc=0x00007ffb\n"
            "# Problematic frame:\n"
            "# C  [nvoglv64.dll+0x1234]\n"
        )
        ids = self._ids(texto)
        self.assertIn("jvm_fatal", ids)
        self.assertIn("gpu_driver_crash", ids)

    def test_glfw_opengl(self):
        texto = "[Render thread/ERROR]: GLFW error 65542: WGL: The driver does not appear to support OpenGL"
        ids = self._ids(texto)
        self.assertIn("glfw_opengl", ids)

    def test_disco_lleno(self):
        texto = "java.io.IOException: There is not enough space on the disk"
        self.assertEqual(crashes.analizar(texto)["causa_probable"]["id"], "disk_full")

    def test_puerto_ocupado(self):
        texto = "**** FAILED TO BIND TO PORT!\nThe exception was: java.net.BindException: Address already in use"
        self.assertIn("port_in_use", self._ids(texto))

    def test_clase_faltante(self):
        texto = "java.lang.NoClassDefFoundError: net/fabricmc/api/EnvType"
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "missing_class")
        self.assertIn("net/fabricmc/api/EnvType", d["causa_probable"]["detalle"])

    def test_resolucion_incompatible_sin_dependencia(self):
        texto = "[main/ERROR]: Incompatible mods found!"
        self.assertEqual(crashes.analizar(texto)["causa_probable"]["id"], "mod_resolution")

    def test_texto_vacio_o_none(self):
        for valor in ("", None):
            d = crashes.analizar(valor)
            self.assertEqual(d["total"], 0)
            self.assertEqual(d["hallazgos"], [])

    def test_texto_gigante_no_se_corta_el_error_del_final(self):
        relleno = "[12:00:00] [main/INFO]: ruido de log\n" * 20000
        d = crashes.analizar(relleno + "java.lang.OutOfMemoryError: Java heap space")
        self.assertEqual(d["causa_probable"]["id"], "oom_heap")

    def test_resumen_con_causa(self):
        d = crashes.analizar("java.lang.OutOfMemoryError: Java heap space")
        self.assertIn("Memoria heap agotada", crashes.resumen(d))

    def test_prioridad_java_sobre_jar(self):
        texto = (
            "java.util.zip.ZipException: zip END header not found\n"
            "java.lang.UnsupportedClassVersionError: class file version 65.0 only recognizes class file versions up to 61.0\n"
        )
        d = crashes.analizar(texto)
        self.assertEqual(d["causa_probable"]["id"], "java_version")


if __name__ == "__main__":
    unittest.main()
