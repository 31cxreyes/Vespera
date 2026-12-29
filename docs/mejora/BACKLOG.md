# Backlog de Vespera
Estados: idea, lista, en curso, en revision, hecha, descartada.

| ID | Pri | Tarea | Criterio de aceptacion | Estado |
|----|-----|-------|------------------------|--------|
| V1 | P0 | Pedir aprobacion del App ID de Microsoft (aka.ms/mce-reviewappid) | Solicitud enviada; login real probado al aprobarse | lista |
| V2 | P0 | Alinear el build publico con docs/LEGAL.md (modo offline) | El build publico exige cuenta con el juego para lanzar | lista |
| V3 | P0 | Decidir que pasa con la musica via yt-dlp | Fuera del build publico o sustituida por una via permitida | lista |
| V4 | P1 | Firmar el instalador | Firma valida en las propiedades del .exe | lista |
| V5 | P1 | Probar en una PC limpia | Instalar, crear instancia y jugar sin Python ni Java previos | lista |
| V6 | P2 | Validar Host en la API local (DNS rebinding) | Host ajeno recibe 403 en GET y POST; hay prueba | hecha |
| V7 | P2 | Mejorar la web | 3+ capturas, comparativa honesta y preguntas frecuentes | hecha |
| V8 | P2 | CurseForge: explorar API oficial para buscar e instalar mods y modpacks | Buscar e instalar un mod de CurseForge con clave opcional; si no hay clave, mensaje claro | lista |
| V9 | P2 | Analizador de crashes: leer latest.log/crash-report y sugerir causa probable | Endpoint que devuelve 3 causas probables con enlace a la linea relevante | lista |
| V10 | P2 | Servidor local: soporte Quilt y gestor de backups del mundo del servidor | Crear servidor Quilt y respaldar/restaurar world con un boton | lista |
| V11 | P2 | Instalar `gh` y `oxlint` para CI local y lint de JS en `herramientas/` | `gh` autenticado y lint de los JS de `ui/` corriendo limpio | lista |
| V12 | P3 | Auto-verificacion del instalador al descargar (SHA-256 visible en la web y copiable) | El hash de la ficha coincide con el del release | lista |

## Hechas en la ronda 2026-12-28

- **V6**: `remoto.host_permitido()` + 403 para Host ajeno en GET y POST; pruebas unitarias, HTTP con token y HTTP sin token en `pruebas/test_remoto.py`.
- **V7**: `web/index.html` con galeria de 3 capturas reales, comparativa honesta, requisitos, aviso de SmartScreen y 10 preguntas frecuentes; `pruebas/test_web.py`.

## Siguiente ronda sugerida

1. V9 (analizador de crashes) — alto impacto para jugadores nuevos.
2. V8 (CurseForge) — lo que mas pide la gente frente a Prism/Modrinth.
3. V11 (herramientas de CI local) — acelera todas las demas rondas.
