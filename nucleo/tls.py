"""HTTPS autofirmado para el modo telefono (red local).

Genera un certificado X.509 con el `openssl` que ya trae Git para Windows y lo
usa para envolver el socket del backend. No hay dependencias fuera de la
biblioteca estandar: si no aparece openssl, se informa y el backend sigue HTTP.
El certificado y la clave viven solo en datos/tls/, nunca en el repositorio.
"""

from __future__ import annotations

import os
import shutil
import socket
import ssl
import subprocess
import time
from pathlib import Path

CARPETA = "tls"
CERT = "vespera.crt"
CLAVE = "vespera.key"
DIAS = 825

_RUTAS_WINDOWS = (
    r"C:\Program Files\Git\usr\bin\openssl.exe",
    r"C:\Program Files\Git\ucrt64\bin\openssl.exe",
    r"C:\Program Files (x86)\Git\usr\bin\openssl.exe",
    r"C:\Program Files (x86)\Git\ucrt64\bin\openssl.exe",
)


def buscar_openssl() -> str | None:
    """Ruta del openssl utilizable: PATH primero, luego instalacion de Git."""
    en_path = shutil.which("openssl")
    if en_path:
        return en_path
    for ruta in _RUTAS_WINDOWS:
        if Path(ruta).is_file():
            return ruta
    return None


def rutas(datos: Path) -> tuple[Path, Path]:
    carpeta = Path(datos) / CARPETA
    return carpeta / CERT, carpeta / CLAVE


def _correr(openssl: str, args: list[str], timeout: float = 30.0) -> subprocess.CompletedProcess:
    banderas = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        [openssl, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=banderas,
        check=False,
    )


def _par_valido(cert: Path, clave: Path) -> bool:
    """True si el certificado y la clave existen, casan entre si y son TLS validos."""
    if not cert.is_file() or not clave.is_file():
        return False
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=str(cert), keyfile=str(clave))
    except (ssl.SSLError, OSError):
        return False
    return True


def vigente(datos: Path) -> bool:
    """True si el par cert/clave carga y el certificado aun no vence."""
    cert, clave = rutas(datos)
    if not _par_valido(cert, clave):
        return False
    openssl = buscar_openssl()
    if not openssl:
        return True
    try:
        r = _correr(openssl, ["x509", "-checkend", "0", "-noout", "-in", str(cert)])
    except (OSError, subprocess.SubprocessError):
        return True
    return r.returncode == 0


def _alt_names(datos: Path) -> str:
    nombres = ["DNS:localhost", "IP:127.0.0.1"]
    try:
        equipo = (socket.gethostname() or "").strip().rstrip(".")
    except OSError:
        equipo = ""
    if equipo and equipo.lower() != "localhost":
        nombres.append(f"DNS:{equipo}")
    try:
        from . import remoto
        ip = (remoto.ip_local() or "").strip()
    except Exception:  # noqa: BLE001
        ip = ""
    if ip:
        nombres.append(f"IP:{ip}")
    return ",".join(nombres)


def crear(datos: Path, dias: int = DIAS) -> dict:
    """Crea certificado y clave autofirmados en datos/tls/."""
    openssl = buscar_openssl()
    if not openssl:
        return {"ok": False, "motivo": "no encontre openssl (instala Git para Windows o agrega openssl al PATH)"}
    cert, clave = rutas(datos)
    cert.parent.mkdir(parents=True, exist_ok=True)
    sufijo = f".{os.getpid()}.tmp"
    temporal_cert = cert.with_name(cert.name + sufijo)
    temporal_clave = clave.with_name(clave.name + sufijo)
    for ruta in (temporal_cert, temporal_clave):
        ruta.unlink(missing_ok=True)
    try:
        r = _correr(openssl, [
            "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-nodes",
            "-keyout", str(temporal_clave), "-out", str(temporal_cert),
            "-days", str(int(dias)), "-subj", "/CN=Vespera",
            "-addext", f"subjectAltName={_alt_names(datos)}",
        ])
    except (OSError, subprocess.SubprocessError) as fallo:
        for ruta in (temporal_cert, temporal_clave):
            ruta.unlink(missing_ok=True)
        return {"ok": False, "motivo": f"openssl fallo: {fallo}"}
    if r.returncode != 0 or not temporal_cert.is_file() or not temporal_clave.is_file():
        for ruta in (temporal_cert, temporal_clave):
            ruta.unlink(missing_ok=True)
        detalle = (r.stderr or r.stdout or "").strip().splitlines()
        return {"ok": False, "motivo": detalle[-1][:200] if detalle else "openssl no genero el certificado"}
    if not _par_valido(temporal_cert, temporal_clave):
        for ruta in (temporal_cert, temporal_clave):
            ruta.unlink(missing_ok=True)
        return {"ok": False, "motivo": "el certificado generado no valida con su clave"}
    try:
        temporal_clave.replace(clave)
        temporal_cert.replace(cert)
    except OSError as fallo:
        for ruta in (temporal_cert, temporal_clave):
            ruta.unlink(missing_ok=True)
        return {"ok": False, "motivo": f"no pude guardar el certificado: {fallo}"}
    return {"ok": True, "cert": str(cert), "clave": str(clave), "dias": int(dias), "openssl": openssl}


def asegurar(datos: Path) -> dict:
    """Crea el certificado solo si falta o vencio. Devuelve el estado."""
    cert, clave = rutas(datos)
    if vigente(datos):
        return {"ok": True, "cert": str(cert), "clave": str(clave), "creado": False}
    resultado = crear(datos)
    if resultado.get("ok"):
        resultado["creado"] = True
    return resultado


def estado(datos: Path) -> dict:
    cert, clave = rutas(datos)
    return {
        "disponible": bool(buscar_openssl()),
        "listo": vigente(datos),
        "cert": str(cert) if cert.is_file() else "",
        "dias_caducidad": DIAS,
        "ahora": int(time.time()),
    }


def contexto(datos: Path) -> ssl.SSLContext | None:
    """Contexto TLS servidor, o None si no hay certificado vigente."""
    if not vigente(datos):
        return None
    cert, clave = rutas(datos)
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile=str(cert), keyfile=str(clave))
    except (ssl.SSLError, OSError):
        return None
    return ctx


def activar(servidor, datos: Path) -> ssl.SSLContext | None:
    """Envuelve el socket de un HTTPServer ya creado sin bloquear accept().

    El handshake TLS queda diferido al hilo de cada conexion (Manejador.setup),
    asi un cliente TCP mudo no congela al resto del servidor.
    """
    ctx = contexto(datos)
    if ctx is None:
        return None
    servidor.socket = ctx.wrap_socket(servidor.socket, server_side=True,
                                      do_handshake_on_connect=False)
    return ctx
