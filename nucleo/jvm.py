"""Presets de argumentos JVM para las instancias.

Los flags comunes (G1GC tipo Aikar) sirven desde Java 8; ZGC solo se ofrece
cuando la version de Minecraft ya pide Java 21 o mas, y el preset ligero usa
SerialGC para equipos con poca memoria.
"""

from __future__ import annotations

import re

from . import catalogo

# Flags que jamás deben viajar desde un ajuste guardado o un JSON editado a mano:
# cargan código nativo, ejecutan comandos o cambian el classpath.
_PROHIBIDO_XX = (
    "javaagent", "onerror", "onoutofmemoryerror", "oninternalerror",
    "compilecommand", "flags", "vmoptionsfile", "unlockdiagnosticvmoptions",
    "errorfile", "heapdumppath", "sharedarchivefile", "startflightrecording",
    "managedvmoptions", "nativeagent",
)
_PROHIBIDO_D = (
    "java.library.path", "java.home", "java.ext.dirs", "jdk.module.path",
    "java.class.path", "java.system.class.loader", "java.rmi.server.codebase",
    "javax.management.builder.initial", "java.security.manager",
    "jdk.attach.allowattachself",
)
_PREFIJOS_PROHIBIDOS = (
    "-javaagent", "-agentpath", "-agentlib", "-xrun", "-xbootclasspath",
    "-cp", "-classpath", "-jar", "-m", "--module", "@",
)
_FORMA_XX = re.compile(r"^-XX:[A-Za-z0-9_+\-=.]+$")
_FORMA_MEM = re.compile(r"^-x(mx|ms|mn|ss)\d+[kmgt]?$", re.IGNORECASE)
_FORMA_D = re.compile(r"^-D([A-Za-z_][A-Za-z0-9_.]*)=(.+)$")


def token_seguro(token: str) -> bool:
    """True si el token es un argumento JVM de memoria/GC/propiedad inofensivo."""
    if not token or len(token) > 160:
        return False
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in token):
        return False
    bajo = token.lower()
    if bajo.startswith(_PREFIJOS_PROHIBIDOS):
        return False
    if _FORMA_MEM.match(token):
        return True
    if token.startswith("-XX:"):
        if not _FORMA_XX.match(token):
            return False
        cuerpo = bajo[4:]
        return not any(prohibido in cuerpo for prohibido in _PROHIBIDO_XX)
    match = _FORMA_D.match(token)
    if match:
        clave = match.group(1).lower()
        if clave in _PROHIBIDO_D or any(clave.startswith(p + ".") for p in _PROHIBIDO_D):
            return False
        return True
    return False


def args_seguros(texto: str | None) -> list[str]:
    """Separa por espacios y descarta cualquier flag que no pase la allowlist."""
    if not texto:
        return []
    return [t for t in str(texto).split() if token_seguro(t)]


def limpiar_args(texto: str | None) -> str:
    """Devuelve solo los argumentos JVM seguros, unidos por un espacio."""
    return " ".join(args_seguros(texto))

G1 = [
    "-XX:+UseG1GC",
    "-XX:+ParallelRefProcEnabled",
    "-XX:MaxGCPauseMillis=200",
    "-XX:+UnlockExperimentalVMOptions",
    "-XX:+DisableExplicitGC",
    "-XX:+AlwaysPreTouch",
    "-XX:G1NewSizePercent=30",
    "-XX:G1MaxNewSizePercent=40",
    "-XX:G1HeapRegionSize=8M",
    "-XX:G1ReservePercent=20",
    "-XX:G1HeapWastePercent=5",
    "-XX:G1MixedGCCountTarget=4",
    "-XX:InitiatingHeapOccupancyPercent=15",
    "-XX:G1MixedGCLiveThresholdPercent=90",
    "-XX:G1RSetUpdatingPauseTimePercent=5",
    "-XX:SurvivorRatio=32",
    "-XX:+PerfDisableSharedMem",
    "-XX:MaxTenuringThreshold=1",
]

SERIAL = ["-XX:+UseSerialGC", "-XX:+DisableExplicitGC"]
ZGC = ["-XX:+UseZGC", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch"]


def presets(mc: str, ram_mb: int = 4096) -> list[dict]:
    """Lista de presets aplicables a la version de Minecraft dada."""
    mc = str(mc or "").strip()
    try:
        mayor = catalogo.java_para(mc) if mc else 21
    except Exception:  # noqa: BLE001 - version rara: se asume Java moderno
        mayor = 21
    salida = [{
        "id": "equilibrado",
        "nombre": "Equilibrado (G1GC)",
        "texto": " ".join(G1),
        "descripcion": "Colector G1 afinado para Minecraft: pausas parejas y buen rendimiento general.",
        "recomendado": True,
    }]
    if mayor >= 21:
        salida.append({
            "id": "zgc",
            "nombre": "Pausas minimas (ZGC)",
            "texto": " ".join(ZGC),
            "descripcion": "ZGC de Java 21+: casi sin pausas visibles; gasta algo mas de memoria.",
            "recomendado": False,
        })
    salida.append({
        "id": "ligero",
        "nombre": "Ligero (SerialGC)",
        "texto": " ".join(SERIAL),
        "descripcion": "Para equipos con poca RAM o CPUs antiguas: menos sobrecarga, pausas mas largas.",
        "recomendado": False,
    })
    return salida
