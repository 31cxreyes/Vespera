# Cambios de Vespera

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
La versión instalada se ve en Ajustes; el actualizador consulta los releases
de GitHub y muestra estas mismas notas con `Ver cambios`.

## [Sin publicar]

### Agregado

- **RAM recomendada por versión y cargador**: `ram_recomendada()` calcula una
  sugerencia según el peso de la versión de Minecraft y el cargador (Fabric,
  Quilt, Forge, NeoForge o Vanilla). Ajustes y el asistente muestran la pista
  y un botón **Usar recomendada**; el asistente la aplica solo si el jugador
  no movió el control de RAM, y nunca baja del mínimo de 1 GB.
- **Respaldo liviano de instancias**: `nucleo/respaldo.py` comprime mundos,
  configuración, opciones y servidores (sin mods ni logs), con nombres únicos
  y poda de los 3 respaldos más recientes por instancia. Hay botón
  **Respaldar** en Ajustes y la reinstalación del cargador hace un respaldo
  automático antes de tocar archivos.
- Endpoints `GET /api/ram-recomendada` y `POST /api/instancias/respaldo`.
- Pruebas `pruebas/test_ram_respaldo.py` para la fórmula de RAM, el respaldo,
  la poda y los endpoints.
- **Historial de respaldos con Restaurar**: Ajustes lista los respaldos
  livianos de la instancia activa (fecha y tamaño) y permite restaurarlos.
  Antes de restaurar se guarda una copia de seguridad del estado actual; se
  rechazan nombres de otra instancia, rutas `..` y zips dañados.
  Endpoints `GET /api/instancias/respaldos` y `POST /api/instancias/restaurar`.
- **Presets JVM**: `nucleo/jvm.py` con perfiles G1GC equilibrado, ZGC (solo
  Java 21+) y SerialGC ligero; selector y botón **Usar preset** en Ajustes.
  Endpoint `GET /api/jvm/presets?mc=` o `?instancia=`.
- **Tu servidor**: nueva vista para crear y administrar servidores locales de
  Minecraft (`nucleo/servidor_local.py`): Vanilla con `server.jar` oficial,
  Fabric con el lanzador oficial y Forge/NeoForge con `--installServer`.
  Permite RAM, puerto, dificultad, máximo de jugadores, online-mode,
  argumentos JVM, iniciar/detener/reiniciar, reinstalar, borrar a papelera,
  consola en vivo, enviar comandos y ver `server.properties`. El registro vive
  en `datos/servidores-locales.json` y cada servidor en
  `datos/servidores-locales/<id>/`.
  Endpoints `/api/servidores-locales`, `/api/servidores-locales/{crear,ajustar,iniciar,detener,reiniciar,reinstalar,comando,borrar,abrir,log,propiedades}`.
- Pruebas `pruebas/test_servidor_local.py` (CRUD, validaciones, proceso
  simulado, consola y API) y `pruebas/test_respaldo_jvm.py` (restaurar y
  presets), además de los estados visuales `local` y `ajustes-respaldos`.
- **Exportar instancia como `.mrpack`**: `exportar.mrpack()` arma un pack
  compatible con Modrinth/Prism (`formatVersion: 1`, `game: minecraft`,
  `dependencies` con version de Minecraft y cargador, `files` con URL del CDN
  original y hashes SHA-1/SHA-512) y `overrides/` con configs, scripts y mods
  locales; excluye `saves`, `logs`, `options.txt`, `servers.dat`, resource
  packs y shader packs. `mods.instalar` guarda ahora `version_id` para resolver
  el archivo exacto; si un mod no se puede resolver, va dentro de
  `overrides/mods/`. Boton **Exportar .mrpack** en Ajustes y
  `POST /api/instancias/exportar` con `formato: "mrpack"`.
- **Sitio web completo**: tres capturas nuevas (`servidor-local.png`,
  `respaldos.png` e `instancias.png`), galería con la vista *Tu servidor*,
  comparativa honesta contra Prism Launcher, Modrinth App, CurseForge App y el
  launcher oficial (incluye lo que Vespera todavía no tiene), requisitos,
  aviso de SmartScreen y diez preguntas frecuentes.
- **Agentes de mejora**: `.opencode/agents/` y `opencode.jsonc` en
  `02_Vespera`, con director, constructor, critico, disenador, investigador,
  validador, arsenal, cazador y seguridad; `docs/mejora/` guarda backlog,
  arsenal, fuentes y guia de agentes.

### Seguridad

- **Validación de `Host` en la API local**: `remoto.host_permitido()` rechaza
  con 403 cualquier petición cuyo `Host` no sea de este equipo (loopback,
  nombre local o, con token en modo red, la IP o el nombre de la PC), en GET
  y POST, para cerrar la puerta a DNS rebinding. Si la cabecera `Host` es
  ajena no se atiende nada: ni estáticos, ni login por token, ni API.

## [0.2.0] - 2026-12-28

Segunda entrega pública: interfaz renovada, actualizador dentro del launcher y
sitio web. Se actualiza desde **Ajustes → Actualizaciones** en instalaciones
0.1.0, o descargando el instalador nuevo.

### Agregado

- **Actualizador en Ajustes**: consulta el último release estable de GitHub,
  muestra las notas de cambios con formato, verifica el SHA-256 publicado del
  instalador y lo descarga a `datos/actualizaciones/` sin ejecutarlo solo.
  Se puede apagar con `VESPERA_SIN_ACTUALIZACIONES=1`.
- **Sitio web** estático en `web/`, publicado con GitHub Pages en
  <https://31cxreyes.github.io/Vespera/>: descarga, SHA-256 del instalador y
  notas del último release leídas de la API de GitHub.
- **Changelog** `CHANGELOG.md` en formato Keep a Changelog.
- Sistema de diseño oscuro con tokens de superficies, tinta, acento, estados,
  tipografía, espaciado, radios, sombras, movimiento y capas; foco visible y
  estados hover/activo/deshabilitado en todos los controles.
- Regresión visual automática: capturas headless en Edge en tres tamaños sobre
  24 estados, con chequeos de desbordes, errores JS, botones sin nombre o
  demasiado chicos, en un job propio de CI.
- Cobertura de clases CSS contra HTML y JS dentro de las pruebas.
- `docs/PUBLICAR.md` documenta actualizador, firma Authenticode opcional,
  sitio web, changelog y sincronización de versión.

### Corregido

- Menú de **Jugar** (acceso rápido): al bajar el cursor desde el botón hacia las
  opciones ya no se cierra. El hueco entre el botón y el menú ahora es parte
  del propio menú, el cierre por `pointerleave` tiene 220 ms de margen
  cancelable y `Escape` lo cierra devolviendo el foco a la flecha. La
  regresión visual prueba el recorrido real del mouse sobre el hueco hasta una
  opción (`inicio-menu-hover`).

### Cambiado

- `ui/app.js` (4060 líneas) dividido en 13 módulos numerados en `ui/js/`, con
  pruebas de orden de carga, sin declaraciones duplicadas y arranque único.

## [0.1.0] - 2026-12-26

Primer instalador público de Vespera para Windows x64.

### Agregado

- Launcher nativo Tauri sobre WebView2 con la interfaz oscura (modos Básica y
  Experta), reproductor de música, Spotify+, mods desde Modrinth, shaders,
  mundos, servidores, cargadores y asistente de primera vez.
- Backend empaquetado con PyInstaller, sin pedir Python en la máquina del jugador.
- Cuenta de Microsoft por código de dispositivo (requiere Application ID
  aprobado y archivo `cliente_ms.txt`; ver `docs/PUBLICAR.md`).
