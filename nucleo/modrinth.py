"""Modrinth: versiones exactas, dependencias y descarga de mods.

La API es publica y no pide clave. Se piden versiones filtradas por juego y
cargador, se resuelven las dependencias obligatorias y se baja solo el archivo
principal de cada mod. Los hashes se verifican antes de dejar el jar en mods/.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.modrinth.com/v2"
AGENTE = "Vespera/1.0 (contacto: local)"

# Solo se bajan archivos de estos CDN por https. Un .mrpack o un manifiesto
# modificado no puede apuntar a file://, a la red local ni a un host cualquiera.
DESCARGA_HOSTS = frozenset({
    "cdn.modrinth.com",
    "raw.githubusercontent.com",
    "github.com",
    "objects.githubusercontent.com",
    "edge.forgecdn.net",
    "mediafilez.forgecdn.net",
})

# Medios (iconos y galeria) que el cliente puede mostrar. Es una allowlist
# propia, separada de DESCARGA_HOSTS: aca solo viajan imagenes, nunca archivos.
HOSTS_MEDIA = frozenset({
    "cdn.modrinth.com",
    "media.forgecdn.net",
    "mediafilez.forgecdn.net",
})
MAX_GALERIA = 6
MAX_LECTURA = 3 * 1024 * 1024
MAX_DESCRIPCION = 6000
MAX_BYTES_DESCRIPCION = 24000
_TIPOS_MODRINTH = {
    "mod": "mod", "modpack": "modpack", "shader": "shader",
    "resourcepack": "resourcepack", "plugin": "plugin", "datapack": "datapack",
}


class FalloModrinth(Exception):
    pass


def url_permitida(url: str) -> bool:
    """Solo https, sin credenciales, puerto 443 y host de la allowlist."""
    if not isinstance(url, str):
        return False
    limpia = url.strip()
    if not limpia or limpia != url:
        return False
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in limpia):
        return False
    try:
        parsed = urllib.parse.urlparse(limpia)
        puerto = parsed.port
    except ValueError:
        return False
    if parsed.scheme != "https":
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if puerto not in (None, 443):
        return False
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if host not in DESCARGA_HOSTS:
        return False
    if not parsed.path.startswith("/") or len(parsed.path) < 2:
        return False
    return True


def url_media_permitida(url, hosts: frozenset[str] | set[str] | None = None) -> bool:
    """Imagenes: solo https, puerto 443, sin credenciales y host de medios permitido."""
    if not isinstance(url, str):
        return False
    limpia = url.strip()
    if not limpia or limpia != url or len(limpia) > 2048:
        return False
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in limpia):
        return False
    try:
        parsed = urllib.parse.urlparse(limpia)
        puerto = parsed.port
    except ValueError:
        return False
    if parsed.scheme != "https":
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if puerto not in (None, 443):
        return False
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if host not in (HOSTS_MEDIA if hosts is None else hosts):
        return False
    return parsed.path.startswith("/") and len(parsed.path) >= 2


def sanear_medios(urls, hosts: frozenset[str] | set[str] | None = None,
                  tope: int = MAX_GALERIA) -> list[str]:
    """Deja solo URLs de medios validas, sin repetir y hasta el tope."""
    salida: list[str] = []
    for url in urls or []:
        if not isinstance(url, str):
            continue
        limpia = url.strip()
        if limpia != url or not url_media_permitida(limpia, hosts):
            continue
        if limpia not in salida:
            salida.append(limpia)
        if len(salida) >= tope:
            break
    return salida


class _SoloRedireccionSegura(urllib.request.HTTPRedirectHandler):
    """Revalida cada salto de redireccion antes de seguirlo."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not url_permitida(newurl):
            raise FalloModrinth(f"redireccion no permitida: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _json(url: str, limite: float = 30.0,
          limite_bytes: int = MAX_LECTURA) -> dict | list:
    peticion = urllib.request.Request(url, headers={
        "User-Agent": AGENTE,
        "Accept": "application/json",
    })
    ultimo: Exception | None = None
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=limite) as r:
                crudo = r.read(limite_bytes + 1)
            if len(crudo) > limite_bytes:
                raise FalloModrinth(
                    f"respuesta demasiado grande de Modrinth (>{limite_bytes} bytes): {url}")
            return json.loads(crudo.decode("utf-8", "replace"))
        except urllib.error.HTTPError as fallo:
            if fallo.code == 404:
                raise FalloModrinth(f"no existe en Modrinth: {url}") from fallo
            ultimo = fallo
        except (urllib.error.URLError, TimeoutError, OSError) as fallo:
            ultimo = fallo
        time.sleep(1.2 * (intento + 1))
    raise FalloModrinth(f"sin respuesta de Modrinth: {ultimo}")


def _post_json(url: str, cuerpo: dict, limite: float = 30.0) -> dict | list:
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(url, data=datos, headers={
        "User-Agent": AGENTE,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }, method="POST")
    ultimo: Exception | None = None
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=limite) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as fallo:
            if fallo.code in (400, 404, 422):
                raise FalloModrinth(f"Modrinth rechazo la consulta ({fallo.code}): {url}") from fallo
            ultimo = fallo
        except (urllib.error.URLError, TimeoutError, OSError) as fallo:
            ultimo = fallo
        time.sleep(1.2 * (intento + 1))
    raise FalloModrinth(f"sin respuesta de Modrinth: {ultimo}")


def actualizaciones_en_lote(hashes: list[str], juego: str, cargador: str) -> dict[str, dict]:
    """POST /v2/version_files/update: un solo pedido para varios mods.

    Devuelve {sha512: version} solo para los hashes que tienen una version
    compatible con ese juego y cargador. Un hash desconocido no es error.
    """
    validos = []
    for h in hashes or []:
        texto = str(h or "").strip().lower()
        if len(texto) == 128 and texto not in validos:
            validos.append(texto)
    if not validos or not juego or not cargador or cargador == "vanilla":
        return {}
    datos = _post_json(f"{API}/version_files/update", {
        "hashes": validos[:256],
        "algorithm": "sha512",
        "loaders": [cargador],
        "game_versions": [juego],
        "version_types": ["release"],
    })
    if not isinstance(datos, dict):
        return {}
    return {str(k).lower(): v for k, v in datos.items() if isinstance(v, dict)}


def buscar(consulta: str, juego: str = "", cargador: str = "",
           limite: int = 20, tipo: str = "mod") -> list[dict]:
    """Busqueda publica de Modrinth, filtrada por version y cargador."""
    facetas: list[list[str]] = []
    tipo = (tipo or "mod").strip().lower()
    if tipo in ("mod", "shader", "resourcepack", "modpack"):
        facetas.append([f"project_type:{tipo}"])
    if juego:
        facetas.append([f"versions:{juego}"])
    if cargador and tipo in ("mod", "modpack"):
        facetas.append([f"categories:{cargador}"])
    params = {
        "query": str(consulta or "").strip(),
        "limit": str(max(1, min(40, int(limite or 20)))),
        "index": "relevance",
    }
    if facetas:
        params["facets"] = json.dumps(facetas)
    datos = _json(f"{API}/search?{urllib.parse.urlencode(params)}")
    if not isinstance(datos, dict):
        return []
    hits = datos.get("hits") or []
    salida = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        salida.append({
            "id": hit.get("project_id") or hit.get("slug") or "",
            "slug": hit.get("slug") or "",
            "titulo": hit.get("title") or hit.get("slug") or "",
            "descripcion": (hit.get("description") or "")[:240],
            "autor": hit.get("author") or "",
            "descargas": int(hit.get("downloads") or 0),
            "icono": hit.get("icon_url") or "",
            "categorias": hit.get("categories") or [],
            "versiones": hit.get("versions") or [],
            "tipo": hit.get("project_type") or tipo,
        })
    return salida


def recortar_descripcion(texto, max_chars: int = MAX_DESCRIPCION,
                         max_bytes: int = MAX_BYTES_DESCRIPCION) -> str:
    """Recorta la descripcion a un tope de caracteres y de bytes UTF-8."""
    limpio = str(texto or "")
    if len(limpio) > max_chars:
        limpio = limpio[:max(max_chars - 2, 0)].rstrip() + "\n…"
    crudo = limpio.encode("utf-8")
    if len(crudo) > max_bytes:
        crudo = crudo[:max(max_bytes - 3, 0)]
        limpio = crudo.decode("utf-8", "ignore").rstrip() + "…"
    return limpio


def proyecto(ident: str) -> dict:
    return _json(f"{API}/project/{urllib.parse.quote(str(ident), safe='')}")


def detalle_proyecto(ident: str) -> dict:
    """Ficha de un proyecto de Modrinth lista para el modal de detalle."""
    datos = proyecto(ident)
    if not isinstance(datos, dict) or not datos.get("id"):
        raise FalloModrinth("Modrinth no devolvio la ficha del proyecto")
    galeria = []
    for imagen in datos.get("gallery") or []:
        url = imagen.get("url") if isinstance(imagen, dict) else imagen
        if isinstance(url, str) and url_media_permitida(url) and url not in galeria:
            galeria.append(url)
        if len(galeria) >= MAX_GALERIA:
            break
    icono = datos.get("icon_url")
    if not isinstance(icono, str) or not url_media_permitida(icono):
        icono = ""
    slug = str(datos.get("slug") or "")
    tipo = _TIPOS_MODRINTH.get(str(datos.get("project_type") or "").lower(), "mod")
    referencia = urllib.parse.quote(slug or str(datos.get("id") or ident), safe="")
    return {
        "id": str(datos.get("id") or ""),
        "slug": slug,
        "titulo": str(datos.get("title") or slug or ident),
        "autor": str(datos.get("organization") or ""),
        "resumen": str(datos.get("description") or "")[:400],
        "descripcion": recortar_descripcion(datos.get("body") or ""),
        "icono": icono,
        "galeria": galeria,
        "categorias": [str(c) for c in (datos.get("categories") or [])
                       if isinstance(c, str)][:12],
        "descargas": int(datos.get("downloads") or 0),
        "enlace": f"https://modrinth.com/{tipo}/{referencia}",
        "fuente": "modrinth",
    }


def versiones(ident: str, juego: str, cargador: str) -> list[dict]:
    consulta = urllib.parse.urlencode({
        "game_versions": json.dumps([juego]),
        "loaders": json.dumps([cargador]),
    })
    datos = _json(f"{API}/project/{urllib.parse.quote(ident)}/version?{consulta}")
    return datos if isinstance(datos, list) else []


def version_por_id(ident: str) -> dict:
    return _json(f"{API}/version/{urllib.parse.quote(ident)}")


def versiones_para(ident: str, juego: str) -> list[dict]:
    """Todas las versiones del proyecto que declaran ese juego.

    Sirve para packs de shaders, que no se atan a un cargador, y para
    cualquier proyecto cuyo archivo no sea un mod de Forge.
    """
    datos = _json(f"{API}/project/{urllib.parse.quote(ident)}/version")
    if not isinstance(datos, list):
        return []
    if not juego:
        return [v for v in datos if isinstance(v, dict)]
    return [v for v in datos if juego in v.get("game_versions", [])]


def elegir(lista: list[dict], pin: str | None = None) -> dict | None:
    """Version pedida por numero/id, o la ultima publicada."""
    if pin:
        for version in lista:
            if version.get("version_number") == pin or version.get("id") == pin:
                return version
        return None
    if not lista:
        return None
    firmes = [v for v in lista if v.get("version_type") == "release"]
    return (firmes or lista)[0]


def _dependencias(version: dict, juego: str, cargador: str,
                  vistos: set[str]) -> list[tuple[str, str | None]]:
    salida = []
    for dep in version.get("dependencies", []):
        if dep.get("dependency_type") != "required":
            continue
        destino = dep.get("project_id")
        if not destino or destino in vistos:
            continue
        salida.append((destino, dep.get("version_id")))
    return salida


def resolver(pines: list[tuple[str, str | None]], juego: str, cargador: str,
             decir=None) -> list[dict]:
    """Pines: [(slug o id, version_number o None)]. Devuelve versiones finales."""
    say = decir or (lambda *a, **k: None)
    cola: list[tuple[str, str | None]] = list(pines)
    vistos: set[str] = set()
    salida: list[dict] = []

    while cola:
        ident, pin = cola.pop(0)
        try:
            info = proyecto(ident)
        except FalloModrinth as fallo:
            raise FalloModrinth(f"proyecto {ident}: {fallo}") from fallo

        pid = info.get("id", ident)
        if pid in vistos:
            continue
        vistos.add(pid)

        if pin and pin.startswith("ver:"):
            version = version_por_id(pin[4:])
        else:
            lista = versiones(pid, juego, cargador)
            version = elegir(lista, pin)
            if version is None:
                raise FalloModrinth(
                    f"{info.get('title', ident)} no tiene versión {pin or 'compatible'} "
                    f"para {juego}/{cargador}")
        salida.append({"proyecto": info, "version": version})
        say("mod", info.get("title", ident))

        for dep_pid, dep_version in _dependencias(version, juego, cargador, vistos):
            if dep_version:
                try:
                    dep = version_por_id(dep_version)
                    if juego in dep.get("game_versions", []) and cargador in dep.get("loaders", []):
                        if dep_pid not in vistos:
                            vistos.add(dep_pid)
                            try:
                                dinfo = proyecto(dep_pid)
                            except FalloModrinth:
                                dinfo = {"id": dep_pid, "title": dep.get("name", dep_pid)}
                            salida.append({"proyecto": dinfo, "version": dep})
                            say("mod", dinfo.get("title", dep_pid))
                            cola.extend(_dependencias(dep, juego, cargador, vistos))
                            continue
                except FalloModrinth:
                    pass
            if dep_pid not in vistos:
                cola.append((dep_pid, None))

    return salida


def archivo(version: dict) -> dict:
    for f in version.get("files", []):
        if f.get("primary"):
            return f
    if version.get("files"):
        return version["files"][0]
    raise FalloModrinth(f"{version.get('name', 'mod')} no trae archivo")


def elegir_archivo_zip(version: dict) -> dict | None:
    """Archivo .zip de una version (shaders/resource packs), primario primero."""
    zips = [f for f in (version.get("files") or [])
            if str(f.get("filename") or "").lower().endswith(".zip")]
    for f in zips:
        if f.get("primary"):
            return f
    return zips[0] if zips else None


def sha512(ruta: Path) -> str:
    h = hashlib.sha512()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar(url: str, destino: Path, esperado: str | None = None,
              limite: float = 120.0) -> None:
    if not url_permitida(url):
        raise FalloModrinth(f"url de descarga no permitida: {url}")
    esperado = (str(esperado).strip().lower() if esperado else None) or None
    if esperado and (len(esperado) != 128 or any(c not in "0123456789abcdef" for c in esperado)):
        raise FalloModrinth("sha512 esperado invalido")
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        if not esperado or sha512(destino) == esperado:
            return
    temporal = destino.with_suffix(destino.suffix + ".part")
    peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    abridor = urllib.request.build_opener(_SoloRedireccionSegura)
    ultimo: Exception | None = None
    for intento in range(3):
        try:
            with abridor.open(peticion, timeout=limite) as r, open(temporal, "wb") as f:
                while True:
                    bloque = r.read(1 << 18)
                    if not bloque:
                        break
                    f.write(bloque)
            if esperado and sha512(temporal) != esperado:
                raise FalloModrinth(f"hash distinto en {destino.name}")
            temporal.replace(destino)
            return
        except FalloModrinth:
            temporal.unlink(missing_ok=True)
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as fallo:
            ultimo = fallo
            temporal.unlink(missing_ok=True)
            time.sleep(1.5 * (intento + 1))
    raise FalloModrinth(f"no se pudo bajar {destino.name}: {ultimo}")
