"""Servidor local del launcher: API para la interfaz.

    python servidor.py              127.0.0.1:8765
    python servidor.py --puerto 9000
    python servidor.py --host 0.0.0.0   red local para el telefono (pide token)

En loopback no pide clave. Escucha solo en loopback salvo `--host`; la interfaz
no toca archivos por su cuenta: pide todo por aqui, y aqui se valida que cada
ruta caiga dentro de datos/.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import shutil
import ssl
import subprocess
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    _meipass = getattr(sys, "_MEIPASS", None)
    if _meipass:
        RAIZ = Path(_meipass)
sys.path.insert(0, str(RAIZ))

from nucleo import (
    actualizador,
    cargadores,
    catalogo,
    compartir,
    crashes,
    curseforge,
    desarrollo,
    estado,
    exportar,
    fondo,
    gpu,
    java,
    jvm,
    modpacks,
    modrinth,
    mods,
    mundos,
    musica,
    recursos,
    registro,
    remoto,
    respaldo,
    servidor_local,
    servidores,
    shaders,
    spotify,
    tls,
)
from nucleo.cuenta import Cuenta
from nucleo.estado import Procesos, latido, modalidad
from nucleo.instancias import Instancias, ram_recomendada
from nucleo.mojang import Version
from nucleo.rutas import preparar_datos, raiz_programa

RAIZ = raiz_programa()
UI = RAIZ / "ui"
DATOS = preparar_datos(RAIZ)
CUERPO_MAX = 4 * 1024 * 1024

instancias = Instancias(DATOS)
servidores_locales = servidor_local.ServidoresLocales(DATOS)
procesos = Procesos()
cuenta = Cuenta(DATOS)
fases: dict[str, dict] = {}
cerrojo = threading.Lock()
TOKEN: str | None = None
TOKENS: list[str] | None = None
TOKENS_AUTO = False
DEV = False
HTTPS = False
VERSION = actualizador.VERSION


# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------
def _fase(ident: str, texto: str, detalle: str = "", **extra) -> None:
    with cerrojo:
        fases[ident] = {"fase": texto, "detalle": detalle, **extra}


def _fase_actual(ident: str) -> dict | None:
    with cerrojo:
        actual = fases.get(ident)
        return dict(actual) if actual else None


def _reservar_fase(ident: str, estados_ocupado: tuple[str, ...],
                   nueva_fase: str, detalle: str = "") -> bool:
    """Reserva atomicamente una tarea de fondo para evitar dobles ejecuciones."""
    with cerrojo:
        actual = fases.get(ident)
        if actual and actual.get("fase") in estados_ocupado:
            return False
        fases[ident] = {"fase": nueva_fase, "detalle": detalle}
        return True


def _dentro_de_datos(ruta: Path) -> bool:
    try:
        objetivo = Path(ruta).resolve()
        base = DATOS.resolve()
    except OSError:
        return False
    return objetivo == base or base in objetivo.parents


def _mc_de(instancia: dict) -> str:
    """Version base de Minecraft de una instancia (sin el cargador)."""
    mc = str(instancia.get("mc") or "").strip()
    if mc:
        return mc
    encontrado = re.match(r"^(\d+\.\d+(?:\.\d+)?)", str(instancia.get("version") or ""))
    return encontrado.group(1) if encontrado else ""


def _java_mayor(instancia: dict) -> int:
    mc = _mc_de(instancia)
    return catalogo.java_para(mc) if mc else 21


def _con_java(instancia: dict) -> dict:
    """La instancia con el Java que pide su version, para no duplicar la tabla."""
    return {**instancia, "java": _java_mayor(instancia)}


def _java_de(ident: str) -> Path | None:
    """Ruta del java.exe que usaria esa instancia."""
    instancia = instancias.obtener(ident)
    elegido = java.elegir(DATOS, _java_mayor(instancia))
    return Path(elegido["ruta"]) if elegido else None


def _direccion(consulta: dict) -> str:
    """Lee 'direccion' o el par 'host'/'puerto' de la query."""
    direccion = (consulta.get("direccion") or [""])[0].strip()
    if direccion:
        return direccion
    host = (consulta.get("host") or [""])[0].strip()
    puerto = (consulta.get("puerto") or [""])[0].strip()
    if not host:
        raise ValueError("falta el servidor")
    return f"{host}:{puerto}" if puerto else host


def _entero(consulta: dict, nombre: str, defecto: int) -> int:
    try:
        return int((consulta.get(nombre) or [defecto])[0])
    except (TypeError, ValueError) as fallo:
        raise ValueError(f"{nombre} invalido") from fallo


def _abrir(ruta: Path) -> None:
    if not _dentro_de_datos(ruta):
        raise PermissionError("fuera de la carpeta de datos")
    destino = Path(ruta)
    if not destino.exists():
        raise FileNotFoundError(str(destino))
    if sys.platform == "win32":
        os.startfile(str(destino))
    else:
        subprocess.Popen(["xdg-open", str(destino)])


def _instalar_cargador_en_fondo(ident: str, mc: str, cargador: str,
                                cargador_version: str) -> None:
    clave = f"cargador-{ident}"

    def trabajo() -> None:
        try:
            def decir(etapa: str, detalle: str = "") -> None:
                texto = f"{etapa} {detalle}".strip()
                if texto:
                    _fase(clave, "instalando", texto)

            # Antes de tocar el cargador, copia liviana de mundos y configs.
            try:
                _fase(clave, "instalando", "respaldando mundos y configs")
                respaldo.respaldar(instancias.juego(ident), DATOS / "respaldos" / "instancias", ident)
            except Exception:  # noqa: BLE001
                traceback.print_exc()

            resultado = cargadores.instalar(DATOS, mc, cargador, cargador_version, decir=decir)
            _fase(clave, "listo", resultado.get("version", mc))
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

    _fase(clave, "instalando", "iniciando")
    threading.Thread(target=trabajo, daemon=True).start()


# --------------------------------------------------------------------------
# arranque del juego
# --------------------------------------------------------------------------
def _arrancar(ident: str) -> None:
    try:
        instancia = instancias.obtener(ident)
        version_pedida = instancia["version"]
        if not version_pedida:
            _fase(ident, "error", "la instancia no tiene version")
            return
        destino = instancia.get("destino") or {}
        tipo = destino.get("tipo", "menu")
        valor = str(destino.get("valor", ""))
        if tipo == "servidor" and valor:
            valor = servidores.normalizar(valor)
        _fase(ident, "preparando", version_pedida)

        mayor = _java_mayor(instancia)
        if java.elegir(DATOS, mayor) is None:
            _fase(ident, "falta-java", f"Java {mayor}")
            return

        try:
            version = Version.preparar(DATOS, version_pedida)
        except FileNotFoundError as fallo:
            _fase(ident, "error", f"falta instalar la version {version_pedida} ({fallo})")
            return

        falta_jar = not (version.carpeta / f"{version_pedida}.jar").exists()
        _fase(ident, "descargando", "primera vez" if falta_jar else "comprobando archivos")

        def aviso(etapa: str, cuantos: int) -> None:
            if etapa in ("librerias", "assets"):
                _fase(ident, "descargando", f"{etapa} {cuantos}")
            elif etapa == "nativos":
                _fase(ident, "descargando", "nativos")
            elif etapa == "listo":
                _fase(ident, "descargando", "verificando")

        # instalar es idempotente: si el jar ya estaba, igual baja lo que falte
        # y extrae los nativos de LWJGL que piden 1.12.2 y anteriores.
        version.instalar(aviso)

        _fase(ident, "arrancando", "")

        try:
            shaders.sincronizar(
                instancias.juego(ident), bool(instancia.get("shaders")),
                mc=_mc_de(instancia))
        except shaders.FalloShaders as fallo:
            # el juego arranca igual; solo queda sin shaders
            _fase(ident, "shaders", str(fallo))

        elegida = str(instancia.get("graficos") or "")
        if elegida:
            try:
                gpu.aplicar(version.ruta_java(), elegida)
            except gpu.FalloGpu as fallo:
                _fase(ident, "graficos", str(fallo))

        sesion = None
        if instancias.ajustes.get("cuenta") == "microsoft":
            sesion = cuenta.sesion()
            if sesion is None:
                _fase(ident, "falta-cuenta",
                      cuenta.motivo or "vuelve a entrar con Microsoft")
                return

        # La lista de servidores es del launcher: se copia a servers.dat justo
        # antes de abrir el juego y, si es Quick Play, se le pasa la ip exacta
        # que quedo guardada para que Minecraft no invente su entrada oculta.
        juego = instancias.juego(ident)
        try:
            if tipo == "servidor" and valor:
                valor = servidores.preparar_lanzamiento(juego, valor)
            else:
                servidores.sincronizar(juego)
        except OSError:
            pass

        extra_jvm = jvm.args_seguros(instancia.get("jvm_args"))
        proceso = version.lanzar(
            instancias.ajustes.get("jugador", "Jugador"),
            juego,
            int(instancia["ram"]),
            int(instancia.get("ancho", 1280)),
            int(instancia.get("alto", 720)),
            extra_jvm=extra_jvm or None,
            mundo=valor if tipo == "mundo" else None,
            servidor=valor if tipo == "servidor" else None,
            sesion=sesion,
        )
        procesos.guardar(ident, proceso)
        _fase(ident, "jugando", f"PID {proceso.pid}")
        threading.Thread(target=_al_cerrar_juego,
                         args=(proceso, juego, ident), daemon=True).start()
    except Exception as fallo:  # noqa: BLE001
        _fase(ident, "error", f"{type(fallo).__name__}: {fallo}")
        traceback.print_exc()
    finally:
        procesos.liberar(ident)


def _al_cerrar_juego(proceso: subprocess.Popen, juego: Path, ident: str) -> None:
    """Al salir el juego, devuelve servers.dat a la lista del launcher.

    Una partida abierta vuelca su lista en memoria aunque el launcher haya
    agregado servidores mientras tanto; aqui se repara en cuanto se cierra.
    Tambien limpia la fase para que la interfaz no siga diciendo "jugando".
    """
    codigo = None
    try:
        codigo = proceso.wait()
    except OSError:
        pass
    finally:
        procesos.liberar(ident)
        actual = _fase_actual(ident)
        if actual and actual.get("fase") in ("jugando", "arrancando"):
            if codigo not in (0, None):
                _fase(ident, "error",
                      f"el juego se cerro con codigo {codigo}",
                      codigo=int(codigo), log=True)
            else:
                _fase(ident, "inactivo", "juego cerrado")
    try:
        servidores.cerrar_sesion(juego)
    except OSError:
        pass


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
class _Prohibido(Exception):
    """Operacion reservada a la clave principal (responde 403)."""


class Manejador(BaseHTTPRequestHandler):
    server_version = "Vespera/1.0"
    timeout = 15

    def setup(self) -> None:
        # Con TLS diferido (do_handshake_on_connect=False) el handshake se hace
        # aqui, en el hilo de la conexion y con timeout, no en accept().
        if isinstance(self.request, ssl.SSLSocket):
            try:
                self.timeout = self.timeout or 15
                self.request.settimeout(self.timeout)
                self.request.do_handshake()
            except (ssl.SSLError, OSError):
                self._tls_rota = True
                try:
                    self.request.close()
                except OSError:
                    pass
                return
        super().setup()

    def handle(self) -> None:
        if getattr(self, "_tls_rota", False):
            return
        super().handle()

    def end_headers(self) -> None:
        # El telefono entra con /?token=...: que el navegador no mande esa URL
        # como Referer al pedir recursos ni al navegar fuera.
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def log_message(self, formato: str, *args) -> None:
        # Sin log de peticiones: la query del enlace lleva el token.
        pass

    def _json(self, datos, codigo: int = 200) -> None:
        crudo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(crudo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(crudo)

    def _archivo(self, ruta: Path) -> None:
        if not ruta.is_file():
            self._json({"error": "no existe"}, 404)
            return
        tipo = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
        if ruta.suffix in (".ttf", ".otf"):
            tipo = "font/ttf"
        crudo = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(crudo)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(crudo)

    def _media(self, ruta: Path) -> None:
        """Como _archivo, pero acepta Range: un video se ve sin bajarlo entero."""
        if not ruta.is_file():
            self._json({"error": "no existe"}, 404)
            return
        tipo = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
        total = ruta.stat().st_size
        desde, hasta = 0, total - 1
        pedido = str(self.headers.get("Range") or "").strip()
        parcial = False
        if pedido.startswith("bytes=") and total > 0:
            tramo = pedido[6:].split(",")[0]
            inicio, _, fin = tramo.partition("-")
            try:
                if inicio:
                    desde = max(0, int(inicio))
                    hasta = min(total - 1, int(fin)) if fin else total - 1
                elif fin:
                    desde = max(0, total - int(fin))
                    hasta = total - 1
                if desde > hasta:
                    desde, hasta = 0, total - 1
                else:
                    parcial = True
            except ValueError:
                desde, hasta = 0, total - 1

        largo = hasta - desde + 1
        self.send_response(206 if parcial else 200)
        self.send_header("Content-Type", tipo)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(largo))
        if parcial:
            self.send_header("Content-Range", f"bytes {desde}-{hasta}/{total}")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        with open(ruta, "rb") as entrada:
            entrada.seek(desde)
            restante = largo
            while restante > 0:
                trozo = entrada.read(min(1 << 20, restante))
                if not trozo:
                    break
                self.wfile.write(trozo)
                restante -= len(trozo)

    def _cuerpo(self) -> dict:
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo < 0:
            raise ValueError("Content-Length invalido")
        if largo > CUERPO_MAX:
            raise ValueError("el cuerpo pasa de 4 MB")
        if not largo:
            return {}
        crudo = self.rfile.read(largo)
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as fallo:
            raise ValueError("cuerpo JSON invalido") from fallo
        if not isinstance(datos, dict):
            raise ValueError("el cuerpo debe ser un objeto JSON")
        return datos

    def _tokens_gate(self) -> list[str] | None:
        """Claves aceptadas: fijas/automaticas de red y telefonos registrados."""
        if TOKENS is None:
            if TOKEN is None:
                return None
            if isinstance(TOKEN, str):
                return [TOKEN]
            return list(TOKEN)
        return remoto.tokens_vigentes(DATOS, TOKENS, TOKENS_AUTO)

    def _autorizado(self, consulta: dict, permitir_query: bool = True) -> bool:
        return remoto.autorizado(
            self.headers.get("Cookie", ""),
            consulta if permitir_query else {},
            self.headers.get("X-Vespera-Token", ""),
            self._tokens_gate(),
        )

    def _clave_recibida(self, consulta: dict, permitir_query: bool = True) -> str:
        dado = self.headers.get("X-Vespera-Token", "").strip()
        if not dado:
            cookie = self.headers.get("Cookie", "")
            if cookie:
                dado = remoto._leer_cookie(cookie).get(remoto.COOKIE, "")
        if not dado and permitir_query and consulta:
            dado = (consulta.get("token") or [""])[0].strip()
        return dado

    def _tokens_admin(self) -> list[str] | None:
        """Claves administrativas (nunca las de un telefono). None = modo local."""
        if TOKENS is None:
            return None
        try:
            return remoto.tokens_principales(DATOS, TOKENS, TOKENS_AUTO)
        except OSError:
            return []

    def _es_admin(self, consulta: dict, permitir_query: bool = True) -> bool:
        admin = self._tokens_admin()
        if admin is None:
            return True
        dado = self._clave_recibida(consulta, permitir_query)
        if not dado:
            return False
        return any(remoto._igual(dado, clave) for clave in admin if clave)

    def _host_valido(self) -> bool:
        """Bloquea DNS rebinding: el Host debe ser de este equipo."""
        return remoto.host_permitido(self.headers.get("Host", ""),
                                     TOKENS is not None or TOKEN is not None)

    def _origen_valido(self) -> bool:
        """Evita CSRF: si hay Origin debe ser este mismo servidor (host y puerto)."""
        origen = (self.headers.get("Origin") or "").strip()
        sitio = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if sitio and sitio not in ("same-origin", "none"):
            return False
        if not origen:
            return True
        try:
            parsed = urlparse(origen)
            puerto_orig = parsed.port
            req = urlparse("//" + (self.headers.get("Host") or "").strip())
            puerto_req = req.port
        except ValueError:
            return False
        if parsed.scheme not in ("http", "https"):
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        if parsed.path not in ("", "/") or parsed.params or parsed.query or parsed.fragment:
            return False
        host_orig = (parsed.hostname or "").strip().lower()
        host_req = (req.hostname or "").strip().lower()
        if not host_orig or not host_req or host_orig != host_req:
            return False
        try:
            puerto_srv = int(self.server.server_address[1])
        except (AttributeError, IndexError, TypeError, ValueError):
            return False
        if puerto_orig is None or puerto_orig != puerto_srv:
            return False
        if puerto_req is not None and puerto_req != puerto_srv:
            return False
        return True

    def _entrar(self, tokens, consulta: dict) -> bool:
        """El enlace con ?token= deja la cookie y limpia la URL."""
        dado = (consulta.get("token") or [""])[0].strip()
        if not dado:
            return False
        if isinstance(tokens, str):
            tokens = [tokens]
        valido = ""
        for clave in (tokens or []):
            if clave and remoto._igual(dado, clave):
                valido = clave
        if not valido:
            return False
        self.send_response(302)
        self.send_header("Set-Cookie", remoto.cookie_para(valido, secure=HTTPS))
        self.send_header("Location", "/")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def _descartar_cuerpo_corto(self) -> None:
        """Drena cuerpos pequenos antes de responder 401/403 para evitar TCP RST en Windows."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            return
        if 0 < largo <= 65536:
            try:
                self.rfile.read(largo)
            except OSError:
                pass

    def _sin_clave(self) -> None:
        self._descartar_cuerpo_corto()
        self._json({"error": "clave requerida"}, 401)

    def _get_compartir(self, ruta: str, consulta: dict) -> None:
        """Manifiesto o archivo de una invitacion LAN (clave propia, sin sesion)."""
        clave = (self.headers.get("X-Vespera-Compartir")
                 or (consulta.get("clave") or [""])[0])
        ident = (consulta.get("id") or [""])[0]
        try:
            if ruta == "/api/compartir/manifiesto":
                registro = compartir.cargar_recurso(DATOS, ident, clave)
                self._json({"ok": True, "manifiesto": registro["manifiesto"]})
                return
            indice = (consulta.get("indice") or ["-1"])[0]
            archivo, sha, tamano = compartir.resolver_archivo(DATOS, ident, clave, indice)
            if not archivo.is_file() or modrinth.sha512(archivo) != sha:
                raise compartir.FalloCompartir("archivo no disponible")
            self._enviar_binario(archivo, tamano)
        except compartir.FalloCompartir as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 404)
        except (ValueError, OSError) as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)

    def _enviar_binario(self, archivo: Path, tamano: int) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(tamano))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        with open(archivo, "rb") as f:
            while True:
                bloque = f.read(1 << 18)
                if not bloque:
                    break
                self.wfile.write(bloque)

    # ------------------------------------------------------------------ GET
    def do_GET(self) -> None:
        url = urlparse(self.path)
        ruta, consulta = url.path, parse_qs(url.query)

        if not self._host_valido():
            self._json({"error": "host no permitido"}, 403)
            return
        if ruta.startswith("/api/") and not self._origen_valido():
            self._json({"error": "origen no permitido"}, 403)
            return
        if ruta in ("/", "/index.html") and self._entrar(self._tokens_gate(), consulta):
            return
        if ruta in ("/api/compartir/manifiesto", "/api/compartir/archivo"):
            self._get_compartir(ruta, consulta)
            return
        if not self._autorizado(consulta):
            self._sin_clave()
            return

        try:
            if ruta == "/api/inicio":
                self._json({
                    "ajustes": instancias.ajustes,
                    "instancias": [_con_java(i) for i in instancias.lista()],
                    "java": java.detectar(DATOS),
                    "instaladas": catalogo.instaladas(DATOS),
                    "ultimas": catalogo.ultimas(DATOS, 6),
                    "cuenta": cuenta.resumen(),
                    "fondo": fondo.estado(DATOS, instancias.ajustes),
                    "configurado": bool(instancias.ajustes.get("configurado")),
                    "modo": instancias.ajustes.get("modo", "guiado"),
                    "dev": DEV,
                    "version_launcher": VERSION,
                    "actualizacion": actualizador.estado_inicial(VERSION),
                })
                return

            if ruta == "/api/actualizacion":
                forzar = (consulta.get("forzar") or ["0"])[0].lower() in ("1", "si", "sí", "true")
                self._json(actualizador.consultar(VERSION, forzar=forzar))
                return

            if ruta == "/api/cuenta":
                self._json(cuenta.resumen())
                return

            if ruta == "/api/versiones":
                tipo = (consulta.get("tipo") or ["release"])[0]
                buscar = (consulta.get("buscar") or [""])[0]
                self._json({"versiones": catalogo.listar(DATOS, tipo, buscar)})
                return

            if ruta == "/api/ram-recomendada":
                mc = (consulta.get("mc") or [""])[0].strip()
                cargador = (consulta.get("cargador") or ["vanilla"])[0].strip().lower()
                self._json(ram_recomendada(mc, cargador))
                return

            if ruta == "/api/jvm/presets":
                mc = (consulta.get("mc") or [""])[0].strip()
                ident = (consulta.get("instancia") or [""])[0].strip()
                ram = 4096
                if not mc and ident:
                    inst = instancias.obtener(ident)
                    mc = _mc_de(inst)
                    ram = int(inst.get("ram") or 4096)
                self._json({"mc": mc, "presets": jvm.presets(mc, ram)})
                return

            if ruta == "/api/instancias/respaldos":
                ident = (consulta.get("id") or consulta.get("instancia") or [""])[0].strip()
                instancias.obtener(ident)
                self._json({"ok": True, "id": ident,
                            "respaldos": respaldo.listar(DATOS / "respaldos" / "instancias", ident)})
                return

            if ruta == "/api/servidores-locales":
                self._json({"ok": True, "servidores": servidores_locales.listar()})
                return

            if ruta == "/api/servidores-locales/log":
                ident = (consulta.get("id") or [""])[0].strip()
                lineas = _entero(consulta, "lineas", 160)
                self._json(servidores_locales.log(ident, lineas))
                return

            if ruta == "/api/servidores-locales/propiedades":
                ident = (consulta.get("id") or [""])[0].strip()
                self._json(servidores_locales.propiedades(ident))
                return

            if ruta == "/api/servidores-locales/respaldos":
                ident = (consulta.get("id") or [""])[0].strip()
                self._json(servidores_locales.listar_respaldos(ident))
                return

            if ruta == "/api/cargadores":
                mc = (consulta.get("mc") or [""])[0].strip()
                if not mc:
                    raise ValueError("falta la version de minecraft")
                if not catalogo.existe(DATOS, mc):
                    raise ValueError(f"version de Minecraft desconocida: {mc}")
                self._json({"mc": mc, "cargadores": cargadores.listar(DATOS, mc)})
                return

            if ruta == "/api/java":
                self._json({"java": java.detectar(DATOS, refrescar=True)})
                return

            if ruta == "/api/estado":
                ident = (consulta.get("instancia") or [""])[0]
                with cerrojo:
                    copia = {k: dict(v) for k, v in fases.items()}
                self._json({"fases": copia, "proceso": procesos.estado(ident) if ident else {}})
                return

            if ruta == "/api/mods":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                self._json({
                    "ok": True,
                    "mods": mods.listar(juego),
                    "mc": _mc_de(instancia),
                    "cargador": instancia.get("cargador") or "vanilla",
                    "fase": _fase_actual(f"mods-{ident}"),
                })
                return

            if ruta == "/api/mods/buscar":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                q = (consulta.get("q") or [""])[0]
                fuente = str((consulta.get("fuente") or ["modrinth"])[0]).strip().lower()
                cargador = str(instancia.get("cargador") or "vanilla")
                if fuente == "curseforge":
                    try:
                        resultados = curseforge.buscar(DATOS, q, _mc_de(instancia), cargador)
                    except curseforge.FalloCurseForge as fallo:
                        self._json({"ok": False, "motivo": str(fallo)}, 400)
                        return
                    self._json({"ok": True, "resultados": resultados, "fuente": "curseforge"})
                    return
                resultados = mods.buscar(q, _mc_de(instancia), cargador)
                self._json({"ok": True, "resultados": resultados, "fuente": "modrinth"})
                return

            if ruta == "/api/mods/detalle":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                slug = (consulta.get("slug") or consulta.get("id") or [""])[0]
                fuente = (consulta.get("fuente") or ["modrinth"])[0]
                try:
                    ficha = mods.detalle(instancias.juego(ident), DATOS, slug, fuente)
                except (mods.FalloMods, modrinth.FalloModrinth,
                        curseforge.FalloCurseForge) as fallo:
                    self._json({"ok": False, "error": str(fallo), "motivo": str(fallo)}, 400)
                    return
                self._json({"ok": True, "detalle": ficha})
                return

            if ruta == "/api/curseforge/clave":
                self._json({"ok": True, **curseforge.estado(DATOS)})
                return

            if ruta == "/api/modpacks/buscar":
                q = (consulta.get("q") or [""])[0]
                mc = str((consulta.get("mc") or [""])[0]).strip()
                cargador = str((consulta.get("cargador") or [""])[0]).strip().lower()
                try:
                    resultados = modrinth.buscar(q, mc, cargador, limite=12,
                                                 tipo="modpack")
                except modrinth.FalloModrinth as fallo:
                    self._json({"ok": False, "motivo": str(fallo), "resultados": []})
                    return
                self._json({"ok": True, "resultados": resultados})
                return

            if ruta == "/api/mods/actualizaciones":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                try:
                    info = mods.buscar_actualizaciones(
                        instancias.juego(ident), _mc_de(instancia),
                        str(instancia.get("cargador") or "vanilla"))
                except mods.FalloMods as fallo:
                    self._json({"ok": False, "motivo": str(fallo)})
                    return
                self._json({"ok": True, **info})
                return

            if ruta == "/api/shaders/requisito":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                info = shaders.requisito(instancia.get("cargador") or "vanilla", _mc_de(instancia))
                self._json({"ok": True, **info, "motor": shaders.cargador_shaders(juego),
                            **shaders.leer(juego)})
                return

            if ruta == "/api/gpu":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                try:
                    lista = gpu.detectar()
                except gpu.FalloGpu as fallo:
                    self._json({"ok": False, "motivo": str(fallo), "gpus": []})
                    return
                exe = _java_de(ident)
                actual = gpu.leer(exe)["nivel"] if exe else 0
                preferido = str(instancia.get("graficos") or "")
                self._json({
                    "ok": True,
                    "gpus": lista,
                    "preferido": preferido,
                    "actual": actual,
                    "resumen": gpu.resumen(lista, preferido, actual),
                    "java": str(exe) if exe else "",
                })
                return

            if ruta == "/api/log":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                fuente = (consulta.get("fuente") or ["juego"])[0]
                try:
                    lineas = int((consulta.get("lineas") or [registro.LINEAS])[0])
                except ValueError:
                    lineas = registro.LINEAS
                datos = registro.leer(DATOS, ident, fuente, lineas)
                cola_diag = registro.leer(DATOS, ident, fuente, 2000)
                diagnostico = crashes.analizar("\n".join(cola_diag["lineas"]))
                self._json({
                    "ok": True, **datos,
                    "resumen": registro.resumen(datos),
                    "diagnostico": diagnostico,
                    "causa": crashes.resumen(diagnostico),
                })
                return

            if ruta == "/api/shaders":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                req = shaders.requisito(instancia.get("cargador") or "vanilla",
                                        _mc_de(instancia))
                self._json({"ok": True, **shaders.leer(juego),
                            "resumen": shaders.resumen(juego),
                            "requisito": req})
                return

            if ruta == "/api/recursos":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                juego = instancias.juego(ident)
                self._json({"ok": True, **recursos.listar(juego)})
                return

            if ruta == "/api/recursos/buscar":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                q = (consulta.get("q") or [""])[0]
                tipo = (consulta.get("tipo") or ["resourcepack"])[0]
                if tipo not in ("resourcepack", "shader"):
                    tipo = "resourcepack"
                mc = _mc_de(instancia)
                try:
                    resultados = modrinth.buscar(q, mc, "", limite=12, tipo=tipo)
                except modrinth.FalloModrinth as fallo:
                    self._json({"ok": False, "motivo": str(fallo), "resultados": []})
                    return
                self._json({"ok": True, "resultados": resultados})
                return

            if ruta == "/api/telefono":
                if not self._es_admin(consulta, permitir_query=True):
                    self._json({"ok": False, "motivo": "solo la PC puede administrar telefonos"}, 403)
                    return
                puerto = int(self.server.server_address[1])
                self._json({
                    "ok": True,
                    "modo_red": TOKENS is not None,
                    "auto": TOKENS_AUTO,
                    "ip": remoto.ip_local(),
                    "puerto": puerto,
                    "dispositivos": remoto.listar_dispositivos(DATOS),
                    "aviso": remoto.aviso_red(HTTPS),
                    "https": HTTPS,
                    "tls": tls.estado(DATOS),
                })
                return

            if ruta == "/api/mundos":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                self._json({"mundos": mundos.listar(instancias.juego(ident))})
                return

            if ruta == "/api/servidores":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                self._json({"servidores": servidores.leer(instancias.juego(ident),
                                                           reparar=True)})
                return

            if ruta == "/api/servidor":
                direccion = _direccion(consulta)
                protocolo = _entero(consulta, "protocolo", 777)
                self._json(latido(direccion, protocolo))
                return

            if ruta == "/api/servidor/modo":
                direccion = _direccion(consulta)
                protocolo = _entero(consulta, "protocolo", 777)
                nombre = (consulta.get("nombre") or
                          [instancias.ajustes.get("jugador", "Jugador")])[0]
                self._json(modalidad(direccion, protocolo, 4.0, nombre))
                return

            if ruta == "/api/servidor/nombre-libre":
                direccion = _direccion(consulta)
                protocolo = _entero(consulta, "protocolo", 777)
                base = (consulta.get("base") or
                        [instancias.ajustes.get("jugador", "Jugador")])[0]
                self._json(estado.nombre_libre(direccion, base, protocolo))
                return

            if ruta == "/api/musica/buscar":
                consulta_txt = (consulta.get("q") or [""])[0]
                limite = _entero(consulta, "limite", 12)
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                canciones = musica.buscar(DATOS, consulta_txt, limite, refrescar)
                self._json({"ok": True, "canciones": canciones})
                return

            if ruta == "/api/musica/resolver":
                ident_video = (consulta.get("id") or [""])[0]
                url_video = (consulta.get("url") or [""])[0]
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                self._json({"ok": True, **musica.resolver(DATOS, ident_video, url_video, refrescar)})
                return

            if ruta == "/api/musica/listas":
                self._json({"ok": True, **musica.listas(DATOS)})
                return

            if ruta == "/api/musica/sugerencias":
                ident_video = (consulta.get("id") or [""])[0]
                limite = _entero(consulta, "limite", 10)
                evitar_raw = (consulta.get("evitar") or [""])[0]
                evitar = [x.strip() for x in evitar_raw.split(",") if x.strip()]
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                sugeridas = musica.sugerencias(DATOS, ident_video, evitar, limite, refrescar)
                self._json({"ok": True, "canciones": sugeridas})
                return

            if ruta == "/api/spotify/resolver":
                consulta_sp = (consulta.get("q") or [""])[0]
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                self._json({"ok": True, **spotify.resolver(DATOS, consulta_sp, refrescar)})
                return

            if ruta == "/api/fondo":
                self._json({"ok": True, **fondo.estado(DATOS, instancias.ajustes)})
                return

            if ruta == "/api/fondo/archivo":
                guardado = fondo.estado(DATOS, instancias.ajustes)
                if not guardado["existe"]:
                    self._json({"error": "no hay fondo"}, 404)
                    return
                try:
                    self._media(fondo.ruta(DATOS, guardado["archivo"]))
                except fondo.FalloFondo:
                    self._json({"error": "fuera de rango"}, 403)
                return

            if ruta in ("/", "/index.html"):
                self._archivo(UI / "index.html")
                return

            destino = (UI / ruta.lstrip("/")).resolve()
            if (UI.resolve() in destino.parents or destino == UI.resolve()) and not any(
                parte.startswith(".") for parte in destino.relative_to(UI.resolve()).parts
            ):
                self._archivo(destino)
            else:
                self._json({"error": "fuera de rango"}, 403)
        except KeyError as fallo:
            self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
        except (ValueError, FileNotFoundError, PermissionError, mods.FalloMods) as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            self._json({"error": f"{type(fallo).__name__}: {fallo}"}, 500)

    # ------------------------------------------------------------------ POST
    def _subir_modpack(self, consulta: dict) -> None:
        """Recibe un .mrpack o .zip y crea una instancia nueva."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo <= 0:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > modpacks.LIMITE_ZIP:
            self._json({"ok": False, "motivo": "el pack pasa de 1 GB"}, 413)
            return

        nombre = str((consulta.get("nombre") or [""])[0])
        mc = str((consulta.get("mc") or [""])[0])
        cargador = str((consulta.get("cargador") or ["fabric"])[0])
        carpeta = DATOS / "cache"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f"pack-{time.time_ns()}.zip"
        try:
            with open(temporal, "wb") as salida:
                restante = largo
                while restante > 0:
                    trozo = self.rfile.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    salida.write(trozo)
                    restante -= len(trozo)
            if restante:
                raise ValueError("la subida quedo incompleta")
            clave = "modpack"
            _fase(clave, "instalando", "leyendo pack")
            resultado = modpacks.importar(
                DATOS, temporal, instancias, nombre=nombre, mc_zip=mc,
                cargador_zip=cargador,
                decir=lambda etapa, detalle="": _fase(
                    clave, "instalando", f"{etapa} {detalle}".strip()))
            nueva = resultado["instancia"]
            if str(nueva.get("cargador") or "vanilla") not in ("", "vanilla"):
                _instalar_cargador_en_fondo(
                    nueva["id"], nueva.get("mc") or mc,
                    nueva["cargador"], nueva.get("cargador_version") or "")
            _fase(clave, "listo", nueva["id"])
            self._json({"ok": True, "instancia": _con_java(nueva), "pack": resultado["pack"]})
        finally:
            temporal.unlink(missing_ok=True)

    def _subir_mundo(self, consulta: dict) -> None:
        """Recibe el .zip tal cual desde el navegador y lo importa."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo <= 0:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > 1024 * 1024 * 1024:
            self._json({"ok": False, "motivo": "el archivo pasa de 1 GB"}, 413)
            return

        ident = str((consulta.get("instancia") or [""])[0])
        instancias.obtener(ident)

        carpeta = DATOS / "cache"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f"mundo-{time.time_ns()}.zip"
        try:
            with open(temporal, "wb") as salida:
                restante = largo
                while restante > 0:
                    trozo = self.rfile.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    salida.write(trozo)
                    restante -= len(trozo)
            if restante:
                raise ValueError("la subida quedo incompleta")

            mundo = mundos.importar(instancias.juego(ident), temporal)
            self._json({"ok": True, "mundo": mundo})
        finally:
            temporal.unlink(missing_ok=True)

    def _subir_shader(self, consulta: dict) -> None:
        """Recibe un .zip de shader tal cual desde el navegador y lo importa."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo <= 0:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > shaders.LIMITE_ZIP:
            self._json({"ok": False, "motivo": "el shader pasa de 256 MB"}, 413)
            return

        ident = str((consulta.get("instancia") or [""])[0])
        instancias.obtener(ident)
        nombre = str((consulta.get("nombre") or [""])[0])
        activar = (consulta.get("activar") or ["1"])[0] not in ("0", "false", "no")

        carpeta = DATOS / "cache"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f"shader-{time.time_ns()}.zip"
        try:
            with open(temporal, "wb") as salida:
                restante = largo
                while restante > 0:
                    trozo = self.rfile.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    salida.write(trozo)
                    restante -= len(trozo)
            if restante:
                raise ValueError("la subida quedo incompleta")

            juego = instancias.juego(ident)
            resultado = shaders.importar(juego, temporal, nombre=nombre, activar_ahora=activar)
            instancias.ajustar(ident, {"shaders": bool(resultado.get("activado"))})
            self._json({"ok": True, **resultado, **shaders.leer(juego)})
        finally:
            temporal.unlink(missing_ok=True)

    def do_POST(self) -> None:
        url = urlparse(self.path)
        consulta = parse_qs(url.query)

        if not self._host_valido():
            self._descartar_cuerpo_corto()
            self._json({"ok": False, "motivo": "host no permitido"}, 403)
            return
        if not self._origen_valido():
            self._descartar_cuerpo_corto()
            self._json({"ok": False, "motivo": "origen no permitido"}, 403)
            return
        if not self._autorizado(consulta, permitir_query=False):
            self._sin_clave()
            return

        if url.path == "/api/shaders/importar":
            try:
                self._subir_shader(consulta)
            except KeyError as fallo:
                self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
            except shaders.FalloShaders as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        if url.path == "/api/modpacks/instalar":
            try:
                cuerpo = self._cuerpo()
                slug = str(cuerpo.get("slug") or "").strip()
                if not slug:
                    raise ValueError("falta el modpack")
                mc = str(cuerpo.get("mc") or "").strip()
                cargador = str(cuerpo.get("cargador") or "").strip().lower()
                clave = "modpack"
                if not _reservar_fase(clave, ("instalando", "descargando"), "descargando", slug):
                    self._json({"ok": False, "motivo": "ya hay un pack instalando"}, 409)
                    return
                try:
                    resultado = modpacks.instalar_modrinth(
                        DATOS, slug, instancias, mc=mc, cargador=cargador,
                        decir=lambda etapa, detalle="": _fase(
                            clave, "instalando", f"{etapa} {detalle}".strip()))
                    nueva = resultado["instancia"]
                    if str(nueva.get("cargador") or "vanilla") not in ("", "vanilla"):
                        _instalar_cargador_en_fondo(
                            nueva["id"], nueva.get("mc") or mc,
                            nueva["cargador"], nueva.get("cargador_version") or "")
                    _fase(clave, "listo", nueva["id"])
                    self._json({"ok": True, "instancia": _con_java(nueva),
                                "pack": resultado["pack"],
                                "version": resultado.get("version", "")})
                except Exception as fallo:
                    _fase(clave, "error", str(fallo))
                    raise
            except modpacks.FalloModpack as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except modrinth.FalloModrinth as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 502)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        if url.path == "/api/modpacks/importar":
            try:
                self._subir_modpack(consulta)
            except modpacks.FalloModpack as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        if url.path == "/api/mundos/subir":
            try:
                self._subir_mundo(consulta)
            except KeyError as fallo:
                self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        try:
            cuerpo = self._cuerpo()
        except ValueError as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
            return

        # Revalidar despues de leer el cuerpo: una revocacion o rotacion en
        # vuelo deja de valer aunque la cabecera se autentico antes.
        if not self._autorizado(consulta, permitir_query=False):
            self._json({"error": "clave requerida"}, 401)
            return

        try:
            respuesta = self._post(url.path, cuerpo)
            self._json(respuesta or {"ok": True})
        except _Prohibido as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 403)
        except compartir.FalloCompartir as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except curseforge.FalloCurseForge as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except KeyError as fallo:
            self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
        except (ValueError, FileNotFoundError, PermissionError, mods.FalloMods,
                exportar.FalloExportar, actualizador.FalloActualizador,
                servidor_local.FalloServidor, shaders.FalloShaders,
                recursos.FalloRecursos) as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)

    def _post(self, ruta: str, cuerpo: dict):
        if ruta == "/api/actualizacion/descargar":
            return actualizador.descargar_ultima(VERSION, DATOS)

        if ruta == "/api/jugar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            if not procesos.reservar(ident):
                return {"ok": False, "motivo": "ya esta corriendo"}
            _fase(ident, "preparando", "")
            threading.Thread(target=_arrancar, args=(ident,), daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/matar":
            ident = str(cuerpo.get("instancia", ""))
            return {"ok": procesos.matar(ident)}

        if ruta == "/api/instancias/crear":
            nombre = str(cuerpo.get("nombre", "Instancia"))
            cargador = str(cuerpo.get("cargador", "vanilla") or "vanilla").strip().lower()
            cargador_version = str(cuerpo.get("cargador_version", "") or "").strip()
            mc = str(cuerpo.get("mc", "") or cuerpo.get("version", "")).strip()
            if not mc:
                raise ValueError("falta la version de Minecraft")
            if not catalogo.existe(DATOS, mc):
                raise ValueError(f"version de Minecraft desconocida: {mc}")
            if cargador in ("", "vanilla"):
                cargador, cargador_version = "vanilla", ""
                version_final = mc
            else:
                if cargador not in ("forge", "neoforge", "fabric", "quilt"):
                    raise ValueError(f"cargador desconocido: {cargador}")
                if not cargador_version:
                    raise ValueError("falta la version del cargador")
                version_final = cargadores.ident(mc, cargador, cargador_version)
            nueva = instancias.crear(
                nombre, version_final, cargador=cargador,
                cargador_version=cargador_version, mc=mc,
                nota=str(cuerpo.get("nota", "") or ""),
                ram=cuerpo.get("ram", 6144),
                ancho=cuerpo.get("ancho", 1280),
                alto=cuerpo.get("alto", 720),
            )
            clave = f"cargador-{nueva['id']}"
            if cargador != "vanilla":
                _instalar_cargador_en_fondo(nueva["id"], mc, cargador, cargador_version)
            else:
                _fase(clave, "listo", mc)
            return {"ok": True, "instancia": _con_java(nueva), "instalacion": clave}

        if ruta == "/api/instancias/cargador":
            ident = str(cuerpo.get("id", ""))
            instancia = instancias.obtener(ident)
            cargador = str(instancia.get("cargador") or "vanilla").lower()
            clave = f"cargador-{ident}"
            if cargador in ("", "vanilla"):
                _fase(clave, "listo", instancia.get("mc") or instancia.get("version", ""))
                return {"ok": True, "instalacion": clave, "listo": True}
            if not instancia.get("cargador_version"):
                raise ValueError("la instancia no tiene version de cargador")
            if _reservar_fase(clave, ("instalando",), "instalando", "iniciando"):
                _instalar_cargador_en_fondo(ident, _mc_de(instancia), cargador,
                                            instancia["cargador_version"])
            return {"ok": True, "instalacion": clave}

        if ruta == "/api/instancias/ajustar":
            ident = str(cuerpo.get("id", ""))
            cambios = {k: v for k, v in cuerpo.items() if k != "id"}
            return {"ok": True, "instancia": _con_java(instancias.ajustar(ident, cambios))}

        if ruta == "/api/instancias/borrar":
            instancias.borrar(str(cuerpo.get("id", "")))
            return {"ok": True}

        if ruta == "/api/instancias/duplicar":
            ident = str(cuerpo.get("id", ""))
            nueva = instancias.duplicar(ident, str(cuerpo.get("nombre", "") or ""))
            return {"ok": True, "instancia": _con_java(nueva)}

        if ruta == "/api/instancias/exportar":
            ident = str(cuerpo.get("id", ""))
            instancia = instancias.obtener(ident)
            formato = str(cuerpo.get("formato", "zip") or "zip").strip().lower()
            if formato in ("mrpack", "modrinth"):
                destino = DATOS / "exportados" / f"{ident}.mrpack"
                resultado = exportar.mrpack(instancias.juego(ident), instancia, destino)
            else:
                destino = DATOS / "exportados" / f"{ident}.zip"
                resultado = exportar.instancia(instancias.juego(ident), destino, instancia)
            return {"ok": True, **resultado}

        if ruta == "/api/instancias/respaldo":
            ident = str(cuerpo.get("id", ""))
            instancias.obtener(ident)
            try:
                resultado = respaldo.respaldar(instancias.juego(ident), DATOS / "respaldos" / "instancias", ident)
            except respaldo.FalloRespaldo as fallo:
                return {"ok": False, "motivo": str(fallo)}
            mb = round(resultado["bytes"] / 1048576, 1)
            return {"ok": True, **resultado, "mb": mb,
                    "resumen": f"{resultado['nombre']} · {mb} MB"}

        if ruta == "/api/instancias/restaurar":
            ident = str(cuerpo.get("id", ""))
            instancias.obtener(ident)
            carpeta = DATOS / "respaldos" / "instancias"
            try:
                respaldo.ruta_respaldo(carpeta, ident, str(cuerpo.get("nombre", "")))
                # copia de seguridad antes de sobrescribir lo actual (si hay algo que guardar);
                # se conserva una de mas para no podar el respaldo que el usuario pidio
                try:
                    respaldo.respaldar(instancias.juego(ident), carpeta, ident,
                                       conservar=respaldo.MAX_RESPALDOS + 1)
                except respaldo.FalloRespaldo:
                    pass
                resultado = respaldo.restaurar(instancias.juego(ident), carpeta, ident, str(cuerpo.get("nombre", "")))
            except respaldo.FalloRespaldo as fallo:
                return {"ok": False, "motivo": str(fallo)}
            return {**resultado, "respaldos": respaldo.listar(carpeta, ident)}

        if ruta == "/api/servidores-locales/crear":
            creado = servidores_locales.crear(
                cuerpo.get("nombre", ""), cuerpo.get("mc", ""), cuerpo.get("cargador", "vanilla"),
                cuerpo.get("cargador_version", cuerpo.get("version", "")), cuerpo.get("ram", 4096),
                cuerpo.get("puerto", 25565), bool(cuerpo.get("online_mode", False)),
                cuerpo.get("difficulty", "normal"), cuerpo.get("max_jugadores", 8),
            )
            return {"ok": True, "servidor": creado}

        if ruta == "/api/servidores-locales/ajustar":
            return {"ok": True, "servidor": servidores_locales.ajustar(str(cuerpo.get("id", "")), cuerpo)}

        if ruta == "/api/servidores-locales/iniciar":
            return {"ok": True, "servidor": servidores_locales.iniciar(str(cuerpo.get("id", "")))}

        if ruta == "/api/servidores-locales/detener":
            return {"ok": True, "servidor": servidores_locales.detener(
                str(cuerpo.get("id", "")), forzar=bool(cuerpo.get("forzar", False)))}

        if ruta == "/api/servidores-locales/reiniciar":
            return {"ok": True, "servidor": servidores_locales.reiniciar(str(cuerpo.get("id", "")))}

        if ruta == "/api/servidores-locales/reinstalar":
            ident = str(cuerpo.get("id", ""))
            return {"ok": True, "servidor": servidores_locales.reinstalar(ident)}

        if ruta == "/api/servidores-locales/comando":
            return servidores_locales.enviar_comando(str(cuerpo.get("id", "")), str(cuerpo.get("comando", "")))

        if ruta == "/api/servidores-locales/borrar":
            return servidores_locales.borrar(str(cuerpo.get("id", "")), a_papelera=True)

        if ruta == "/api/servidores-locales/abrir":
            ident = str(cuerpo.get("id", ""))
            _abrir(servidores_locales.carpeta(ident))
            return {"ok": True}

        if ruta == "/api/servidores-locales/respaldar":
            return servidores_locales.respaldar_mundo(str(cuerpo.get("id", "")))

        if ruta == "/api/servidores-locales/restaurar":
            return servidores_locales.restaurar_mundo(
                str(cuerpo.get("id", "")), str(cuerpo.get("nombre", "")))

        if ruta == "/api/servidores-locales/compartir":
            ident = str(cuerpo.get("id", ""))
            info = servidores_locales.obtener(ident)
            puerto_launcher = int(self.server.server_address[1])
            host_bind = str(self.server.server_address[0])
            with cerrojo:
                datos = compartir.crear_invitacion(
                    DATOS, ident, servidores_locales.carpeta(ident), info,
                    host_bind, puerto_launcher)
            return {"ok": True, **datos}

        if ruta == "/api/servidores-locales/unirse":
            codigo = str(cuerpo.get("codigo", "") or "")
            conexion, manifiesto = compartir.leer_invitacion(DATOS, codigo)
            mc = manifiesto["mc"]
            cargador = manifiesto["cargador"]
            cargador_version = manifiesto.get("cargador_version") or ""
            if not catalogo.existe(DATOS, mc):
                raise compartir.FalloCompartir(f"version de Minecraft desconocida: {mc}")
            if cargador == "vanilla":
                version_final = mc
            else:
                version_final = cargadores.ident(mc, cargador, cargador_version)
            puerto_mc = int(manifiesto["servidor"]["puerto"])
            host_juego = conexion["host"]
            visible = f"[{host_juego}]" if ":" in host_juego else host_juego
            direccion = f"{visible}:{puerto_mc}"
            nota = f"Compartido por LAN: {direccion}"
            nueva = instancias.crear(
                manifiesto["nombre"], version_final, cargador=cargador,
                cargador_version=cargador_version, mc=mc, nota=nota)
            ident = nueva["id"]
            try:
                resumen = compartir.sincronizar(instancias.juego(ident), manifiesto, conexion)
            except Exception:
                try:
                    instancias.borrar(ident, a_papelera=False)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
                carpetas = instancias.datos / "instancias" / ident
                shutil.rmtree(carpetas, ignore_errors=True)
                raise
            clave = f"cargador-{ident}"
            if cargador != "vanilla":
                _instalar_cargador_en_fondo(ident, mc, cargador, cargador_version)
            else:
                _fase(clave, "listo", mc)
            try:
                jugadores = int(manifiesto["servidor"].get("max_jugadores") or 8)
            except (TypeError, ValueError):
                jugadores = 8
            juego_nuevo = instancias.juego(ident)
            entradas = list(servidores.leer(juego_nuevo))
            nombre_srv = (f"{manifiesto['nombre']} (LAN)")[:30]
            if not any((s.get("ip") or "") == direccion for s in entradas):
                try:
                    servidores.agregar(juego_nuevo, nombre_srv, direccion)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
            return {
                "ok": True,
                "instancia": _con_java(instancias.obtener(ident)),
                "instalacion": clave,
                "resumen": resumen,
                "servidor": {
                    "nombre": manifiesto["nombre"],
                    "direccion": direccion,
                    "puerto": puerto_mc,
                    "online_mode": bool(manifiesto["servidor"].get("online_mode", False)),
                    "dificultad": manifiesto["servidor"].get("dificultad") or "normal",
                    "max_jugadores": jugadores,
                },
                "nota": nota,
            }

        if ruta == "/api/ajustes":
            return {"ok": True, "ajustes": instancias.cambiar_ajustes(cuerpo)}

        if ruta == "/api/cuenta/iniciar":
            return {"ok": True, **cuenta.iniciar()}

        if ruta == "/api/cuenta/salir":
            cuenta.salir()
            return {"ok": True, **cuenta.resumen()}

        if ruta == "/api/curseforge/clave":
            try:
                return {"ok": True, **curseforge.guardar_clave(DATOS, str(cuerpo.get("clave", "")))}
            except curseforge.FalloCurseForge as fallo:
                return {"ok": False, "motivo": str(fallo)}

        if ruta == "/api/mods/instalar":
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            slug = str(cuerpo.get("slug") or cuerpo.get("id") or "").strip()
            origen = str(cuerpo.get("origen") or "modrinth").strip().lower()
            if not slug:
                raise ValueError("falta el mod")
            if origen == "curseforge":
                if not curseforge.clave(DATOS):
                    raise curseforge.FalloCurseForge(
                        "CurseForge necesita una clave API gratuita: pégala en Ajustes > CurseForge")
                clave = f"mods-{ident}"
                if not _reservar_fase(clave, ("instalando",), "instalando", slug):
                    return {"ok": True, "instancia": ident}
                datos_inst = instancia
                juego_inst = instancias.juego(ident)

                def trabajo_cf():
                    decir = lambda etapa, detalle="": _fase(
                        clave, "instalando", f"{etapa} {detalle}".strip())
                    try:
                        resultado = curseforge.instalar(
                            DATOS, juego_inst, slug, _mc_de(datos_inst),
                            str(datos_inst.get("cargador") or "vanilla"), decir=decir)
                        nombres = ", ".join(m["titulo"] for m in resultado.get("instalados") or [])
                        _fase(clave, "listo", nombres or slug)
                    except curseforge.FalloCurseForge as fallo:
                        _fase(clave, "error", str(fallo), log=True)
                    except Exception as fallo:  # noqa: BLE001
                        traceback.print_exc()
                        _fase(clave, "error", f"{type(fallo).__name__}: {fallo}", log=True)

                threading.Thread(target=trabajo_cf, daemon=True).start()
                return {"ok": True, "instancia": ident, "origen": "curseforge"}
            clave = f"mods-{ident}"
            if not _reservar_fase(clave, ("instalando",), "instalando", slug):
                return {"ok": False, "motivo": "ya hay una instalacion de mods en curso"}

            def trabajo() -> None:
                try:
                    resultado = mods.instalar(
                        instancias.juego(ident), slug, _mc_de(instancia),
                        str(instancia.get("cargador") or "vanilla"),
                        decir=lambda etapa, detalle="": _fase(
                            clave, "instalando", f"{etapa} {detalle}".strip()))
                    nombres = ", ".join(m["titulo"] for m in resultado.get("instalados") or [])
                    _fase(clave, "listo", nombres or slug)
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

            threading.Thread(target=trabajo, daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/mods/activar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            return {"ok": True, **mods.activar(
                instancias.juego(ident), str(cuerpo.get("archivo", "")),
                bool(cuerpo.get("activo")))}

        if ruta == "/api/mods/quitar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            mods.quitar(instancias.juego(ident), str(cuerpo.get("archivo", "")))
            return {"ok": True}

        if ruta == "/api/mods/fijar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            return {"ok": True, **mods.fijar(
                instancias.juego(ident), str(cuerpo.get("archivo", "")),
                bool(cuerpo.get("fijado", True)))}

        if ruta in ("/api/mods/actualizar", "/api/mods/rollback"):
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            archivo = str(cuerpo.get("archivo", ""))
            version_id = str(cuerpo.get("version_id") or "").strip() or None
            clave = f"mods-{ident}"
            if not _reservar_fase(clave, ("instalando",), "instalando", archivo):
                return {"ok": False, "motivo": "ya hay una instalacion de mods en curso"}
            es_rollback = ruta == "/api/mods/rollback"

            def trabajo() -> None:
                try:
                    if es_rollback:
                        r = mods.rollback(instancias.juego(ident), archivo, version_id=version_id,
                                          decir=lambda etapa, detalle="": _fase(clave, "instalando", f"{etapa} {detalle}".strip()))
                        _fase(clave, "listo", f"volvio a {r.get('version') or archivo}")
                    else:
                        r = mods.actualizar(
                            instancias.juego(ident), archivo, _mc_de(instancia),
                            str(instancia.get("cargador") or "vanilla"), version_id=version_id,
                            decir=lambda etapa, detalle="": _fase(clave, "instalando", f"{etapa} {detalle}".strip()))
                        _fase(clave, "listo", f"actualizado a {r.get('version') or archivo}"
                              if r.get("actualizado") else (r.get("motivo") or "al dia"))
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

            threading.Thread(target=trabajo, daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/java/instalar":
            try:
                mayor = int(cuerpo.get("mayor", 21))
            except (TypeError, ValueError) as fallo:
                raise ValueError("version de Java invalida") from fallo
            if mayor < 8 or mayor > 30:
                raise ValueError("solo se puede instalar Java entre 8 y 30")
            clave = f"java-{mayor}"
            if not _reservar_fase(clave, ("bajando",), "bajando", f"Java {mayor} · 0%"):
                return {"ok": False, "motivo": f"Java {mayor} ya se está descargando"}

            def trabajo() -> None:
                try:
                    def avance(leido: int, total: int) -> None:
                        porcentaje = int(leido * 100 / total) if total else 0
                        _fase(clave, "bajando", f"Java {mayor} · {porcentaje}%")

                    resultado = java.instalar(DATOS, mayor, progreso=avance)
                    _fase(clave, "listo", resultado["ruta"])
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

            threading.Thread(target=trabajo, daemon=True).start()
            return {"ok": True, "mayor": mayor}

        if ruta == "/api/gpu":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            elegida = str(cuerpo.get("gpu", "") or "")
            exe = _java_de(ident)
            if exe is None:
                return {"ok": False, "motivo": "no hay Java instalado para esa instancia"}
            lista = gpu.detectar(refrescar=True)
            if elegida:
                gpu.aplicar(exe, elegida, lista)
            else:
                gpu.limpiar(exe)
            instancias.ajustar(ident, {"graficos": elegida})
            actual = gpu.leer(exe)["nivel"]
            return {"ok": True, "preferido": elegida, "actual": actual,
                    "resumen": gpu.resumen(lista, elegida, actual)}

        if ruta == "/api/recursos/activar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)
            activo = bool(cuerpo.get("activo", True))
            estado = recursos.activar(juego, str(cuerpo.get("archivo", "")), activo)
            return {"ok": True, **estado}

        if ruta == "/api/recursos/instalar":
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            juego = instancias.juego(ident)
            slug = str(cuerpo.get("slug") or "").strip()
            if not slug:
                raise ValueError("falta el recurso")
            tipo = str(cuerpo.get("tipo") or "resourcepack").strip().lower()
            mc = _mc_de(instancia)
            if tipo == "shader":
                req = shaders.requisito(instancia.get("cargador") or "vanilla", mc)
                if not req.get("ok"):
                    return {"ok": False, "motivo": req.get("texto") or "shaders no disponibles"}
                resultado = shaders.instalar_modrinth(juego, slug, mc=mc)
            else:
                resultado = recursos.instalar(juego, slug, mc=mc)
            return {"ok": True, **resultado}

        if ruta == "/api/shaders":
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            juego = instancias.juego(ident)
            if cuerpo.get("pack"):
                req = shaders.requisito(instancia.get("cargador") or "vanilla", _mc_de(instancia))
                if not req.get("ok"):
                    return {"ok": False, "motivo": req.get("texto") or "shaders no disponibles"}
                try:
                    shaders.asegurar_motor(
                        juego, str(instancia.get("cargador") or ""), _mc_de(instancia))
                except Exception as fallo:  # noqa: BLE001
                    return {"ok": False, "motivo": f"no se pudo instalar el motor de shaders: {fallo}"}
                estado_pack = shaders.activar_pack(juego, str(cuerpo.get("pack")))
                instancias.ajustar(ident, {"shaders": True})
                return {"ok": True, **estado_pack, "resumen": shaders.resumen(juego),
                        "requisito": req}
            activo = bool(cuerpo.get("activo"))
            req = shaders.requisito(instancia.get("cargador") or "vanilla", _mc_de(instancia))
            if activo and not req.get("ok"):
                return {"ok": False, "motivo": req.get("texto") or "shaders no disponibles"}
            if activo:
                try:
                    shaders.asegurar_motor(
                        juego, str(instancia.get("cargador") or ""), _mc_de(instancia))
                except Exception as fallo:  # noqa: BLE001
                    return {"ok": False, "motivo": f"no se pudo instalar el motor de shaders: {fallo}"}
                shaders.instalar(juego, mc=_mc_de(instancia))
                estado_pack = shaders.activar(juego, True)
            else:
                estado_pack = shaders.activar(juego, False)
            instancias.ajustar(ident, {"shaders": activo})
            return {"ok": True, **estado_pack,
                    "resumen": shaders.resumen(juego),
                    "requisito": req}

        if ruta.startswith("/api/mundos/"):
            accion = ruta.rsplit("/", 1)[-1]
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)

            if accion == "respaldar":
                resultado = mundos.respaldar(juego, str(cuerpo.get("carpeta", "")),
                                             DATOS / "respaldos")
                return {"ok": True, **resultado}

            if accion == "duplicar":
                return {"ok": True, "mundo": mundos.duplicar(juego, str(cuerpo.get("carpeta", "")))}

            if accion == "borrar":
                mundos.borrar(juego, str(cuerpo.get("carpeta", "")), DATOS / "papelera")
                return {"ok": True}

            if accion == "abrir":
                _abrir(mundos.ruta_mundo(juego, str(cuerpo.get("carpeta", ""))))
                return {"ok": True}

        if ruta == "/api/servidores/agregar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)
            return {"ok": True, "servidor": servidores.agregar(
                juego, str(cuerpo.get("nombre", "")), str(cuerpo.get("ip", "")))}

        if ruta == "/api/servidores/borrar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)
            return {"ok": servidores.borrar(juego, str(cuerpo.get("ip", "")))}

        if ruta == "/api/musica/listas":
            guardado = musica.guardar_listas(DATOS, {
                "favoritos": cuerpo.get("favoritos"),
                "listas": cuerpo.get("listas"),
            })
            return {"ok": True, **guardado}

        if ruta == "/api/musica/importar":
            url_lista = str(cuerpo.get("url") or "").strip()
            destino = str(cuerpo.get("destino") or "lista").strip().lower()
            nombre_custom = str(cuerpo.get("nombre") or "").strip()[:60]
            try:
                limite = int(cuerpo.get("limite") or 100)
            except (TypeError, ValueError):
                limite = 100
            importada = musica.importar_playlist(DATOS, url_lista, limite)
            actual = musica.listas(DATOS)
            favoritos = list(actual["favoritos"])
            listas_guardadas = list(actual["listas"])
            agregadas = 0
            if destino == "favoritos":
                ids = {c["id"] for c in favoritos}
                nuevas = []
                for c in importada["canciones"]:
                    if c["id"] not in ids:
                        ids.add(c["id"])
                        nuevas.append(c)
                favoritos = nuevas + favoritos
                agregadas = len(nuevas)
                nombre_final = "Favoritos"
            else:
                nombre_final = nombre_custom or importada["titulo"]
                existente = next(
                    (l for l in listas_guardadas if l["nombre"].lower() == nombre_final.lower()),
                    None,
                )
                if existente is None:
                    listas_guardadas.append({"nombre": nombre_final, "canciones": importada["canciones"]})
                    agregadas = len(importada["canciones"])
                else:
                    ids = {c["id"] for c in existente["canciones"]}
                    for c in importada["canciones"]:
                        if c["id"] not in ids:
                            ids.add(c["id"])
                            existente["canciones"].append(c)
                            agregadas += 1
                    nombre_final = existente["nombre"]
            guardado = musica.guardar_listas(DATOS, {
                "favoritos": favoritos,
                "listas": listas_guardadas,
            })
            return {
                "ok": True,
                "titulo": nombre_final,
                "origen": importada["titulo"],
                "destino": destino,
                "agregadas": agregadas,
                "total": importada["total"],
                **guardado,
            }

        if ruta == "/api/spotify/audio":
            pistas = cuerpo.get("pistas")
            if not isinstance(pistas, list) or not pistas:
                raise ValueError("faltan las pistas de Spotify")
            try:
                limite = int(cuerpo.get("limite") or 12)
            except (TypeError, ValueError):
                limite = 12
            return {"ok": True, **spotify.resolver_audio(DATOS, pistas, limite)}

        if ruta == "/api/fondo/elegir":
            elegido = fondo.elegir_con_dialogo()
            if elegido is None:
                return {"ok": True, "cancelado": True,
                        **fondo.estado(DATOS, instancias.ajustes)}
            nuevo = fondo.instalar(DATOS, elegido)
            instancias.cambiar_ajustes({"fondo": nuevo})
            return {"ok": True, **fondo.estado(DATOS, instancias.ajustes)}

        if ruta == "/api/fondo/quitar":
            instancias.cambiar_ajustes({"fondo": None})
            fondo.quitar(DATOS)
            return {"ok": True, **fondo.estado(DATOS, instancias.ajustes)}

        if ruta.startswith("/api/telefono/"):
            # Serializado con el cerrojo del servidor: la revocacion y el alta
            # no pueden cruzarse, y la clave emisora se revalida dentro.
            with cerrojo:
                if not self._es_admin({}, permitir_query=False):
                    raise _Prohibido("solo la clave principal de la PC puede administrar telefonos")
                return self._telefono_admin(ruta, cuerpo)

        if ruta == "/api/abrir":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            que = str(cuerpo.get("que", "juego"))
            base = instancias.juego(ident)
            if que == "mundos":
                base = instancias.mundos(ident)
            elif que == "mods":
                base = base / "mods"
                base.mkdir(parents=True, exist_ok=True)
            _abrir(base)
            return {"ok": True}

        return {"ok": False, "motivo": "ruta desconocida"}

    def _telefono_admin(self, ruta: str, cuerpo: dict):
        esquema = "https" if HTTPS else "http"
        if ruta == "/api/telefono/dispositivos":
            puerto = int(self.server.server_address[1])
            nuevo = remoto.crear_dispositivo(DATOS, str(cuerpo.get("nombre") or ""))
            nuevo["enlace"] = remoto.direccion_telefono("0.0.0.0", puerto, nuevo["token"], esquema)
            return {"ok": True, "dispositivo": nuevo}
        if ruta == "/api/telefono/dispositivos/revocar":
            return {"ok": True,
                    "revocado": remoto.revocar_dispositivo(DATOS, str(cuerpo.get("id") or ""))}
        if ruta == "/api/telefono/dispositivos/rotar":
            puerto = int(self.server.server_address[1])
            item = remoto.rotar_dispositivo(DATOS, str(cuerpo.get("id") or ""),
                                            str(cuerpo.get("nombre") or ""))
            item["enlace"] = remoto.direccion_telefono("0.0.0.0", puerto, item["token"], esquema)
            return {"ok": True, "dispositivo": item}
        if ruta == "/api/telefono/principal/rotar":
            if not TOKENS_AUTO:
                return {"ok": False, "motivo": "el token principal esta fijado por --token o "
                                               "VESPERA_TOKEN; no hay archivo que rotar"}
            puerto = int(self.server.server_address[1])
            nuevo = remoto.rotar_token(DATOS)
            return {"ok": True, "enlace": remoto.direccion_telefono("0.0.0.0", puerto, nuevo, esquema)}
        raise KeyError(ruta)


def main() -> int:
    global TOKEN, TOKENS, TOKENS_AUTO, DEV, HTTPS

    ap = argparse.ArgumentParser(description="Servidor local de Vespera")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1",
                    help="interfaz donde escuchar; 0.0.0.0 para la red local")
    ap.add_argument("--token", default="",
                    help="clave para la red local; si falta se usa o crea datos/token-telefono.txt")
    ap.add_argument("--puerto-archivo", default="",
                    help="archivo donde escribir el puerto real (para la ventana de escritorio)")
    ap.add_argument("--dev", action="store_true",
                    help="muestra herramientas de desarrollo (no visibles para jugadores)")
    ap.add_argument("--https", action="store_true",
                    help="HTTPS autofirmado (certificado en datos/tls/; solo por linea de comandos)")
    args = ap.parse_args()

    UI.mkdir(exist_ok=True)
    DATOS.mkdir(exist_ok=True)
    DEV = desarrollo.activo(DATOS)
    pedido = (args.token or "").strip()
    entorno = (os.environ.get("VESPERA_TOKEN", "") or "").strip()
    modo = remoto.modo_token(args.host, pedido, entorno)
    TOKENS_AUTO = modo == "auto"
    if modo == "local":
        TOKENS = None
        TOKEN = None
    elif modo == "auto":
        TOKENS = []
        TOKEN = remoto.token_guardado(DATOS)
    else:
        TOKENS = [pedido or entorno]
        TOKEN = TOKENS[0]
    try:
        servidor = ThreadingHTTPServer((args.host, args.puerto), Manejador)
    except OSError as fallo:
        print(f"no pude abrir {args.host}:{args.puerto}: {fallo}", flush=True)
        return 1
    if args.https:
        listo = tls.asegurar(DATOS)
        if not listo.get("ok") or tls.activar(servidor, DATOS) is None:
            print(f"HTTPS no disponible: {listo.get('motivo') or 'certificado invalido'}; no arranco en HTTP sin cifrar",
                  flush=True)
            servidor.server_close()
            return 1
        HTTPS = True
    puerto = servidor.server_address[1]
    if args.puerto_archivo:
        try:
            archivo_puerto = Path(args.puerto_archivo)
            archivo_puerto.parent.mkdir(parents=True, exist_ok=True)
            temporal = archivo_puerto.with_name(archivo_puerto.name + ".tmp")
            temporal.write_text(str(puerto), encoding="utf-8")
            temporal.replace(archivo_puerto)
        except OSError:
            pass
    print(f"Vespera en {'https' if HTTPS else 'http'}://127.0.0.1:{puerto}", flush=True)
    enlace = remoto.direccion_telefono(args.host, puerto, TOKEN, "https" if HTTPS else "http")
    if enlace:
        print(f"Telefono: {enlace}", flush=True)
        print(remoto.aviso_red(HTTPS), flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\ncerrando")
    finally:
        try:
            servidores_locales.detener_todos()
        except Exception:  # noqa: BLE001
            pass
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
