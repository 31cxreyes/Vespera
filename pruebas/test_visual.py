"""Regresion visual: capturas headless en 3 tamanos y chequeos de layout.

Se activa con VESPERA_VISUAL=1 (y requiere Edge + Node). Levanta un backend
falso con `mock_ui.py` para no tocar datos reales, recorre vistas/estados y
valida que no haya desbordes, errores JS, botones sin nombre ni roturas.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from pruebas.mock_ui import iniciar
except ImportError:  # descubrimiento con -s pruebas
    from mock_ui import iniciar

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "pruebas" / "capturas_ui.mjs"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
NODE = shutil.which("node")

TAMANOS_ESPERADOS = {"escritorio", "compacto", "angosto"}
ESTADOS_CLAVE = {
    "inicio", "inicio-menu", "inicio-menu-hover", "inicio-aviso-error", "instancias",
    "instancias-favoritos", "instancias-catalogo", "mundos",
    "servidores", "local", "mods", "mods-detalle", "registro", "musica-buscar", "musica-cola",
    "musica-listas", "musica-spotify-vacio", "musica-spotify-error", "ajustes",
    "ajustes-apariencia", "ajustes-shaders", "ajustes-actualizacion", "ajustes-descarga",
    "ajustes-actualizador-error", "ajustes-respaldos",
    "ajustes-basico", "ajustes-telefono", "asistente-modo", "asistente-version",
    "asistente-instalar", "reproductor", "inicio-vacio",
    "interfaz-aurora", "interfaz-aurora-ajustes",
    "interfaz-estacion", "interfaz-estacion-ajustes",
    "interfaz-nocturna", "interfaz-nocturna-ajustes",
    "instancias-menu", "descargas-panel", "inicio-badges", "barra-version",
    "paleta-command", "atajos-hoja", "paleta-color",
}


@unittest.skipUnless(
    os.environ.get("VESPERA_VISUAL") == "1",
    "regresion visual desactivada (definir VESPERA_VISUAL=1)",
)
class RegresionVisual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not EDGE.is_file():
            raise unittest.SkipTest("Edge no esta instalado en esta maquina")
        if not NODE:
            raise unittest.SkipTest("node no esta en el PATH")
        cls.servidor, cls.url = iniciar()
        cls.salida = Path(tempfile.mkdtemp(prefix="vespera-visual-"))
        try:
            for intento in range(2):
                proceso = subprocess.run(
                    [NODE, str(SCRIPT), cls.url, str(cls.salida), str(EDGE)],
                    cwd=str(RAIZ), capture_output=True, text=True, timeout=420,
                )
                salida = f"{proceso.stdout}\n{proceso.stderr}"
                reporte = None
                archivo = cls.salida / "reporte.json"
                if proceso.returncode == 0 and archivo.is_file():
                    try:
                        reporte = json.loads(archivo.read_text(encoding="utf-8"))
                    except json.JSONDecodeError:
                        reporte = None
                red = (reporte or {}).get("redFallida") or []
                # Edge headless en el runner de CI a veces corta conexiones locales
                # con net::ERR_* (a veces aun con exit 0); un segundo intento limpio
                # lo distingue de un fallo real.
                reintentable = (
                    "net::ERR_" in salida
                    or "conexion con Edge" in salida
                    or "CDP sin respuesta" in salida
                    or (bool(red) and all(str(x).startswith("net::ERR_") for x in red))
                )
                if intento == 0 and reintentable:
                    shutil.rmtree(cls.salida, ignore_errors=True)
                    cls.salida.mkdir(parents=True, exist_ok=True)
                    cls.servidor, cls.url = iniciar()
                    continue
                break
        finally:
            cls.servidor.shutdown()
            cls.servidor.server_close()
        if proceso.returncode != 0:
            raise AssertionError(
                f"el script de capturas fallo ({proceso.returncode}): "
                f"{proceso.stdout}\n{proceso.stderr}"
            )
        cls.reporte = reporte if reporte is not None else json.loads(
            (cls.salida / "reporte.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "salida", None):
            shutil.rmtree(cls.salida, ignore_errors=True)

    def test_corrio_en_todos_los_tamanos_y_estados(self):
        estados = self.reporte["estados"]
        combinaciones = {(e["tamano"], e["estado"]) for e in estados}
        self.assertEqual({t for t, _ in combinaciones}, TAMANOS_ESPERADOS)
        vistas = {e for _, e in combinaciones}
        self.assertTrue(ESTADOS_CLAVE.issubset(vistas), ESTADOS_CLAVE - vistas)
        self.assertGreaterEqual(len(estados), len(TAMANOS_ESPERADOS) * len(ESTADOS_CLAVE))

    def test_sin_errores_de_javascript_ni_red(self):
        self.assertEqual(self.reporte["errores"], [])
        self.assertEqual(self.reporte["redFallida"], [])

    def test_sin_desbordes_ni_controles_rotos(self):
        for e in self.reporte["estados"]:
            with self.subTest(tamano=e["tamano"], estado=e["estado"]):
                self.assertFalse(e.get("error"), e.get("error"))
                self.assertFalse(e.get("overflowX"), "desborde horizontal de pagina")
                self.assertFalse(e.get("overflowContenido"), "desborde horizontal del contenido")
                self.assertGreater(e.get("altoVista", 0), 0, "la vista activa no tiene alto")
                self.assertEqual(e.get("botonesSinNombre", 0), 0, "botones sin texto accesible")
                self.assertEqual(e.get("botonesChicos", 0), 0, "controles tactiles < 24px")
                self.assertEqual(e.get("erroresNuevos"), [])
                self.assertEqual(e.get("redFallidaNueva"), [])

    def test_accesibilidad_axe_sin_violaciones(self):
        # axe-core es obligatorio en la regresion visual: si no carga, el gate no pasa en silencio.
        self.assertTrue(
            self.reporte.get("axe"),
            "axe-core no se cargo (definir VESPERA_AXE o instalar node_modules/axe-core/axe.min.js)",
        )
        hallazgos = []
        for e in self.reporte["estados"]:
            for v in e.get("axe") or []:
                ejemplos = ", ".join(v.get("ejemplos") or [])
                hallazgos.append(
                    f"{e['estado']}/{e['tamano']}: {v['id']} ({v.get('impacto')}, "
                    f"{v.get('nodos')} nodos) {ejemplos}"
                )
        self.assertEqual(hallazgos, [])

    def test_cada_estado_genera_una_captura_legible(self):
        for e in self.reporte["estados"]:
            with self.subTest(tamano=e["tamano"], estado=e["estado"]):
                png = Path(e["archivo"])
                self.assertTrue(png.is_file(), f"falta {png}")
                self.assertGreater(png.stat().st_size, 5000, f"captura demasiado chica: {png}")


if __name__ == "__main__":
    unittest.main()
