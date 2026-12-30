"""Panel persistente de descargas: tareas reales, historial y Reintentar."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"
DL = (MODULOS / "02d-panel-descargas.js").read_text(encoding="utf-8")
MUNDOS = (MODULOS / "03-mundos.js").read_text(encoding="utf-8")
JUEGO = (MODULOS / "05-jugar.js").read_text(encoding="utf-8")
AJUSTES = (MODULOS / "06-ajustes-fondo.js").read_text(encoding="utf-8")
SHADERS = (MODULOS / "06b-shaders-ui.js").read_text(encoding="utf-8")
ACTUALIZADOR = (MODULOS / "11-actualizador.js").read_text(encoding="utf-8")
EVENTOS = (MODULOS / "12-eventos.js").read_text(encoding="utf-8")
ASISTENTE = (MODULOS / "08-asistente.js").read_text(encoding="utf-8")


class PanelDescargas(unittest.TestCase):
    def test_script_en_orden_y_antes_de_paleta(self):
        scripts = re.findall(r'<script src="js/([^"]+)"', HTML)
        self.assertIn("02d-panel-descargas.js", scripts)
        self.assertLess(scripts.index("02d-panel-descargas.js"), scripts.index("12c-paleta-atajos.js"))
        self.assertEqual(scripts, sorted(scripts))

    def test_boton_de_tira_y_modal_accesible(self):
        self.assertRegex(
            HTML,
            r'<button type="button" class="tira-descargas" id="abrir-descargas" aria-expanded="false" '
            r'aria-controls="modal-descargas"[^>]*>',
        )
        self.assertIn('id="estado-descarga"', HTML)
        self.assertRegex(
            HTML,
            r'<div class="dl-overlay" id="modal-descargas" role="dialog" aria-modal="true" '
            r'aria-labelledby="dl-titulo" hidden>',
        )
        for ident in ("dl-activas", "dl-historial", "dl-resumen", "dl-limpiar", "dl-cerrar"):
            self.assertIn(f'id="{ident}"', HTML)

    def test_modelo_de_tareas_e_historial(self):
        self.assertIn('const CLAVE_DESCARGAS = "vespera.descargas.historial";', DL)
        self.assertIn("const MAX_HISTORIAL_DESCARGAS = 16;", DL)
        self.assertIn("const MAX_TAREAS_DESCARGAS = 24;", DL)
        self.assertIn("lista.slice(0, MAX_HISTORIAL_DESCARGAS)", DL)
        for estado in ("activa", "ok", "error", "cancelada"):
            self.assertIn(f"{estado}:", DL)
        self.assertIn("abierto: false,", DL)
        self.assertIn("DL.abierto = true;", DL)
        self.assertIn("DL.abierto = false;", DL)
        self.assertNotIn("innerHTML", DL)

    def test_reintentar_solo_borra_si_arranca(self):
        self.assertIn("const activasAntes = new Set(DL.tareas.filter((t) => t.estado === \"activa\").map((t) => t.id));", DL)
        self.assertIn("const nueva = DL.tareas.find((t) => t !== tarea && t.estado === \"activa\" && !activasAntes.has(t.id));", DL)
        self.assertIn("const arranco = Boolean(nueva)", DL)
        self.assertIn("if (!arranco) {", DL)
        self.assertIn('boton.dataset.reintentar = tarea.id;', DL)
        self.assertIn("dlReintentar(boton.dataset.reintentar);", DL)

    def test_foco_y_escape(self):
        self.assertIn("function trampaFocoDescargas(evento)", DL)
        self.assertIn("if (evento.key !== \"Tab\") return false;", DL)
        self.assertIn("trampaFocoDescargas(e)", EVENTOS)
        self.assertIn("conectarDescargas();", EVENTOS)
        self.assertIn("dlRetornoEnfocable(retorno) ? retorno : boton", DL)

    def test_hooks_reales_en_todas_las_descargas(self):
        self.assertIn('dlCrear("mod"', MUNDOS)
        self.assertIn('dlCrear("java"', JUEGO)
        self.assertIn('dlCrear("java"', ASISTENTE)
        self.assertIn('dlCrear("pack"', AJUSTES)
        self.assertIn('dlCrear("recurso"', AJUSTES)
        self.assertIn('dlCrear("shader"', AJUSTES)
        self.assertIn('dlCrear("cargador"', AJUSTES)
        self.assertIn('dlCrear("shader"', SHADERS)
        self.assertIn('dlCrear("actualizador"', ACTUALIZADOR)
        for fuente in (MUNDOS, JUEGO, AJUSTES, SHADERS, ACTUALIZADOR):
            self.assertIn('dlCerrar(tarea, "error"', fuente)
            self.assertIn('dlCerrar(tarea, "ok"', fuente)

    def test_reintentos_conservan_instancia(self):
        self.assertIn("reintentar: () => instalarMod(slug, origen, null, idInst)", MUNDOS)
        self.assertIn("reintentar: () => actualizarMod(m, null, idInst)", MUNDOS)
        self.assertIn("reintentar: () => volverVersionMod(m, null, idInst)", MUNDOS)
        self.assertIn("reintentar: () => instalarRecurso(slug, null, null, idInst)", AJUSTES)
        self.assertIn("reintentar: () => instalarShader(slug, null, null, idInst)", SHADERS)

    def test_tira_de_estado_y_css(self):
        self.assertIn("pintarDescargasTira", (MODULOS / "02-instancias.js").read_text(encoding="utf-8"))
        for regla in (
            r"\.tira-descargas\s*\{",
            r"\.tira-descargas-activa\s*\{[^}]*var\(--acento-borde\)",
            r"\.dl-overlay\[hidden\]",
            r"\.dl-estado\s*\{",
            r'\.dl-item\[data-estado="error"\]\s*\{[^}]*var\(--peligro-borde\)',
            r"\.dl-vacio\s*\{",
            r"\.dl-item-acciones\s*\{",
        ):
            self.assertRegex(CSS, regla)


if __name__ == "__main__":
    unittest.main()
