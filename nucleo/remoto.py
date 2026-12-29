"""Acceso desde el telefono al backend de la PC.

En loopback el launcher de escritorio habla sin clave. Cuando el backend
escucha en la red local (``--host 0.0.0.0``) exige un token guardado en
``datos/token-telefono.txt``. La WebView del telefono entra una vez con
``/?token=...``, recibe una cookie HttpOnly y sigue pidiendo la API con ella.
"""

from __future__ import annotations

import hmac
import json
import secrets
import socket
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from pathlib import Path

ARCHIVO_TOKEN = "token-telefono.txt"
ARCHIVO_DISPOSITIVOS = "telefonos.json"
COOKIE = "vespera_token"
DURACION_COOKIE = 60 * 60 * 24 * 30
MAX_DISPOSITIVOS = 16
LARGO_NOMBRE = 40
LOCALES = {"127.0.0.1", "localhost", "::1"}


def es_local(host: str) -> bool:
    """True si el host solo se alcanza desde este mismo equipo."""
    host = (host or "").strip().lower().strip("[]")
    if host in LOCALES:
        return True
    partes = host.split(".")
    return (len(partes) == 4 and partes[0] == "127"
            and all(p.isdigit() and 0 <= int(p) <= 255 for p in partes))


def host_permitido(cabecera: str, con_token: bool = False) -> bool:
    """True si la cabecera Host apunta a este equipo (bloquea DNS rebinding).

    En loopback solo valen los nombres locales. En modo red (con token) se
    acepta ademas la IP y el nombre de esta PC, que es como entra el telefono.
    """
    host = (cabecera or "").strip().lower()
    if not host or any(c in host for c in "/\\@ \t"):
        return False
    if host.startswith("["):
        nombre, cierre, resto = host[1:].partition("]")
        if not cierre or (resto and not resto.startswith(":")):
            return False
        puerto = resto[1:] if resto else ""
    else:
        nombre, _, puerto = host.partition(":")
        if ":" in puerto:
            return False
    if puerto and (not puerto.isdigit() or not 0 < int(puerto) <= 65535):
        return False
    nombre = nombre.strip().rstrip(".")
    if not nombre:
        return False
    if es_local(nombre):
        return True
    if not con_token:
        return False
    propio = (socket.gethostname() or "").strip().lower().rstrip(".")
    if propio and nombre in (propio, f"{propio}.local"):
        return True
    ip = (ip_local() or "").strip().lower()
    return bool(ip) and nombre == ip


def token_guardado(datos: Path) -> str:
    """Lee la clave del telefono o crea una nueva si no existe."""
    ruta = Path(datos) / ARCHIVO_TOKEN
    if ruta.is_file():
        texto = ruta.read_text(encoding="utf-8").strip()
        if texto:
            return texto
    token = secrets.token_urlsafe(18)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(token + "\n", encoding="utf-8")
    return token


def preparar_token(datos: Path, host: str, pedido: str = "", entorno: str = "") -> str | None:
    """Clave que debe exigir el backend, o None si queda solo en loopback."""
    pedido = (pedido or "").strip()
    if pedido:
        return pedido
    if es_local(host):
        return None
    entorno = (entorno or "").strip()
    if entorno:
        return entorno
    return token_guardado(datos)


def _leer_cookie(cabecera: str) -> dict[str, str]:
    caja = SimpleCookie()
    try:
        caja.load(cabecera)
    except Exception:  # noqa: BLE001 - una cookie rota es una cookie ausente
        return {}
    return {clave: galleta.value for clave, galleta in caja.items()}


def _igual(a: str, b: str) -> bool:
    """compare_digest tolerante a texto no ASCII (cookie o cabecera basura)."""
    try:
        return hmac.compare_digest(a, b)
    except TypeError:
        return hmac.compare_digest(a.encode("utf-8", "replace"), b.encode("utf-8", "replace"))


def autorizado(cookie: str, consulta: dict, cabecera: str, esperado) -> bool:
    """Acepta la clave por cabecera, cookie o query.

    ``None`` significa modo local sin clave (todo pasa). Una lista vacia
    significa modo red sin claves legibles: se deniega (fallo cerrado).
    ``esperado`` puede ser una clave o una lista de claves validas (dispositivos).
    """
    if esperado is None:
        return True
    if isinstance(esperado, str):
        esperados = [esperado] if esperado else []
    else:
        esperados = [str(t) for t in esperado if t]
    if not esperados:
        return False
    recibido = (cabecera or "").strip()
    if not recibido and cookie:
        recibido = _leer_cookie(cookie).get(COOKIE, "")
    if not recibido and consulta:
        recibido = (consulta.get("token") or [""])[0].strip()
    if not recibido:
        return False
    valida = False
    for clave in esperados:
        valida = _igual(recibido, clave) or valida
    return valida


def nombre_dispositivo(nombre: str) -> str:
    """Nombre corto y limpio para un telefono registrado."""
    texto = "".join(" " if (ord(c) < 32 or ord(c) == 127) else c
                    for c in str(nombre or ""))
    texto = " ".join(texto.split())[:LARGO_NOMBRE].strip()
    return texto or "Telefono"


def _ruta_dispositivos(datos: Path) -> Path:
    return Path(datos) / ARCHIVO_DISPOSITIVOS


def _cargar_dispositivos(datos: Path) -> list[dict]:
    ruta = _ruta_dispositivos(datos)
    try:
        datos_json = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    lista = datos_json.get("dispositivos") if isinstance(datos_json, dict) else None
    if not isinstance(lista, list):
        return []
    salida = []
    vistos = set()
    for item in lista:
        if not isinstance(item, dict):
            continue
        ident = str(item.get("id") or "").strip()
        token = str(item.get("token") or "").strip()
        if not ident or not token or ident in vistos:
            continue
        vistos.add(ident)
        salida.append({
            "id": ident,
            "nombre": nombre_dispositivo(item.get("nombre", "")),
            "token": token,
            "creado": str(item.get("creado") or ""),
        })
    return salida


def _guardar_dispositivos(datos: Path, lista: list[dict]) -> None:
    ruta = _ruta_dispositivos(datos)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    carga = json.dumps({"version": 1, "dispositivos": lista}, ensure_ascii=False, indent=1)
    temporal.write_text(carga + "\n", encoding="utf-8")
    temporal.replace(ruta)


def _publico(item: dict) -> dict:
    return {"id": item["id"], "nombre": item["nombre"], "creado": item.get("creado", "")}


def listar_dispositivos(datos: Path) -> list[dict]:
    """Telefonos registrados sin exponer su clave."""
    return [_publico(d) for d in _cargar_dispositivos(datos)]


def tokens_dispositivos(datos: Path) -> list[str]:
    return [d["token"] for d in _cargar_dispositivos(datos)]


def crear_dispositivo(datos: Path, nombre: str = "") -> dict:
    """Registra un telefono nuevo con su propia clave; la clave se devuelve una vez."""
    lista = _cargar_dispositivos(datos)
    if len(lista) >= MAX_DISPOSITIVOS:
        raise ValueError(f"ya hay {MAX_DISPOSITIVOS} telefonos registrados; revoca alguno")
    existentes = {d["id"] for d in lista}
    ident = secrets.token_hex(4)
    while ident in existentes:
        ident = secrets.token_hex(4)
    item = {
        "id": ident,
        "nombre": nombre_dispositivo(nombre),
        "token": secrets.token_urlsafe(18),
        "creado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    lista.append(item)
    _guardar_dispositivos(datos, lista)
    return {**_publico(item), "token": item["token"]}


def revocar_dispositivo(datos: Path, ident: str) -> bool:
    """Elimina un telefono; su cookie deja de valer en la siguiente peticion."""
    ident = str(ident or "").strip()
    lista = _cargar_dispositivos(datos)
    nueva = [d for d in lista if d["id"] != ident]
    if len(nueva) == len(lista):
        return False
    _guardar_dispositivos(datos, nueva)
    return True


def rotar_dispositivo(datos: Path, ident: str, nombre: str = "") -> dict:
    """Genera una clave nueva para un telefono; la anterior deja de valer."""
    ident = str(ident or "").strip()
    lista = _cargar_dispositivos(datos)
    for item in lista:
        if item["id"] == ident:
            item["token"] = secrets.token_urlsafe(18)
            if str(nombre or "").strip():
                item["nombre"] = nombre_dispositivo(nombre)
            _guardar_dispositivos(datos, lista)
            return {**_publico(item), "token": item["token"]}
    raise KeyError(ident)


def rotar_token(datos: Path) -> str:
    """Reemplaza la clave principal de la red local por una nueva."""
    token = secrets.token_urlsafe(18)
    ruta = Path(datos) / ARCHIVO_TOKEN
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(token + "\n", encoding="utf-8")
    temporal.replace(ruta)
    return token


def tokens_principales(datos: Path, fijos: list[str] | None = None,
                       auto: bool = False) -> list[str]:
    """Claves administrativas: fijas y/o la principal automatica, nunca las de un telefono."""
    salida: list[str] = []
    for token in (fijos or []):
        if token and token not in salida:
            salida.append(token)
    if auto:
        principal = token_guardado(datos)
        if principal and principal not in salida:
            salida.append(principal)
    return salida


def tokens_vigentes(datos: Path, fijos: list[str] | None = None, auto: bool = False) -> list[str]:
    """Claves aceptadas ahora: fijas, la principal (si es automatica) y los telefonos.

    Si la clave principal automatica no se puede leer (archivo roto o
    reemplazado), devuelve lista vacia para que el backend deniegue todo.
    """
    try:
        salida = tokens_principales(datos, fijos, auto)
    except OSError:
        return []
    for token in tokens_dispositivos(datos):
        if token and token not in salida:
            salida.append(token)
    return salida


def modo_token(host: str, pedido: str = "", entorno: str = "") -> str:
    """Como se protege el backend: local (sin clave), fijo (dada) o auto (archivo)."""
    if (pedido or "").strip():
        return "fijo"
    if es_local(host):
        return "local"
    if (entorno or "").strip():
        return "fijo"
    return "auto"


def aviso_red(https: bool = False) -> str:
    if https:
        return ("Aviso: HTTPS autofirmado activo; el telefono mostrara una advertencia de "
                "certificado la primera vez y la red local debe ser de confianza.")
    return ("Aviso: el telefono solo debe usarse en una red local de confianza; "
            "sin HTTPS el enlace con la clave viaja en claro.")


def cookie_para(token: str, secure: bool = False) -> str:
    """Cabecera Set-Cookie que deja la sesion abierta en la WebView."""
    caja = SimpleCookie()
    caja[COOKIE] = token
    caja[COOKIE]["path"] = "/"
    caja[COOKIE]["httponly"] = True
    if secure:
        caja[COOKIE]["secure"] = True
    caja[COOKIE]["samesite"] = "Lax"
    caja[COOKIE]["max-age"] = DURACION_COOKIE
    return caja[COOKIE].OutputString()


def _prioridad_ip(ip: str) -> tuple[int, int]:
    """Prefiere direcciones de red domestica sobre VPN o adaptadores virtuales."""
    octetos = [int(p) for p in ip.split(".")]
    if octetos[0] == 192 and octetos[1] == 168:
        grupo = 0
    elif octetos[0] == 10:
        grupo = 1
    elif octetos[0] == 172 and 16 <= octetos[1] <= 31:
        grupo = 2
    elif octetos[0] == 169 and octetos[1] == 254:
        grupo = 9
    else:
        grupo = 5
    return (grupo, octetos[0] * 65536 + octetos[1] * 256 + octetos[2])


def _elegir_ip(candidatas: list[str]) -> str:
    """Elige la IP mas probable para que el telefono llegue a esta PC."""
    validas = []
    for ip in candidatas:
        try:
            partes = [int(p) for p in ip.split(".")]
        except ValueError:
            continue
        if len(partes) != 4 or not all(0 <= p <= 255 for p in partes):
            continue
        if ip.startswith(("127.", "169.254.", "0.")):
            continue
        if ip not in validas:
            validas.append(ip)
    if not validas:
        return ""
    return min(validas, key=_prioridad_ip)


def ip_local() -> str:
    """IP de esta PC en la red local, o cadena vacia si no hay salida."""
    candidatas: list[str] = []
    try:
        _, _, direcciones = socket.gethostbyname_ex(socket.gethostname())
        candidatas.extend(direcciones)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonda:
            # No manda paquetes: solo pide a la tabla de rutas la IP de salida.
            # Si hay VPN activa puede devolver la IP del tunel; por eso solo se
            # usa como pista cuando el nombre del equipo no dio direcciones.
            sonda.connect(("10.255.255.255", 1))
            ruta = sonda.getsockname()[0]
            if ruta not in candidatas:
                candidatas.append(ruta)
    except OSError:
        pass
    return _elegir_ip(candidatas)


def direccion_telefono(host: str, puerto: int, token: str | None,
                       esquema: str = "http") -> str:
    """Linea para la consola con los datos que se escriben en el telefono."""
    if es_local(host) or not token:
        return ""
    visible = host
    if host in ("0.0.0.0", "::", ""):
        visible = ip_local() or "IP-DE-TU-PC"
    seguro = "https" if str(esquema).lower().startswith("https") else "http"
    return f"{seguro}://{visible}:{puerto}/?token={token}"
