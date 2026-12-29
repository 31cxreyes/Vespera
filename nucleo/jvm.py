"""Presets de argumentos JVM para las instancias.

Los flags comunes (G1GC tipo Aikar) sirven desde Java 8; ZGC solo se ofrece
cuando la version de Minecraft ya pide Java 21 o mas, y el preset ligero usa
SerialGC para equipos con poca memoria.
"""

from __future__ import annotations

from . import catalogo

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
