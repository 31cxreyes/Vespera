"""CurseForge: busqueda e instalacion de mods con clave API opcional (V8).

La API oficial vive en ``api.curseforge.com/v1`` y exige una clave gratuita
en la cabecera ``x-api-key``. Sin clave se devuelve un mensaje claro y no se
hace ninguna peticion. Las descargas se aceptan solo desde los CDN de la
allowlist de ``modrinth.url_permitida``; los archivos que traen hashes SHA-1
o MD5 se verifican antes de quedar en ``mods/``.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import modrinth

API = "https://api.curseforge.com/v1"
ARCHIVO_CLAVE = "curseforge-key.txt"
VARIABLES = ("VESPERA_CURSEFORGE_KEY", "CURSEFORGE_API_KEY")
JUEGO_MINECRAFT = 432
CLASE_MODS = 6
CARGADORES = {"forge": 1, "fabric": 4, "quilt": 5, "neoforge": 6}
RELACION_OBLIGATORIA = 3
RELACION_INCLUIDA = 6
MAX_DEPENDENCIAS = 20
_ALGORITMOS = {1: "sha1", 2: "md5"}
_ID_RE = re.compile(r"^(?:cf-)?(\d{1,12})$")


class FalloCurseForge(Exception):
    pass


# ------------------------------------------------------------------ clave
def _limpiar_clave(valor: str) -> str:
    texto = str(valor or "").strip()
    if not texto:
        return ""
    if len(texto) < 8 or len(texto) > 256:
        raise FalloCurseForge("la clave de CurseForge tiene un largo invalido")
    if any(ord(c) < 33 or ord(c) > 126 for c in texto):
        raise FalloCurseForge("la clave de CurseForge tiene caracteres invalidos")
    return texto


def _ruta_clave(datos: Path) -> Path:
    return Path(datos) / ARCHIVO_CLAVE


def clave(datos: Path) -> str:
    """Clave activa: entorno primero, luego ``datos/curseforge-key.txt``."""
    for nombre in VARIABLES:
        valor = os.environ.get(nombre, "").strip()
        if valor:
            return _limpiar_clave(valor)
    ruta = _ruta_clave(datos)
    try:
        if ruta.is_file():
            return _limpiar_clave(ruta.read_text(encoding="utf-8"))
    except OSError:
        return ""
    return ""


def guardar_clave(datos: Path, nueva: str) -> dict:
    """Guarda (o borra, con texto vacio) la clave en ``datos/``."""
    limpia = _limpiar_clave(nueva)
    ruta = _ruta_clave(datos)
    if not limpia:
        try:
            ruta.unlink(missing_ok=True)
        except OSError as fallo:
            raise FalloCurseForge(f"no se pudo borrar la clave: {fallo}") from fallo
        return estado(datos)
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(limpia + "\n", encoding="utf-8")
    except OSError as fallo:
        raise FalloCurseForge(f"no se pudo guardar la clave: {fallo}") from fallo
    return estado(datos)


def estado(datos: Path) -> dict:
    for nombre in VARIABLES:
        if os.environ.get(nombre, "").strip():
            return {"configurada": True, "origen": "entorno", "variable": nombre}
    try:
        ruta = _ruta_clave(datos)
        if ruta.is_file() and ruta.read_text(encoding="utf-8").strip():
            return {"configurada": True, "origen": "archivo", "variable": ""}
    except OSError:
        pass
    return {"configurada": False, "origen": "", "variable": ""}


# ------------------------------------------------------------------ HTTP
def _exigir_clave(datos: Path) -> str:
    clave_api = clave(datos)
    if not clave_api:
        raise FalloCurseForge(
            "CurseForge necesita una clave API gratuita. Pégala en Ajustes > "
            "CurseForge o define VESPERA_CURSEFORGE_KEY.")
    return clave_api


def _pedir(datos: Path, ruta: str, parametros: dict | None = None, timeout: float = 25.0):
    clave_api = _exigir_clave(datos)
    url = API + ruta
    if parametros:
        limpios = {k: v for k, v in parametros.items() if v not in (None, "")}
        if limpios:
            url += "?" + urllib.parse.urlencode(limpios)
    cabeceras = {
        "x-api-key": clave_api,
        "Accept": "application/json",
        "User-Agent": modrinth.AGENTE,
    }
    peticion = urllib.request.Request(url, headers=cabeceras)
    ultimo: Exception | None = None
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
                crudo = respuesta.read(modrinth.MAX_LECTURA + 1)
            if len(crudo) > modrinth.MAX_LECTURA:
                raise FalloCurseForge("respuesta demasiado grande de CurseForge")
            datos_json = json.loads(crudo.decode("utf-8"))
            if not isinstance(datos_json, dict):
                raise FalloCurseForge("respuesta invalida de CurseForge")
            return datos_json.get("data")
        except urllib.error.HTTPError as fallo:
            if fallo.code in (401, 403):
                raise FalloCurseForge("CurseForge rechazo la clave API (revisa que sea valida)") from fallo
            if fallo.code == 404:
                raise FalloCurseForge("CurseForge no encontro ese recurso") from fallo
            if fallo.code == 429:
                raise FalloCurseForge("CurseForge limito las peticiones; espera un momento") from fallo
            ultimo = fallo
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError) as fallo:
            ultimo = fallo
        if intento < 2:
            time.sleep(1.2 * (intento + 1))
    raise FalloCurseForge(f"sin respuesta de CurseForge: {ultimo}")


def _id_mod(valor) -> int:
    texto = str(valor or "").strip()
    coincidencia = _ID_RE.fullmatch(texto)
    if not coincidencia:
        raise FalloCurseForge("identificador de CurseForge invalido")
    numero = int(coincidencia.group(1))
    if numero <= 0:
        raise FalloCurseForge("identificador de CurseForge invalido")
    return numero


# ------------------------------------------------------------------ busqueda
def buscar(datos: Path, consulta: str, mc: str = "", cargador: str = "",
           limite: int = 20) -> list[dict]:
    """Busca mods en CurseForge filtrados por version y cargador."""
    _exigir_clave(datos)
    cargador = str(cargador or "").strip().lower()
    if cargador == "vanilla":
        raise FalloCurseForge("esta instancia es Vanilla: elige Fabric, Forge, NeoForge o Quilt")
    tipo_cargador = CARGADORES.get(cargador)
    try:
        limite = max(1, min(50, int(limite)))
    except (TypeError, ValueError):
        limite = 20
    parametros = {
        "gameId": JUEGO_MINECRAFT,
        "classId": CLASE_MODS,
        "searchFilter": str(consulta or "").strip()[:100],
        "gameVersion": str(mc or "").strip(),
        "modLoaderType": tipo_cargador,
        "pageSize": limite,
        "index": 0,
        "sortField": 2,
        "sortOrder": "desc",
    }
    datos_resp = _pedir(datos, "/mods/search", parametros)
    salida = []
    for mod in datos_resp or []:
        if not isinstance(mod, dict):
            continue
        autores = mod.get("authors") or []
        autor = ""
        if autores and isinstance(autores[0], dict):
            autor = str(autores[0].get("name") or "")
        salida.append({
            "id": f"cf-{mod.get('id')}",
            "slug": f"cf-{mod.get('id')}",
            "titulo": str(mod.get("name") or "Mod de CurseForge"),
            "autor": autor,
            "descargas": int(mod.get("downloadCount") or 0),
            "descripcion": str(mod.get("summary") or ""),
            "origen": "curseforge",
        })
    return salida


# ------------------------------------------------------------------ detalle
def _texto_plano(valor) -> str:
    """Pasa la descripcion HTML de CurseForge a texto plano (el cliente no interpreta HTML)."""
    texto = str(valor or "")
    if not texto:
        return ""
    texto = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1\s*>", " ", texto)
    texto = re.sub(r"(?i)<br\s*/?>", "\n", texto)
    texto = re.sub(r"(?i)<li\b[^>]*>", "- ", texto)
    texto = re.sub(r"(?i)</(p|div|li|h[1-6]|tr)\s*>", "\n", texto)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = html.unescape(texto)
    texto = re.sub(r"[ \t\r\f\v]+", " ", texto)
    texto = re.sub(r" *\n *", "\n", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def detalle(datos: Path, ident: str) -> dict:
    """Ficha de un mod de CurseForge; la descripcion es opcional y no rompe si falta."""
    mod_id = _id_mod(ident)
    proyecto = _pedir(datos, f"/mods/{mod_id}")
    if not isinstance(proyecto, dict) or not proyecto.get("id"):
        raise FalloCurseForge("CurseForge no devolvio la ficha del mod")
    descripcion = ""
    try:
        cuerpo = _pedir(datos, f"/mods/{mod_id}/description")
        if isinstance(cuerpo, dict):
            cuerpo = cuerpo.get("data") or cuerpo.get("description") or ""
        descripcion = modrinth.recortar_descripcion(_texto_plano(cuerpo))
    except FalloCurseForge:
        descripcion = ""
    logo = proyecto.get("logo") if isinstance(proyecto.get("logo"), dict) else {}
    icono = ""
    for clave in ("thumbnailUrl", "url"):
        valor = logo.get(clave)
        if isinstance(valor, str) and modrinth.url_media_permitida(valor):
            icono = valor
            break
    galeria: list[str] = []
    for captura in proyecto.get("screenshots") or []:
        if isinstance(captura, dict):
            url = captura.get("thumbnailUrl") or captura.get("url")
        else:
            url = captura
        if isinstance(url, str) and modrinth.url_media_permitida(url) and url not in galeria:
            galeria.append(url)
        if len(galeria) >= modrinth.MAX_GALERIA:
            break
    autores = [str(a.get("name")) for a in (proyecto.get("authors") or [])
               if isinstance(a, dict) and a.get("name")]
    categorias = [str(c.get("name")) for c in (proyecto.get("categories") or [])
                  if isinstance(c, dict) and c.get("name")][:12]
    enlaces = proyecto.get("links") if isinstance(proyecto.get("links"), dict) else {}
    sitio = str(enlaces.get("websiteUrl") or "")
    try:
        if urllib.parse.urlparse(sitio).scheme not in ("http", "https"):
            sitio = ""
    except ValueError:
        sitio = ""
    slug = str(proyecto.get("slug") or "")
    enlace = (f"https://www.curseforge.com/minecraft/mc-mods/{urllib.parse.quote(slug, safe='')}"
              if slug else sitio)
    return {
        "id": f"cf-{int(proyecto.get('id') or mod_id)}",
        "slug": f"cf-{mod_id}",
        "titulo": str(proyecto.get("name") or f"Mod {mod_id}"),
        "autor": ", ".join(autores[:4]),
        "resumen": str(proyecto.get("summary") or "")[:400],
        "descripcion": descripcion,
        "icono": icono,
        "galeria": galeria,
        "categorias": categorias,
        "descargas": int(proyecto.get("downloadCount") or 0),
        "enlace": enlace,
        "fuente": "curseforge",
    }


# ------------------------------------------------------------------ archivos
def _archivos_mod(datos: Path, mod_id: int, mc: str, cargador: str) -> list[dict]:
    parametros = {
        "gameVersion": str(mc or "").strip(),
        "modLoaderType": CARGADORES.get(str(cargador or "").lower()),
        "pageSize": 50,
        "index": 0,
    }
    datos_resp = _pedir(datos, f"/mods/{mod_id}/files", parametros)
    return [f for f in (datos_resp or []) if isinstance(f, dict)]


def _elegir_archivo(archivos: list[dict]) -> dict:
    utiles = [f for f in archivos if f.get("id") and f.get("fileName")]
    if not utiles:
        raise FalloCurseForge("el mod no tiene archivos para esa version y cargador")
    disponibles = [f for f in utiles if f.get("isAvailable", True) is not False
                   and f.get("releaseType") in (None, 1, 2, 3)]
    if not disponibles:
        raise FalloCurseForge("el autor no permite descargar sus archivos por la API")
    releases = [f for f in disponibles if f.get("releaseType") == 1]
    candidatos = releases or disponibles
    candidatos.sort(key=lambda f: (str(f.get("fileDate") or ""), int(f.get("id") or 0)),
                    reverse=True)
    return candidatos[0]


def _url_de_archivo(datos: Path, mod_id: int, archivo: dict) -> str:
    url = str(archivo.get("downloadUrl") or "").strip()
    if not url:
        url = str(_pedir(datos, f"/mods/{mod_id}/files/{archivo['id']}/download-url") or "").strip()
    if not url or not modrinth.url_permitida(url):
        raise FalloCurseForge("CurseForge devolvio una URL de descarga no permitida")
    return url


def _verificar_hashes(ruta: Path, archivo: dict) -> str:
    """Verifica SHA-1/MD5 si el archivo los declara y devuelve el SHA-512."""
    hashes = archivo.get("hashes") or []
    if isinstance(hashes, dict):
        hashes = [{"algo": 1, "value": hashes.get("sha1")},
                  {"algo": 2, "value": hashes.get("md5")}]
    contenidos = {}
    for item in hashes:
        if not isinstance(item, dict):
            continue
        algoritmo = _ALGORITMOS.get(int(item.get("algo") or 0))
        valor = str(item.get("value") or "").strip().lower()
        if algoritmo and re.fullmatch(r"[0-9a-f]{32,40}", valor):
            contenidos[algoritmo] = valor
    sha512 = hashlib.sha512()
    lectores = {nombre: hashlib.new(nombre) for nombre in contenidos}
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            sha512.update(bloque)
            for lector in lectores.values():
                lector.update(bloque)
    for nombre, lector in lectores.items():
        if lector.hexdigest() != contenidos[nombre]:
            raise FalloCurseForge(f"el archivo no coincide con su {nombre.upper()} de CurseForge")
    return sha512.hexdigest()


def _descargar_mod(datos: Path, proyecto: dict, archivo: dict, destino: Path,
                   decir=None) -> dict:
    from . import mods as modulo_mods

    say = decir or (lambda *a, **k: None)
    mod_id = int(proyecto["id"])
    nombre = modulo_mods._seguro(str(archivo.get("fileName") or ""))
    if not nombre.lower().endswith(".jar"):
        raise FalloCurseForge("el archivo de CurseForge no es un .jar")
    carpeta_mods = modulo_mods.carpeta(destino)
    ruta = carpeta_mods / nombre
    url = _url_de_archivo(datos, mod_id, archivo)
    say("descargando", nombre)
    modrinth.descargar(url, ruta, None)
    try:
        sha512 = _verificar_hashes(ruta, archivo)
    except Exception:
        ruta.unlink(missing_ok=True)
        raise
    (carpeta_mods / f"{nombre}.disabled").unlink(missing_ok=True)
    return {
        "id": f"cf-{mod_id}",
        "slug": f"cf-{mod_id}",
        "titulo": str(proyecto.get("name") or nombre),
        "version": str(archivo.get("displayName") or archivo.get("fileName") or ""),
        "version_id": str(archivo.get("id") or ""),
        "archivo": nombre,
        "sha512": sha512,
        "origen": "curseforge",
        "activo": True,
    }


def _dependencias(datos: Path, mod_id: int, archivo_id: int) -> list[int]:
    try:
        datos_resp = _pedir(datos, f"/mods/{mod_id}/dependencies", {"fileId": archivo_id})
    except FalloCurseForge:
        return []
    salida = []
    for dep in datos_resp or []:
        if not isinstance(dep, dict):
            continue
        if int(dep.get("relationType") or 0) not in (RELACION_OBLIGATORIA, RELACION_INCLUIDA):
            continue
        dep_id = int(dep.get("modId") or 0)
        if dep_id > 0:
            salida.append(dep_id)
    return salida


def instalar(datos: Path, juego: Path, ident: str, mc: str, cargador: str,
             decir=None) -> dict:
    """Instala un mod de CurseForge y sus dependencias obligatorias."""
    from . import mods as modulo_mods

    say = decir or (lambda *a, **k: None)
    _exigir_clave(datos)
    juego = Path(juego)
    mc = str(mc or "").strip()
    cargador = str(cargador or "").strip().lower()
    if cargador in ("", "vanilla"):
        raise FalloCurseForge("esta instancia es Vanilla: elige Fabric, Forge, NeoForge o Quilt")
    if not mc:
        raise FalloCurseForge("la instancia no tiene version de Minecraft")
    mod_id = _id_mod(ident)
    pendientes = [mod_id]
    vistos: set[int] = set()
    instalados: list[dict] = []
    while pendientes:
        if len(instalados) >= MAX_DEPENDENCIAS:
            raise FalloCurseForge("el mod pide demasiadas dependencias")
        actual = pendientes.pop(0)
        if actual in vistos:
            continue
        vistos.add(actual)
        say("resolviendo", f"mod {actual}")
        proyecto = _pedir(datos, f"/mods/{actual}")
        if not isinstance(proyecto, dict) or not proyecto.get("id"):
            raise FalloCurseForge("CurseForge no devolvio el mod")
        archivos = _archivos_mod(datos, actual, mc, cargador)
        archivo = _elegir_archivo(archivos)
        registro = _descargar_mod(datos, proyecto, archivo, juego, decir=say)
        instalados.append(registro)
        for dep_id in _dependencias(datos, actual, int(archivo["id"])):
            if dep_id not in vistos:
                pendientes.append(dep_id)
    modulo_mods._registrar(juego, instalados)
    return {"instalados": instalados,
            "mods": modulo_mods.listar(juego)}


def archivo_por_ids(datos: Path, project_id: int, file_id: int) -> tuple[dict, dict]:
    """Devuelve (proyecto, archivo) para un par ID de modpack de CurseForge."""
    proyecto = _pedir(datos, f"/mods/{int(project_id)}")
    if not isinstance(proyecto, dict) or not proyecto.get("id"):
        raise FalloCurseForge("CurseForge no devolvio el mod del modpack")
    archivo = _pedir(datos, f"/mods/{int(project_id)}/files/{int(file_id)}")
    if not isinstance(archivo, dict) or not archivo.get("id"):
        raise FalloCurseForge("CurseForge no devolvio el archivo del modpack")
    return proyecto, archivo


def instalar_archivo_pack(datos: Path, juego: Path, project_id: int,
                          file_id: int, decir=None) -> dict:
    """Descarga un archivo puntual de un manifiesto de modpack de CurseForge."""
    proyecto, archivo = archivo_por_ids(datos, project_id, file_id)
    registro = _descargar_mod(datos, proyecto, archivo, juego, decir=decir)
    return registro
