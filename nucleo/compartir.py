"""Compartir un servidor local por LAN (V17).

El anfitrion arma un manifiesto con los mods y configs de su servidor, lo
guarda bajo una clave de invitacion y entrega un codigo corto. Otra PC lee el
manifiesto por HTTP en la red local, crea una instancia con el mismo cargador
y baja cada archivo verificando su SHA-512. Los mods que existen en Modrinth
se bajan del CDN con la allowlist de siempre; los locales y los configs salen
del backend del anfitrion.

El codigo de invitacion solo lleva id, host, puerto y clave (nunca rutas ni
secretos del sistema). Las rutas del manifiesto se limitan a ``mods/`` y
``config/``, sin traversal, ADS ni nombres reservados de Windows.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from . import modrinth, mods, remoto, servidor_local

PREFIJO = "VSP1-"
CARPETA = "compartidos"
MAX_ARCHIVOS = 800
MAX_BYTES_ARCHIVO = 512 * 1024 * 1024
MAX_BYTES_TOTAL = 2 * 1024 * 1024 * 1024
MAX_CONFIG = 64 * 1024 * 1024
MAX_MANIFIESTO = 2 * 1024 * 1024
MAX_CODIGO = 4096
TIMEOUT = 30.0
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_CLAVE_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_MC_RE = re.compile(r"^[A-Za-z0-9._+-]{1,40}$")
_SHA_RE = re.compile(r"^[0-9a-f]{128}$")
_RAIZ_PROHIBIDA = set('<>:"|?*')
_RESERVADOS_WIN = frozenset({
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
})
_REDES_LAN = tuple(ipaddress.ip_network(red) for red in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
    "169.254.0.0/16", "100.64.0.0/10", "fc00::/7", "fe80::/10", "::1/128",
))


class FalloCompartir(Exception):
    pass


# ------------------------------------------------------------------ utilidades
def _ip_lan(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(str(host or "").strip())
    except ValueError:
        return False
    return any(ip in red for red in _REDES_LAN)


def host_publico(bind_host: str) -> str:
    """Host que va en el codigo: la IP de la PC si escucha en red, si no loopback."""
    bind_host = str(bind_host or "").strip()
    if not bind_host or remoto.es_local(bind_host):
        return "127.0.0.1"
    limpio = bind_host.strip("[]")
    if _ip_lan(limpio):
        return limpio
    ip = remoto.ip_local()
    if _ip_lan(ip):
        return ip
    return "127.0.0.1"


def _parte_ok(parte: str) -> bool:
    if not parte or parte in (".", "..") or len(parte) > 120:
        return False
    if any(ord(c) < 32 for c in parte):
        return False
    if any(c in _RAIZ_PROHIBIDA for c in parte):
        return False
    if parte != parte.rstrip(" ."):
        return False
    return parte.split(".", 1)[0].lower() not in _RESERVADOS_WIN


def _ruta_relativa(rel: str) -> str:
    """Valida una ruta de cliente: solo mods/<archivo> o config/... segura."""
    if not isinstance(rel, str) or not rel or len(rel) > 240:
        raise FalloCompartir("ruta de archivo invalida")
    normal = rel.replace("\\", "/")
    if normal.startswith("/") or "\\" in normal or ":" in normal:
        raise FalloCompartir("ruta de archivo invalida")
    partes = normal.split("/")
    if len(partes) < 2 or not all(_parte_ok(p) for p in partes):
        raise FalloCompartir("ruta de archivo invalida")
    if partes[0] == "mods" and len(partes) != 2:
        raise FalloCompartir("ruta de mod invalida")
    if partes[0] not in ("mods", "config"):
        raise FalloCompartir("ruta fuera de mods/ o config/")
    return "/".join(partes)


def ruta_destino(base: Path, rel: str) -> Path:
    """Resuelve una ruta del manifiesto dentro de la carpeta del cliente."""
    normal = _ruta_relativa(rel)
    base_res = Path(base).resolve()
    destino = (base_res / Path(*normal.split("/"))).resolve()
    if base_res not in destino.parents:
        raise FalloCompartir("ruta de archivo invalida")
    return destino


def ruta_servida(datos: Path, servidor_ident: str, rel: str) -> Path:
    """Resuelve un archivo del anfitrion dentro de su carpeta de servidor."""
    if not isinstance(servidor_ident, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,80}", servidor_ident):
        raise FalloCompartir("servidor invalido")
    normal = _ruta_relativa(rel)
    base = (Path(datos) / "servidores-locales" / servidor_ident).resolve()
    destino = (base / Path(*normal.split("/"))).resolve()
    if base not in destino.parents:
        raise FalloCompartir("ruta de archivo invalida")
    return destino


def _hash_archivo(ruta: Path) -> str:
    h = hashlib.sha512()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


# ------------------------------------------------------------------ manifiesto
def _url_modrinth(item: dict, mc: str, cargador: str, sha_local: str) -> str:
    """URL de Modrinth solo si el hash del CDN coincide con el jar local."""
    if not item.get("version_id"):
        return ""
    try:
        version = modrinth.version_por_id(str(item["version_id"]))
        archivo = modrinth.archivo(version)
    except Exception:  # noqa: BLE001 - sin red o sin version: se comparte por LAN
        return ""
    hashes = archivo.get("hashes") or {}
    url = str(archivo.get("url") or "")
    if str(hashes.get("sha512") or "").lower() != sha_local.lower():
        return ""
    if not url or not modrinth.url_permitida(url):
        return ""
    return url


def _mods_a_archivos(carpeta: Path, mc: str, cargador: str) -> tuple[list[dict], list[dict]]:
    archivos: list[dict] = []
    registros: list[dict] = []
    for item in mods.listar(carpeta):
        nombre = str(item.get("archivo") or "")
        try:
            normal = _ruta_relativa(f"mods/{nombre}")
        except FalloCompartir:
            continue
        ruta = carpeta / "mods" / nombre
        if not ruta.is_file() or ruta.is_symlink():
            continue
        if ruta.stat().st_size > MAX_BYTES_ARCHIVO:
            continue
        sha = _hash_archivo(ruta)
        url = _url_modrinth(item, mc, cargador, sha)
        entrada = {
            "ruta": normal,
            "sha512": sha,
            "bytes": ruta.stat().st_size,
            "origen": "modrinth" if url else "lan",
        }
        if url:
            entrada["url"] = url
        archivos.append(entrada)
        registros.append({
            "ruta": normal,
            "archivo": nombre,
            "titulo": str(item.get("titulo") or nombre),
            "slug": str(item.get("slug") or ""),
            "id": str(item.get("id") or ""),
            "version_id": str(item.get("version_id") or ""),
            "version": str(item.get("version") or ""),
            "activo": bool(item.get("activo", True)),
            "sha512": sha,
        })
    return archivos, registros


def _configs_a_archivos(carpeta: Path, decir=None) -> list[dict]:
    say = decir or (lambda *a, **k: None)
    base = carpeta / "config"
    if not base.is_dir():
        return []
    salida: list[dict] = []
    total = 0
    for ruta in sorted(base.rglob("*"), key=lambda p: p.as_posix().lower()):
        if len(salida) >= MAX_ARCHIVOS:
            break
        if ruta.is_symlink() or not ruta.is_file():
            continue
        rel = ruta.relative_to(carpeta).as_posix()
        try:
            normal = _ruta_relativa(rel)
        except FalloCompartir:
            continue
        if servidor_local_es_secreto(normal):
            continue
        tamano = ruta.stat().st_size
        if tamano > MAX_CONFIG or total + tamano > MAX_BYTES_TOTAL:
            continue
        say("anotando", normal)
        salida.append({
            "ruta": normal,
            "sha512": _hash_archivo(ruta),
            "bytes": tamano,
            "origen": "lan",
        })
        total += tamano
    return salida


def servidor_local_es_secreto(rel: str) -> bool:
    """Archivos de config que huelen a credenciales no se comparten."""
    partes = [p for p in str(rel).replace("\\", "/").split("/") if p]
    if not partes:
        return False
    nombre = partes[-1].lower()
    ext = (".pem", ".key", ".p12", ".pfx", ".env", ".jks", ".keystore", ".ppk", ".kdbx")
    if nombre == ".env" or nombre.startswith(".env.") or nombre.endswith(ext):
        return True
    carpetas = ("secrets", ".ssh", ".gnupg", ".aws")
    if any(p.lower() in carpetas for p in partes[:-1]):
        return True
    claves = ("api_key", "apikey", "api-key", "token", "secret", "password",
              "passwd", "credential", "creds", "credencial", "auth")
    return any(clave in nombre for clave in claves)


def crear_manifiesto(carpeta: Path, info: dict, decir=None) -> dict:
    """Arma el manifiesto de mods y configs del cliente para un servidor local."""
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        raise FalloCompartir("no esta la carpeta del servidor")
    nombre = str(info.get("nombre") or "").strip()
    if not nombre or len(nombre) > 80:
        raise FalloCompartir("nombre de servidor invalido")
    mc = str(info.get("mc") or "").strip()
    if not _MC_RE.fullmatch(mc):
        raise FalloCompartir("version de Minecraft invalida")
    cargador = str(info.get("cargador") or "vanilla").strip().lower()
    if cargador not in servidor_local.CARGADORES:
        raise FalloCompartir("cargador no soportado")
    cargador_version = str(info.get("cargador_version") or "").strip()
    if cargador != "vanilla" and not _MC_RE.fullmatch(cargador_version):
        raise FalloCompartir("falta la version del cargador")
    if cargador == "vanilla":
        cargador_version = ""
    archivos, registros = _mods_a_archivos(carpeta, mc, cargador)
    archivos.extend(_configs_a_archivos(carpeta, decir=decir))
    if len(archivos) > MAX_ARCHIVOS:
        raise FalloCompartir("el servidor tiene demasiados archivos para compartir")
    total = sum(int(a["bytes"]) for a in archivos)
    if total > MAX_BYTES_TOTAL:
        raise FalloCompartir("los archivos del servidor superan el limite de 2 GB")
    try:
        puerto_mc = int(info.get("puerto") or 25565)
    except (TypeError, ValueError) as fallo:
        raise FalloCompartir("puerto de Minecraft invalido") from fallo
    if not 1 <= puerto_mc <= 65535:
        raise FalloCompartir("puerto de Minecraft invalido")
    manifiesto = {
        "version": 1,
        "nombre": nombre,
        "mc": mc,
        "cargador": cargador,
        "cargador_version": cargador_version,
        "servidor": {
            "puerto": puerto_mc,
            "online_mode": bool(info.get("online_mode", False)),
            "dificultad": str(info.get("difficulty") or "normal"),
            "max_jugadores": int(info.get("max_jugadores") or 8),
        },
        "archivos": archivos,
        "mods": registros,
        "creado": datetime.now().isoformat(timespec="seconds"),
    }
    return validar_manifiesto(manifiesto)


def validar_manifiesto(datos: dict) -> dict:
    """Rechaza manifiestos con rutas, hashes, URLs o tamanos fuera de contrato."""
    if not isinstance(datos, dict) or datos.get("version") != 1:
        raise FalloCompartir("manifiesto invalido")
    nombre = datos.get("nombre")
    if not isinstance(nombre, str) or not nombre.strip() or len(nombre) > 80:
        raise FalloCompartir("manifiesto sin nombre valido")
    mc = datos.get("mc")
    if not isinstance(mc, str) or not _MC_RE.fullmatch(mc):
        raise FalloCompartir("manifiesto con Minecraft invalido")
    cargador = datos.get("cargador")
    if cargador not in servidor_local.CARGADORES:
        raise FalloCompartir("manifiesto con cargador invalido")
    cv = datos.get("cargador_version") or ""
    if cargador != "vanilla" and (not isinstance(cv, str) or not _MC_RE.fullmatch(cv)):
        raise FalloCompartir("manifiesto sin version de cargador")
    servidor = datos.get("servidor")
    if not isinstance(servidor, dict):
        raise FalloCompartir("manifiesto sin datos del servidor")
    try:
        puerto_mc = int(servidor.get("puerto"))
        max_jugadores = int(servidor.get("max_jugadores") or 8)
    except (TypeError, ValueError) as fallo:
        raise FalloCompartir("manifiesto con puerto invalido") from fallo
    if not 1 <= puerto_mc <= 65535 or not 1 <= max_jugadores <= 100:
        raise FalloCompartir("manifiesto con puerto invalido")
    archivos = datos.get("archivos")
    if not isinstance(archivos, list) or len(archivos) > MAX_ARCHIVOS:
        raise FalloCompartir("manifiesto con lista de archivos invalida")
    vistos: set[str] = set()
    total = 0
    limpios: list[dict] = []
    for entrada in archivos:
        if not isinstance(entrada, dict):
            raise FalloCompartir("manifiesto con archivo invalido")
        ruta = _ruta_relativa(entrada.get("ruta"))
        clave = ruta.casefold()
        if clave in vistos:
            raise FalloCompartir(f"el manifiesto repite {ruta}")
        vistos.add(clave)
        sha = str(entrada.get("sha512") or "").lower()
        if not _SHA_RE.fullmatch(sha):
            raise FalloCompartir(f"hash invalido para {ruta}")
        try:
            tamano = int(entrada.get("bytes"))
        except (TypeError, ValueError) as fallo:
            raise FalloCompartir(f"tamano invalido para {ruta}") from fallo
        if tamano < 0 or tamano > MAX_BYTES_ARCHIVO:
            raise FalloCompartir(f"tamano invalido para {ruta}")
        total += tamano
        if total > MAX_BYTES_TOTAL:
            raise FalloCompartir("el manifiesto supera el limite de 2 GB")
        origen = entrada.get("origen")
        if origen not in ("modrinth", "lan"):
            raise FalloCompartir(f"origen invalido para {ruta}")
        limpio = {"ruta": ruta, "sha512": sha, "bytes": tamano, "origen": origen}
        if origen == "modrinth":
            url = str(entrada.get("url") or "")
            if not url or not modrinth.url_permitida(url):
                raise FalloCompartir(f"url invalida para {ruta}")
            limpio["url"] = url
        limpios.append(limpio)
    por_ruta = {a["ruta"]: a for a in limpios}
    mods_lista = datos.get("mods")
    if not isinstance(mods_lista, list) or len(mods_lista) > MAX_ARCHIVOS:
        raise FalloCompartir("manifiesto con mods invalidos")
    limpios_mods: list[dict] = []
    for item in mods_lista:
        if not isinstance(item, dict):
            raise FalloCompartir("manifiesto con mod invalido")
        ruta = _ruta_relativa(item.get("ruta"))
        if not ruta.startswith("mods/") or ruta not in por_ruta:
            raise FalloCompartir("mod del manifiesto sin archivo")
        archivo = por_ruta[ruta]
        sha = str(item.get("sha512") or "").lower()
        if sha != archivo["sha512"]:
            raise FalloCompartir("hash de mod distinto al archivo")
        nombre_archivo = ruta.split("/", 1)[1]
        if str(item.get("archivo") or "") != nombre_archivo:
            raise FalloCompartir("nombre de mod distinto a la ruta")
        limpios_mods.append({
            "ruta": ruta,
            "archivo": nombre_archivo,
            "titulo": str(item.get("titulo") or nombre_archivo)[:120],
            "slug": str(item.get("slug") or "")[:120],
            "id": str(item.get("id") or "")[:120],
            "version_id": str(item.get("version_id") or "")[:120],
            "version": str(item.get("version") or "")[:120],
            "activo": bool(item.get("activo", True)),
            "sha512": sha,
        })
    salida = {
        "version": 1,
        "nombre": nombre.strip(),
        "mc": mc,
        "cargador": cargador,
        "cargador_version": cv,
        "creado": str(datos.get("creado") or "")[:40],
    }
    salida["servidor"] = {
        "puerto": puerto_mc,
        "online_mode": bool(servidor.get("online_mode", False)),
        "dificultad": str(servidor.get("dificultad") or "normal")[:20],
        "max_jugadores": max_jugadores,
    }
    salida["archivos"] = limpios
    salida["mods"] = limpios_mods
    return salida


# ------------------------------------------------------------------ invitacion
def crear_codigo(ident: str, host: str, puerto: int, clave: str) -> str:
    if not _ID_RE.fullmatch(str(ident or "")):
        raise FalloCompartir("id de invitacion invalido")
    if not _ip_lan(host):
        raise FalloCompartir("host de invitacion invalido")
    if not _CLAVE_RE.fullmatch(str(clave or "")):
        raise FalloCompartir("clave de invitacion invalida")
    try:
        puerto = int(puerto)
    except (TypeError, ValueError) as fallo:
        raise FalloCompartir("puerto de invitacion invalido") from fallo
    if not 1 <= puerto <= 65535:
        raise FalloCompartir("puerto de invitacion invalido")
    carga = {"v": 1, "id": ident, "host": host, "puerto": puerto, "clave": clave}
    crudo = json.dumps(carga, separators=(",", ":"), sort_keys=True).encode("utf-8")
    cuerpo = base64.urlsafe_b64encode(zlib_compress(crudo)).decode("ascii").rstrip("=")
    return PREFIJO + cuerpo


def zlib_compress(datos: bytes) -> bytes:
    import zlib

    return zlib.compress(datos, 9)


def _zlib_decompress(datos: bytes) -> bytes:
    import zlib

    descompresor = zlib.decompressobj()
    salida = descompresor.decompress(datos, MAX_CODIGO)
    if descompresor.unconsumed_tail or not descompresor.eof:
        raise FalloCompartir("codigo de invitacion invalido")
    return salida


def leer_codigo(codigo: str) -> dict:
    texto = re.sub(r"\s+", "", str(codigo or ""))
    if not texto.startswith(PREFIJO) or len(texto) > MAX_CODIGO:
        raise FalloCompartir("codigo de invitacion invalido")
    cuerpo = texto[len(PREFIJO):]
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,3000}", cuerpo):
        raise FalloCompartir("codigo de invitacion invalido")
    try:
        crudo = _zlib_decompress(base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4)))
        datos = json.loads(crudo.decode("utf-8"))
    except FalloCompartir:
        raise
    except Exception as fallo:
        raise FalloCompartir("codigo de invitacion invalido") from fallo
    if not isinstance(datos, dict) or datos.get("v") != 1:
        raise FalloCompartir("codigo de invitacion invalido")
    ident = str(datos.get("id") or "")
    host = str(datos.get("host") or "")
    clave = str(datos.get("clave") or "")
    try:
        puerto = int(datos.get("puerto"))
    except (TypeError, ValueError) as fallo:
        raise FalloCompartir("codigo de invitacion invalido") from fallo
    if not _ID_RE.fullmatch(ident) or not _ip_lan(host):
        raise FalloCompartir("codigo de invitacion invalido")
    if not _CLAVE_RE.fullmatch(clave) or not 1 <= puerto <= 65535:
        raise FalloCompartir("codigo de invitacion invalido")
    visible = f"[{host}]" if ":" in host else host
    return {
        "id": ident,
        "host": host,
        "puerto": puerto,
        "clave": clave,
        "base": f"http://{visible}:{puerto}",
    }


# ------------------------------------------------------------------ almacen
def _carpeta(datos: Path) -> Path:
    destino = Path(datos) / CARPETA
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def guardar_recurso(datos: Path, servidor_ident: str, clave: str, manifiesto: dict) -> str:
    """Guarda el manifiesto bajo una clave y devuelve el id publico."""
    if not isinstance(servidor_ident, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,80}", servidor_ident):
        raise FalloCompartir("servidor invalido")
    if not _CLAVE_RE.fullmatch(str(clave or "")):
        raise FalloCompartir("clave de invitacion invalida")
    limpio = validar_manifiesto(manifiesto)
    ident = secrets.token_hex(8)
    registro = {
        "version": 1,
        "id": ident,
        "servidor": servidor_ident,
        "clave_hash": hashlib.sha256(clave.encode("utf-8")).hexdigest(),
        "creado": int(time.time()),
        "manifiesto": limpio,
    }
    ruta = _carpeta(datos) / f"{ident}.json"
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(registro, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)
    return ident


def _registro(datos: Path, ident: str, clave: str) -> dict:
    ident = str(ident or "").strip()
    clave = str(clave or "").strip()
    if not _ID_RE.fullmatch(ident) or not _CLAVE_RE.fullmatch(clave):
        raise FalloCompartir("invitacion no valida")
    ruta = Path(datos) / CARPETA / f"{ident}.json"
    try:
        registro = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as fallo:
        raise FalloCompartir("invitacion no valida") from fallo
    if not isinstance(registro, dict) or registro.get("id") != ident:
        raise FalloCompartir("invitacion no valida")
    esperado = str(registro.get("clave_hash") or "")
    actual = hashlib.sha256(clave.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(esperado, actual):
        raise FalloCompartir("invitacion no valida")
    return registro


def cargar_recurso(datos: Path, ident: str, clave: str) -> dict:
    registro = _registro(datos, ident, clave)
    registro["manifiesto"] = validar_manifiesto(registro.get("manifiesto"))
    return registro


def resolver_archivo(datos: Path, ident: str, clave: str, indice) -> tuple[Path, str, int]:
    registro = cargar_recurso(datos, ident, clave)
    try:
        indice = int(indice)
    except (TypeError, ValueError) as fallo:
        raise FalloCompartir("indice de archivo invalido") from fallo
    archivos = registro["manifiesto"]["archivos"]
    if indice < 0 or indice >= len(archivos):
        raise FalloCompartir("indice de archivo invalido")
    entrada = archivos[indice]
    ruta = ruta_servida(datos, registro["servidor"], entrada["ruta"])
    return ruta, entrada["sha512"], int(entrada["bytes"])


def crear_invitacion(datos: Path, ident_servidor: str, carpeta: Path, info: dict,
                     bind_host: str, puerto_launcher: int, decir=None) -> dict:
    manifiesto = crear_manifiesto(carpeta, info, decir=decir)
    clave = secrets.token_urlsafe(24)
    ident = guardar_recurso(datos, ident_servidor, clave, manifiesto)
    host = host_publico(bind_host)
    codigo = crear_codigo(ident, host, puerto_launcher, clave)
    total = sum(int(a["bytes"]) for a in manifiesto["archivos"])
    configs = sum(1 for a in manifiesto["archivos"] if a["ruta"].startswith("config/"))
    en_red = bool(bind_host) and not remoto.es_local(str(bind_host))
    aviso = "" if en_red else (
        "Este Vespera escucha solo en tu PC. Para invitar a otra PC, inicia el "
        "backend en la red local (--host 0.0.0.0) y vuelve a compartir.")
    return {
        "id": ident,
        "codigo": codigo,
        "manifiesto": manifiesto,
        "en_red": en_red,
        "aviso": aviso,
        "resumen": {
            "mods": len(manifiesto["mods"]),
            "configs": configs,
            "archivos": len(manifiesto["archivos"]),
            "bytes": total,
            "mb": round(total / 1048576, 1),
        },
    }


# ------------------------------------------------------------------ unirse
class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _pedir(url: str, cabeceras: dict, timeout: float = 12.0):
    peticion = urllib.request.Request(url, headers=cabeceras)
    abridor = urllib.request.build_opener(_SinRedireccion)
    return abridor.open(peticion, timeout=timeout)


def _leer_json_remoto(conexion: dict, timeout: float = 12.0) -> dict:
    url = (f"{conexion['base']}/api/compartir/manifiesto?"
           f"id={quote(conexion['id'])}")
    cabeceras = {"X-Vespera-Compartir": conexion["clave"],
                 "Accept": "application/json"}
    try:
        with _pedir(url, cabeceras, timeout) as respuesta:
            if respuesta.status != 200:
                raise FalloCompartir("el anfitrion no acepto la invitacion")
            crudo = respuesta.read(MAX_MANIFIESTO + 1)
    except urllib.error.HTTPError as fallo:
        raise FalloCompartir("el anfitrion no acepto la invitacion") from fallo
    except (urllib.error.URLError, TimeoutError, OSError) as fallo:
        raise FalloCompartir("no se pudo hablar con el anfitrion por LAN") from fallo
    if len(crudo) > MAX_MANIFIESTO:
        raise FalloCompartir("el manifiesto del anfitrion es demasiado grande")
    try:
        datos = json.loads(crudo.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as fallo:
        raise FalloCompartir("el anfitrion respondio algo invalido") from fallo
    if not isinstance(datos, dict) or not datos.get("ok"):
        raise FalloCompartir("el anfitrion no entrego el manifiesto")
    return validar_manifiesto(datos.get("manifiesto"))


def leer_invitacion(datos: Path, codigo: str) -> tuple[dict, dict]:
    conexion = leer_codigo(codigo)
    manifiesto = _leer_json_remoto(conexion)
    return conexion, manifiesto


def _bajar_lan(conexion: dict, indice: int, destino: Path, sha_esperado: str,
               bytes_esperados: int, decir=None, timeout: float = 300.0) -> None:
    say = decir or (lambda *a, **k: None)
    url = (f"{conexion['base']}/api/compartir/archivo?"
           f"id={quote(conexion['id'])}&indice={int(indice)}")
    cabeceras = {"X-Vespera-Compartir": conexion["clave"]}
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.is_file() and _hash_archivo(destino) == sha_esperado:
        return
    temporal = destino.with_suffix(destino.suffix + ".part")
    say("descargando", destino.name)
    try:
        with _pedir(url, cabeceras, timeout) as respuesta:
            if respuesta.status != 200:
                raise FalloCompartir(f"el anfitrion no entrego {destino.name}")
            largo = respuesta.headers.get("Content-Length")
            try:
                largo_num = int(largo) if largo is not None else -1
            except ValueError:
                largo_num = -1
            if largo_num > MAX_BYTES_ARCHIVO or (largo_num >= 0 and bytes_esperados
                                                 and largo_num != bytes_esperados):
                raise FalloCompartir(f"tamano inesperado para {destino.name}")
            h = hashlib.sha512()
            escritos = 0
            with open(temporal, "wb") as salida:
                while True:
                    bloque = respuesta.read(1 << 18)
                    if not bloque:
                        break
                    escritos += len(bloque)
                    if escritos > MAX_BYTES_ARCHIVO or (bytes_esperados and escritos > bytes_esperados):
                        raise FalloCompartir(f"{destino.name} paso del tamano declarado")
                    h.update(bloque)
                    salida.write(bloque)
        if bytes_esperados and escritos != bytes_esperados:
            raise FalloCompartir(f"{destino.name} llego incompleto")
        if h.hexdigest() != sha_esperado:
            raise FalloCompartir(f"hash distinto en {destino.name}")
        temporal.replace(destino)
    except urllib.error.HTTPError as fallo:
        temporal.unlink(missing_ok=True)
        raise FalloCompartir(f"el anfitrion no entrego {destino.name}") from fallo
    except (urllib.error.URLError, TimeoutError, OSError) as fallo:
        temporal.unlink(missing_ok=True)
        raise FalloCompartir(f"no se pudo bajar {destino.name} por LAN") from fallo
    except FalloCompartir:
        temporal.unlink(missing_ok=True)
        raise


def sincronizar(juego: Path, manifiesto: dict, conexion: dict, decir=None) -> dict:
    """Baja mods y configs con SHA-512 y registra los mods en la instancia."""
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    juego.mkdir(parents=True, exist_ok=True)
    manifiesto = validar_manifiesto(manifiesto)
    descargados = 0
    reusados = 0
    total_bytes = 0
    for indice, entrada in enumerate(manifiesto["archivos"]):
        destino = ruta_destino(juego, entrada["ruta"])
        sha = entrada["sha512"]
        bytes_esperados = int(entrada["bytes"])
        if destino.is_file() and _hash_archivo(destino) == sha:
            reusados += 1
            total_bytes += bytes_esperados
            continue
        bajado = False
        if entrada["origen"] == "modrinth" and entrada.get("url"):
            try:
                say("descargando", entrada["ruta"])
                destino.parent.mkdir(parents=True, exist_ok=True)
                modrinth.descargar(entrada["url"], destino, sha)
                bajado = True
            except modrinth.FalloModrinth:
                bajado = False
        if not bajado:
            _bajar_lan(conexion, indice, destino, sha, bytes_esperados, decir=say)
        descargados += 1
        total_bytes += bytes_esperados
    registros = []
    for item in manifiesto["mods"]:
        registros.append({
            "id": item["id"],
            "slug": item["slug"],
            "titulo": item["titulo"],
            "version": item["version"],
            "version_id": item["version_id"],
            "archivo": item["archivo"],
            "sha512": item["sha512"],
            "origen": "compartido",
            "activo": item["activo"],
        })
    if registros:
        mods._registrar(juego, registros)
    configs = sum(1 for a in manifiesto["archivos"] if a["ruta"].startswith("config/"))
    return {
        "archivos": len(manifiesto["archivos"]),
        "mods": len(registros),
        "configs": configs,
        "descargados": descargados,
        "reusados": reusados,
        "bytes": total_bytes,
        "mb": round(total_bytes / 1048576, 1),
    }
