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
| V8 | P2 | CurseForge: explorar API oficial para buscar e instalar mods y modpacks | Buscar e instalar un mod de CurseForge con clave opcional; si no hay clave, mensaje claro | hecha |
| V9 | P2 | Analizador de crashes: leer latest.log/crash-report y sugerir causa probable | Endpoint que devuelve causas probables y sugerencia; recuadro en Registro | hecha |
| V10 | P2 | Servidor local: soporte Quilt y gestor de backups del mundo del servidor | Crear servidor Quilt y respaldar/restaurar world con un boton | hecha |
| V11 | P2 | Instalar `gh` y `oxlint` para CI local y lint de JS en `herramientas/` | `gh` autenticado y lint de los JS de `ui/` corriendo limpio | hecha (lint limpio con `.oxlintrc.json`; ruff y oxlint en `verificar.yml`; `gh` instalado, `gh auth login` queda para Verse) |
| V12 | P3 | Auto-verificacion del instalador al descargar (SHA-256 visible en la web y copiable) | El hash de la ficha coincide con el del release | lista |
| V13 | P1 | Exportar instancia como `.mrpack` compatible | Round-trip con `modpacks.inspeccionar`, indice valido y boton en Ajustes | hecha |
| V14 | P1 | Catalogo de modpacks en la UI: buscar en Modrinth e instalar packs en un clic (loader resuelto) | Buscar "modpack" filtrado por MC/cargador devuelve resultados e instalar crea instancia funcional | hecha |
| V15 | P1 | Actualizar mods instalados: buscar updates, fijar version (pin) y volver atras (rollback) | Con 3 mods Modrinth, "Buscar actualizaciones" lista solo los que tienen version nueva; pin bloquea; rollback restaura el jar anterior | hecha |
| V16 | P2 | Gestor de resource packs y shaders: listar, buscar en Modrinth, activar/desactivar y ordenar | Instalar con hash verificado en `resourcepacks/` o `shaderpacks/`, activar en `options.txt`/`iris.properties` y listar instalados con estado | hecha |
| V17 | P3 | Compartir servidor local: manifiesto + codigo de invitacion y sincronizacion de mods/configs del cliente por LAN | "Compartir" genera codigo/manifiesto; "Unirse" en otra PC crea instancia y descarga mods con SHA-512 | hecha |
| V18 | P3 | Token de telefono rotable por dispositivo + aviso de red de confianza / HTTPS | Rotar o revocar un dispositivo corta su cookie al instante sin afectar a los demas; hay aviso claro de red/HTTP | hecha (HTTP con aviso; HTTPS autofirmado solo con `--https`; si no se puede activar, el backend no arranca en HTTP) |
| V19 | P1 | Endurecer import `.mrpack`: `formatVersion`/`game`, cargador unico, orden de capas, duplicados por mayusculas y opcionales `.disabled` | Pack con `client-overrides` pisa a `overrides`, duplicados se rechazan y opcional queda `.disabled` | hecha |
| V20 | P2 | `POST /v2/version_files/update` en lote para buscar actualizaciones de mods | Una sola peticion con todos los SHA-512 de los mods no fijados; si falla, cae a la consulta por mod | hecha |

## Hechas en la ronda 2026-12-29/30 (UX de jugador)

- **Ola 1 (0a2fc31)**: toasts globales (`#toasts`, `avisar()`), buscadores compactos `.fila-herramienta` en mods/modpacks/recursos/shaders, Inicio vacio con titular y CTA ("Crear mi primera instancia"/"Importar un modpack"), "Seguir jugando" con hasta 4 mundos, estados vacios de Mods (Vanilla + "Limpiar busqueda"), etiqueta "Jugador".
- **Ola 2 (f5a7316)**: asistente "Crear y jugar" (primera vez sin paso de modo, release recomendada preseleccionada con chip, "Crear y jugar" + "Solo crear"), trampa de foco en el modal, `aria-pressed`/`aria-current` y retorno de foco.
- **Ola 3a (c3b8b54)**: pestanas en Instancias ("Mis instancias" y "Catalogo de modpacks") con `tablist`, `aria-selected`, roving tabindex y flechas/Home/End; captura visual `instancias-catalogo`.
- **Ola 3b (8b08212, 21e315d)**: hallazgos de axe-core corregidos (`#ajuste-jvm-preset` con nombre accesible, "Tu servidor" con `aria-label` coherente), pestanas de Musica accesibles (`#musica-tabs`).
- **Ola 3c (5fd3e51)**: Ajustes en 4 secciones (`#ajustes-tabs`: Cuenta, Apariencia, Instancia, Avanzado solo en experto) con `tablist`/`tabpanel`, roving tabindex y flechas/Home/End; autoguardado de modo de interfaz y cristal con pista "Guardando…/Guardado" y reversión si falla (se eliminaron `#global-guardar` y `#ajuste-modo-guardar`); el guardado de instancia sigue explícito. `pruebas/test_ux_ajustes.py` y capturas `ajustes-apariencia`/por sección.
- **Ola 3d (bf71733)**: axe-core 4.14.1 integrado a la regresion visual (tags WCAG 2.0/2.1/2.2 A+AA por estado en `capturas_ui.mjs`; `test_visual.py` falla si hay violaciones o si axe no carga; CI instala axe-core con `--ignore-scripts`). Corregidos los 4 hallazgos (`#log-fuente`, `.wizard-cuerpo`, botones del reproductor con `aria-label`/`aria-pressed`, `.toast-cerrar` 24 px) y unificados `.m-tab`/`.aj-tab`; harness con timeouts/rechazo de pendientes CDP y reintento ante caida de Edge. Instalador recompilado (9:42 pm) e instalado en `dist` y raiz. Capturas de `web/` renovadas (9f3ed34).

- **Ola 4a (2dbe54c)**: orden, favoritas y recientes en Mis instancias: select #instancias-orden (Recientes/Nombre/Versión), botón estrella accesible por tarjeta (aria-label="Favorita", aria-pressed, 36 px, foco visible), persistencia en localStorage (vespera.instancias.favoritas/recientes/orden) con lectura defensiva y purga de ids huérfanos; ui/js/02b-instancias-preferencias.js; estado visual instancias-favoritos en 3 tamaños. Pendientes priorizados de la ronda: menú contextual por instancia y panel persistente de descargas con Reintentar (spec de diseño).
- **Ola 4d (792c262, merge 7ec4f4c, d536ce8)**: Ajustes suma la pestaña propia "Teléfono" (Cuenta, Apariencia, Instancia, Teléfono, Avanzado), visible en modo guiado y experto, fuera de Avanzado: explicación llana de qué hace, estado honesto del servidor ("Solo en esta PC" en 127.0.0.1 con el paso a `--host 0.0.0.0` / `servidor-telefono.bat`, o "Red local activa" con IP, puerto y cantidad), error 403 solo con clave principal, aviso HTTP/HTTPS, pasos 01/02/03, alta con nombre, enlace de un solo uso con botón Copiar (respaldo por selección) y QR local con `qrcode-svg@1.1.0` vendorizado (`ui/vendor/qrcode.min.js` + licencia MIT), limpieza de valor/QR al salir de la sección; `Referrer-Policy: no-referrer` y sin log de query en `servidor.py`; lógica en `ui/js/06d-telefono.js`; mock `/api/telefono*` y `/vendor/*.js`; captura `ajustes-telefono` en la verificación axe obligatoria. Pendiente operativo: el enlace y el QR solo se muestran cuando `/api/telefono` responde en modo red (en loopback se explica cómo activarla; el QR no tiene respaldo remoto a propósito).
- **Ola 4b (a87facb, merge 199d49f)**: cuatro interfaces intercambiables en Ajustes › Apariencia (bloque "Interfaz" visible en básico y experto, radios nativos `name="ajuste-interfaz"` en `radiogroup` "Estilo de interfaz" con miniaturas): Vespera (clásica), Aurora (nav superior turquesa, plana, radios 12, Ajustes segmentados), Estación (riel 76 px solo iconos, compacta, mono, esmeralda, Ajustes en lista lateral 196 px + 1fr que cae a 1 columna ≤980) y Nocturna (dock flotante centrado abajo, contenido 1120 px, radios 24, magenta/hielo, Ajustes en tarjetas). Todo sale del mismo HTML con `body[data-interfaz]` (overrides scopeados, sin pisar `vespera`), aplica al instante, autoguarda con debounce 180 ms y reversión (`#ajuste-interfaz-estado`), persiste `interfaz` con allowlist en `nucleo/instancias.py` (`vespera|aurora|estacion|nocturna`; desconocidos o archivos viejos caen a `vespera`). `ui/js/06e-interfaces.js`; 6 capturas nuevas (`interfaz-*` × inicio y ajustes-apariencia, con recarga real en Nocturna) en la verificación axe obligatoria; cobertura en `pruebas/test_ux_interfaces.py` y `pruebas/test_accesibilidad.py`. Limitación: las capturas de variantes no abren el reproductor (`.player-bar` en variantes cubierto por CSS/tokens, no por captura); el acceso activo se auto-desplaza con `scrollIntoView`.

## Hechas en la ronda 2026-12-28

- **V20**: `modrinth.actualizaciones_en_lote` (`POST /v2/version_files/update` con hash SHA-512 de cada jar, cargador y version de Minecraft) integrado en `mods.buscar_actualizaciones` con caida automatica a la consulta por mod; pruebas en `pruebas/test_mods.py`.
- **V11**: `gh` 2.108.0 y `oxlint` 1.100.0 instalados; `oxlint` quedó limpio con `--deny-warnings` gracias a `.oxlintrc.json` (`no-unused-vars` solo para variables locales, porque las funciones de nivel superior se llaman desde HTML/otros modulos), `web/app.js` usa `startsWith` y `ruff.toml` limita a `E9,F` con 13 arreglos reales (imports y variables sin usar). `ruff` y `oxlint` agregados a `.github/workflows/verificar.yml`. `gitleaks` 8.30.1 y `ripgrep` 16.0.0 instalados por winget; `gitleaks git` escaneo 91 commits sin fugas.
- **V18 (HTTPS)**: `nucleo/tls.py` con certificado autofirmado generado por `openssl` (Git for Windows o PATH), SAN local, handshake diferido al hilo de cada conexion (un socket TCP mudo ya no congela el servidor), validacion del par cert/clave con regeneracion automatica, `servidor.py --https` fail-closed (sin openssl o con cert invalido no arranca en HTTP), cookie `Secure` en TLS, enlaces `https://` en `/api/telefono*` y en Ajustes; pruebas en `pruebas/test_tls.py`. La app Android (WebView) no acepta el autofirmado: para HTTPS en telefono usar el navegador (aviso de certificado) o dejar HTTP en red de confianza.
- **V8**: `nucleo/curseforge.py` con clave API opcional (entorno `VESPERA_CURSEFORGE_KEY`/`CURSEFORGE_API_KEY` o `datos/curseforge-key.txt`): busqueda filtrada por Minecraft y cargador, instalacion con dependencias obligatorias/incluidas, verificacion SHA-1/MD5 y allowlist de CDN, y descarga de archivos de manifiestos de modpacks de CurseForge cuando hay clave; sin clave avisa claro y no pide red. Endpoints `GET|POST /api/curseforge/clave` y `GET /api/mods/buscar?fuente=curseforge`; `POST /api/mods/instalar` acepta `origen: "curseforge"`; selector de fuente en Mods y campo de clave en Ajustes; pruebas en `pruebas/test_curseforge.py`.
- **V17**: compartir servidor local por LAN en `nucleo/compartir.py`: manifiesto validado de `mods/` y `config/` sin credenciales, SHA-512 por archivo, URLs de Modrinth solo si coinciden con el hash local, codigo `VSP1-` comprimido con id/IP/puerto/clave (registro guarda solo SHA-256 de la clave), endpoints `GET /api/compartir/manifiesto|archivo` y `POST /api/servidores-locales/compartir|unirse`, instancia creada y revertida si falla la sincronizacion; UI en Servidor local para generar/copiar invitacion y unirse; pruebas en `pruebas/test_compartir.py`.
- **V10**: servidor local Quilt con instalador oficial en `servidor_local._descargar_quilt`; respaldos del mundo (`respaldar_mundo`, `listar_respaldos`, `restaurar_mundo`) con poda a 5, `save-off`/`save-all` si esta vivo y restauracion validada; endpoints `/api/servidores-locales/respaldos|respaldar|restaurar`; UI en Servidor local con Quilt y tarjetas de respaldo; pruebas en `pruebas/test_servidor_local.py`.
- **V18**: `nucleo/remoto.py` con dispositivos en `datos/telefonos.json` (alta, lista, rotar, revocar), token principal rotable en modo automatico, gate multi-clave que relee claves en cada peticion, endpoints `/api/telefono*` y bloque **Telefono en la red local** en Ajustes (experto) con aviso de red de confianza; pruebas unitarias y HTTP en `pruebas/test_remoto.py`.
- **V16**: `nucleo/recursos.py` (listar/activar/importar/buscar/instalar resource packs), `shaders.instalar_modrinth` y `shaders.activar` por nombre, endpoints `/api/recursos*`, seccion Resource packs en Ajustes; pruebas en `pruebas/test_recursos.py` y `pruebas/test_respaldo_jvm.py`. Cierre de UI: `ui/js/06b-shaders-ui.js` con selector de packs instalados, boton **Usar pack** y busqueda/instalacion de shaders de Modrinth en Ajustes.
- **V14**: `modpacks.instalar_modrinth()` + `GET /api/modpacks/buscar` + `POST /api/modpacks/instalar`; catalogo de modpacks con filtros en la vista Instancias; pruebas en `pruebas/test_mods.py` y `pruebas/test_respaldo_jvm.py`.
- **V9**: `nucleo/crashes.py` (16 reglas clean-room), `GET /api/log` con `diagnostico`/`causa`, recuadro de diagnostico en la vista Registro y causa automatica en el aviso de crash; pruebas en `pruebas/test_crashes.py` y `pruebas/test_respaldo_jvm.py`.
- **V19**: import `.mrpack` endurecido (formato 1, `game: minecraft`, cargador unico, capas `overrides` -> `client-overrides`, duplicados por mayusculas, opcionales `.disabled`, `client: unsupported` omitido, limite de descompresion compartido); pruebas en `pruebas/test_mods.py`.
- **V15**: actualizaciones, pin y rollback de mods con copia local y endpoints `/api/mods/*`; pruebas en `pruebas/test_mods.py` y `pruebas/test_respaldo_jvm.py`.
- **V6**: `remoto.host_permitido()` + 403 para Host ajeno en GET y POST; pruebas unitarias, HTTP con token y HTTP sin token en `pruebas/test_remoto.py`.
- **V7**: `web/index.html` con galeria de 3 capturas reales, comparativa honesta, requisitos, aviso de SmartScreen y 10 preguntas frecuentes; `pruebas/test_web.py`.
- **V13**: `exportar.mrpack()` + `mods.instalar` guarda `version_id`, boton **Exportar .mrpack**, `POST /api/instancias/exportar` con `formato: "mrpack"`; pruebas en `pruebas/test_mods.py` y `pruebas/test_respaldo_jvm.py`.

## Hechas en la ronda 2026-12-28 (seguridad)

- **P1-A**: allowlist https de CDN y `sha512` obligatorio en `.mrpack`; redirecciones revalidadas (`nucleo/modrinth.py`, `nucleo/modpacks.py`).
- **P1-B**: allowlist de args JVM (`jvm.args_seguros`/`limpiar_args`) en instancias y servidores locales; `Origin` exacto (host + puerto) y `Sec-Fetch-Site` en GET/POST de `/api/` (`servidor.py`).
- **P2**: filtro de secretos en export zip/mrpack (`exportar._es_secreto`); ruta Windows reservadas/ADS en `_seguro_miembro`.
- **Informe @critico**: respaldo m�s viejo ya no se poda al restaurar; colisi�n de nombres `mc`/`mc-2` cerrada con regex estricta; inyecci�n de l�neas en `server.properties` bloqueada; `detener(forzar=True)` mata el �rbol de procesos; GET con Origin ajeno bloqueado; mods desactivados no se reactivan en `.mrpack`; contador de overrides real y manifiesto excluido; cerrojo de arranque, log con rotaci�n y carga de solo 256 KB; sin loader inventado en `.mrpack`; botones Exportar deshabilitados sin instancia.
- Pendiente P3-11 (token en URL HTTP plano en modo tel�fono): requiere HTTPS/rotaci�n de token por dispositivo.

## Informe de @cazador (2026-12-28)

- **`.mrpack` (Prism/Modrinth App/spec, solo comportamiento)**: validar `formatVersion == 1` y `game == "minecraft"`; orden de overrides `overrides` antes que `client-overrides`; opcionales como `.disabled`; duplicados por mayusculas (`sodium.jar` vs `SODIUM.jar`). -> **V19 hecha en la ronda 2026-12-28** (mas validacion de cargador unico y dependencias conocidas, omision de `client: unsupported`, limite de descompresion compartido).
- **Modrinth API**: `POST /v2/version_files` (lookup por SHA-512) y `POST /v2/version_files/update` (update en lote) para V15; ignorar dependencias `optional`/`incompatible`; detectar "ya instalado" por nombre laxo.
- **Crashes/logs (V9)**: Crash-Assistant (referencia, all rights reserved) y mcla (AGPL, solo patron) inspiran 14 reglas clean-room: OOM heap, mods duplicados, conflicto Mixin `@Redirect`, Java 17 vs clase Java 21, jar corrupto, hs_err con driver, dependencia faltante, log sano sin falsos positivos. -> V9.
- **Host/Origin**: confirmadas las brechas ya corregidas en `fcabdef`/`7b23cc6` (Origin de otro puerto local y split IPv6 con token); revisar `[::1]` en modo token con la nueva `_origen_valido`.

## Informe de @arsenal (2026-12-29, V11)

- `gh` 2.108.0 confirmado en `C:\Program Files\GitHub CLI\gh.exe` (winget), sin sesion (`gh auth status` -> not logged in); requiere `gh auth login` de Verse.
- `oxlint` 1.100.0 instalado global con `npm.cmd install -g oxlint`; corre como `& "$env:APPDATA\npm\oxlint.cmd" ui\js web\app.js`. Da avisos `no-unused-vars` (funciones de arranque de `ui/js/`, catch `e` sin usar, `wzRamSugerida` en `08-asistente.js`) y `prefer-string-starts-ends-with` en `web/app.js`; aun no corre limpio.
- `npm.cmd`/`npx.cmd` 11.21.3 funcionan; los `.ps1` siguen bloqueados por ExecutionPolicy.
- `ruff 0.17.8` en `~/.local/bin/ruff.exe`, con avisos preexistentes en `modpacks.py`, `servidor.py`, `mods.py`; no conectado a CI.
- `gitleaks` 8.30.1 y `ripgrep` 16.0.0 (MSVC) instalados via winget y verificados; `gitleaks git .` escaneo 91 commits y 2.63 MB sin fugas.
- `oxlint` quedo limpio con `--deny-warnings` (`.oxlintrc.json`, `vars: "local"`, `caughtErrors: "none"`); `ruff` limpio con `ruff.toml` (`select = ["E9", "F"]`) y 13 arreglos reales de imports/variables. Ambos conectados a `.github/workflows/verificar.yml`.
- `7z` y `pwsh` 7 siguen ausentes. `revisar-publicacion.py` y `gitleaks` cubren secretos.
- Actualizado `docs/mejora/ARSENAL.md`.

## Informe de @investigador (2026-12-28)

Fuentes verificadas: Modrinth App (changelogs 0.12.0, 0.17.1, 0.20.0, 0.23.0; noticia server-play 2-nov-2026), Prism Launcher (releases 7.0, 11.0.0, 12.0.0), GDLauncher (guias "Updated: May 2026", comparativa vs Prism). Ideas traidas: catalogo de modpacks (V14), updates/pin/rollback de mods (V15), resource packs y shaders (V16), exportar .mrpack (V13, ya hecha), compartir servidor con sync de cliente (V17). Licencias verificadas: Prism/ATLauncher/Modrinth App/HMCL son GPL-3.0; Vespera no copia codigo de ellas, reimplementa ideas con su propio motor.

## Informe de @cazador: detalle V15 y V9

- V15 hecha en la ronda 2026-12-28 (ver CHANGELOG). `version_files/update` en lote queda como mejora opcional (V20).
- V9 (analizador de crashes/logs): implementar `nucleo/crashes.py` clean-room con reglas basicas (OOM, mods duplicados por nombre, jar corrupto, Java incompatible, dependencia faltante, Mixin `@Redirect`, hs_err con driver, log sano) y exponer el diagnostico en `/api/registro`.

## Revision semanal automatica

- Automatizacion `Vespera revision semanal` (cron lunes 09:00 America/Mexico_City, id `aut_2c06bf2ff001ZhwLcgdrGSNR1b`): cada semana corre `git fetch`, suite con `VESPERA_DATOS` temporal, `ruff`, `oxlint`, `gitleaks`, `revisar-publicacion.py` y revisa el ultimo run de `verificar.yml` con `gh`; si algo falla lo arregla y pushea a `main` sin tocar releases. Se creo tras `gh auth login` de Verse (2026-12-29).

## Siguiente ronda sugerida

1. `gh auth login` (ya hecho) y comprobar que el workflow `verificar` corre verde con `ruff` y `oxlint` en GitHub Actions (run `52460716183` en success).
2. Opcion de UI para activar `--https` en el backend del escritorio (hoy es flag/entorno al lanzar `servidor.py`).
3. Compilar el instalador solo si Verse quiere ver la UI nueva (shaders, CurseForge) y el HTTPS en el `.exe`.
4. Instalar `7z` y `pwsh` 7 si hace falta para inspeccionar jars y correr CI igual que GitHub.
