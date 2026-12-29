"""Gestor de resource packs: listar, activar y bajar de Modrinth.

Los packs viven en ``resourcepacks/``. Minecraft apunta a ellos desde
``options.txt`` con ``resourcePacks:["vanilla", ..., "file/Pack.zip"]``.
Solo se editan las lineas ``resourcePacks`` / ``incompatibleResourcePacks``;
el resto de opciones se conserva tal cual.
"""

from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from . import comprimir, modrinth

CARPETA = "resourcepacks"
LIMITE_ZIP = 256 * 1024 * 1024
LIMITE_DESCOMPRIMIDO = 1024 * 1024 * 1024
LIMITE_ENTRADA = 256 * 1024 * 1024
_RAIZ_PROHIBIDA = set('<>:"/\\|?*')
_STATUS_RE = re.compile(r"^[A-Za-z0-9._ -]+$")


class FalloRecursos(Exception):
    pass


def carpeta(juego: Path) -> Path:
    destino = Path(juego) / CARPETA
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _options(juego: Path) -> Path:
    return Path(juego) / "options.txt"


def _leer_lineas(juego: Path) -> list[str]:
    ruta = _options(juego)
    if not ruta.is_file():
        return []
    return ruta.read_text(encoding="utf-8", errors="replace").splitlines()


def _parse_lista(valor: str) -> list[str]:
    valor = (valor or "").strip()
    if not valor:
        return []
    try:
        datos = json.loads(valor)
    except ValueError:
        return []
    if not isinstance(datos, list):
        return []
    return [str(x) for x in datos if isinstance(x, str)]


def _url_pack(nombre: str) -> str:
    return f"file/{nombre}"


def activos(juego: Path) -> list[str]:
    for linea in _leer_lineas(juego):
        if linea.startswith("resourcePacks:"):
            return [x[len("file/"):] if x.startswith("file/") else x
                    for x in _parse_lista(linea.split(":", 1)[1])]
    return []


def _escribir_options(juego: Path, refs: list[str]) -> None:
    ruta = _options(juego)
    lineas = _leer_lineas(juego)
    valor = json.dumps(refs, separators=(",", ":"))
    nuevas: list[str] = []
    puesta = False
    for linea in lineas:
        if linea.startswith("resourcePacks:"):
            nuevas.append(f"resourcePacks:{valor}")
            puesta = True
        elif linea.startswith("incompatibleResourcePacks:"):
            nuevas.append("incompatibleResourcePacks:[]")
        else:
            nuevas.append(linea)
    if not puesta:
        nuevas.append(f"resourcePacks:{valor}")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text("\n".join(nuevas) + "\n", encoding="utf-8")
    temporal.replace(ruta)


def _icono(juego: Path, archivo: str) -> str:
    ruta = carpeta(juego) / archivo
    try:
        if ruta.is_file():
            with zipfile.ZipFile(ruta) as z:
                if "pack.png" in z.namelist():
                    return "pack.png"
        elif ruta.is_dir() and (ruta / "pack.png").is_file():
            return "pack.png"
    except (OSError, zipfile.BadZipFile):
        pass
    return ""


def listar(juego: Path) -> dict:
    juego = Path(juego)
    base = carpeta(juego)
    activos_ref = set(activos(juego))
    packs = []
    for ruta in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if ruta.name.startswith("."):
            continue
        if ruta.is_file() and ruta.suffix.lower() == ".zip":
            tipo = "zip"
        elif ruta.is_dir():
            tipo = "carpeta"
        else:
            continue
        packs.append({
            "archivo": ruta.name,
            "nombre": ruta.stem,
            "tipo": tipo,
            "activo": ruta.name in activos_ref,
            "tamano": ruta.stat().st_size if ruta.is_file() else 0,
            "icono": _icono(juego, ruta.name),
        })
    return {"packs": packs, "activos": sorted(activos_ref & {p["archivo"] for p in packs})}


def _resolver_pack(juego: Path, archivo: str) -> Path:
    nombre = str(archivo or "").strip()
    if (not nombre or nombre != Path(nombre).name or nombre.startswith(".")
            or not _STATUS_RE.match(nombre)):
        raise FalloRecursos("nombre de resource pack invalido")
    ruta = carpeta(juego) / nombre
    if not ruta.exists() or (ruta.is_file() and ruta.suffix.lower() != ".zip"):
        raise FalloRecursos(f"el resource pack {nombre} no esta instalado")
    return ruta


def activar(juego: Path, archivo: str, activo: bool = True) -> dict:
    juego = Path(juego)
    ruta = _resolver_pack(juego, archivo)
    refs: list[str] = []
    for linea in _leer_lineas(juego):
        if linea.startswith("resourcePacks:"):
            refs = _parse_lista(linea.split(":", 1)[1])
            break
    nueva = _url_pack(ruta.name)
    otras = [r for r in refs if r != nueva]
    if activo:
        otras.append(nueva)
    _escribir_options(juego, otras)
    return listar(juego)


def _nombre_pack(original: str) -> str:
    base = Path(str(original or "pack")).name
    if base.lower().endswith(".zip"):
        base = base[:-4]
    limpio = "".join("_" if (c in _RAIZ_PROHIBIDA or ord(c) < 32) else c for c in base).strip(" .")
    limpio = re.sub(r"\s+", " ", limpio)[:80]
    return f"{limpio or 'pack'}.zip"


def _validar_pack(z: zipfile.ZipFile) -> None:
    nombres = [n.replace("\\", "/") for n in z.namelist()]
    if not nombres:
        raise FalloRecursos("el zip esta vacio")
    total = 0
    meta = False
    for info in z.infolist():
        nombre = info.filename.replace("\\", "/")
        if nombre.startswith("/") or ".." in nombre.split("/") or Path(nombre).drive:
            raise FalloRecursos("el zip tiene rutas peligrosas")
        total += max(0, info.file_size)
        if total > LIMITE_DESCOMPRIMIDO:
            raise FalloRecursos("el resource pack descomprimido pasa de 1 GB")
        if nombre == "pack.mcmeta":
            meta = True
    if not meta:
        raise FalloRecursos("el zip no parece un resource pack (falta pack.mcmeta)")


def importar(juego: Path, archivo_zip: Path, nombre: str = "", activar_ahora: bool = False) -> dict:
    juego = Path(juego)
    archivo_zip = Path(archivo_zip)
    if not archivo_zip.is_file():
        raise FalloRecursos("no se recibio el archivo")
    tamano = archivo_zip.stat().st_size
    if tamano <= 0:
        raise FalloRecursos("el archivo esta vacio")
    if tamano > LIMITE_ZIP:
        raise FalloRecursos("el resource pack pasa de 256 MB")
    try:
        with zipfile.ZipFile(archivo_zip) as z:
            _validar_pack(z)
            comprimir.verificar(z, LIMITE_DESCOMPRIMIDO, LIMITE_ENTRADA, FalloRecursos)
    except zipfile.BadZipFile as fallo:
        raise FalloRecursos("el archivo no es un zip valido") from fallo
    destino_dir = carpeta(juego)
    destino = destino_dir / _nombre_pack(nombre or archivo_zip.name)
    contador = 2
    while destino.exists():
        destino = destino_dir / f"{Path(destino.name).stem}-{contador}.zip"
        contador += 1
    shutil.copyfile(archivo_zip, destino)
    if activar_ahora:
        try:
            activar(juego, destino.name, True)
        except FalloRecursos:
            pass
    return {"archivo": destino.name, **listar(juego)}


def buscar(q: str, mc: str = "") -> list[dict]:
    return modrinth.buscar(q, mc, "", limite=12, tipo="resourcepack")


def instalar(juego: Path, slug: str, mc: str = "", decir=None) -> dict:
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    slug = str(slug or "").strip()
    if not slug or len(slug) > 120 or any(c in slug for c in "/\\?# "):
        raise FalloRecursos("identificador de resource pack invalido")
    say("buscando", slug)
    versiones = modrinth.versiones_para(slug, str(mc or "").strip())
    if not versiones:
        raise FalloRecursos("el resource pack no tiene una version para esta Minecraft")
    elegida = modrinth.elegir(versiones, None)
    if not elegida:
        raise FalloRecursos("el resource pack no tiene una version compatible")
    archivo = modrinth.elegir_archivo_zip(elegida)
    if not archivo:
        raise FalloRecursos("el resource pack no publica un .zip")
    hashes = archivo.get("hashes") or {}
    sha = str(hashes.get("sha512") or "")
    if not re.match(r"^[0-9a-fA-F]{128}$", sha):
        raise FalloRecursos("el resource pack remoto no trae sha512 valido")
    destino = carpeta(juego) / _nombre_pack(str(archivo.get("filename") or slug))
    say("descargando", destino.name)
    modrinth.descargar(str(archivo.get("url") or ""), destino, sha, limite=180.0)
    try:
        with zipfile.ZipFile(destino) as z:
            _validar_pack(z)
            comprimir.verificar(z, LIMITE_DESCOMPRIMIDO, LIMITE_ENTRADA, FalloRecursos)
    except zipfile.BadZipFile as fallo:
        destino.unlink(missing_ok=True)
        raise FalloRecursos("el archivo descargado no es un zip valido") from fallo
    except FalloRecursos:
        destino.unlink(missing_ok=True)
        raise
    return {"archivo": destino.name, "version": str(elegida.get("version_number") or ""),
            **listar(juego)}
