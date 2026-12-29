"""Diagnostico de crashes y logs de Minecraft (clean-room, solo biblioteca estandar).

Ideas de reglas tomadas como referencia de comportamiento de Crash-Assistant
(KostromDan) y mcla (GlobeMC), sin copiar codigo de esos proyectos.

``analizar(texto)`` devuelve ``causa_probable``, ``hallazgos`` y ``total``.
No escribe archivos ni usa red: solo lee el texto del log que se le pasa.
"""

from __future__ import annotations

import re

TOPE_TEXTO = 512 * 1024

REG_DUPLICADOS = re.compile(r"Found duplicate mods:\s*\r?\n((?:[ \t]+[^\r\n]+\r?\n?)+)", re.IGNORECASE)
REG_REDIRECT = re.compile(
    r"@Redirect conflict\. Skipping ([^\s:]+)\.mixins\.json:[^\r\n]*?already redirected by ([^\s:]+)\.mixins\.json"
)
REG_FABRIC_FALTA = re.compile(
    r"Mod(?: file)?\s+'([^']+)'[^\r\n]*?\s(?:requires|needs)\s+(?:version\s+)?(.+?)\s+of\s+([^,\r\n]+?),\s+which is missing",
    re.IGNORECASE,
)
REG_FORGE_FALTA = re.compile(
    r"Mod ID:\s*'([^']+)',\s*Requested by:\s*'([^']+)',\s*Expected range:\s*'([^']+)',\s*Actual version:\s*'([^']+)'"
)
REG_FABRIC_MISSING_BLOCK = re.compile(r"Missing or unsupported mandatory dependencies:", re.IGNORECASE)
REG_CLASSFILE = re.compile(
    r"class file version\s+(\d+)(?:\.(\d+))?[\s\S]{0,160}?only recognizes[^\d]{0,40}(\d+)(?:\.(\d+))?"
)
REG_UNSUPPORTED = re.compile(r"UnsupportedClassVersionError(?::\s*([^\r\n]+))?")
REG_OOM_META = re.compile(r"OutOfMemoryError:\s*Metaspace|Metaspace")
REG_OOM_HEAP = re.compile(
    r"OutOfMemoryError:\s*(Java heap space|GC overhead limit exceeded|Direct buffer memory)|java\.lang\.OutOfMemoryError\b"
)
REG_MODULES = re.compile(r"Modules?\s+(\S+)\s+and\s+(\S+)\s+export package\s+(\S+)")
REG_JVM_FATAL = re.compile(r"A fatal error has been detected by the Java Runtime Environment|EXCEPTION_(?:ACCESS_VIOLATION|STACK_OVERFLOW)\s*\(")
REG_GPU_DRIVER = re.compile(r"(atio6axx(?:64)?|nvoglv64|ig[0-9]+icd(?:64)?|OPENGL32)\.dll", re.IGNORECASE)
REG_GLFW = re.compile(r"GLFW error[^\r\n]*|driver does not appear to support OpenGL|Pixel format not accelerated|Failed to create window", re.IGNORECASE)
REG_CORRUPTO = re.compile(r"zip END header not found|invalid LOC header \(bad signature\)|zip file is empty|Failed to create secure jar", re.IGNORECASE)
REG_FALTA_CLASE = re.compile(r"(?:NoClassDefFoundError|ClassNotFoundException):\s*([^\s:\r\n]+)")
REG_DISCO = re.compile(r"not enough space on the disk|No space left on device|There is not enough space", re.IGNORECASE)
REG_PUERTO = re.compile(r"FAILED TO BIND TO PORT|Address already in use", re.IGNORECASE)
REG_RESOLUCION = re.compile(r"Incompatible mods found!|Mod resolution encountered an incompatible mod set", re.IGNORECASE)
REG_MIXIN_APPLY = re.compile(r"Mixin apply failed[^\r\n]*|MixinApplyError[^\r\n]*|Error loading mixin config[^\r\n]*")


def _java_para(major: int) -> int:
    return major - 44


def analizar(texto: str) -> dict:
    """Analiza el texto de un log o crash-report y devuelve los hallazgos."""
    log = (texto or "")[-TOPE_TEXTO:]
    hallazgos: list[dict] = []
    vistos: set[str] = set()

    def add(ident: str, gravedad: str, titulo: str, detalle: str, sugerencia: str) -> None:
        if ident in vistos:
            return
        vistos.add(ident)
        hallazgos.append({
            "id": ident,
            "gravedad": gravedad,
            "titulo": titulo,
            "detalle": detalle[:400],
            "sugerencia": sugerencia,
        })

    m = REG_OOM_META.search(log)
    if m and REG_OOM_HEAP.search(log):
        add("oom_metaspace", "error", "Se agoto el Metaspace (no el heap)",
            "java.lang.OutOfMemoryError: Metaspace",
            "Subir -XX:MaxMetaspaceSize o quitar mods con muchos mixins.")
    else:
        m = REG_OOM_HEAP.search(log)
        if m:
            add("oom_heap", "error", "Memoria heap agotada",
                m.group(0),
                "Asignar mas RAM en la instancia (dejar 2-4 GB libres al sistema) y revisar mods con fugas.")

    m = REG_DUPLICADOS.search(log)
    if m:
        lineas = [l.strip() for l in m.group(1).splitlines() if l.strip()]
        nombres = []
        for l in lineas:
            if " : " in l:
                nombres.append(l.split(" : ", 1)[0].strip())
            elif ":" in l:
                nombres.append(l.split(":", 1)[0].strip())
        add("duplicate_mods", "error", "Mods duplicados en la carpeta mods/",
            ", ".join(dict.fromkeys(nombres)) or m.group(0)[:200],
            "Dejar una sola copia de cada mod (misma version o versiones distintas que se pisan).")

    m = REG_REDIRECT.search(log)
    if m:
        add("mixin_redirect_conflict", "error", "@Redirect en conflicto entre dos mods",
            f"{m.group(1)} ya redirige; {m.group(2)} intenta redirigir lo mismo",
            f"Quitar uno de los dos mods ({m.group(1)} / {m.group(2)}) o actualizarlos.")

    faltan = []
    for mm in REG_FABRIC_FALTA.finditer(log):
        faltan.append(f"{mm.group(1).strip()} necesita {mm.group(3).strip()} {mm.group(2).strip()}")
    for mm in REG_FORGE_FALTA.finditer(log):
        faltan.append(f"{mm.group(2)} pide {mm.group(1)} {mm.group(3)} (tiene {mm.group(4)})")
    if faltan:
        add("missing_dependency", "error", "Falta una dependencia o version incompatible",
            "; ".join(dict.fromkeys(faltan)),
            "Instalar/actualizar la dependencia que falta en la version pedida (Modrinth la resuelve sola).")
    elif REG_FABRIC_MISSING_BLOCK.search(log):
        add("missing_dependency", "error", "Faltan dependencias obligatorias",
            "Missing or unsupported mandatory dependencies",
            "Instalar las dependencias listadas arriba en el log.")

    m = REG_MIXIN_APPLY.search(log)
    if m:
        add("mixin_apply_failed", "error", "Un mixin no se pudo aplicar",
            m.group(0), "Actualizar el mod que falla o el mod contra el que parchea; revisar el mod citado.")

    m = REG_UNSUPPORTED.search(log) or REG_CLASSFILE.search(log)
    if m:
        cf = REG_CLASSFILE.search(log)
        detalle = m.group(0)
        sug = "Usar la version de Java que pide la instancia (revisar ajustes de Java en Vespera)."
        if cf:
            req = _java_para(int(cf.group(1)))
            act = _java_para(int(cf.group(3)))
            detalle = f"clase compilada para Java {req}; el runtime actual es Java {act}"
            sug = f"Cambiar la instancia a Java {req}."
        add("java_version", "error", "Java equivocado para esta version", detalle, sug)

    m = REG_MODULES.search(log)
    if m:
        add("module_export_conflict", "error", "Dos mods exportan el mismo paquete",
            f"{m.group(1)} y {m.group(2)} exportan {m.group(3)}",
            "Quitar uno de los dos mods (conflicto de modulos de Java).")

    m = REG_GPU_DRIVER.search(log)
    if m:
        add("gpu_driver_crash", "aviso", "El driver de la GPU aparece en el crash",
            f"modulo nativo: {m.group(1)}.dll",
            "Actualizar (o limpiar e instalar de cero) los drivers de video; probar sin shaders/optifine.")

    m = REG_JVM_FATAL.search(log)
    if m:
        add("jvm_fatal", "error", "Crash nativo de la JVM (hs_err)",
            m.group(0),
            "Revisar el hs_err_pid*.log; suele ser driver GPU, Java corrupto o un mod con codigo nativo.")

    m = REG_GLFW.search(log)
    if m:
        add("glfw_opengl", "error", "No se pudo crear la ventana / OpenGL",
            m.group(0), "Actualizar drivers GPU o usar Java con el OpenGL correcto para esta PC.")

    m = REG_CORRUPTO.search(log)
    if m:
        add("corrupted_jar", "error", "Jar corrupto o descarga a medias",
            m.group(0), "Borrar el jar afectado y volver a descargarlo/verificar hash.")

    m = REG_FALTA_CLASE.search(log)
    if m:
        clase = m.group(1).strip()
        add("missing_class", "aviso", "Clase que falta en tiempo de ejecucion",
            clase,
            "Si empieza por el nombre de un mod, reinstalar ese mod; si no, instalar la dependencia que la aporta.")

    m = REG_DISCO.search(log)
    if m:
        add("disk_full", "error", "Sin espacio en disco", m.group(0),
            "Liberar espacio en la unidad donde esta la instancia.")

    m = REG_PUERTO.search(log)
    if m:
        add("port_in_use", "aviso", "Puerto ocupado", m.group(0),
            "Cerrar el otro proceso que usa el puerto o cambiar el puerto en ajustes.")

    if REG_RESOLUCION.search(log) and "missing_dependency" not in vistos:
        add("mod_resolution", "error", "Mods incompatibles entre si",
            REG_RESOLUCION.search(log).group(0),
            "Revisar la lista de mods que imprime el log y quitar el que choca.")

    prioridad = {
        "oom_heap": 1, "oom_metaspace": 1, "java_version": 2, "missing_dependency": 3,
        "duplicate_mods": 4, "mixin_redirect_conflict": 5, "module_export_conflict": 6,
        "corrupted_jar": 7, "mod_resolution": 8, "jvm_fatal": 9, "gpu_driver_crash": 10,
    }
    hallazgos.sort(key=lambda h: prioridad.get(h["id"], 50))
    return {
        "causa_probable": hallazgos[0] if hallazgos else None,
        "hallazgos": hallazgos,
        "total": len(hallazgos),
    }


def resumen(diagnostico: dict) -> str:
    """Frase corta para mostrar en la UI o en un aviso."""
    causa = (diagnostico or {}).get("causa_probable")
    if not causa:
        return "sin problemas conocidos detectados en el registro"
    return f"{causa.get('titulo', 'hallazgo')}: {causa.get('sugerencia', '')}".strip()
