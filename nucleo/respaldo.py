"""Respaldos livianos de una instancia antes de tocar su cargador.

Guarda en un zip lo que no se puede volver a descargar: mundos, servidores,
opciones y configs. Mods, resourcepacks y shaderpacks quedan afuera para que
el respaldo sea rapido aunque la instancia pese varios GB.
"""

from __future__ import annotations

import re
import shutil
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


def _nombre_valido(nombre: str, prefijo: str) -> bool:
    """Solo acepta <prefijo>-AAAAMMDD-HHMMSS[-n].zip de esa misma instancia.

    Evita que respaldos de 'mc-2' cuenten como de 'mc' (el prefijo se confunde).
    """
    patron = rf"^{re.escape(prefijo)}-\d{{8}}-\d{{6}}(?:-\d+)?\.zip$"
    return re.match(patron, str(nombre or "")) is not None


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
    _podar(carpeta, prefijo, conservar, protegido=archivo.name)
    return {
        "archivo": str(archivo),
        "nombre": archivo.name,
        "bytes": archivo.stat().st_size,
        "archivos": copiados,
    }


def listar(carpeta: Path, ident: str) -> list[dict]:
    """Respaldos de una instancia, del mas nuevo al mas viejo."""
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return []
    prefijo = _nombre_seguro(ident)
    salida = []
    for ruta in carpeta.glob(f"{prefijo}-*.zip"):
        if not _nombre_valido(ruta.name, prefijo):
            continue
        try:
            st = ruta.stat()
        except OSError:
            continue
        salida.append({
            "nombre": ruta.name,
            "bytes": st.st_size,
            "mb": round(st.st_size / (1024 * 1024), 2),
            "fecha": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "mtime": st.st_mtime,
        })
    salida.sort(key=lambda x: (x["mtime"], x["nombre"]), reverse=True)
    for item in salida:
        item.pop("mtime", None)
    return salida


def ruta_respaldo(carpeta: Path, ident: str, nombre: str) -> Path:
    """Valida el nombre y devuelve la ruta del zip dentro de la carpeta de respaldos."""
    carpeta = Path(carpeta)
    nombre = str(nombre or "")
    if not nombre or Path(nombre).name != nombre or not nombre.endswith(".zip"):
        raise FalloRespaldo("nombre de respaldo invalido")
    if not _nombre_valido(nombre, _nombre_seguro(ident)):
        raise FalloRespaldo("ese respaldo no pertenece a esta instancia")
    archivo = (carpeta / nombre).resolve()
    if archivo.parent != carpeta.resolve() or not archivo.is_file():
        raise FalloRespaldo("no existe ese respaldo")
    return archivo


def restaurar(juego: Path, carpeta: Path, ident: str, nombre: str) -> dict:
    """Devuelve un respaldo a la carpeta de la instancia (sobrescribe lo que traiga)."""
    juego = Path(juego).resolve()
    if not juego.is_dir():
        raise FalloRespaldo("no existe la carpeta de la instancia")
    archivo = ruta_respaldo(carpeta, ident, nombre)
    try:
        with zipfile.ZipFile(archivo) as z:
            malos = [n for n in z.namelist()
                     if n.startswith(("/", "\\")) or ".." in re.split(r"[\\/]", n)
                     or Path(n).is_absolute()]
            if malos:
                raise FalloRespaldo("el respaldo tiene rutas inesperadas")
            restaurados = 0
            for info in z.infolist():
                if info.is_dir():
                    continue
                destino = (juego / info.filename).resolve()
                try:
                    destino.relative_to(juego)
                except ValueError as fallo:
                    raise FalloRespaldo("el respaldo intenta salir de la instancia") from fallo
                destino.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as entrada, open(destino, "wb") as salida:
                    shutil.copyfileobj(entrada, salida)
                restaurados += 1
    except zipfile.BadZipFile as fallo:
        raise FalloRespaldo("el respaldo esta danado") from fallo
    return {"ok": True, "nombre": nombre, "archivos": restaurados}


def _podar(carpeta: Path, prefijo: str, conservar: int,
           protegido: str | None = None) -> None:
    if conservar <= 0 and not protegido:
        return
    copias: list[tuple[float, Path]] = []
    for ruta in carpeta.glob(f"{prefijo}-*.zip"):
        if not _nombre_valido(ruta.name, prefijo):
            continue
        try:
            copias.append((ruta.stat().st_mtime, ruta))
        except OSError:
            continue
    copias.sort(key=lambda par: (par[0], par[1].name), reverse=True)
    conservar_nombres = {ruta.name for _, ruta in copias[:max(0, conservar)]}
    if protegido:
        conservar_nombres.add(protegido)
    for _, viejo in copias:
        if viejo.name in conservar_nombres:
            continue
        try:
            viejo.unlink()
        except OSError:
            pass
