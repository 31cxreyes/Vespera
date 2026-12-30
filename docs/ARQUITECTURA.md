# Arquitectura

## Capas

```
+-----------------------------------------------------------+
|  ui/  HTML + CSS + JS   (ventana Tauri / WebView2)        |
|  barra, lateral, inicio, vistas, asistente                 |
+---------------------------+-------------------------------+
                            | HTTP en 127.0.0.1
+---------------------------v-------------------------------+
|  servidor.py   API local y archivos estáticos de ui/      |
|  /api/inicio /versiones /java /estado /mundos /servidores |
|  /api/jugar /matar /instancias /ajustes /abrir            |
+---------------------------+-------------------------------+
                            |
+---------------------------v-------------------------------+
|  nucleo/                                                  |
|    mojang.py     versiones, descargas, argumentos, launch |
|    catalogo.py   manifiesto de Mojang y Java por versión   |
|    java.py       JVMs del equipo y descarga de Temurin     |
|    instancias.py instancias, ajustes, RAM recomendada y migración           |
|    mundos.py     listar, respaldar, duplicar, importar     |
|    respaldo.py   respaldo liviano de instancias (poda a 3, listar y restaurar) |
|    jvm.py        presets de argumentos JVM por version de Java |
|    servidor_local.py  crear/administrar servidores locales (Vanilla/Fabric/Forge/NeoForge) |
|    servidores.py servers.dat                              |
|    nbt.py        lector/escritor NBT                      |
|    estado.py     procesos vivos y Server List Ping         |
|    mods.py       mods de Modrinth por instancia            |
|    curseforge.py busqueda e instalacion de mods de CurseForge (clave opcional) |
|    compartir.py invitaciones LAN de servidor local (V17)   |
|    modpacks.py   importar .mrpack y zip                    |
|    exportar.py  exportar instancia a .zip o .mrpack        |
|    actualizador.py releases de GitHub, SHA-256 y descarga |
+-----------------------------------------------------------+
```

## Por qué WebView2 y no Tkinter

- El estilo se escribe en CSS: fondo, tipografía, animaciones, estados.
- Se puede cambiar el diseño sin tocar Python.
- WebView2 viene con Windows 11; no hay dependencia que instalar.
- `escritorio/` es la cáscara nativa en Tauri v2: abre la ventana, arranca
  `servidor.py` en un puerto libre de loopback y mata ese backend
  cuando la ventana se cierra. La UI se sigue sirviendo desde `ui/`.
  El launcher publicado no incluye el panel personal del dueño.

## Flujo de arranque

```
1. ui pide /api/inicio       -> ajustes, instancias, Java, últimas versiones
2. usuario elige instancia    -> /api/mundos y /api/servidores de esa carpeta
3. usuario pulsa Jugar        -> POST /api/jugar {instancia}
4. servidor llama al núcleo   -> instalar() si falta la versión
5. comprueba Java             -> si falta, fase "falta-java" y la UI ofrece bajarlo
6. nucleo arma el comando     -> JVM + mainClass + argumentos + quickPlay
7. subprocess.Popen           -> stdout/stderr a logs/arranque.log
8. /api/estado consulta el PID -> botón cambia a "Jugando · salir"
```

Los pasos 4–7 corren en un hilo aparte: la interfaz nunca se bloquea.

## Modo teléfono

La app Android es una cáscara Tauri con una pantalla de conexión propia
(`movil/index.html`): no ejecuta Minecraft, solo muestra la UI de `ui/` contra
el backend de la PC.

```
Teléfono (Tauri Android)
  movil/index.html  ->  comando Rust conectar(url)
        |  ventana.navigate(http://IP:8765/?token=...)
        v
servidor.py --host 0.0.0.0 --puerto 8765
  /?token=   -> Set-Cookie vespera_token (HttpOnly) + 302 a /
  /api/*     -> exige cookie, cabecera X-Vespera-Token o ?token=
        |
        v
   misma API y ui/ que usa la PC
```

- `nucleo/remoto.py`: genera/lee `datos/token-telefono.txt` (clave principal
  rotable en modo automático) y `datos/telefonos.json` (un teléfono por
  dispositivo con su propia clave). Valida cookie o cabecera con comparación de
  tiempo constante contra todas las claves vigentes, que se releen en cada
  petición: rotar o revocar un dispositivo corta su acceso al instante. Arma el
  enlace de consola y el aviso de red de confianza (sin HTTPS el enlace viaja en
  claro).
- `nucleo/tls.py`: HTTPS autofirmado opcional con `--https` o
  `--https` (solo linea de comandos; si no hay TLS valido no arranca en HTTP). Genera `datos/tls/vespera.crt` y `vespera.key` (RSA 2048,
  SAN `localhost`, `127.0.0.1`, nombre de la PC e IP local) con el `openssl` de
  Git o del PATH; si no hay openssl lo avisa y el backend sigue en HTTP. El
  socket de `ThreadingHTTPServer` se envuelve con TLS 1.2+ y los enlaces de
  `/api/telefono*` salen con `https://`. `GET /api/telefono` informa `https` y
  `tls.estado()` (disponible/listo).
- En loopback (`--host 127.0.0.1`, valor por defecto) no hay clave: el
  launcher de PC sigue igual.
- En red local (`--host 0.0.0.0`) la clave es obligatoria; el enlace con
  `?token=` deja la cookie y limpia la URL.
- Toda petición exige `Host` de este equipo: `remoto.host_permitido()` acepta
  loopback (`127.*`, `localhost`, `::1`) y, solo con token en modo red, la IP
  local o el nombre de la PC; cualquier otro `Host` recibe 403 en GET y POST
  (bloqueo de DNS rebinding).
- `ui/estilo.css` incluye un bloque `@media (max-width: 760px)`: rail como
  chips horizontales, una columna, sin hover y campos de 16 px.
- El APK debug permite HTTP en claro (`usesCleartextTraffic=true`); el proyecto
  Android se genera en `escritorio/gen/android/` (no versionado).
- Android 17+: `MainActivity.kt` pide `ACCESS_LOCAL_NETWORK` en tiempo de
  ejecución (declarado en el manifiesto); sin él la WebView da
  `ERR_LOCAL_NETWORK_PERMISSION_MISSING` al llamar a la IP de la PC. El parche
  reproducible vive en `escritorio/android/MainActivity.kt` + `parche.ps1`.
- `escritorio/.cargo/config.toml` compila el `.so` de `aarch64-linux-android`
  con `max-page-size=16384` para que Android 17 no marque incompatibilidad de
  16 KB. `compileSdk`/`targetSdk` quedan en 36 mientras el SDK local no tenga
  `android-37`.
- `remoto.ip_local()` ordena las IP del equipo (red doméstica antes que VPN)
  para que el enlace de consola apunte a la LAN real aunque WARP esté activo.

## Modelo de datos

```
datos/
  versions/<id>/          json + jar de cada versión instalada
  libraries/              dependencias por hash
  assets/                 recursos por hash
  java/temurin-<mayor>/   JRE bajados desde Adoptium
  instancias.json         ajustes + instancias
  instancias/<id>/juego/  .minecraft privado de esa instancia
      saves/              mundos
      mods/               mods (cuando se instalen)
      logs/               latest.log y arranque.log
  papelera/               instancias y mundos borrados
  respaldos/              .zip de mundos
    instancias/           respaldo liviano por instancia (mundo, config, options, servers)
  servidores-locales.json registro de servidores locales
  servidores-locales/     una carpeta por servidor local (server.jar, server.properties, mods, world, logs/vespera.log, respaldos/mundo-*.zip)
  compartidos/            invitaciones LAN: <id>.json con manifiesto y SHA-256 de la clave (no la clave)
  actualizaciones/        instaladores verificados por SHA-256
  cache/                  manifiesto, Java detectado, descargas temporales
  token-telefono.txt      clave principal de la red local (modo --host 0.0.0.0)
  telefonos.json          claves por telefono registrado (id, nombre, token, creado)
```

`instancias.json` guarda por instancia: nombre, versión, RAM, ancho, alto,
destino (`menu`, `mundo` o `servidor` con su valor), nota, `shaders`
(interruptor) y `graficos` (id de la placa elegida, vacío = automático). Si
existe el viejo `perfiles.json`, se migra una sola vez.

## Shaders

`nucleo/shaders.py` baja **Complementary Shaders - Reimagined** de Modrinth
para la version de la instancia y lo deja en `shaderpacks/`. El interruptor
escribe `config/iris.properties` y `config/oculus.properties`.

Combinaciones:

- Fabric o Quilt: Iris + Sodium
- Forge 1.20.1: Oculus + Embeddium
- NeoForge: Iris
- Vanilla: no carga shaders

- `shaderPack=<archivo>.zip` y `enableShaders=true` → activados.
- `shaderPack=` vacío → apagados, el pack queda en disco.

Se aplica al instante desde Ajustes (`POST /api/shaders`) y otra vez antes de
lanzar (`sincronizar`), por si el juego estaba abierto y reescribió la config
al cerrarse. Si la descarga falla, el juego arranca igual sin shaders.

## Gráficos

Windows elige la placa **por ejecutable**, no por juego, en:

```
HKCU\Software\Microsoft\DirectX\UserGpuPreferences
    <ruta de java.exe>  =  "GpuPreference=2;"   alto rendimiento (dedicada)
    <ruta de java.exe>  =  "GpuPreference=1;"   ahorro de energía (integrada)
```

`nucleo/gpu.py` lista las placas con `Win32_VideoController`, las clasifica en
`dedicada` / `integrada` / `otra` y escribe esa clave para `java.exe` y
`javaw.exe` del runtime de la instancia. El selector guarda el id en
`graficos`; vacío borra la clave y deja decidir a Windows.

Se aplica al elegir (`POST /api/gpu`) y otra vez antes de lanzar, porque el
runtime puede cambiar si la instancia cambia de versión. Sin privilegios de
administrador: es `HKCU`, del usuario.

La VRAM no sale de `AdapterRAM`: ese campo es un entero de 32 bits y una placa
de 6 GB informa 4095 MB. `_vram_registro()` lee
`HardwareInformation.qwMemorySize` (QWORD) de la clase de vídeo y lo empareja
por `DriverDesc`; si no está esa clave, cae al valor de WMI.

## Fondo de pantalla

Ajustes → **Fondo de pantalla** → *Elegir imagen o vídeo*. El selector es el de
Windows (`System.Windows.Forms.OpenFileDialog`, sin dependencias nuevas) y el
archivo se **copia** a `datos/fondos/`, así que se puede borrar o mover el
original. Un solo fondo a la vez: al elegir otro se borra el anterior.

Formatos: `png jpg jpeg webp gif bmp` como imagen; `mp4 webm` como vídeo.
Máximo 250 MB. El ajuste vive en `instancias.json` (`ajustes.fondo`) y guarda
solo el nombre dentro de la carpeta, nunca la ruta elegida; `fondo.ruta()`
rechaza cualquier nombre que intente salir de `datos/fondos/`.

| ruta | qué hace |
| --- | --- |
| `GET /api/fondo` | tipo, nombre y si el archivo sigue existiendo |
| `GET /api/fondo/archivo` | sirve el archivo, con `Range` para que el vídeo no se baje entero |
| `POST /api/fondo/elegir` | abre el selector, copia y guarda |
| `POST /api/fondo/quitar` | vuelve al fondo de fábrica |

En la interfaz, un vídeo se monta como `<video muted loop autoplay>` dentro de
`#fondo`; una imagen va como `background-image`. `body.fondo-propio` suaviza el
velo radial para que el fondo se note.

## Registro

La pestaña **Registro** lee la cola de tres archivos, sin abrirlos para
escritura y sin bloquearlos aunque el juego esté escribiendo:

| fuente | archivo |
| --- | --- |
| `juego` | `instancias/<id>/juego/logs/latest.log` |
| `arranque` | `instancias/<id>/juego/logs/arranque.log` (stdout del proceso) |

`nucleo/registro.py` se salta a los últimos 64 KB, descarta la primera línea
partida y devuelve como mucho 2000. La UI refresca cada 3 s mientras la pestaña
esté abierta y la casilla `auto` marcada; el filtro es local y colorea `WARN` y
`ERROR` sin interpretar nada.

El proceso del cliente se lanza con `CREATE_NO_WINDOW`: antes Java abría una
consola de Windows Terminal aparte porque es un ejecutable de consola.

## Panel personal

El launcher publicado no incluye ni arranca un panel de servidor, playit, VPN
ni herramientas de un mundo concreto. El dueño puede seguir usando un panel
aparte en su PC; esa pieza vive fuera de este programa.

## Actualizaciones

`nucleo/actualizador.py` lee `releases/latest` del repo publico
`31cxreyes/Vespera` y lo compara con `VERSION` (`0.2.0`), que `servidor.py`
importa de ahi. No hay servidor de versiones propio ni se inventa un GUID o
un canal.

```
Ajustes (ui/js/11-actualizador.js)
  GET /api/actualizacion?forzar=1  -> actualizador.consultar()
  POST /api/actualizacion/descargar -> actualizador.descargar_ultima()
        |
        v
  api.github.com/.../releases/latest
        |  tag_name, draft, prerelease, body, assets[].digest
        v
  datos/actualizaciones/<instalador>.part -> SHA-256 -> renombrar
```

- `/api/inicio` llama a `actualizador.estado_inicial()`: no sale a la red,
  solo devuelve una consulta cacheada vigente o `sin consultar`.
- La cache es de 300 s por `version actual | URL`; `forzar=1` la saltea.
- Solo se aceptan releases estables (no borrador ni prerelease) con una
  version numerica mayor. El instalador es el `.exe` con `vespera` y `setup`
  en el nombre, preferentemente `x64`.
- El SHA-256 sale del campo `digest` del asset (`sha256:...`). Si falta, la
  interfaz muestra la version nueva pero no ofrece descarga.
- La descarga exige HTTPS (o loopback en pruebas), corta a los 250 MB, escribe
  un `.part` y solo renombra si el hash coincide. Si el archivo ya existe con
  el mismo hash, lo reutiliza. Nunca ejecuta ni instala nada.
- `VESPERA_SIN_ACTUALIZACIONES=1` apaga todo; `VESPERA_ACTUALIZACIONES_URL`
  cambia el canal (solo HTTPS o loopback).
- La interfaz muestra estado, notas del release con formato markdown simple,
  enlace al release y error legible si no hay red, no hay releases o GitHub
  limita las consultas.

El sitio publico (`web/`) no depende de `servidor.py`: es HTML, CSS y JS
estaticos, publicados en <https://31cxreyes.github.io/Vespera/> por el
workflow `.github/workflows/paginas.yml` (GitHub Pages, artifact de `web/`).
`web/app.js` consulta la misma API de GitHub directamente desde el navegador
para mostrar version, archivo, peso, SHA-256 y notas, con enlaces de respaldo
a los releases.

El detalle de publicacion, firma Authenticode opcional, deploy del sitio y
sincronizacion de versiones esta en `docs/PUBLICAR.md`.

## Decisiones

- **Cero dependencias externas** en el motor: solo biblioteca estándar.
- **Idempotencia**: instalar dos veces no rompe nada; cada archivo se verifica
  por SHA-1 antes de darse por bueno.
- **Descarga paralela** con 8 hilos; 589 MB en 132 s medidos en este equipo.
- **Instancias aisladas**: cada una tiene su carpeta de juego. Un mundo roto no
  contamina a las demás.
- **Java por versión**: `catalogo.java_para()` traduce versión → Java mayor
  (8, 16, 17, 21, 25) y `java.elegir()` busca el exacto o uno más nuevo cuando
  el JSON lo permite.
- **NBT propio** para leer `level.dat` y `servers.dat` sin abrir el juego.
- **Descargas legales**: el repo nunca incluye jars ni assets; el launcher los
  pide a Mojang en el equipo del usuario.
- **Identidad offline** por ahora: UUID determinista. La build pública con
  OAuth de Microsoft irá aparte. El client id no se inventa: ver
  `docs/PUBLICAR.md`.
- **Datos del jugador** en `%APPDATA%\Vespera`, no junto al programa.
  Si hay una carpeta `datos/` vieja, se copia y se deja el original.

## API local

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/inicio` | ajustes, instancias (con Java), JVMs, últimas versiones y estado del actualizador |
| GET | `/api/actualizacion?forzar=1` | consulta el último release estable de GitHub |
| POST | `/api/actualizacion/descargar` | baja y verifica el instalador en `datos/actualizaciones/` |
| GET | `/api/versiones?tipo=&buscar=` | catálogo de Mojang filtrado |
| GET | `/api/java` | JVMs detectados (refresca) |
| GET | `/api/estado?instancia=` | fases y proceso de esa instancia |
| GET | `/api/mundos?instancia=` | mundos reales de la instancia |
| GET | `/api/shaders?instancia=` | pack instalado y si está activo |
| POST | `/api/shaders` | prende/apaga y baja el pack si falta |
| GET | `/api/gpu?instancia=` | placas detectadas, preferida y nivel actual |
| POST | `/api/gpu` | escribe la preferencia (`gpu` vacío = automático) |
| GET | `/api/log?instancia=&fuente=&lineas=` | cola del registro, solo lectura; incluye `diagnostico` y `causa` de `nucleo/crashes.py` |
| GET | `/api/servidores?instancia=` | servidores guardados |
| GET | `/api/servidor?host=&puerto=` | latido real |
| POST | `/api/jugar` | prepara y arranca en un hilo |
| POST | `/api/matar` | cierra el proceso de la instancia |
| POST | `/api/instancias/crear` | nueva instancia |
| POST | `/api/instancias/ajustar` | nombre, versión, RAM, destino |
| POST | `/api/instancias/borrar` | a papelera |
| GET | `/api/ram-recomendada?instancia=` | RAM sugerida por versi��n y cargador |
| GET | `/api/jvm/presets?mc=&instancia=` | presets de argumentos JVM |
| GET | `/api/instancias/respaldos?id=` | historial de respaldos livianos |
| POST | `/api/instancias/respaldo` | respaldo liviano en `datos/respaldos/instancias` |
| POST | `/api/instancias/restaurar` | restaura un respaldo (con copia previa) |
| GET | `/api/servidores-locales` | lista de servidores locales y su estado |
| GET | `/api/servidores-locales/log?id=&lineas=` | consola del servidor local |
| GET | `/api/servidores-locales/propiedades?id=` | `server.properties` leído |
| GET | `/api/servidores-locales/respaldos?id=` | respaldos del mundo del servidor local |
| POST | `/api/servidores-locales/respaldar` | zipea el mundo (pausa guardado si corre) y poda a 5 |
| POST | `/api/servidores-locales/restaurar` | reemplaza el mundo actual por un respaldo (servidor detenido) |
| POST | `/api/servidores-locales/crear` | crea carpeta, EULA y propiedades |
| POST | `/api/servidores-locales/ajustar` | guarda RAM, puerto, dificultad, etc. |
| POST | `/api/servidores-locales/{iniciar,detener,reiniciar,reinstalar}` | control del proceso |
| POST | `/api/servidores-locales/comando` | envía una línea a la consola |
| POST | `/api/servidores-locales/{borrar,abrir}` | papelera o abrir carpeta |
| GET | `/api/compartir/manifiesto?id=` | manifiesto LAN (cabecera `X-Vespera-Compartir`, sin sesión) |
| GET | `/api/compartir/archivo?id=&indice=` | archivo del manifiesto servido solo con la clave de la invitación |
| POST | `/api/servidores-locales/compartir` | arma manifiesto, guarda clave y devuelve código `VSP1-` |
| POST | `/api/servidores-locales/unirse` | lee invitación, crea instancia y sincroniza mods/configs con SHA-512 |
| POST | `/api/ajustes` | nombre de jugador, última instancia |
| POST | `/api/java/instalar` | baja un Temurin en segundo plano |
| POST | `/api/mundos/subir?instancia=` | importa un .zip como cuerpo crudo |
| POST | `/api/mundos/respaldar` | .zip en `datos/respaldos` |
| POST | `/api/mundos/duplicar` | copia el mundo |
| POST | `/api/mundos/borrar` | a papelera |
| POST | `/api/servidores/agregar` | escribe `servers.dat` |
| POST | `/api/servidores/borrar` | quita el servidor |
| POST | `/api/abrir` | abre carpeta de juego, mundos o mods |
| GET | `/api/mods?instancia=` | mods instalados |
| GET | `/api/mods/buscar?instancia=&q=&fuente=` | búsqueda Modrinth (por defecto) o CurseForge con clave |
| GET | `/api/mods/detalle?instancia=&slug=&fuente=` | ficha de un mod (descripción, icono, galería, enlace e `instalado`) con medios validados por allowlist https y error 400 claro si falla la red o falta la clave de CurseForge |
| GET | `/api/curseforge/clave` | estado de la clave de CurseForge (nunca la devuelve) |
| POST | `/api/curseforge/clave` | guarda o borra la clave de CurseForge |
| GET | `/api/mods/actualizaciones?instancia=` | compara los mods de Modrinth con la última versión en un solo POST a `/v2/version_files/update` (cae a consulta por mod si falla); separa los fijados (pin) |
| POST | `/api/mods/instalar` | instala un mod y dependencias (Modrinth o CurseForge con `origen`) |
| POST | `/api/mods/activar` | prende o apaga un jar |
| POST | `/api/mods/fijar` | fija o suelta un mod para que no se actualice |
| POST | `/api/mods/actualizar` | actualiza en segundo plano y guarda copia en `mods/.vespera-rollback` |
| POST | `/api/mods/rollback` | vuelve a la versión anterior (copia local con SHA-512 o CDN) |
| POST | `/api/mods/quitar` | borra un jar |
| GET | `/api/modpacks/buscar?q=&mc=&cargador=` | busca modpacks en Modrinth con filtros |
| POST | `/api/modpacks/importar` | crea instancia desde .mrpack o zip |
| POST | `/api/modpacks/instalar` | descarga e importa el .mrpack mas reciente compatible de un proyecto de Modrinth |
| GET | `/api/recursos?instancia=` | lista resource packs instalados y activos |
| GET | `/api/recursos/buscar?instancia=&tipo=&q=` | busca resource packs o shaders en Modrinth |
| POST | `/api/recursos/activar` | activa o desactiva un resource pack en `options.txt` |
| POST | `/api/recursos/instalar` | descarga e instala un resource pack o shader de Modrinth |
| POST | `/api/instancias/duplicar` | copia una instancia |
| POST | `/api/instancias/exportar` | zip de la instancia; con `formato: "mrpack"` genera un `.mrpack` valido |
| GET | `/api/telefono` | estado de la red local y telefonos registrados (sin claves) |
| POST | `/api/telefono/dispositivos` | registra un telefono y devuelve su clave y enlace una sola vez |
| POST | `/api/telefono/dispositivos/rotar` | genera clave nueva para un telefono; la anterior deja de valer |
| POST | `/api/telefono/dispositivos/revocar` | elimina un telefono y corta su cookie |
| POST | `/api/telefono/principal/rotar` | rota la clave principal automatica de `token-telefono.txt` |

Todo se sirve solo en `127.0.0.1`. Las rutas que abren carpetas se validan
contra `datos/` para que la interfaz no pueda pedir cualquier ruta del disco.
