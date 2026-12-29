"""Importar un modpack como instancia nueva.

Soporta:

- ``.mrpack`` de Modrinth (``modrinth.index.json`` + overrides)
- ``.zip`` con carpeta ``mods/`` o ``overrides/mods``
- zip de CurseForge: trae overrides y jars sueltos; si el manifiesto lista
  IDs, se bajan con la API oficial cuando hay clave (Ajustes > CurseForge o
  VESPERA_CURSEFORGE_KEY) y, sin clave, se rechaza con un mensaje claro
"""

from __future__ import annotations

import json
import os
import re
import shutil
import zipfile
from pathlib import Path

from . import cargadores, catalogo, comprimir, curseforge, modrinth
from . import instancias as instmod
from . import mods as modulo_mods

LIMITE_ZIP = 1024 * 1024 * 1024
LIMITE_DESCOMPRIMIDO = 4 * 1024 * 1024 * 1024
LIMITE_ENTRADA = 1024 * 1024 * 1024
_SHA512_RE = re.compile(r"^[0-9a-fA-F]{128}$")
_DEPENDENCIAS_MRPACK = frozenset({
    "minecraft", "forge", "neoforge", "fabric-loader", "quilt-loader",
})
_RESERVADOS_WIN = frozenset({
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
})
_MALOS_WIN = frozenset('<>:"|?*')


class FalloModpack(Exception):
    pass


def _segmento_seguro(segmento: str) -> bool:
    if not segmento or segmento in (".", ".."):
        return False
    if segmento.endswith((" ", ".")):
        return False
    if any(c in _MALOS_WIN or ord(c) < 32 for c in segmento):
        return False
    base = segmento.split(".", 1)[0].strip().lower()
    if base in _RESERVADOS_WIN:
        return False
    return True


def _seguro_miembro(nombre: str) -> str:
    limpio = nombre.replace("\\", "/")
    partes = limpio.split("/")
    if limpio.startswith("/") or ".." in partes or Path(limpio).drive:
        raise FalloModpack("el pack tiene rutas peligrosas")
    for parte in partes:
        if parte in ("", "."):
            continue
        if not _segmento_seguro(parte):
            raise FalloModpack("el pack tiene rutas peligrosas")
    return limpio


def _leer_json_zip(z: zipfile.ZipFile, nombre: str) -> dict | None:
    try:
        crudo = z.read(nombre)
    except KeyError:
        return None
    try:
        datos = json.loads(crudo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as fallo:
        raise FalloModpack(f"{nombre} no es JSON valido") from fallo
    return datos if isinstance(datos, dict) else None


def _dependencias_mrpack(indice: dict) -> tuple[str, str, str]:
    if indice.get("formatVersion") != 1:
        raise FalloModpack("version de formato de mrpack no soportada (se espera 1)")
    juego = str(indice.get("game") or "").strip().lower()
    if juego != "minecraft":
        raise FalloModpack("el mrpack no es de Minecraft")
    deps = indice.get("dependencies") or {}
    if not isinstance(deps, dict):
        raise FalloModpack("el mrpack no declara dependencias")
    desconocidas = sorted(k for k in deps if str(k) not in _DEPENDENCIAS_MRPACK)
    if desconocidas:
        raise FalloModpack(f"el mrpack pide dependencias desconocidas: {', '.join(desconocidas)}")
    mc = str(deps.get("minecraft") or "").strip()
    if not mc:
        raise FalloModpack("el mrpack no dice la version de Minecraft")
    encontrados = []
    for clave, cargador in (
        ("forge", "forge"),
        ("neoforge", "neoforge"),
        ("fabric-loader", "fabric"),
        ("quilt-loader", "quilt"),
    ):
        valor = str(deps.get(clave) or "").strip()
        if valor:
            encontrados.append((cargador, valor))
    if len(encontrados) > 1:
        raise FalloModpack("el mrpack declara mas de un cargador")
    if encontrados:
        return mc, encontrados[0][0], encontrados[0][1]
    return mc, "vanilla", ""


def _registrar_ruta(vistas: set[str], relativo: str) -> None:
    """Rechaza dos entradas que solo cambian mayusculas/minusculas."""
    clave = relativo.replace("\\", "/").casefold()
    if clave in vistas:
        raise FalloModpack(f"el pack repite una ruta: {relativo}")
    vistas.add(clave)


def _cargar_cf(manifiesto: dict) -> tuple[str, str, str, str]:
    mc_info = manifiesto.get("minecraft") or {}
    mc = str(mc_info.get("version") or "").strip()
    nombre = str(manifiesto.get("name") or "Modpack").strip() or "Modpack"
    cargador, version = "vanilla", ""
    for item in mc_info.get("modLoaders") or []:
        if not isinstance(item, dict):
            continue
        ident = str(item.get("id") or "")
        if ident.startswith("forge-"):
            cargador, version = "forge", ident.split("-", 1)[1]
        elif ident.startswith("neoforge-"):
            cargador, version = "neoforge", ident.split("-", 1)[1]
        elif ident.startswith("fabric-"):
            cargador, version = "fabric", ident.split("-", 1)[1]
        elif ident.startswith("quilt-"):
            cargador, version = "quilt", ident.split("-", 1)[1]
        if item.get("primary"):
            break
    if not mc:
        raise FalloModpack("el zip de CurseForge no dice la version de Minecraft")
    return nombre, mc, cargador, version


def inspeccionar(archivo: Path) -> dict:
    archivo = Path(archivo)
    if not archivo.is_file():
        raise FalloModpack("no se recibio el archivo")
    if archivo.stat().st_size > LIMITE_ZIP:
        raise FalloModpack("el pack pasa de 1 GB")
    try:
        with zipfile.ZipFile(archivo) as z:
            nombres = [_seguro_miembro(n) for n in z.namelist()]
            comprimir.verificar(z, LIMITE_DESCOMPRIMIDO, LIMITE_ENTRADA, FalloModpack)
            indice = _leer_json_zip(z, "modrinth.index.json")
            if indice:
                mc, cargador, version = _dependencias_mrpack(indice)
                return {
                    "tipo": "mrpack",
                    "nombre": str(indice.get("name") or archivo.stem),
                    "mc": mc,
                    "cargador": cargador,
                    "cargador_version": version,
                    "archivos": len(indice.get("files") or []),
                }
            manifiesto = _leer_json_zip(z, "manifest.json")
            if manifiesto and "minecraft" in manifiesto:
                nombre, mc, cargador, version = _cargar_cf(manifiesto)
                tiene_jars = any(n.lower().endswith(".jar") for n in nombres)
                return {
                    "tipo": "curseforge",
                    "nombre": nombre,
                    "mc": mc,
                    "cargador": cargador,
                    "cargador_version": version,
                    "archivos": len(manifiesto.get("files") or []),
                    "jars_dentro": tiene_jars,
                }
            jars = [n for n in nombres if n.lower().endswith(".jar")]
            if not jars:
                raise FalloModpack("el zip no es un mrpack ni trae mods")
            return {
                "tipo": "zip",
                "nombre": archivo.stem,
                "mc": "",
                "cargador": "",
                "cargador_version": "",
                "archivos": len(jars),
            }
    except zipfile.BadZipFile as fallo:
        raise FalloModpack("el archivo no es un zip valido") from fallo


def _extraer_overrides(z: zipfile.ZipFile, juego: Path, prefijos: tuple[str, ...],
                       acumulado: list[int] | None = None) -> int:
    """Copia una capa de overrides. Cada capa detecta duplicados por mayusculas;
    una capa posterior (client-overrides) puede pisar a proposito a la anterior."""
    copiados = 0
    vistas: set[str] = set()
    juego = Path(juego)
    total = acumulado if acumulado is not None else [0]
    for info in z.infolist():
        nombre = _seguro_miembro(info.filename)
        if info.is_dir():
            continue
        relativo = None
        for prefijo in prefijos:
            if nombre.startswith(prefijo):
                relativo = nombre[len(prefijo):]
                break
        if relativo is None:
            continue
        if not relativo or relativo.endswith("/"):
            continue
        _registrar_ruta(vistas, relativo)
        total[0] += max(0, info.file_size)
        if total[0] > LIMITE_DESCOMPRIMIDO:
            raise FalloModpack("el pack descomprimido es demasiado grande")
        destino = (juego / relativo).resolve()
        if juego.resolve() not in destino.parents and destino != juego.resolve():
            raise FalloModpack("el pack intenta escribir fuera de la instancia")
        destino.parent.mkdir(parents=True, exist_ok=True)
        with z.open(info) as origen, open(destino, "wb") as salida:
            shutil.copyfileobj(origen, salida)
        copiados += 1
    return copiados


def _bajar_archivos_mrpack(z_unused, indice: dict, juego: Path, decir) -> int:
    archivos = indice.get("files") or []
    bajados = 0
    juego = Path(juego)
    vistas: set[str] = set()
    for item in archivos:
        if not isinstance(item, dict):
            continue
        env = item.get("env") or {}
        if not isinstance(env, dict):
            env = {}
        if env.get("client") == "unsupported":
            continue
        ruta = _seguro_miembro(str(item.get("path") or ""))
        if not ruta:
            continue
        _registrar_ruta(vistas, ruta)
        opcional = env.get("client") == "optional"
        hashes = item.get("hashes") or {}
        if not isinstance(hashes, dict) or not hashes.get("sha512"):
            raise FalloModpack(f"{Path(ruta).name} no declara sha512; se rechaza")
        esperado = str(hashes.get("sha512") or "").strip()
        if not _SHA512_RE.match(esperado):
            raise FalloModpack(f"{Path(ruta).name} trae un sha512 invalido")
        urls = item.get("downloads") or []
        if not isinstance(urls, list) or not urls:
            continue
        permitidas = [str(u) for u in urls if modrinth.url_permitida(str(u))]
        if not permitidas:
            raise FalloModpack(f"{Path(ruta).name} solo trae URLs de descarga no permitidas")
        destino = (juego / ruta).resolve()
        if juego.resolve() not in destino.parents and destino != juego.resolve():
            raise FalloModpack("el pack intenta escribir fuera de la instancia")
        if opcional:
            destino = destino.with_name(destino.name + ".disabled")
        decir("descargando", Path(ruta).name)
        ultimo = None
        for url in permitidas:
            try:
                modrinth.descargar(url, destino, esperado.lower())
                ultimo = None
                break
            except Exception as fallo:  # noqa: BLE001
                ultimo = fallo
        if ultimo:
            raise FalloModpack(f"no se pudo bajar {Path(ruta).name}: {ultimo}")
        bajados += 1
    return bajados


def _bajar_mods_cf(datos: Path, manifiesto: dict, juego: Path, decir) -> list[dict]:
    """Descarga los archivos listados por el manifiesto de CurseForge."""
    archivos = manifiesto.get("files") or []
    if not isinstance(archivos, list):
        raise FalloModpack("el manifiesto de CurseForge no lista archivos")
    registros: list[dict] = []
    for item in archivos[:500]:
        if not isinstance(item, dict):
            continue
        try:
            proyecto = int(item.get("projectID") or 0)
            archivo = int(item.get("fileID") or 0)
        except (TypeError, ValueError):
            continue
        if proyecto <= 0 or archivo <= 0:
            continue
        obligatorio = item.get("required", True) is not False
        try:
            registro = curseforge.instalar_archivo_pack(
                datos, juego, proyecto, archivo, decir=decir)
        except curseforge.FalloCurseForge as fallo:
            if obligatorio:
                raise FalloModpack(
                    f"no se pudo bajar el mod {proyecto}/{archivo} del pack: {fallo}") from fallo
            continue
        registros.append(registro)
    return registros


def _resolver_cargador(datos: Path, mc: str, cargador: str, version: str) -> tuple[str, str, str]:
    if cargador in ("", "vanilla"):
        return mc, "vanilla", ""
    if version:
        return cargadores.ident(mc, cargador, version), cargador, version
    lista = cargadores.listar(datos, mc)
    for item in lista:
        if item.get("id") == cargador:
            recomendada = str(item.get("recomendada") or "")
            if not recomendada:
                raise FalloModpack(f"no hay version de {cargador} para {mc}")
            return cargadores.ident(mc, cargador, recomendada), cargador, recomendada
    raise FalloModpack(f"cargador desconocido: {cargador}")


def importar(datos: Path, archivo: Path, instancias: instmod.Instancias,
             nombre: str = "", mc_zip: str = "", cargador_zip: str = "fabric",
             decir=None) -> dict:
    """Crea una instancia e instala el contenido del pack."""
    say = decir or (lambda *a, **k: None)
    datos = Path(datos)
    archivo = Path(archivo)
    info = inspeccionar(archivo)
    tipo = info["tipo"]

    if tipo == "curseforge" and not info.get("jars_dentro") and not curseforge.clave(datos):
        raise FalloModpack(
            "este zip de CurseForge solo lista IDs; para bajar esos mods por la "
            "API oficial hace falta una clave de API gratuita (Ajustes > CurseForge "
            "o VESPERA_CURSEFORGE_KEY). Exportalo como .mrpack o un zip que ya "
            "traiga los jars."
        )

    if tipo == "zip":
        mc = str(mc_zip or "").strip()
        if not mc:
            raise FalloModpack("un zip sin manifiesto necesita la version de Minecraft")
        cargador = str(cargador_zip or "fabric").strip().lower() or "fabric"
        version_cargador = ""
    else:
        mc = info["mc"]
        cargador = info["cargador"]
        version_cargador = info["cargador_version"]

    if not catalogo.existe(datos, mc):
        # sin red el catalogo puede no conocerla; igual se acepta el id limpio
        if not mc:
            raise FalloModpack("falta la version de Minecraft")

    version_final, cargador, version_cargador = _resolver_cargador(
        datos, mc, cargador, version_cargador)
    titulo = str(nombre or info.get("nombre") or "Modpack").strip() or "Modpack"
    say("instancia", titulo)
    nueva = instancias.crear(
        titulo, version_final, cargador=cargador,
        cargador_version=version_cargador, mc=mc,
    )
    juego = instancias.juego(nueva["id"])

    with zipfile.ZipFile(archivo) as z:
        if tipo == "mrpack":
            indice = _leer_json_zip(z, "modrinth.index.json") or {}
            say("descargando", "archivos del pack")
            _bajar_archivos_mrpack(z, indice, juego, say)
            acumulado = [0]
            _extraer_overrides(z, juego, ("overrides/",), acumulado)
            _extraer_overrides(z, juego, ("client-overrides/",), acumulado)
        elif tipo == "curseforge":
            _extraer_overrides(z, juego, ("overrides/",))
            # jars sueltos en la raiz o en mods/
            _extraer_overrides(z, juego, ("mods/",))
            for info_zip in z.infolist():
                nombre_zip = _seguro_miembro(info_zip.filename)
                if info_zip.is_dir() or not nombre_zip.lower().endswith(".jar"):
                    continue
                if "/" in nombre_zip:
                    continue
                destino = juego / "mods" / Path(nombre_zip).name
                destino.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info_zip) as origen, open(destino, "wb") as salida:
                    shutil.copyfileobj(origen, salida)
            manifiesto_cf = _leer_json_zip(z, "manifest.json") or {}
            if curseforge.clave(datos):
                registros_cf = _bajar_mods_cf(datos, manifiesto_cf, juego, say)
                if registros_cf:
                    # los jars ya estaban en el zip no pisan el manifiesto
                    existentes = modulo_mods.listar(juego)
                    por_archivo = {m["archivo"]: m for m in existentes}
                    for registro in registros_cf:
                        por_archivo[registro["archivo"]] = registro
                    modulo_mods._registrar(juego, list(por_archivo.values()))
        else:
            # zip generico: mods/ o jars en la raiz
            extraidos = _extraer_overrides(z, juego, ("overrides/",))
            destino_mods = juego / "mods"
            destino_mods.mkdir(parents=True, exist_ok=True)
            for info_zip in z.infolist():
                nombre_zip = _seguro_miembro(info_zip.filename)
                if info_zip.is_dir() or not nombre_zip.lower().endswith(".jar"):
                    continue
                if nombre_zip.startswith("overrides/"):
                    continue
                destino = destino_mods / Path(nombre_zip).name
                with z.open(info_zip) as origen, open(destino, "wb") as salida:
                    shutil.copyfileobj(origen, salida)
                extraidos += 1
            if extraidos == 0:
                raise FalloModpack("el zip no trajo mods")

    say("listo", nueva["id"])
    return {"instancia": nueva, "pack": info}


def _archivo_mrpack(version: dict) -> dict | None:
    archivos = [f for f in (version.get("files") or [])
                if str(f.get("filename") or "").lower().endswith(".mrpack")]
    for f in archivos:
        if f.get("primary"):
            return f
    return archivos[0] if archivos else None


def instalar_modrinth(datos: Path, slug: str, instancias: instmod.Instancias,
                      mc: str = "", cargador: str = "", nombre: str = "",
                      decir=None) -> dict:
    """Descarga el .mrpack mas reciente de un proyecto de Modrinth y lo importa.

    Filtra por version de Minecraft y, si se indica, por cargador. Exige
    SHA-512 valido y URL permitida por ``modrinth.descargar``.
    """
    say = decir or (lambda *a, **k: None)
    slug = str(slug or "").strip()
    if not slug or len(slug) > 120 or any(c in slug for c in "/\\?# "):
        raise FalloModpack("identificador de modpack invalido")
    mc = str(mc or "").strip()
    cargador = str(cargador or "").strip().lower()
    say("buscando", slug)
    versiones = modrinth.versiones_para(slug, mc)
    if cargador:
        compatibles = [v for v in versiones if cargador in (v.get("loaders") or [])]
        if not compatibles:
            raise FalloModpack("el modpack no tiene una version para ese cargador")
        versiones = compatibles
    elegida = modrinth.elegir(versiones, None)
    if not elegida:
        raise FalloModpack("el modpack no tiene una version compatible")
    archivo = _archivo_mrpack(elegida)
    if not archivo:
        raise FalloModpack("el modpack no publica un archivo .mrpack")
    hashes = archivo.get("hashes") or {}
    sha = str(hashes.get("sha512") or "")
    if not _SHA512_RE.match(sha):
        raise FalloModpack("el .mrpack remoto no trae sha512 valido")
    cache = Path(datos) / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    temporal = cache / f"mrpack-{os.getpid()}-{abs(hash((slug, sha))) % (10 ** 12)}.mrpack"
    say("descargando", f"{slug} {elegida.get('version_number', '')}".strip())
    try:
        modrinth.descargar(str(archivo.get("url") or ""), temporal, sha, limite=300.0)
        resultado = importar(Path(datos), temporal, instancias, nombre=nombre,
                             decir=say)
        resultado["version"] = str(elegida.get("version_number") or "")
        resultado["proyecto"] = slug
        return resultado
    finally:
        temporal.unlink(missing_ok=True)
