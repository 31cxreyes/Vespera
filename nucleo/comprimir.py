"""Verificacion segura de zips: primero tamanos declarados, despues CRC en streaming.

Evita que un zip bomba con cabeceras chicas pero contenido enorme se
descomprima entero (como hacia ``ZipFile.testzip``) antes de aplicar el limite.
"""

from __future__ import annotations

BLOQUE = 1 << 20


def verificar(z, limite_total: int, limite_entrada: int, error) -> int:
    """Valida tamanos declarados y luego lee cada entrada con tope.

    ``error`` es una fabrica de excepciones (por ejemplo ``FalloRecursos``).
    Devuelve el total de bytes descomprimidos. Propaga ``zipfile.BadZipFile``
    si el CRC no coincide. No extrae nada a disco.
    """
    total = 0
    for info in z.infolist():
        if info.is_dir():
            continue
        declarado = max(0, int(info.file_size or 0))
        if declarado > limite_entrada:
            raise error("una entrada del zip pasa del limite permitido")
        total += declarado
        if total > limite_total:
            raise error("el zip descomprimido pasa del limite permitido")
    leidos_total = 0
    for info in z.infolist():
        if info.is_dir():
            continue
        leidos = 0
        with z.open(info) as entrada:
            while True:
                bloque = entrada.read(BLOQUE)
                if not bloque:
                    break
                leidos += len(bloque)
                leidos_total += len(bloque)
                if leidos > limite_entrada or leidos_total > limite_total:
                    raise error("el zip descomprimido pasa del limite permitido")
    return leidos_total
