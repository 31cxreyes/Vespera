"""Mods de una instancia: listar, prender, apagar, quitar e instalar.

La carpeta ``mods/`` es la fuente de verdad. Un jar apagado se renombra a
``.jar.disabled`` para que el cargador lo ignore. Instalar desde Modrinth
resuelve dependencias obligatorias (Fabric API, librerias) y verifica SHA-512.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import modrinth

MANIFIESTO = "vespera-mods.json"
CARPETA_ROLLBACK = ".vespera-rollback"
MAX_HISTORIAL = 5
_NOMBRE_OK = re.compile(r"^[\w.\-+ ()\[\],]+\.jar(?:\.disabled)?$", re.IGNORECASE)


class FalloMods(Exception):
    pass


def carpeta(juego: Path) -> Path:
    destino = Path(juego) / "mods"
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _manifiesto(juego: Path) -> Path:
    return carpeta(juego) / MANIFIESTO


def _leer_manifiesto(juego: Path) -> dict:
    ruta = _manifiesto(juego)
    if not ruta.is_file():
        return {"mods": []}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"mods": []}
    if not isinstance(datos, dict):
        return {"mods": []}
    datos.setdefault("mods", [])
    return datos


def _guardar_manifiesto(juego: Path, datos: dict) -> None:
    ruta = _manifiesto(juego)
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)


def _seguro(nombre: str) -> str:
    base = Path(str(nombre or "")).name
    if not base or base in (".", "..") or not _NOMBRE_OK.match(base):
        raise FalloMods("nombre de mod invalido")
    return base


def _titulo(nombre: str) -> str:
    base = nombre
    if base.lower().endswith(".disabled"):
        base = base[: -len(".disabled")]
    if base.lower().endswith(".jar"):
        base = base[: -len(".jar")]
    return base.replace("_", " ").replace("-", " ")


def listar(juego: Path) -> list[dict]:
    destino = carpeta(juego)
    meta = {str(m.get("archivo", "")): m for m in _leer_manifiesto(juego).get("mods", [])
            if isinstance(m, dict)}
    salida = []
    vistos = set()
    for ruta in sorted(destino.iterdir(), key=lambda p: p.name.lower()):
        if not ruta.is_file():
            continue
        nombre = ruta.name
        activo = True
        if nombre.lower().endswith(".jar.disabled"):
            activo = False
        elif not nombre.lower().endswith(".jar"):
            continue
        vistos.add(nombre)
        extra = meta.get(nombre) or meta.get(nombre.replace(".disabled", "")) or {}
        salida.append({
            "archivo": nombre,
            "titulo": extra.get("titulo") or _titulo(nombre),
            "version": extra.get("version") or "",
            "slug": extra.get("slug") or "",
            "id": extra.get("id") or "",
            "version_id": extra.get("version_id") or "",
            "activo": activo,
            "bytes": ruta.stat().st_size,
            "origen": extra.get("origen") or "local",
            "pin": bool(extra.get("pin")),
            "historial": len(extra.get("historial") or []),
        })
    return salida


def _ruta_mod(juego: Path, archivo: str) -> Path:
    nombre = _seguro(archivo)
    destino = carpeta(juego)
    directo = destino / nombre
    if directo.is_file():
        return directo
    if nombre.lower().endswith(".jar"):
        otro = destino / f"{nombre}.disabled"
        if otro.is_file():
            return otro
    if nombre.lower().endswith(".jar.disabled"):
        otro = destino / nombre[: -len(".disabled")]
        if otro.is_file():
            return otro
    raise FalloMods(f"no esta el mod {nombre}")


def activar(juego: Path, archivo: str, activo: bool) -> dict:
    ruta = _ruta_mod(juego, archivo)
    destino = carpeta(juego)
    if activo:
        if ruta.name.lower().endswith(".disabled"):
            nuevo = destino / ruta.name[: -len(".disabled")]
            if nuevo.exists():
                raise FalloMods(f"ya existe {nuevo.name}")
            ruta.replace(nuevo)
            ruta = nuevo
    else:
        if not ruta.name.lower().endswith(".disabled"):
            nuevo = destino / f"{ruta.name}.disabled"
            if nuevo.exists():
                raise FalloMods(f"ya existe {nuevo.name}")
            ruta.replace(nuevo)
            ruta = nuevo
    return {"archivo": ruta.name, "activo": activo}


def quitar(juego: Path, archivo: str) -> None:
    ruta = _ruta_mod(juego, archivo)
    ruta.unlink()
    datos = _leer_manifiesto(juego)
    datos["mods"] = [m for m in datos.get("mods", [])
                     if isinstance(m, dict) and m.get("archivo") not in (archivo, ruta.name)]
    _guardar_manifiesto(juego, datos)


def _registrar(juego: Path, registros: list[dict]) -> None:
    datos = _leer_manifiesto(juego)
    por_archivo = {str(m.get("archivo")): m for m in datos.get("mods", []) if isinstance(m, dict)}
    for item in registros:
        por_archivo[item["archivo"]] = item
    datos["mods"] = sorted(por_archivo.values(), key=lambda m: str(m.get("titulo", "")).lower())
    _guardar_manifiesto(juego, datos)


def instalar(juego: Path, slug: str, mc: str, cargador: str, decir=None) -> dict:
    """Baja un proyecto de Modrinth y sus dependencias obligatorias."""
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    cargador = str(cargador or "").strip().lower()
    mc = str(mc or "").strip()
    slug = str(slug or "").strip()
    if not slug:
        raise FalloMods("falta el mod")
    if not mc:
        raise FalloMods("la instancia no tiene version de Minecraft")
    if cargador in ("", "vanilla"):
        raise FalloMods("esta instancia es Vanilla: elegi Fabric, Forge, NeoForge o Quilt")

    say("resolviendo", slug)
    elegidos = modrinth.resolver([(slug, None)], mc, cargador, decir=say)
    carpeta_mods = carpeta(juego)
    instalados = []
    for item in elegidos:
        info, version = item["proyecto"], item["version"]
        archivo = modrinth.archivo(version)
        nombre = Path(str(archivo.get("filename") or "mod.jar")).name
        if not nombre.lower().endswith(".jar"):
            continue
        destino = carpeta_mods / nombre
        esperado = (archivo.get("hashes") or {}).get("sha512")
        say("descargando", info.get("title") or nombre)
        modrinth.descargar(str(archivo["url"]), destino, esperado)
        # si estaba apagado con el mismo nombre, se deja activo
        disabled = carpeta_mods / f"{nombre}.disabled"
        disabled.unlink(missing_ok=True)
        registro = {
            "id": info.get("id", ""),
            "slug": info.get("slug", slug),
            "titulo": info.get("title", nombre),
            "version": version.get("version_number", ""),
            "version_id": version.get("id", ""),
            "archivo": nombre,
            "sha512": esperado or "",
            "origen": "modrinth",
            "activo": True,
        }
        instalados.append(registro)
    _registrar(juego, instalados)
    return {"instalados": instalados, "mods": listar(juego)}


def buscar(consulta: str, mc: str, cargador: str, limite: int = 20) -> list[dict]:
    return modrinth.buscar(consulta, juego=mc, cargador=cargador, limite=limite, tipo="mod")


# ------------------------------------------------------------------ detalle
MAX_IDENTIFICADOR = 120
_IDENT_PROHIBIDOS = frozenset("/\\?#")
FUENTES_DETALLE = ("modrinth", "curseforge")


def validar_ident(ident, fuente: str = "modrinth") -> tuple[str, str]:
    """Valida slug/id (<=120, sin / \\ ? # ni espacios) y la fuente del detalle."""
    origen = str(fuente or "modrinth").strip().lower()
    if origen not in FUENTES_DETALLE:
        raise FalloMods("fuente invalida: usa modrinth o curseforge")
    texto = str(ident or "").strip()
    if not texto:
        raise FalloMods("falta el slug o id del mod")
    if len(texto) > MAX_IDENTIFICADOR:
        raise FalloMods("el slug o id del mod es demasiado largo")
    if (any(c in _IDENT_PROHIBIDOS for c in texto)
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in texto)
            or set(texto) <= {"."}):
        raise FalloMods("slug o id del mod invalido")
    return texto, origen


def _medios_seguros(ficha: dict) -> dict:
    """Revalida icono y galeria contra la allowlist de medios (solo https, puerto 443)."""
    icono = ficha.get("icono")
    ficha["icono"] = (icono if isinstance(icono, str)
                      and modrinth.url_media_permitida(icono) else "")
    ficha["galeria"] = modrinth.sanear_medios(ficha.get("galeria"))
    return ficha


def detalle(juego: Path, datos: Path, ident: str, fuente: str = "modrinth") -> dict:
    """Ficha completa de un mod (Modrinth o CurseForge) con el estado de instalado."""
    texto, origen = validar_ident(ident, fuente)
    if origen == "curseforge":
        from . import curseforge
        ficha = curseforge.detalle(Path(datos), texto)
    else:
        ficha = modrinth.detalle_proyecto(texto)
    ficha = _medios_seguros(dict(ficha))
    ficha["instalado"] = esta_instalado(juego, ficha)
    return ficha


def esta_instalado(juego: Path, ficha: dict) -> bool:
    """True si la instancia ya tiene un mod con el mismo id o slug y origen."""
    origen = str(ficha.get("fuente") or "").lower()
    claves = {str(ficha.get(k) or "").strip().lower() for k in ("id", "slug")}
    claves.discard("")
    if not claves:
        return False
    for m in listar(juego):
        if str(m.get("origen") or "").lower() != origen:
            continue
        propias = {str(m.get(k) or "").strip().lower() for k in ("id", "slug")}
        if claves & propias:
            return True
    return False


def _clave_registro(nombre: str) -> str:
    base = str(nombre or "")
    if base.lower().endswith(".disabled"):
        base = base[: -len(".disabled")]
    return base


def _registro_para(datos: dict, archivo: str) -> dict | None:
    clave = _clave_registro(archivo)
    for m in datos.get("mods", []):
        if isinstance(m, dict) and _clave_registro(str(m.get("archivo", ""))) == clave:
            return m
    return None


def _item_por_archivo(juego: Path, archivo: str) -> dict:
    clave = _clave_registro(_seguro(archivo))
    for m in listar(juego):
        if _clave_registro(m["archivo"]) == clave:
            return m
    raise FalloMods(f"no esta el mod {archivo}")


def _version_resuelta(mod: dict, version_id: str | None, mc: str, cargador: str) -> dict:
    if version_id:
        try:
            return modrinth.version_por_id(version_id)
        except modrinth.FalloModrinth as fallo:
            raise FalloMods(f"no se pudo consultar esa version: {fallo}") from fallo
    if not mc or not cargador or cargador == "vanilla":
        raise FalloMods("la instancia no tiene version o cargador para buscar actualizaciones")
    try:
        lista = modrinth.versiones(mod["id"], mc, cargador)
    except modrinth.FalloModrinth as fallo:
        raise FalloMods(f"no se pudo consultar Modrinth: {fallo}") from fallo
    elegida = modrinth.elegir(lista)
    if not elegida:
        raise FalloMods(f"{mod['titulo']} no tiene versiones para {mc} {cargador}")
    return elegida


def _nombre_rollback(archivo: str, version_id: str) -> str:
    base = _clave_registro(archivo)
    if base.lower().endswith(".jar"):
        base = base[: -4]
    limpio = re.sub(r"[^\w.\-]+", "_", base)[:80] or "mod"
    sello = re.sub(r"[^\w.\-]+", "_", str(version_id or "anterior"))[:40]
    return f"{limpio}__{sello}.jar"


def fijar(juego: Path, archivo: str, fijado: bool = True) -> dict:
    """Fija un mod de Modrinth a su version actual: no se actualiza hasta soltarlo."""
    juego = Path(juego)
    item = _item_por_archivo(juego, archivo)
    datos = _leer_manifiesto(juego)
    reg = _registro_para(datos, item["archivo"])
    if reg is None or not reg.get("id") or reg.get("origen") != "modrinth":
        raise FalloMods("solo los mods instalados desde Modrinth se pueden fijar")
    reg["pin"] = bool(fijado)
    _guardar_manifiesto(juego, datos)
    return {"archivo": item["archivo"], "pin": bool(fijado), "version_id": reg.get("version_id", "")}


def buscar_actualizaciones(juego: Path, mc: str, cargador: str, decir=None) -> dict:
    """Compara cada mod de Modrinth con la ultima version compatible.

    Los mods fijados (pin) se informan aparte y nunca se actualizan solos.
    """
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    mc = str(mc or "").strip()
    cargador = str(cargador or "").strip().lower()
    datos = _leer_manifiesto(juego)
    actualizaciones: list[dict] = []
    fijados: list[str] = []
    revisados = 0
    pendientes: list[tuple[dict, str]] = []
    carpeta_mods = carpeta(juego)
    for m in listar(juego):
        if not m.get("id") or m.get("origen") != "modrinth":
            continue
        revisados += 1
        reg = _registro_para(datos, m["archivo"])
        if reg and reg.get("pin"):
            fijados.append(m["archivo"])
            continue
        if not mc or not cargador or cargador == "vanilla":
            continue
        huella = ""
        ruta = carpeta_mods / m["archivo"]
        try:
            if ruta.is_file():
                huella = modrinth.sha512(ruta)
        except OSError:
            huella = ""
        if not huella:
            huella = str((reg or {}).get("sha512") or "").strip().lower()
        pendientes.append((m, huella))
    lote: dict[str, dict] = {}
    hashes = [h for _, h in pendientes if h]
    if hashes:
        try:
            lote = modrinth.actualizaciones_en_lote(hashes, mc, cargador)
        except modrinth.FalloModrinth:
            lote = {}
    for m, huella in pendientes:
        say("consultando", m["titulo"])
        nueva = lote.get(huella) if huella else None
        if nueva is None:
            try:
                lista = modrinth.versiones(m["id"], mc, cargador)
            except modrinth.FalloModrinth:
                continue
            nueva = modrinth.elegir(lista)
        if not nueva:
            continue
        id_nuevo = str(nueva.get("id") or "")
        numero_nuevo = str(nueva.get("version_number") or "")
        if id_nuevo and id_nuevo == m.get("version_id"):
            continue
        if not id_nuevo and numero_nuevo == m.get("version"):
            continue
        try:
            archivo = modrinth.archivo(nueva)
        except modrinth.FalloModrinth:
            continue
        actualizaciones.append({
            "archivo": m["archivo"],
            "id": m["id"],
            "slug": m.get("slug") or "",
            "titulo": m["titulo"],
            "version_actual": m.get("version") or "",
            "version_nueva": numero_nuevo,
            "version_id_actual": m.get("version_id") or "",
            "version_id_nueva": id_nuevo,
            "archivo_nuevo": Path(str(archivo.get("filename") or "mod.jar")).name,
        })
    return {"actualizaciones": actualizaciones, "fijados": fijados, "revisados": revisados}


def _copiar_a_rollback(juego: Path, ruta: Path, version_id: str) -> dict | None:
    """Guarda una copia del jar actual para poder volver atras."""
    try:
        texto = ruta.read_bytes()
    except OSError:
        return None
    carpeta_rb = carpeta(juego) / CARPETA_ROLLBACK
    carpeta_rb.mkdir(parents=True, exist_ok=True)
    copia = _nombre_rollback(ruta.name, version_id or "anterior")
    destino = carpeta_rb / copia
    try:
        destino.write_bytes(texto)
    except OSError:
        return None
    return {"copia": copia, "bytes": len(texto)}


def actualizar(juego: Path, archivo: str, mc: str, cargador: str,
               version_id: str | None = None, decir=None) -> dict:
    """Actualiza un mod de Modrinth a la ultima version (o a una version_id).

    Antes de reemplazar el jar guarda una copia del anterior en
    mods/.vespera-rollback y apunta la version vieja en el manifiesto.
    """
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    item = _item_por_archivo(juego, archivo)
    datos = _leer_manifiesto(juego)
    reg = _registro_para(datos, item["archivo"])
    if reg is None or not reg.get("id") or reg.get("origen") != "modrinth":
        raise FalloMods("solo los mods instalados desde Modrinth se pueden actualizar")
    if reg.get("pin"):
        raise FalloMods(f"{item['titulo']} esta fijado: soltalo antes de actualizar")
    nueva = _version_resuelta(item, version_id, mc, cargador)
    id_nuevo = str(nueva.get("id") or "")
    numero_nuevo = str(nueva.get("version_number") or "")
    if id_nuevo and id_nuevo == str(reg.get("version_id") or ""):
        return {"actualizado": False, "motivo": "ya esta en la ultima version",
                "version": reg.get("version", "")}
    archivo_nuevo = modrinth.archivo(nueva)
    nombre = Path(str(archivo_nuevo.get("filename") or "mod.jar")).name
    if not nombre.lower().endswith(".jar"):
        raise FalloMods("la version nueva no trae un .jar")
    nombre = _seguro(nombre)
    esperado = (archivo_nuevo.get("hashes") or {}).get("sha512")
    ruta_vieja = _ruta_mod(juego, item["archivo"])
    activo = not ruta_vieja.name.lower().endswith(".disabled")
    carpeta_mods = carpeta(juego)
    destino = carpeta_mods / (nombre if activo else f"{nombre}.disabled")

    historial = [h for h in (reg.get("historial") or []) if isinstance(h, dict)]
    copia = _copiar_a_rollback(juego, ruta_vieja, str(reg.get("version_id") or "anterior"))
    if copia:
        historial.append({
            "version": reg.get("version", ""),
            "version_id": reg.get("version_id", ""),
            "archivo": _clave_registro(ruta_vieja.name),
            "sha512": reg.get("sha512", ""),
            "copia": copia["copia"],
        })
        historial = historial[-MAX_HISTORIAL:]

    say("descargando", item["titulo"])
    temporal = carpeta_mods / (nombre + ".nuevo")
    modrinth.descargar(str(archivo_nuevo["url"]), temporal, esperado)
    if not activo:
        temporal.replace(destino)
        if ruta_vieja != destino and ruta_vieja.exists():
            ruta_vieja.unlink()
    else:
        if ruta_vieja != destino and ruta_vieja.exists():
            ruta_vieja.unlink()
        temporal.replace(destino)
        apagado = carpeta_mods / f"{destino.name}.disabled"
        if apagado != destino and apagado.exists():
            apagado.unlink()

    registro = {
        "id": reg.get("id", ""),
        "slug": reg.get("slug", ""),
        "titulo": reg.get("titulo") or item["titulo"],
        "version": numero_nuevo,
        "version_id": id_nuevo,
        "archivo": nombre,
        "sha512": esperado or "",
        "origen": "modrinth",
        "activo": True,
        "pin": False,
        "historial": historial,
    }
    datos["mods"] = [m for m in datos.get("mods", [])
                     if not (isinstance(m, dict)
                             and _clave_registro(str(m.get("archivo", ""))) == _clave_registro(item["archivo"]))]
    datos["mods"].append(registro)
    _guardar_manifiesto(juego, datos)
    return {"actualizado": True, "anterior": reg.get("version", ""),
            "version": numero_nuevo, "version_id": id_nuevo, "archivo": destino.name}


def rollback(juego: Path, archivo: str, version_id: str | None = None,
             decir=None) -> dict:
    """Vuelve a una version anterior guardada en el historial del mod."""
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    item = _item_por_archivo(juego, archivo)
    datos = _leer_manifiesto(juego)
    reg = _registro_para(datos, item["archivo"])
    if reg is None:
        raise FalloMods("este mod no tiene historial de versiones")
    historial = [h for h in (reg.get("historial") or []) if isinstance(h, dict)]
    if not historial:
        raise FalloMods("no hay version anterior para volver")
    indice = len(historial) - 1
    if version_id:
        encontrado = [i for i, h in enumerate(historial)
                      if str(h.get("version_id") or "") == version_id]
        if not encontrado:
            raise FalloMods("esa version no esta en el historial")
        indice = encontrado[-1]
    anterior = historial[indice]
    ruta_actual = _ruta_mod(juego, item["archivo"])
    activo = not ruta_actual.name.lower().endswith(".disabled")
    nombre = _seguro(str(anterior.get("archivo") or item["archivo"]))
    carpeta_mods = carpeta(juego)
    destino = carpeta_mods / (nombre if activo else f"{nombre}.disabled")
    temporal = carpeta_mods / (nombre + ".volviendo")

    say("restaurando", item["titulo"])
    copia = None
    if anterior.get("copia"):
        candidata = carpeta_mods / CARPETA_ROLLBACK / Path(str(anterior["copia"])).name
        if candidata.is_file():
            copia = candidata
    if copia is not None:
        sha = str(anterior.get("sha512") or "").strip().lower()
        if sha and modrinth.sha512(copia) != sha:
            copia = None
    if copia is not None:
        shutil.copyfile(copia, temporal)
    else:
        id_viejo = str(anterior.get("version_id") or "")
        if not id_viejo:
            raise FalloMods("no se puede recuperar la version anterior")
        try:
            vieja = modrinth.version_por_id(id_viejo)
        except modrinth.FalloModrinth as fallo:
            raise FalloMods(f"no se pudo consultar la version anterior: {fallo}") from fallo
        archivo_viejo = modrinth.archivo(vieja)
        sha = (archivo_viejo.get("hashes") or {}).get("sha512")
        modrinth.descargar(str(archivo_viejo["url"]), temporal, sha)
        anterior["sha512"] = sha or anterior.get("sha512", "")

    if ruta_actual != destino and ruta_actual.exists():
        ruta_actual.unlink()
    temporal.replace(destino)
    if not activo:
        otro = carpeta_mods / nombre
        if otro.exists() and otro != destino:
            otro.unlink()

    nuevo_historial = [h for i, h in enumerate(historial) if i != indice]
    reg["version"] = str(anterior.get("version") or "")
    reg["version_id"] = str(anterior.get("version_id") or "")
    reg["archivo"] = nombre
    reg["sha512"] = anterior.get("sha512", "")
    reg["historial"] = nuevo_historial
    _guardar_manifiesto(juego, datos)
    return {"restaurado": True, "version": reg["version"],
            "version_id": reg["version_id"], "archivo": destino.name,
            "historial": len(nuevo_historial)}
