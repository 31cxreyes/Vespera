"""Exportar una instancia a zip o a .mrpack compatible con Modrinth."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from . import modrinth, mods


class FalloExportar(Exception):
    pass


_EXT_SECRETAS = (".pem", ".key", ".p12", ".pfx", ".env", ".jks", ".keystore",
                 ".kdbx", ".ppk")
_CARPETAS_SECRETAS = ("secrets", ".ssh", ".gnupg", ".aws")
_CLAVES_SECRETAS = ("api_key", "apikey", "api-key", "token", "secret",
                    "password", "passwd", "credential", "creds", "credencial", "auth")


def _es_secreto(relativo: str) -> bool:
    """True si la ruta huele a credenciales que no deben salir en un export."""
    partes = [p for p in str(relativo).replace("\\", "/").split("/") if p]
    if not partes:
        return False
    nombre = partes[-1].lower()
    if nombre == ".env" or nombre.startswith(".env.") or nombre.endswith(_EXT_SECRETAS):
        return True
    if any(p.lower() in _CARPETAS_SECRETAS for p in partes[:-1]):
        return True
    return any(clave in nombre for clave in _CLAVES_SECRETAS)


def instancia(juego: Path, destino: Path, meta: dict | None = None) -> dict:
    juego = Path(juego)
    destino = Path(destino)
    if not juego.is_dir():
        raise FalloExportar("no esta la carpeta de la instancia")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED) as z:
        if meta:
            z.writestr("vespera-instancia.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for ruta in juego.rglob("*"):
            if not ruta.is_file():
                continue
            relativo = ruta.relative_to(juego).as_posix()
            if relativo.startswith("logs/") or relativo.endswith(".log"):
                continue
            if _es_secreto(relativo):
                continue
            z.write(ruta, f"juego/{relativo}")
    return {"archivo": str(destino), "bytes": destino.stat().st_size}


# Cosas que nunca viajan como "overrides" de un .mrpack: son del equipo, no del pack.
_EXCLUIDOS = ("saves", "logs", "crash-reports", "versions", "libraries", "natives",
              ".cache", "downloads", "screenshots", "mods", "resourcepacks",
              "shaderpacks", "datapacks")
_EXCLUIDOS_ARCHIVOS = ("options.txt", "optionsof.txt", "servers.dat", "servers.dat_old",
                        "usercache.json", "usernamecache.json", "realms_persistence.json",
                        "vespera-mods.json")


def _dependencias(instancia: dict) -> dict:
    cargador = str(instancia.get("cargador") or "").strip().lower()
    version_loader = str(instancia.get("cargador_version") or "").strip()
    deps = {}
    if not version_loader:
        # sin version real del cargador no se inventa una: el pack lleva solo minecraft
        return deps
    if cargador == "fabric":
        deps["fabric-loader"] = version_loader
    elif cargador == "quilt":
        deps["quilt-loader"] = version_loader
    elif cargador == "forge":
        deps["forge"] = version_loader
    elif cargador == "neoforge":
        deps["neoforge"] = version_loader
    return deps


def _version_resuelta(item: dict, mc: str, cargador: str) -> dict | None:
    """Busca en Modrinth la version exacta de un mod del manifiesto."""
    if not item.get("id"):
        return None
    if item.get("version_id"):
        try:
            return modrinth.version_por_id(item["version_id"])
        except modrinth.FalloModrinth:
            return None
    if cargador in ("", "vanilla") or not mc:
        return None
    try:
        lista = modrinth.versiones(item["id"], mc, cargador)
    except modrinth.FalloModrinth:
        return None
    version = modrinth.elegir(lista, item.get("version") or None)
    if version is None:
        return None
    return version


def mrpack(juego: Path, instancia: dict, destino: Path, decir=None) -> dict:
    """Empaqueta la instancia como .mrpack (indice Modrinth + overrides).

    Los mods de Modrinth viajan como URLs y hashes al CDN original; los jars
    locales (o los que no se puedan resolver) van dentro de overrides/mods/.
    """
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    destino = Path(destino)
    if not juego.is_dir():
        raise FalloExportar("no esta la carpeta de la instancia")
    if not isinstance(instancia, dict):
        raise FalloExportar("faltan los datos de la instancia")
    mc = str(instancia.get("mc") or instancia.get("version") or "").strip()
    if not mc:
        raise FalloExportar("la instancia no tiene version de Minecraft")
    cargador = str(instancia.get("cargador") or "").strip().lower()
    dependencias = {"minecraft": mc}
    dependencias.update({k: v for k, v in _dependencias(instancia).items() if v})
    nombre = str(instancia.get("nombre") or "Instancia Vespera").strip() or "Instancia Vespera"
    version_pack = str(instancia.get("version") or "1.0").replace(" ", "-")

    archivos: list[dict] = []
    locales: list[tuple[Path, str]] = []
    resueltos = 0
    for item in mods.listar(juego):
        ruta = mods.carpeta(juego) / item["archivo"]
        if not item.get("activo", True) or str(item["archivo"]).lower().endswith(".disabled"):
            # Un mod apagado debe seguir apagado al importar el pack.
            locales.append((ruta, f"overrides/mods/{item['archivo']}"))
            continue
        version = _version_resuelta(item, mc, cargador) if cargador not in ("", "vanilla") else None
        if version is None:
            locales.append((ruta, f"overrides/mods/{item['archivo']}"))
            continue
        try:
            archivo = modrinth.archivo(version)
        except modrinth.FalloModrinth:
            locales.append((ruta, f"overrides/mods/{item['archivo']}"))
            continue
        hashes = archivo.get("hashes") or {}
        if not hashes.get("sha512") or not archivo.get("url"):
            locales.append((ruta, f"overrides/mods/{item['archivo']}"))
            continue
        say("anotando", item.get("titulo") or item["archivo"])
        archivos.append({
            "path": f"mods/{Path(str(archivo.get('filename') or item['archivo'])).name}",
            "hashes": {k: str(v) for k, v in hashes.items() if k in ("sha1", "sha512")},
            "env": {"client": "required", "server": "required"},
            "downloads": [str(archivo["url"])],
            "fileSize": int(archivo.get("size") or 0),
        })
        resueltos += 1

    indice = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": version_pack,
        "name": nombre,
        "summary": f"Instancia exportada por Vespera ({cargador or 'vanilla'} {mc})",
        "files": archivos,
        "dependencies": dependencias,
    }

    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("modrinth.index.json", json.dumps(indice, indent=2, ensure_ascii=False))
        overrides_reales = 0
        for ruta, dentro in locales:
            if ruta.is_file():
                z.write(ruta, dentro)
                overrides_reales += 1
        for ruta in juego.rglob("*"):
            if not ruta.is_file():
                continue
            relativo = ruta.relative_to(juego)
            partes = relativo.as_posix()
            if partes.split("/", 1)[0] in _EXCLUIDOS:
                continue
            if relativo.name in _EXCLUIDOS_ARCHIVOS:
                continue
            if _es_secreto(partes):
                continue
            z.write(ruta, f"overrides/{partes}")
            overrides_reales += 1

    return {
        "archivo": str(destino),
        "bytes": destino.stat().st_size,
        "formato": "mrpack",
        "archivos": len(archivos),
        "overrides": overrides_reales,
    }
