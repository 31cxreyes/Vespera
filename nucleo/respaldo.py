"""Respaldos livianos de una instancia antes de tocar su cargador.

Guarda en un zip lo que no se puede volver a descargar: mundos, servidores,
opciones y configs. Mods, resourcepacks y shaderpacks quedan afuera para que
el respaldo sea rapido aunque la instancia pese varios GB.
"""

from __future__ import annotations

import re
import zipfile
from datetime import datetime
from pathlib import Path

MAX_RESPALDOS = 3
_ARCHIVOS_SUELTOS = ("servers.dat", "options.txt", "optionsof.txt", "optionsshaders.txt", "usercache.json")


class FalloRespaldo(Exception):
    pass


def _nombre_seguro(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(texto or "")).strip("-.")
    return limpio[:40] or "instancia"


def _archivos_a_copiar(juego: Path) -> list[Path]:
    salida: list[Path] = []
    saves = juego / "saves"
    if saves.is_dir():
        salida.extend(p for p in saves.rglob("*") if p.is_file())
    config = juego / "config"
    if config.is_dir():
        salida.extend(p for p in config.rglob("*") if p.is_file())
    for nombre in _ARCHIVOS_SUELTOS:
        ruta = juego / nombre
        if ruta.is_file():
            salida.append(ruta)
    return salida


def respaldar(juego: Path, carpeta: Path, ident: str, conservar: int = MAX_RESPALDOS) -> dict:
    """Crea el zip del respaldo y poda los mas viejos de esa instancia."""
    juego = Path(juego)
    carpeta = Path(carpeta)
    if not juego.is_dir():
        raise FalloRespaldo("no existe la carpeta de la instancia")
    archivos = _archivos_a_copiar(juego)
    if not archivos:
        raise FalloRespaldo("todavia no hay mundos ni configs para respaldar")
    carpeta.mkdir(parents=True, exist_ok=True)
    prefijo = _nombre_seguro(ident)
    momento = datetime.now().strftime("%Y%m%d-%H%M%S")
    archivo = carpeta / f"{prefijo}-{momento}.zip"
    previos = list(carpeta.glob(f"{prefijo}-{momento}*.zip"))
    if previos:
        sufijos = []
        for previo in previos:
            cola = previo.stem.rsplit("-", 1)[-1]
            if cola.isdigit():
                sufijos.append(int(cola))
        archivo = carpeta / f"{prefijo}-{momento}-{max(sufijos, default=1) + 1}.zip"
    temporal = archivo.with_name(archivo.name + ".tmp")
    copiados = 0
    with zipfile.ZipFile(temporal, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for ruta in archivos:
            try:
                z.write(ruta, ruta.relative_to(juego).as_posix())
                copiados += 1
            except (OSError, PermissionError, zipfile.BadZipFile):
                # Un archivo bloqueado por el juego no cancela el respaldo.
                continue
    temporal.replace(archivo)
    _podar(carpeta, prefijo, conservar)
    return {
        "archivo": str(archivo),
        "nombre": archivo.name,
        "bytes": archivo.stat().st_size,
        "archivos": copiados,
    }


def _podar(carpeta: Path, prefijo: str, conservar: int) -> None:
    if conservar <= 0:
        return
    copias = sorted(
        carpeta.glob(f"{prefijo}-*.zip"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for viejo in copias[conservar:]:
        try:
            viejo.unlink()
        except OSError:
            pass
