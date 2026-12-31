# Cambios de Vespera

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
La versión instalada se ve en Ajustes; el actualizador consulta los releases
de GitHub y muestra estas mismas notas con `Ver cambios`.

## [Sin publicar]

### Agregado

- **Actualizar todo en Mods**: la cabecera de actualizaciones suma el botón
  `#mods-actualizar-todo`, que aplica las actualizaciones pendientes una por
  una con progreso `Actualizando i/n`, se detiene si cambia la instancia
  activa, deshabilita el botón mientras dura y resume al final los resultados
  (`ui/js/03b-mods-lote.js`); `actualizarMod` devuelve el resultado y acepta
  `{ recargar: false }` para no refrescar en cada paso. Pruebas en
  `pruebas/test_ux_badges.py`.
- **Interfaces v2 y paletas de color (revisión de Verse)**:
  - **Nocturna**: barra superior y tira de estado a sangre (`border-radius: 0`)
    y pestañas de Ajustes compactas tipo píldora (sin numeración 01/02), con
    la activa en el degradado de acento y tinta `--acento-tinta`.
  - **Estación**: riel de 114 px con el nombre visible bajo cada acceso
    (`--player-left: 126px`, `.contenido { left: 112px }`), sin tooltip; en
    ≤760 px el riel pasa a horizontal y oculta los nombres.
  - **Vespera**: las pestañas `.aj-tab` usan `var(--panel)` para no perderse
    sobre fondos de pantalla propios.
  - **Paletas de color**: Ajustes › Apariencia suma `.paleta-actual` y el botón
    "Personalizar color" (`#abrir-personalizar`), que abre
    `#modal-personalizar` (diálogo con trampa de foco y Escape) con seis
    presets (`ambar`, `rosa-hielo`, `turquesa`, `esmeralda`, `brasa`,
    `lavanda`) y dos colores propios (`--acento` y `--acento-2` para conservar
    los degradados de Nocturna), vista previa en vivo, guardado con debounce de
    250 ms y rollback si falla `POST /api/ajustes`; volver a `interfaz` limpia
    los colores inline. Backend con lista blanca y validación hex `#rrggbb`
    (`paleta`, `paleta_a`, `paleta_b`) en `nucleo/instancias.py` y
    `pruebas/mock_ui.py`. Lógica en `ui/js/06f-paletas.js`; captura visual
    `paleta-color` y pruebas en `pruebas/test_ux_paletas.py`.
  - **Correcciones de la revisión del crítico (Ola 5)**: la descarga de Java
    captura la instancia y solo lanza el juego si sigue activa
    (`05-jugar.js`); el asistente registra la descarga de Java como tarea del
    panel y reutiliza `instalarJava` (`08-asistente.js`); el menú contextual y
    la paleta usan `jugarMenu()` y etiquetan "Cerrar juego en X" si ya está en
    marcha (`02c-menu-instancia.js`, `12c-paleta-atajos.js`); `DL.abierto`
    cierra Descargas al abrir otros modales (`02d-panel-descargas.js`,
    `12c-paleta-atajos.js`, `06f-paletas.js`); Reintentar solo borra el fallo
    si arranca una tarea nueva distinta de la fallida; la revisión silenciosa
    de mods solo fija firma/cooldown con respuesta `ok` y reintenta al minuto
    si falla (`03-mundos.js`); Eliminar desde el menú confirma por nombre y
    borra por id sin cambiar de instancia (`06-ajustes-fondo.js`).
- **Ola 5 — ciclo de juego más fluido**:
  - **Menú contextual por instancia (5a)**: clic derecho, `Menu` o `Shift+F10`
    sobre una tarjeta de Instancias abre `#menu-instancia` (`role="menu"`,
    `menuitem`/`separator`, trampa de foco, flechas/Home/End, Escape/Tab,
    clic afuera y retorno de foco) con Jugar, Abrir carpeta, Favorita,
    Ajustes de la instancia, Duplicar, Exportar `.mrpack` y Eliminar (en
    peligro). Revalidación de instancia activa tras cada `await`
    (`02c-menu-instancia.js`); la estrella devuelve el foco a la tarjeta
    reordenada.
  - **Panel de descargas con Reintentar (5b)**: el pie (`#abrir-descargas`,
    `aria-expanded`, `aria-controls`) abre `#modal-descargas` con tareas
    activas en vivo y las últimas 16 en historial (`localStorage`
    `vespera.descargas.historial`, tope 16/24, sin payload de reintento: tras
    recargar no hay botones muertos). Todas las tareas (mods, Java, packs,
    recursos, shaders, cargador, actualizador) crean tarea `DL` y capturan la
    instancia explícita para reintentar; si el callback cancela o no arranca
    tarea nueva, el error se conserva. Estados `ok`/`error`/`cancelada`, foco
    preservado y trampa de foco (`02d-panel-descargas.js`).
  - **Paleta de comandos Ctrl+K y hoja de atajos `?` (5c)**: `#modal-paleta`
    con combobox accesible (`role="combobox"`, `aria-activedescendant`,
    listbox con `option`/`aria-selected`, flechas/Enter/Escape), acciones
    reales (Ir, Acciones, Ajustes, Instancias), tope 80 con total y pista
    para refinar; `#modal-atajos` con la hoja de teclas (Ctrl+K, `?`, Esc,
    Enter en Inicio, flechas, F10). Los atajos globales se procesan antes de
    las trampas de foco; foco validado al cerrar y al ejecutar comandos
    (`12c-paleta-atajos.js`).
  - **Badges de mods y barra de nueva versión (5d)**: badge en la entrada
    Mods de la barra lateral (oculto en 0, `99+` y etiqueta dinámica) y chip
    en el hero; revisión silenciosa con enfriamiento de 5 min por instancia,
    caché por instancia para no borrar el badge al cambiar y volver, debounce
    de 700 ms y botón manual siempre consulta. Barra fina `#barra-nueva-version`
    solo si la versión normalizada difiere y no se descartó
    (`vespera.actualizador.version-descartada`), con `body.con-barra-version`
    y offsets por interfaz; notas del actualizador recortadas a 200 líneas
    (`06g-badges.js`).
  - **Cobertura**: `pruebas/test_ux_menu_instancia.py`,
    `test_ux_descargas.py`, `test_ux_badges.py`, `test_ux_paleta.py`;
    `mock_ui.py` (`/api/mods/actualizaciones`, `/api/_mock/actualizaciones`,
    `/api/_mock/version`) y 6 capturas nuevas (`instancias-menu`,
    `descargas-panel`, `inicio-badges`, `barra-version`, `paleta-command`,
    `atajos-hoja`) en la regresión visual con axe.
- **Teléfono en la red local como pestaña propia**: Ajustes suma la pestaña
  "Teléfono" (orden Cuenta, Apariencia, Instancia, Teléfono, Avanzado), visible
  en modo guiado y experto; Avanzado sigue siendo solo para expertos. Reúne el
  estado honesto del servidor ("Solo en esta PC" en `127.0.0.1` con el paso a
  `python servidor.py --host 0.0.0.0` / `servidor-telefono.bat` /
  `servidor-telefono-https.bat`, o "Red local activa" con IP, puerto y cantidad
  de teléfonos), un error claro si falla `/api/telefono` ("Solo con la clave
  principal" ante 403), el aviso de HTTP en claro o certificado autofirmado,
  los pasos 01/02/03, el alta con nombre y la lista de teléfonos con fecha
  legible y acciones para renovar enlace o revocar acceso. El enlace con token
  se muestra una sola vez (campo de solo lectura, botón `#telefono-copiar` con
  confirmación accesible "Copiado" y respaldo por selección) junto a un QR
  local generado con `qrcode-svg` vendorizado (`ui/vendor/qrcode.min.js`, sin
  red), y se limpia de valor, caja y QR al cambiar de sección o cerrar Ajustes;
  nunca se guarda en `localStorage`/`sessionStorage`, toasts, consola ni
  atributos. El servidor envía `Referrer-Policy: no-referrer` y no registra la
  query en logs. Lógica en `ui/js/06d-telefono.js`, estilos `.telefono-*` en
  `ui/estilo.css`, mock en `pruebas/mock_ui.py`, captura visual
  `ajustes-telefono` y pruebas en `pruebas/test_ux_ajustes.py`,
  `pruebas/test_accesibilidad.py` y `pruebas/test_diseno.py`.
- **Cuatro interfaces intercambiables**: Ajustes › Apariencia suma el bloque
  "Interfaz" (visible en modo básico y experto, arriba de Fondo de pantalla)
  con radios nativos `name="ajuste-interfaz"` dentro de un `radiogroup`
  "Estilo de interfaz" y miniaturas CSS: **Vespera** (la vista clásica, por
  defecto), **Aurora** (navegación superior turquesa, superficies planas,
  Ajustes segmentados e Inicio como banda ancha), **Estación** (riel de 114 px
  con el nombre de cada acceso, densidad compacta, mono en títulos y Ajustes
  en lista lateral) y **Nocturna** (dock flotante centrado, barras a sangre,
  tarjetas de 24 px, títulos grandes y Ajustes en pestañas píldora). El mismo HTML cambia con
  `body[data-interfaz]` mediante variables de layout y tokens de color; el
  selector aplica al instante, autoguarda con debounce de 180 ms, token y
  reversión (`#ajuste-interfaz-estado`), y `POST /api/ajustes` persiste
  `interfaz` con lista blanca en `nucleo/instancias.py` (valores desconocidos o
  archivos viejos caen a `vespera`). Seis capturas visuales nuevas (inicio y
  Ajustes › Apariencia por variante, con recarga real en Nocturna), cobertura
  en `pruebas/test_ux_interfaces.py` y `pruebas/test_accesibilidad.py`. Lógica
  en `ui/js/06e-interfaces.js`.
- **Detalle de mods (Ola 4c)**: nuevo `GET /api/mods/detalle` (`instancia`, `slug`
  o `id`, `fuente=modrinth|curseforge`) que devuelve `{ok, detalle}` con id,
  slug, titulo, autor, resumen, descripcion (recortada a ~6000 caracteres y
  24 KB), icono, galeria (hasta 6 URLs), categorias, descargas, enlace, fuente e
  `instalado`. Valida el identificador como `instalar_modrinth` (<=120, sin
  `/ \ ? #` ni espacios) y la fuente; icono y galeria pasan por una allowlist
  propia de medios (`url_media_permitida`: solo https, puerto 443, sin
  credenciales, hosts `cdn.modrinth.com`/`media.forgecdn.net`/
  `mediafilez.forgecdn.net`) separada de `url_permitida` de descargas, y las
  respuestas de Modrinth/CurseForge tienen tope de lectura de 3 MB. CurseForge
  sin clave o con error responde 400 con `{ok: false, error}` y degrada la
  descripcion a texto vacio si no puede leerla. En la UI las tarjetas de
  busqueda muestran icono 36 px con monograma de respaldo, autor, descripcion
  en dos lineas, descargas formateadas y botones **Detalle** e **Instalar**
  independientes; el modal `#modal-mod` (`role="dialog"`, `aria-modal`,
  `aria-labelledby`, trampa de foco, Escape/clic afuera y retorno de foco al
  disparador, sin cerrar el drawer) pinta la descripcion con un parser
  markdown propio que arma nodos con `createElement`/`textContent` (enlaces
  solo http/https con `noopener noreferrer`), galeria lazy sin referrer,
  enlace externo e **Instalar** reutilizando `instalarMod`. Los mods instalados
  de Modrinth suman boton **Detalle**. Nueva captura visual `mods-detalle` con
  axe y pruebas en `pruebas/test_mods_detalle.py`; `test_diseno.py` controla
  que `ui/index.html` no tenga ids duplicados.
- **Orden y favoritas en Mis instancias**: la cabecera de Instancias suma el
  select `#instancias-orden` ("Recientes" por defecto, "Nombre" y "Versión")
  junto a Importar pack y + Nueva instancia, sobre las pestañas y sin
  depender del modo de interfaz. Cada tarjeta de Mis instancias (y de Inicio)
  pasa a ser un contenedor con botón principal y botón estrella hermano
  (`aria-label="Favorita"`, `aria-pressed` sincronizado, operables con
  Enter/Space, objetivo táctil de 36 px y `:focus-visible`); las favoritas van
  primero en los tres órdenes y alternarlas no cambia `S.activa` y devuelve el
  foco a la estrella. El orden se aplica solo a la copia filtrada de
  `pintarRail()` sin mutar `S.instancias` ni `S.filtro`. Favoritas, recientes
  (marcados al seleccionar y al lanzar Jugar) y orden se guardan en
  `localStorage` con claves `vespera.instancias.favoritas`,
  `vespera.instancias.recientes` y `vespera.instancias.orden` usando `i.id`
  como clave estable, con lectura defensiva y purga de ids ausentes. Nueva
  captura visual `instancias-favoritos` con pruebas de comportamiento y
  cobertura en `pruebas/test_ux_instancias.py` y
  `pruebas/test_accesibilidad.py`. Lógica en
  `ui/js/02b-instancias-preferencias.js`.
- **Instancias en dos pestanas**: la vista Instancias ya no mezcla la lista con
  el catalogo; arriba hay un `tablist` con "Mis instancias" (lista, filtro e
  importar pack) y "Catalogo de modpacks" (busqueda en Modrinth con filtros de
  version y cargador y pista inicial). Cambia con clic y con flechas/Home/End,
  mantiene `aria-selected`, `aria-controls` y el foco, y "Importar un modpack"
  desde Inicio siempre abre la pestana "Mis instancias".
- **Pestanas de Musica accesibles**: `#musica-tabs` es un `tablist` con
  `aria-selected`, `aria-controls`, roving tabindex y navegacion con
  flechas/Home/End (clic delegado); los paneles son `role="tabpanel"` con
  `aria-labelledby`.
- **Ajustes por secciones con autoguardado coherente**: `#vista-ajustes` deja
  de ser una columna larga y suma la barra `#ajustes-tabs` (`role="tablist"`,
  botones `role="tab"` con `aria-selected`/`aria-controls` y paneles
  `role="tabpanel"`) con cuatro secciones: **Cuenta** (cuenta y
  actualizaciones), **Apariencia** (interfaz y fondo de pantalla), **Instancia**
  (instancia activa completa) y **Avanzado** (teléfono en la red local, oculta
  en modo básico). Se muestra una sección a la vez, arranca en la primera
  disponible, recuerda la última elegida en `S.ajustesSeccion`, cae a Cuenta si
  Avanzado deja de estar disponible y responde a flechas izquierda/derecha,
  Inicio/Fin con foco visible. El select de modo de interfaz y el interruptor de
  cristal se autoguardan al cambiar (el cristal con debounce de 180 ms) con una
  pista discreta "Guardando…/Guardado" junto a cada control y sin toasts de
  éxito; se eliminan los botones redundantes `#ajuste-modo-guardar` y
  `#global-guardar` (el fondo oscuro sigue autoguardando y el botón Guardar de
  la instancia sigue explícito). La lógica vive en el módulo nuevo
  `ui/js/06c-ajustes-secciones.js`. Las capturas visuales activan la sección
  que corresponde a cada estado y suman `ajustes-apariencia`, que verifica
  autoguardado de cristal/modo y navegación por teclado; `ajustes-basico` sigue
  abriendo Ajustes con `mostrarDrawer("ajustes")`. Pruebas nuevas en
  `pruebas/test_ux_ajustes.py`.
- **Asistente "Crear y jugar" y foco accesible**: el asistente de primera vez
  ya no arranca con el paso de modo (queda en Ajustes); preselecciona la ultima
  release estable con chip "Recomendada" al entrar a version, enfoca el
  buscador y al terminar el boton principal dice "Crear y jugar" (cierra,
  selecciona la instancia y lanza Minecraft) con "Solo crear" al lado. El modal
  ahora atrapa Tab dentro de la caja, enfoca el primer control util al abrir,
  devuelve el foco al boton que lo abrio al cerrar, marca `aria-pressed` en las
  tarjetas de opcion y `aria-current="page"` en la barra lateral y
  `aria-current="step"` en el paso actual.
- **Avisos globales y UX de jugador**: los mensajes de exito/error ahora tambien
  aparecen como toasts (`#toasts`, `avisar()`) en cualquier vista y sobre el
  asistente, en vez de quedar ocultos en Inicio; errores persistentes con boton
  cerrar y exitos que se van solos. Las busquedas de mods, modpacks, recursos y
  shaders usan `.fila-herramienta` (una sola linea en escritorio). Inicio vacio
  muestra titular real, "Crear mi primera instancia" e "Importar un modpack", y
  oculta los accesos que no aplican; con instancia activa aparece "Seguir
  jugando" con hasta 4 mundos como tarjetas. En Mods, una instancia Vanilla
  muestra banner con "Crear instancia" y oculta el buscador (tambien se valida
  al buscar), estado vacio con boton para enfocar la busqueda y "Limpiar
  busqueda" cuando no hay resultados. La etiqueta del nombre de jugador en la
  barra superior dice "Jugador" para no confundirse con la cuenta Microsoft.
- **HTTPS autofirmado para el telefono (V18)**: `nucleo/tls.py` genera
  `datos/tls/vespera.crt` y `vespera.key` con el `openssl` de Git o del PATH y
  envuelve el socket del backend cuando se arranca con `--https`; el handshake
  TLS corre en el hilo de cada conexion (un cliente TCP mudo no bloquea al
  resto) y un par cert/clave invalido se regenera. Los enlaces de
  `/api/telefono*` y Ajustes pasan a `https://`, la cookie lleva `Secure` y
  `GET /api/telefono` informa `https` y el estado de TLS. Si `--https` no logra
  activar TLS, el backend no arranca en HTTP. El telefono (navegador) muestra
  una advertencia de certificado la primera vez; la app Android aun no acepta
  el autofirmado. `escritorio/servidor-telefono-https.bat` lanza el backend en
  red local con `--https` (la bat normal sigue en HTTP).
- **Actualizaciones de mods en lote (V20)**: `nucleo/modrinth.py` suma
  `actualizaciones_en_lote`, que hace un solo `POST /v2/version_files/update`
  con los SHA-512 de los jars actuales, el cargador y la version de Minecraft.
  `mods.buscar_actualizaciones` lo usa primero y solo cae a la consulta por mod
  si el lote falla o el hash no aparece; los mods fijados (pin) siguen aparte.
- **Selector y busqueda de shaders en Ajustes (V16)**: el bloque Shaders suma
  un selector con los packs instalados (`GET /api/shaders`) y boton **Usar
  pack** (`POST /api/shaders` con `pack`), mas una busqueda en Modrinth
  (`/api/recursos/buscar?tipo=shader`) e instalacion directa con hash
  verificado. El modulo nuevo `ui/js/06b-shaders-ui.js` concentra el selector,
  la busqueda y el estado de packs para no engordar `06-ajustes-fondo.js`.
  La regresion visual suma el estado `ajustes-shaders` con packs de ejemplo
  (`pruebas/mock_ui.py`) y reintenta una vez si Edge headless del runner corta
  conexiones locales con `net::ERR_*`.
- **CurseForge con clave API opcional (V8)**: nuevo `nucleo/curseforge.py`.
  La clave se toma de `VESPERA_CURSEFORGE_KEY`, `CURSEFORGE_API_KEY` o
  `datos/curseforge-key.txt` (se guarda o borra desde Ajustes > CurseForge);
  sin clave se avisa claro y no se hace ninguna peticion. Suma busqueda de mods
  filtrada por version de Minecraft y cargador (`GET /api/mods/buscar` con
  `fuente=curseforge`), instalacion en segundo plano con dependencias
  obligatorias/incluidas verificando SHA-1/MD5 y allowlist de CDN
  (`POST /api/mods/instalar` con `origen: "curseforge"`), selector de fuente en
  la vista Mods y descarga de los archivos de manifiestos de modpacks de
  CurseForge cuando hay clave (si no, se mantiene el rechazo con mensaje
  claro). Endpoints `GET|POST /api/curseforge/clave`; pruebas en
  `pruebas/test_curseforge.py`.
- **Compartir servidor local por LAN (V17)**: nuevo `nucleo/compartir.py`. La
  vista Servidor local suma **Compartir por LAN**: arma un manifiesto con los
  mods (activos y apagados) y `config/` del servidor, omitiendo archivos con
  pinta de credenciales, lo guarda bajo una clave aleatoria (solo se almacena
  su SHA-256) y entrega un codigo `VSP1-...` con id, IP, puerto y clave. Los
  mods que existen en Modrinth se comparten por URL de su CDN solo si el
  SHA-512 coincide con el jar local; el resto y los configs salen del backend
  anfitrion. **Unirse a un servidor por LAN** lee el manifiesto, crea una
  instancia con el mismo Minecraft/cargador, descarga cada archivo verificando
  SHA-512 (con fallback a LAN si el CDN falla), registra los mods y agrega el
  servidor a la lista; si algo falla, borra la instancia a medio crear.
  Endpoints `GET /api/compartir/manifiesto`, `GET /api/compartir/archivo`,
  `POST /api/servidores-locales/compartir` y
  `POST /api/servidores-locales/unirse`; pruebas en
  `pruebas/test_compartir.py`.
- **Servidor local con Quilt y respaldos del mundo (V10)**: `nucleo/servidor_local.py`
  acepta `cargador="quilt"`: baja el `quilt-installer` oficial a `datos/cache` y
  corre `install server <mc> <loader> --install-dir --download-server` con el
  Java de la instancia; deja `quilt-server-launch.jar` como lanzador. Suma
  respaldos del mundo (`respaldar_mundo`, `listar_respaldos`, `restaurar_mundo`)
  en `<servidor>/respaldos/mundo-AAAAMMDD-HHMMSS.zip`: si el servidor corre usa
  `save-off`/`save-all` y luego `save-on`, omite `session.lock`, poda a los 5
  ultimos y al restaurar exige servidor detenido, valida rutas del zip y
  reemplaza la carpeta del mundo de forma atomica. Endpoints
  `GET /api/servidores-locales/respaldos`,
  `POST /api/servidores-locales/respaldar` y
  `POST /api/servidores-locales/restaurar`; la vista Servidor local suma Quilt
  en el selector y la seccion **Respaldos del mundo** con boton de respaldar y
  restaurar por fila.
- **Telefono con clave rotable por dispositivo (V18)**: `nucleo/remoto.py` suma un
  registro de telefonos (`datos/telefonos.json`) con clave propia por dispositivo
  (`crear_dispositivo`, `listar_dispositivos`, `rotar_dispositivo`,
  `revocar_dispositivo`, `tokens_vigentes`, `rotar_token`, `modo_token`).
  El backend acepta cualquiera de las claves vigentes y las relee en cada
  peticion, asi que revocar o rotar corta el acceso al instante; `autorizado()`
  acepta una lista de claves y tolera texto no ASCII. Endpoints nuevos:
  `GET /api/telefono`, `POST /api/telefono/dispositivos`,
  `POST /api/telefono/dispositivos/rotar`,
  `POST /api/telefono/dispositivos/revocar` y
  `POST /api/telefono/principal/rotar`. Ajustes (modo experto) suma el bloque
  **Telefono en la red local** con estado, alta, rotacion, revocacion, enlace de
  un solo uso y aviso de red de confianza. La consola imprime el aviso al
  arrancar en red local.
- **Gestor de resource packs y shaders desde Modrinth (V16)**: `nucleo/recursos.py`
  lista los packs de `resourcepacks/` (zip o carpeta), los activa/desactiva en
  `options.txt` conservando el resto de opciones y limpia
  `incompatibleResourcePacks`; importa zips validando `pack.mcmeta`, rutas y
  tamano; busca e instala resource packs y shaders de Modrinth con SHA-512
  obligatorio (`modrinth.elegir_archivo_zip`, `shaders.instalar_modrinth`).
  Endpoints `GET /api/recursos`, `GET /api/recursos/buscar`,
  `POST /api/recursos/activar`, `POST /api/recursos/instalar` y
  `POST /api/shaders` con `pack` para elegir un shader ya instalado. Ajustes
  suma la seccion **Resource packs** con lista, interruptor y buscador.
- **Catalogo de modpacks en la UI (V14)**: `GET /api/modpacks/buscar` busca
  modpacks en Modrinth filtrando por version de Minecraft y cargador, y
  `POST /api/modpacks/instalar` descarga el `.mrpack` mas reciente compatible
  (con SHA-512 obligatorio y URL permitida), lo importa como instancia nueva y
  deja instalando el cargador en segundo plano. La vista Instancias suma un
  buscador de packs con filtros y boton **Instalar pack**; `modrinth.buscar`
  aplica el filtro de cargador tambien a modpacks y `versiones_para` acepta
  juego vacio.
- **Diagnostico de crashes en el registro (V9)**: `nucleo/crashes.py` analiza el
  texto de logs, crash-reports o `hs_err` (clean-room, sin red) y detecta OOM
  de heap/Metaspace, Java equivocado, dependencias faltantes de Fabric/Forge,
  mods duplicados, conflictos de Mixin `@Redirect`, modulos exportados dos
  veces, jars corruptos, fallos nativos de JVM con driver GPU, errores
  GLFW/OpenGL, disco lleno, puerto ocupado, clases faltantes y resolucion
  incompatible. `GET /api/log` agrega `diagnostico` y `causa`; la vista
  Registro muestra un recuadro con la causa probable y sugerencia, y el aviso
  de crash del juego intenta anotar la causa automaticamente.
- **Importacion `.mrpack` endurecida (V19)**: se exige `formatVersion: 1`,
  `game: "minecraft"`, una sola dependencia de cargador entre las conocidas
  (`forge`, `neoforge`, `fabric-loader`, `quilt-loader`) y version de
  Minecraft. Las capas se aplican en orden fijo `overrides/` y luego
  `client-overrides/` (el cliente pisa al base), se rechazan rutas repetidas
  que solo cambian mayusculas dentro de cada capa y en `files`, los archivos
  con `env.client: "optional"` se guardan como `.disabled` y los
  `env.client: "unsupported"` se omiten. El limite de descompresion se
  comparte entre capas.
- **Actualizaciones, pin y rollback de mods (V15)**: `mods.buscar_actualizaciones()`
  consulta Modrinth por cada mod instalado desde ahí y respeta los fijados;
  `mods.actualizar()` baja la última versión compatible (o una `version_id`),
  guarda una copia del jar anterior en `mods/.vespera-rollback` y anota hasta
  5 versiones en el historial del manifiesto; `mods.rollback()` vuelve a la
  anterior usando la copia local (verificando SHA-512) o el CDN si no está.
  `mods.fijar()` marca/desmarca el pin. Endpoints `GET /api/mods/actualizaciones`,
  `POST /api/mods/fijar`, `/api/mods/actualizar` y `/api/mods/rollback`.
  La pestaña Mods muestra botón **Buscar actualizaciones**, tarjetas de
  actualización y acciones **Fijar/Soltar**, **Actualizar** y **Volver**.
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

### Corregido

- **Accesibilidad WCAG con axe-core en la regresion visual**: el harness de
  capturas corre `axe-core` (tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`,
  `wcag22aa`) por cada estado y `test_visual.py` falla si hay violaciones; el CI
  instala `axe-core@4.14.1` antes de la visual. Corregidos los hallazgos:
  `#log-fuente` con `aria-label`, `.wizard-cuerpo` enfocable
  (`tabindex="0"`, `role="region"`), botones del reproductor con `aria-label`
  que incluye su texto visible (`Auto, autoplay`, `Fav, favorito`) y
  `aria-pressed` en favorito, y `.toast-cerrar` de 24x24 px con foco visible.
- **Nombres accesibles en controles**: el selector de presets JVM
  (`#ajuste-jvm-preset`) ahora tiene `aria-label="Preset de JVM"` y el boton
  lateral "Tu servidor" usa un `aria-label` que coincide con su texto visible
  (hallazgos `select-name` y `label-content-name-mismatch` de axe-core).

### Seguridad

- **Enlaces de teléfono sin fuga por Referer ni logs**: el servidor HTTP envía
  `Referrer-Policy: no-referrer` en todas las respuestas y deja de escribir la
  línea de peticiones en consola, porque `/?token=...` viaja en la query. El
  enlace de un solo uso solo vive en el DOM mientras está abierta la pestaña
  Teléfono y se borra al salir de la sección o cerrar Ajustes.
- **Revalidación y administración de claves del telefono**: el backend vuelve a
  comprobar la clave despues de leer el cuerpo del POST y dentro del cerrojo que
  serializa altas, rotaciones y revocaciones, cerrando la ventana de revocacion
  en vuelo. Las rutas `/api/telefono*` quedan reservadas a la clave principal
  (la de la PC y las fijas por `--token`/`VESPERA_TOKEN`); la clave de un
  telefono recibe 403 ahi. En modo red, una lista de claves vacia o un
  `token-telefono.txt` ilegible ahora deniega todo en vez de abrir la API.
- **Zips sin descompresion previa**: nuevo `nucleo/comprimir.py` valida primero
  los tamanos declarados con tope por entrada y total, y solo despues verifica
  el CRC leyendo en streaming; recursos, shaders y `.mrpack` ya no llaman a
  `ZipFile.testzip()` antes de aplicar el limite, evitando zip bombas que
  consumian RAM antes de rechazarse.
- **Validación de `Host` en la API local**: `remoto.host_permitido()` rechaza
  con 403 cualquier petición cuyo `Host` no sea de este equipo (loopback,
  nombre local o, con token en modo red, la IP o el nombre de la PC), en GET
  y POST, para cerrar la puerta a DNS rebinding. Si la cabecera `Host` es
  ajena no se atiende nada: ni estáticos, ni login por token, ni API.
- **Descargas de Modrinth/.mrpack**: `modrinth.url_permitida()` exige `https`,
  sin credenciales, puerto 443 y host de la allowlist de CDN (cdn.modrinth.com,
  github, raw.githubusercontent, objects.githubusercontent, forgecdn); cada
  redirección se revalida. Importar `.mrpack` exige `sha512` válido de 128
  hex por archivo, rechaza nombres de Windows reservados/ADS (`CON`, `a.txt:ads`)
  y rutas con punto o espacio final.
- **Argumentos JVM**: `jvm.args_seguros()`/`limpiar_args()` permiten solo
  `-Xmx/-Xms/-Xmn/-Xss`, `-XX:` de GC/memoria y `-D` inocuas; bloquean
  `-javaagent`, `-agentlib`, `-Xbootclasspath`, `-cp`, `-jar`, `@argfile`,
  `-XX:OnError`, `-XX:CompileCommand`, `-XX:VMOptionsFile`, `-XX:Flags` y
  `-Djava.library.path`/`java.home`/`java.rmi.server.codebase`, entre otros.
  Se aplica al ajustar, al lanzar instancias y al arrancar servidores locales.
- **CSRF por `Origin` exacto**: `_origen_valido()` exige mismo host y mismo
  puerto real del servidor (sin ruta/query), rechaza `Origin: null`, `https`,
  credenciales en la URL y `Sec-Fetch-Site` cruzado; ahora también se valida
  en los GET de `/api/`.
- **Exportar no filtra secretos**: ni el zip ni el `.mrpack` incluyen
  `config/api_keys.json`, `api_token.json`, `*.pem`, `*.env`, `*.key`,
  `*.p12`, `*.pfx`, carpetas `secrets/` ni archivos con `token`, `secret`,
  `password`, `credential`/`credencial` o `auth` en el nombre.
- **Respaldos**: solo se aceptan nombres `<id>-AAAAMMDD-HHMMSS[-n].zip` de
  la propia instancia (los respaldos de `mc-2` ya no se listan ni restauran
  en `mc`); la poda nunca borra el zip recién creado; restaurar conserva una
  copia extra para no eliminar el respaldo elegido.
- **`server.properties`**: se rechazan saltos de línea y controles en nombre
  y MOTD; `ajustar` valida booleanos y distancias por allowlist y el archivo
  se escribe escapando valores al estilo `java.util.Properties`.
- **Parada de servidores locales**: `detener(forzar=True)` y el timeout de
  parada matan el árbol de procesos completo (`taskkill /T /F` en Windows),
  sin dejar huérfanos los `java` lanzados por `run.bat`.
- **`.mrpack`**: los mods desactivados viajan como override `.jar.disabled`
  (no se reactivan al importar), `vespera-mods.json` no se incluye y el
  contador de overrides refleja las entradas reales del zip; sin
  `cargador_version` no se inventa una versión de loader.
- **Arranque de servidores locales**: el cerrojo cubre comprobación y
  `Popen` (sin doble arranque), el log se abre en modo append con rotación a
  partir de 2 MB y la consola lee solo los últimos 256 KB. Los botones
  Exportar se deshabilitan sin instancia activa.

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
