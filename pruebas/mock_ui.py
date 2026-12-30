"""Servidor HTTP de mentira para las capturas visuales.

Sirve la interfaz real (ui/) con respuestas deterministas, sin tocar datos del
launcher ni salir a internet. Solo se usa desde las pruebas de regresion visual.
"""

from __future__ import annotations

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent.parent
UI = RAIZ / "ui"
INTERFACES = ("vespera", "aurora", "estacion", "nocturna")
PALETAS = (
    "interfaz", "ambar", "rosa-hielo", "turquesa", "esmeralda", "brasa", "lavanda", "personalizada",
)
AJUSTES_BASE = {
    "jugador": "Vespera", "modo": "experto", "cuenta": "offline",
    "interfaz": "vespera", "paleta": "interfaz", "paleta_a": "#f06cb4", "paleta_b": "#a5e6ff",
    "ultima": "vespera", "oscurecer_fondo": 0, "cristal": True,
}

INSTANCIAS = [
    {
        "id": "vespera", "nombre": "Vespera", "version": "26.3", "mc": "26.3",
        "cargador": "vanilla", "cargador_version": "", "ram": 6144, "java": 25,
        "nota": "Instancia principal", "ancho": 1280, "alto": 720, "shaders": False,
        "destino": {"tipo": "menu", "valor": ""}, "graficos": "",
    },
    {
        "id": "aventura", "nombre": "Aventura con amigos", "version": "1.21.1", "mc": "1.21.1",
        "cargador": "fabric", "cargador_version": "0.16.9", "ram": 8192, "java": 21,
        "nota": "Survival", "ancho": 1280, "alto": 720, "shaders": True,
        "destino": {"tipo": "menu", "valor": ""}, "graficos": "gpu-0",
    },
    {
        "id": "creativo", "nombre": "Creativo", "version": "1.20.1", "mc": "1.20.1",
        "cargador": "forge", "cargador_version": "47.3.0", "ram": 4096, "java": 17,
        "nota": "Construir", "ancho": 1280, "alto": 720, "shaders": False,
        "destino": {"tipo": "menu", "valor": ""}, "graficos": "",
    },
]

MUNDOS = [
    {"nombre": "Mundo principal", "carpeta": "Mundo principal", "version": "26.3",
     "peso_mb": 148, "jugado": "hoy", "modo": "survival", "roto": False},
    {"nombre": "Islas de prueba", "carpeta": "Islas de prueba", "version": "26.3",
     "peso_mb": 32, "jugado": "ayer", "modo": "creativo", "roto": False},
    {"nombre": "Mundo viejo", "carpeta": "Mundo viejo", "version": "1.20.1",
     "peso_mb": 611, "jugado": "hace 2 meses", "modo": "survival", "roto": True},
]

SERVIDORES = [
    {"nombre": "DiosesMC", "ip": "mc.diosesmc.net"},
    {"nombre": "Amigos", "ip": "192.168.0.42:25565"},
]

SERVIDORES_LOCALES = [
    {
        "id": "mi-mundo", "nombre": "Mi mundo con amigos", "mc": "1.21.1", "cargador": "fabric",
        "cargador_version": "0.16.9", "ram": 4096, "puerto": 25565, "online_mode": False,
        "difficulty": "normal", "max_jugadores": 8, "jvm_args": "-XX:+UseG1GC",
        "instalado": True, "estado": "corriendo", "error": "", "texto_estado": "",
        "direccion": "127.0.0.1:25565",
        "jugadores": {"online": 2, "max": 8, "nombres": ["Vespera", "Laguna"]},
    },
    {
        "id": "forja", "nombre": "Forja creativa", "mc": "1.20.1", "cargador": "forge",
        "cargador_version": "47.3.0", "ram": 6144, "puerto": 25566, "online_mode": True,
        "difficulty": "hard", "max_jugadores": 12, "jvm_args": "",
        "instalado": True, "estado": "detenido", "error": "", "texto_estado": "",
        "direccion": "127.0.0.1:25566",
        "jugadores": {"online": 0, "max": 0, "nombres": []},
    },
]

LOG_SERVIDOR = [
    "[22:14:01] [Server thread/INFO]: Starting minecraft server version 1.21.1",
    "[22:14:02] [Server thread/INFO]: Loading properties",
    "[22:14:03] [Server thread/INFO]: Default game type: SURVIVAL",
    "[22:14:04] [Server thread/INFO]: Starting Minecraft server on *:25565",
    "[22:14:06] [Server thread/INFO]: Preparing level \"world\"",
    "[22:14:09] [Server thread/INFO]: Done (5.104s)! For help, type \"help\"",
    "[22:14:31] [Server thread/INFO]: Vespera joined the game",
    "[22:15:02] [Server thread/INFO]: Laguna joined the game",
]

MODS = [
    {"titulo": "Sodium", "archivo": "sodium-fabric-0.6.13.jar", "version": "0.6.13", "activo": True,
     "origen": "modrinth", "id": "AANobbMI", "slug": "sodium"},
    {"titulo": "Iris Shaders", "archivo": "iris-fabric-1.8.8.jar", "version": "1.8.8", "activo": False},
]

ICONO_MOCK = "https://cdn.modrinth.com/data/lithium/icon.png"
GALERIA_MOCK = [
    "https://cdn.modrinth.com/data/lithium/gallery/1.png",
    "https://cdn.modrinth.com/data/lithium/gallery/2.png",
]

MODS_BUSCAR = [
    {"slug": "lithium", "id": "gvQqBUqZ", "titulo": "Lithium", "autor": "CaffeineMC", "descargas": 92000000,
     "origen": "modrinth", "icono": ICONO_MOCK,
     "descripcion": "Optimiza la logica del juego sin cambiar su comportamiento."},
    {"slug": "ferrite-core", "id": "uXXizFIs", "titulo": "FerriteCore", "autor": "malte0811", "descargas": 41000000,
     "origen": "modrinth", "icono": "",
     "descripcion": "Reduce el uso de memoria de la instancia."},
]

# Cuerpo markdown con HTML/script suelto para probar que se muestra como texto.
DESCRIPCION_MOCK = (
    "# Lithium\n\n"
    "**Optimizacion** para el servidor integrado y el cliente. "
    "Mirá la [documentacion oficial](https://example.com/lithium) o el enlace roto "
    "[peligro](javascript:alert(1)).\n\n"
    "<script>window.__xssMod = 1;</script>\n"
    "<img src=x onerror=\"window.__xssMod = 2\">\n\n"
    "## Cambios\n\n"
    "- Logica de *entidades* mas rapida\n"
    "- Menos uso de `tick` en el mundo\n\n"
    "```js\nconsole.log('hola');\n```\n\n"
    "> Nota: requiere Fabric API.\n"
)


def detalle_mod(slug: str) -> dict | None:
    base = next((m for m in MODS_BUSCAR if m["slug"] == slug), None)
    if slug == "sodium":
        base = {"slug": "sodium", "id": "AANobbMI", "titulo": "Sodium", "autor": "CaffeineMC",
                "descargas": 148000000, "origen": "modrinth", "icono": ICONO_MOCK,
                "descripcion": "Renderizado mas rapido para Fabric."}
    if not base:
        return None
    return {
        "id": base["id"], "slug": base["slug"], "titulo": base["titulo"],
        "autor": base["autor"], "resumen": base["descripcion"],
        "descripcion": DESCRIPCION_MOCK, "icono": base["icono"],
        "galeria": GALERIA_MOCK, "categorias": ["optimization", "fabric", "utility"],
        "descargas": base["descargas"],
        "enlace": f"https://modrinth.com/mod/{base['slug']}",
        "fuente": "modrinth", "instalado": slug == "sodium",
    }

LOGLINEAS = [
    "[22:10:01] [main/INFO] [Vespera]: cargando instancia Vespera 26.3",
    "[22:10:02] [main/INFO] [Vespera]: Java 25 detectado en C:/Program Files/Eclipse Adoptium",
    "[22:10:03] [main/WARN] [Minecraft]: libreria legacy encontrada, usando compatibilidad",
    "[22:10:04] [Render thread/INFO] [Minecraft]: OpenGL 4.6 listo, GPU dedicada",
    "[22:10:05] [Render thread/INFO] [Minecraft]: cargando 0 mods",
    "[22:10:06] [main/ERROR] [Vespera]: ejemplo de linea de error para revisar el estilo del registro",
    "[22:10:07] [main/INFO] [Minecraft]: mundo listo, esperando al jugador",
]

CANCIONES = [
    {"id": "demo1", "titulo": "Brasas de medianoche", "canal": "Vespera Sessions", "duracion": 213, "miniatura": ""},
    {"id": "demo2", "titulo": "Cristal y polvo", "canal": "Aurora Boreal", "duracion": 187, "miniatura": ""},
    {"id": "demo3", "titulo": "Un titulo bastante largo para probar como se corta en la lista", "canal": "Colectivo Norte", "duracion": 264, "miniatura": ""},
]

VERSIONES = [
    {"id": "26.3", "fecha": "2026-12-01", "java": 25},
    {"id": "1.21.11", "fecha": "2026-10-12", "java": 21},
    {"id": "1.21.1", "fecha": "2024-08-08", "java": 21},
    {"id": "1.20.1", "fecha": "2023-06-12", "java": 17},
]


class MockHandler(BaseHTTPRequestHandler):
    server_version = "VesperaMock/1.0"
    telefono_modo = "red"
    telefonos = []
    actualizaciones_activas = False
    version_nueva = False

    def _actualizacion_mock(self):
        if self.version_nueva:
            return {
                "disponible": True, "comprobado": True, "actual": "0.2.0",
                "ultima": "0.3.0", "tag": "v0.3.0", "nombre": "Vespera 0.3.0",
                "publicado": "2026-12-29T12:00:00Z",
                "notas": "## Novedades\n\n- Paleta de comandos con Ctrl+K.\n- Panel de descargas con reintento.\n- Badges de actualizaciones de mods.",
                "pagina": "https://github.com/31cxreyes/Vespera/releases/tag/v0.3.0",
                "instalador": {
                    "nombre": "Vespera_0.3.0_x64-setup.exe",
                    "url": "https://example.invalid/Vespera_0.3.0_x64-setup.exe",
                    "tamano": 13900000,
                    "sha256": "b" * 64,
                },
                "verificable": True,
            }
        return {
            "disponible": True, "comprobado": True, "actual": "0.2.0",
            "ultima": "0.2.0", "tag": "v0.2.0", "nombre": "Vespera 0.2.0",
            "publicado": "2026-12-26T12:00:00Z",
            "notas": "## Novedades\n\n- Actualizador integrado con verificacion SHA-256.\n- Mejoras del asistente y del reproductor.\n- Correccion de estilos en el registro.",
            "pagina": "https://github.com/31cxreyes/Vespera/releases/tag/v0.2.0",
            "instalador": {
                "nombre": "Vespera_0.2.0_x64-setup.exe",
                "url": "https://example.invalid/Vespera_0.2.0_x64-setup.exe",
                "tamano": 13000000,
                "sha256": "a" * 64,
            },
            "verificable": True,
        }

    def _telefono_respuesta(self, modo=None):
        modo = (modo or self.telefono_modo or "red").strip().lower()
        aviso_http = ("Aviso: el telefono solo debe usarse en una red local de confianza; "
                      "sin HTTPS el enlace con la clave viaja en claro.")
        aviso_https = ("Aviso: HTTPS autofirmado activo; el telefono mostrara una advertencia de "
                       "certificado la primera vez y la red local debe ser de confianza.")
        if modo == "403":
            return {"ok": False, "motivo": "solo la PC puede administrar telefonos"}, 403
        if modo == "error":
            return {"ok": False, "motivo": "fallo simulado del servidor"}, 500
        if modo == "local":
            return {
                "ok": True, "modo_red": False, "auto": True, "ip": "", "puerto": 8765,
                "dispositivos": [], "aviso": aviso_http, "https": False, "tls": {},
            }, 200
        https = modo == "https"
        return {
            "ok": True, "modo_red": True, "auto": True, "ip": "192.168.0.42",
            "puerto": 8765, "dispositivos": [dict(d) for d in self.telefonos],
            "aviso": aviso_https if https else aviso_http,
            "https": https, "tls": {},
        }, 200

    def log_message(self, formato, *args):  # silencio en pruebas
        return

    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _ajustes(self):
        with self.server.ajustes_lock:
            return dict(self.server.ajustes)

    def _guardar_ajustes(self, ajustes):
        with self.server.ajustes_lock:
            self.server.ajustes = dict(ajustes)

    def _archivo(self, ruta: Path):
        if not ruta.is_file():
            self.send_error(404)
            return
        tipo = mimetypes.guess_type(str(ruta))[0] or "application/octet-stream"
        if ruta.suffix == ".ttf":
            tipo = "font/ttf"
        datos = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        url = urlparse(self.path)
        ruta = url.path
        q = parse_qs(url.query)

        if ruta in ("/", "/index.html"):
            return self._archivo(UI / "index.html")
        if ruta == "/estilo.css":
            return self._archivo(UI / "estilo.css")
        if ruta.startswith("/js/") and ruta.endswith(".js") and "/" not in ruta[4:]:
            return self._archivo(UI / "js" / ruta[4:])
        if ruta.startswith("/vendor/") and ruta.endswith(".js"):
            resto = ruta[len("/vendor/"):]
            if "/" not in resto and ".." not in resto:
                return self._archivo(UI / "vendor" / resto)
        if ruta == "/favicon.png":
            return self._archivo(UI / "favicon.png")
        if ruta == "/logo.svg":
            return self._archivo(UI / "logo.svg")
        if ruta.startswith("/fuentes/"):
            return self._archivo(UI / "fuentes" / ruta.split("/", 2)[2])

        if ruta == "/api/inicio":
            return self._json({
                "ajustes": self._ajustes(),
                "instancias": INSTANCIAS,
                "java": [
                    {"mayor": 25, "origen": "sistema", "ruta": "C:/Java/25"},
                    {"mayor": 21, "origen": "sistema", "ruta": "C:/Java/21"},
                ],
                "cuenta": {"estado": "fuera", "configurada": True},
                "fondo": None,
                "configurado": True,
                "dev": False,
            })
        if ruta == "/api/estado":
            return self._json({"fases": {}, "proceso": {}})
        if ruta == "/api/mundos":
            return self._json({"mundos": MUNDOS})
        if ruta == "/api/servidores":
            return self._json({"servidores": SERVIDORES})
        if ruta == "/api/servidor":
            return self._json({"online": True, "ms": 42, "jugadores": 3, "maximo": 20})
        if ruta == "/api/servidor/modo":
            return self._json({"modo": "libre"})
        if ruta == "/api/servidor/nombre-libre":
            return self._json({"nombre": "Vespera"})
        if ruta == "/api/mods":
            return self._json({"ok": True, "mods": MODS, "mc": "26.3", "cargador": "fabric", "fase": {}})
        if ruta == "/api/mods/buscar":
            return self._json({"resultados": MODS_BUSCAR})
        if ruta == "/api/mods/actualizaciones":
            if not self.actualizaciones_activas:
                return self._json({"ok": True, "actualizaciones": [], "fijados": []})
            return self._json({
                "ok": True,
                "actualizaciones": [
                    {"archivo": "sodium-fabric-0.6.13.jar", "titulo": "Sodium",
                     "version_actual": "0.6.13", "version_nueva": "0.6.14",
                     "archivo_nuevo": "sodium-fabric-0.6.14.jar", "slug": "sodium"},
                    {"archivo": "iris-fabric-1.8.8.jar", "titulo": "Iris Shaders",
                     "version_actual": "1.8.8", "version_nueva": "1.9.0",
                     "archivo_nuevo": "iris-fabric-1.9.0.jar", "slug": "iris"},
                ],
                "fijados": [],
            })
        if ruta == "/api/mods/detalle":
            slug = (q.get("slug") or q.get("id") or [""])[0]
            fuente = (q.get("fuente") or ["modrinth"])[0]
            ficha = detalle_mod(slug) if fuente == "modrinth" else None
            if not ficha:
                return self._json({"ok": False, "error": "mod no encontrado", "motivo": "mod no encontrado"}, 404)
            return self._json({"ok": True, "detalle": ficha})
        if ruta == "/api/shaders":
            return self._json({
                "ok": True, "activo": True, "pack": "ComplementaryReimagined_r5.5.1.zip",
                "instalado": "ComplementaryReimagined_r5.5.1.zip",
                "disponibles": ["ComplementaryReimagined_r5.5.1.zip", "BSL_v8.4.zip"],
                "titulo": "Complementary Reimagined", "motor": "iris",
                "resumen": "ComplementaryReimagined_r5.5.1.zip",
                "requisito": {"ok": True, "texto": "Iris + Fabric listo", "motor": "iris"},
            })
        if ruta == "/api/recursos":
            return self._json({
                "ok": True,
                "packs": [
                    {"archivo": "FreshAnimations_v1.9.zip", "nombre": "Fresh Animations",
                     "tipo": "resourcepack", "activo": True, "tamano": 14680064},
                    {"archivo": "StayTrue1.21.zip", "nombre": "Stay True",
                     "tipo": "resourcepack", "activo": False, "tamano": 4194304},
                ],
                "activos": ["FreshAnimations_v1.9.zip"],
            })
        if ruta == "/api/recursos/buscar":
            return self._json({"ok": True, "resultados": [
                {"slug": "fresh-animations", "title": "Fresh Animations",
                 "description": "Animaciones suaves para mobs", "downloads": 1200000,
                 "icon_url": ""},
            ]})
        if ruta == "/api/log":
            return self._json({"ok": True, "lineas": LOGLINEAS, "resumen": "juego · 7 lineas"})
        if ruta == "/api/musica/listas":
            return self._json({
                "ok": True,
                "favoritos": CANCIONES[:2],
                "listas": [
                    {"nombre": "Para lluvia", "canciones": CANCIONES[:2]},
                    {"nombre": "Focus", "canciones": CANCIONES[1:3]},
                ],
            })
        if ruta == "/api/musica/buscar":
            return self._json({"ok": True, "canciones": CANCIONES})
        if ruta == "/api/gpu":
            return self._json({
                "ok": True, "preferido": "gpu-0",
                "gpus": [{"id": "gpu-0", "nombre": "NVIDIA GeForce RTX 4070", "vram_gb": 12, "tipo": "dedicada"}],
                "resumen": "1 gráfica dedicada detectada",
            })
        if ruta == "/api/versiones":
            return self._json({"versiones": VERSIONES})
        if ruta == "/api/cargadores":
            return self._json({"cargadores": [
                {"id": "vanilla", "nombre": "Vanilla", "versiones": ["1.21.1"], "recomendada": "1.21.1"},
                {"id": "fabric", "nombre": "Fabric", "versiones": ["0.16.9", "0.16.8"], "recomendada": "0.16.9"},
                {"id": "forge", "nombre": "Forge", "versiones": ["47.3.0"], "recomendada": "47.3.0"},
                {"id": "neoforge", "nombre": "NeoForge", "versiones": [], "recomendada": ""},
            ]})
        if ruta == "/api/jvm/presets":
            return self._json({"mc": "1.21.1", "presets": [
                {"id": "equilibrado", "nombre": "Equilibrado (G1GC)", "texto": "-XX:+UseG1GC -XX:MaxGCPauseMillis=200",
                 "descripcion": "Colector G1 afinado para Minecraft.", "recomendado": True},
                {"id": "zgc", "nombre": "Pausas minimas (ZGC)", "texto": "-XX:+UseZGC",
                 "descripcion": "ZGC de Java 21+.", "recomendado": False},
            ]})
        if ruta == "/api/instancias/respaldos":
            return self._json({"ok": True, "id": (q.get("id") or ["vespera"])[0], "respaldos": [
                {"nombre": "vespera-20261228-120000.zip", "bytes": 2097152, "mb": 2.0, "fecha": "2026-12-28 12:00:00"},
                {"nombre": "vespera-20261227-183000.zip", "bytes": 1887436, "mb": 1.8, "fecha": "2026-12-27 18:30:00"},
            ]})
        if ruta == "/api/servidores-locales":
            return self._json({"ok": True, "servidores": SERVIDORES_LOCALES})
        if ruta == "/api/servidores-locales/log":
            return self._json({"ok": True, "log": "\n".join(LOG_SERVIDOR),
                               "estado": SERVIDORES_LOCALES[0]})
        if ruta == "/api/servidores-locales/propiedades":
            return self._json({"ok": True, "propiedades": {
                "motd": "Mi mundo con amigos", "server-port": "25565", "online-mode": "false",
                "difficulty": "normal", "max-players": "8", "pvp": "true", "view-distance": "10",
            }})
        if ruta == "/api/java":
            return self._json({"java": [{"mayor": 25, "origen": "sistema", "ruta": "C:/Java/25"}]})
        if ruta == "/api/cuenta":
            return self._json({"estado": "fuera", "configurada": True})
        if ruta == "/api/fondo/archivo":
            self.send_error(404)
            return
        if ruta == "/api/spotify/resolver":
            return self._json({"ok": False, "motivo": "sin conexion en modo de prueba"})
        if ruta == "/api/ram-recomendada":
            mc = (q.get("mc") or [""])[0]
            cargador = (q.get("cargador") or ["vanilla"])[0]
            base = 2048 if mc.startswith("1.8") else 4096
            extra = 2048 if cargador in ("forge", "neoforge") else (1024 if cargador in ("fabric", "quilt") else 0)
            mb = base + extra
            return self._json({
                "ok": True, "mc": mc, "cargador": cargador, "mb": mb,
                "texto": f"{mb / 1024:.1f} GB", "etiqueta": f"{cargador} {mc}".strip(),
                "detalle": f"base de Minecraft {mc or 'reciente'}",
            })
        if ruta == "/api/_mock/telefono":
            modo = (q.get("modo") or ["red"])[0]
            MockHandler.telefono_modo = modo
            return self._json({"ok": True, "modo": modo})
        if ruta == "/api/_mock/actualizaciones":
            activas = (q.get("activas") or ["0"])[0] == "1"
            MockHandler.actualizaciones_activas = activas
            return self._json({"ok": True, "activas": activas})
        if ruta == "/api/_mock/version":
            nueva = (q.get("nueva") or ["0"])[0] == "1"
            MockHandler.version_nueva = nueva
            return self._json({"ok": True, "nueva": nueva})
        if ruta == "/api/telefono":
            modo = (q.get("modo") or [None])[0]
            datos, codigo = self._telefono_respuesta(modo)
            return self._json(datos, codigo)
        if ruta == "/api/actualizacion":
            return self._json(self._actualizacion_mock())
        return self._json({"ok": True})

    def do_POST(self):
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = {}
        if largo:
            crudo = self.rfile.read(largo)
            try:
                cuerpo = json.loads(crudo.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                cuerpo = {}
        ruta = urlparse(self.path).path
        if ruta == "/api/ajustes":
            ajustes = self._ajustes()
            if isinstance(cuerpo, dict):
                if "modo" in cuerpo:
                    ajustes["modo"] = "experto" if cuerpo["modo"] == "experto" else "guiado"
                if "interfaz" in cuerpo and str(cuerpo["interfaz"]) in INTERFACES:
                    ajustes["interfaz"] = str(cuerpo["interfaz"])
                if "paleta" in cuerpo and str(cuerpo["paleta"]) in PALETAS:
                    ajustes["paleta"] = str(cuerpo["paleta"])
                for clave in ("paleta_a", "paleta_b"):
                    color = str(cuerpo.get(clave) or "").strip().lower()
                    if len(color) == 7 and color.startswith("#") and all(c in "0123456789abcdef" for c in color[1:]):
                        ajustes[clave] = color
                if "cristal" in cuerpo:
                    ajustes["cristal"] = bool(cuerpo["cristal"])
                if "oscurecer_fondo" in cuerpo:
                    ajustes["oscurecer_fondo"] = cuerpo["oscurecer_fondo"]
                if "jugador" in cuerpo:
                    ajustes["jugador"] = str(cuerpo["jugador"])
                if "configurado" in cuerpo:
                    ajustes["configurado"] = bool(cuerpo["configurado"])
            self._guardar_ajustes(ajustes)
            return self._json({"ok": True, "ajustes": self._ajustes()})
        if ruta == "/api/musica/listas":
            return self._json({"ok": True, "favoritos": CANCIONES[:2], "listas": []})
        if ruta == "/api/instancias/respaldo":
            return self._json({
                "ok": True, "archivo": "respaldos/instancias/vespera-20261228-120000.zip",
                "nombre": "vespera-20261228-120000.zip", "bytes": 2097152, "archivos": 14,
                "mb": 2.0, "resumen": "vespera-20261228-120000.zip · 2.0 MB",
            })
        if ruta == "/api/instancias/restaurar":
            return self._json({
                "ok": True, "nombre": "vespera-20261228-120000.zip", "archivos": 14,
                "respaldos": [
                    {"nombre": "vespera-20261228-120500.zip", "bytes": 2097152, "mb": 2.0, "fecha": "2026-12-28 12:05:00"},
                    {"nombre": "vespera-20261228-120000.zip", "bytes": 2097152, "mb": 2.0, "fecha": "2026-12-28 12:00:00"},
                ],
            })
        if ruta == "/api/servidores-locales/crear":
            return self._json({"ok": True, "servidor": {**SERVIDORES_LOCALES[1], "id": "nuevo", "nombre": "Nuevo servidor"}})
        if ruta.startswith("/api/servidores-locales/"):
            return self._json({"ok": True, "servidor": SERVIDORES_LOCALES[1], "log": "\n".join(LOG_SERVIDOR)})
        if ruta.startswith("/api/telefono/"):
            if self.telefono_modo == "403":
                return self._json(
                    {"ok": False, "motivo": "solo la clave principal de la PC puede administrar telefonos"},
                    403,
                )
            if ruta == "/api/telefono/dispositivos":
                nombre = str(cuerpo.get("nombre") or "").strip()[:40] or "Telefono"
                ident = f"demo{len(self.telefonos) + 1:04d}"
                creado = "2026-12-29T12:00:00Z"
                self.telefonos.append({"id": ident, "nombre": nombre, "creado": creado})
                return self._json({"ok": True, "dispositivo": {
                    "id": ident, "nombre": nombre, "creado": creado,
                    "enlace": f"http://192.168.0.42:8765/?token=demo-{ident}",
                }})
            if ruta == "/api/telefono/dispositivos/rotar":
                ident = str(cuerpo.get("id") or "")
                buscado = next((d for d in self.telefonos if d["id"] == ident), None)
                if not buscado:
                    return self._json({"ok": False, "motivo": "telefono inexistente"}, 404)
                return self._json({"ok": True, "dispositivo": {
                    **buscado,
                    "enlace": f"http://192.168.0.42:8765/?token=nuevo-{ident}",
                }})
            if ruta == "/api/telefono/dispositivos/revocar":
                ident = str(cuerpo.get("id") or "")
                antes = len(self.telefonos)
                MockHandler.telefonos = [d for d in self.telefonos if d["id"] != ident]
                return self._json({"ok": True, "revocado": len(self.telefonos) < antes})
            if ruta == "/api/telefono/principal/rotar":
                return self._json({"ok": True,
                                   "enlace": "http://192.168.0.42:8765/?token=principal-demo"})
            return self._json({"ok": False, "motivo": "ruta de telefono desconocida"}, 404)
        if ruta == "/api/actualizacion/descargar":
            if self.version_nueva:
                return self._json({
                    "ok": True, "archivo": "Vespera_0.3.0_x64-setup.exe",
                    "bytes": 13900000, "sha256": "b" * 64, "version": "0.3.0",
                })
            return self._json({
                "ok": True, "archivo": "Vespera_0.2.0_x64-setup.exe",
                "bytes": 13000000, "sha256": "a" * 64, "version": "0.2.0",
            })
        return self._json({"ok": True})


class ServidorMock(ThreadingHTTPServer):
    """Backlog amplio: en Windows, con el 5 por defecto, una rafaga de
    conexiones del navegador (varios fetch en paralelo durante Ajustes) recibe
    WSAECONNREFUSED y el harness la ve como net::ERR_CONNECTION_REFUSED."""

    daemon_threads = True
    request_queue_size = 128


def iniciar(host: str = "127.0.0.1", puerto: int = 0) -> tuple[ThreadingHTTPServer, str]:
    MockHandler.telefono_modo = "red"
    MockHandler.actualizaciones_activas = False
    MockHandler.version_nueva = False
    MockHandler.telefonos = [
        {"id": "a1b2c3d4", "nombre": "Pixel de Verse", "creado": "2026-12-20T18:30:00Z"},
        {"id": "e5f6a7b8", "nombre": "Moto de casa", "creado": "2026-12-27T09:15:00Z"},
    ]
    servidor = ServidorMock((host, puerto), MockHandler)
    servidor.ajustes = dict(AJUSTES_BASE)
    servidor.ajustes_lock = threading.Lock()
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    url = f"http://{host}:{servidor.server_address[1]}"
    return servidor, url


if __name__ == "__main__":
    import sys
    srv, direccion = iniciar(puerto=int(sys.argv[1]) if len(sys.argv) > 1 else 8811)
    print(direccion, flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
