"""Servidores locales de Minecraft: crear, administrar y prender sin salir del launcher.

Cada servidor vive en datos/servidores-locales/<id>/ con su server.properties,
su eula.txt y su consola. El registro esta en datos/servidores-locales.json.
Soporta Vanilla (server.jar oficial), Fabric (jar lanzador oficial),
Quilt (instalador oficial con install server) y Forge/NeoForge (instalador
oficial con --installServer). El mundo se puede respaldar y restaurar con
``respaldar_mundo``, ``listar_respaldos`` y ``restaurar_mundo``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from . import cargadores, catalogo, estado as modulo_estado, java, jvm, respaldo
from .mojang import traer, traer_json

CARGADORES = ("vanilla", "fabric", "quilt", "forge", "neoforge")
NOMBRES_CARGADOR = {"vanilla": "Vanilla", "fabric": "Fabric", "quilt": "Quilt",
                    "forge": "Forge", "neoforge": "NeoForge"}
DIFICULTADES = ("peaceful", "easy", "normal", "hard")
RAM_MIN, RAM_MAX = 512, 32768
PUERTO_MIN, PUERTO_MAX = 1024, 65535
MAX_LOG = 400
MAX_RESPALDOS_MUNDO = 5
_FABRIC_LAUNCHER = "1.0.3"
_QUILT_INSTALLER = "0.15.1"
_QUILT_INSTALLER_URL = (
    "https://maven.quiltmc.org/repository/release/org/quiltmc/quilt-installer/"
    f"{_QUILT_INSTALLER}/quilt-installer-{_QUILT_INSTALLER}.jar"
)
_PROPIEDADES_BASE = {
    "motd": "Servidor de Vespera",
    "server-port": "25565",
    "online-mode": "false",
    "difficulty": "normal",
    "max-players": "8",
    "level-name": "world",
    "white-list": "false",
    "pvp": "true",
    "view-distance": "10",
    "simulation-distance": "10",
    "allow-flight": "false",
    "enable-command-block": "false",
    "enforce-secure-profile": "false",
    "spawn-protection": "16",
    "gamemode": "survival",
}
_CLAVES_EDITABLES = set(_PROPIEDADES_BASE)


class FalloServidor(Exception):
    pass


def _slug(texto: str) -> str:
    limpio = re.sub(r"[^a-z0-9]+", "-", str(texto or "").lower()).strip("-")
    return limpio[:32] or "servidor"


def _seguro(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(texto or "")).strip("-.")
    return limpio[:48] or "servidor"


def _sin_ventana() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _exe_java(java_exe: Path) -> Path:
    java_exe = Path(java_exe)
    if java_exe.name.lower() in ("java.exe", "java") and java_exe.is_file():
        return java_exe
    for nombre in ("java.exe", "java"):
        for candidato in (java_exe / "bin" / nombre, java_exe / nombre):
            if candidato.is_file():
                return candidato
    return java_exe


def _leer_propiedades(ruta: Path) -> dict:
    datos = {}
    if not ruta.is_file():
        return datos
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        if not linea or linea.lstrip().startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        datos[clave.strip()] = valor.strip()
    return datos


_CLAVE_PROPIEDAD = re.compile(r"^[A-Za-z0-9_.-]+$")
_BOOLEANOS_PROPIEDAD = ("pvp", "allow-flight", "white-list", "enable-command-block")
_ENTEROS_PROPIEDAD = {"view-distance": (2, 32), "simulation-distance": (2, 32)}


def _escapar_valor(valor) -> str:
    """Escapa un valor al estilo java.util.Properties (sin saltos reales)."""
    texto = str(valor)
    texto = texto.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
    texto = texto.replace("\t", "\\t").replace("\f", "\\f")
    return "".join(c for c in texto if ord(c) >= 32 or c == " ")


def _escribir_propiedades(ruta: Path, datos: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lineas = ["#Minecraft server properties", f"#Creado por Vespera {datetime.now().isoformat(timespec='seconds')}"]
    for clave, valor in datos.items():
        if not _CLAVE_PROPIEDAD.match(str(clave)):
            continue
        lineas.append(f"{clave}={_escapar_valor(valor)}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _sin_control(texto: str) -> bool:
    return not any(ord(c) < 32 or ord(c) == 127 for c in texto)


def _matar_arbol(proceso: subprocess.Popen) -> None:
    """Mata el proceso y todos sus hijos (cmd /c run.bat lanza java como nieto)."""
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proceso.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=_sin_ventana(), timeout=15,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        proceso.kill()
    except OSError:
        pass


class ServidoresLocales:
    def __init__(self, datos: Path, java_detector=None):
        self.datos = Path(datos)
        self.registry = self.datos / "servidores-locales.json"
        self.base = self.datos / "servidores-locales"
        self.cerrojo = threading.RLock()
        self._fases: dict[str, dict] = {}
        self._procesos: dict[str, subprocess.Popen] = {}
        self._jugadores: dict[str, dict] = {}
        self._reiniciando: dict[str, bool] = {}
        self._java_detector = java_detector or (lambda: java)

    # ------------------------------------------------------------ registro
    def _cargar(self) -> dict:
        if not self.registry.exists():
            return {"servidores": []}
        try:
            datos = json.loads(self.registry.read_text(encoding="utf-8"))
            if not isinstance(datos, dict) or not isinstance(datos.get("servidores"), list):
                raise ValueError("formato")
        except (json.JSONDecodeError, OSError, ValueError):
            roto = self.registry.with_name(self.registry.name + f".corrupto-{int(time.time())}")
            try:
                self.registry.replace(roto)
            except OSError:
                pass
            return {"servidores": []}
        return datos

    def _guardar(self, datos: dict) -> None:
        self.registry.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.registry.with_name(self.registry.name + ".tmp")
        temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        temporal.replace(self.registry)

    def _entrada(self, datos: dict, ident: str) -> dict:
        for item in datos["servidores"]:
            if item.get("id") == ident:
                return item
        raise KeyError(ident)

    def carpeta(self, ident: str) -> Path:
        with self.cerrojo:
            datos = self._cargar()
            self._entrada(datos, ident)
        return self.base / _seguro(ident)

    # ------------------------------------------------------------ estado vivo
    def _vivo(self, ident: str) -> bool:
        proceso = self._procesos.get(ident)
        if proceso is not None and proceso.poll() is None:
            return True
        return False

    def _fase_de(self, ident: str) -> dict:
        return dict(self._fases.get(ident, {}))

    def _poner_fase(self, ident: str, fase: str, texto: str = "", error: str = "") -> None:
        self._fases[ident] = {"fase": fase, "texto": texto, "error": error}

    def _vista(self, item: dict) -> dict:
        copia = dict(item)
        ident = item["id"]
        fase = self._fase_de(ident)
        vivo = self._vivo(ident)
        copia["estado"] = "corriendo" if vivo else fase.get("fase") or ("detenido" if item.get("instalado") else "sin-instalar")
        copia["error"] = fase.get("error", "") or item.get("error_instalacion", "")
        copia["texto_estado"] = fase.get("texto", "")
        copia["jugadores"] = self._jugadores.get(ident, {"online": 0, "max": 0, "nombres": []})
        copia["direccion"] = f"127.0.0.1:{item.get('puerto', 25565)}"
        return copia

    def listar(self) -> list[dict]:
        with self.cerrojo:
            datos = self._cargar()
            return [self._vista(item) for item in datos["servidores"]]

    def obtener(self, ident: str) -> dict:
        with self.cerrojo:
            datos = self._cargar()
            return self._vista(self._entrada(datos, ident))

    # ------------------------------------------------------------ validaciones
    def _validar_puerto(self, datos: dict, puerto, ident_excluir: str = "") -> int:
        try:
            puerto = int(puerto)
        except (TypeError, ValueError) as fallo:
            raise FalloServidor("el puerto debe ser un numero") from fallo
        if not PUERTO_MIN <= puerto <= PUERTO_MAX:
            raise FalloServidor(f"el puerto debe estar entre {PUERTO_MIN} y {PUERTO_MAX}")
        for item in datos["servidores"]:
            if item["id"] != ident_excluir and int(item.get("puerto", 0)) == puerto:
                raise FalloServidor(f"el puerto {puerto} ya lo usa {item.get('nombre')}")
        return puerto

    @staticmethod
    def _validar_ram(ram) -> int:
        try:
            ram = int(ram)
        except (TypeError, ValueError) as fallo:
            raise FalloServidor("la RAM debe ser un numero") from fallo
        if not RAM_MIN <= ram <= RAM_MAX:
            raise FalloServidor(f"la RAM debe estar entre {RAM_MIN} MB y {RAM_MAX} MB")
        return max(512, int(round(ram / 512.0)) * 512)

    def _puerto_libre(self, puerto: int) -> bool:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("0.0.0.0", puerto))
            return True
        except OSError:
            return False

    # ------------------------------------------------------------ CRUD
    def crear(self, nombre: str, mc: str, cargador: str = "vanilla", cargador_version: str = "",
              ram=4096, puerto=25565, online_mode: bool = False, difficulty: str = "normal",
              max_jugadores: int = 8, version: str = "") -> dict:
        from . import instancias as modulo_instancias

        nombre = str(nombre or "").strip()
        if not nombre or len(nombre) > 40:
            raise FalloServidor("el nombre debe tener entre 1 y 40 caracteres")
        if not _sin_control(nombre):
            raise FalloServidor("el nombre no puede tener saltos de linea ni caracteres de control")
        mc = str(mc or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9._+-]{1,40}", mc):
            raise FalloServidor("elige una version de Minecraft valida")
        cargador = str(cargador or "vanilla").lower()
        if cargador not in CARGADORES:
            raise FalloServidor("cargador no soportado para servidor")
        version = str(cargador_version or version or "").strip()
        cargador_version = version
        if cargador != "vanilla":
            if not re.fullmatch(r"[A-Za-z0-9._+-]{1,40}", version):
                raise FalloServidor("falta la version del cargador")
        else:
            version = ""
        ram = self._validar_ram(ram)
        difficulty = str(difficulty or "normal").lower()
        if difficulty not in DIFICULTADES:
            raise FalloServidor("dificultad invalida")
        try:
            max_jugadores = int(max_jugadores)
        except (TypeError, ValueError) as fallo:
            raise FalloServidor("maximo de jugadores invalido") from fallo
        if not 1 <= max_jugadores <= 100:
            raise FalloServidor("el maximo de jugadores debe estar entre 1 y 100")

        with self.cerrojo:
            datos = self._cargar()
            puerto = self._validar_puerto(datos, puerto)
            if not self._puerto_libre(puerto):
                raise FalloServidor(f"el puerto {puerto} ya esta ocupado en este equipo")
            existentes = {item["id"] for item in datos["servidores"]}
            base = _slug(nombre)
            ident = base
            n = 2
            while ident in existentes:
                ident = f"{base}-{n}"
                n += 1
            item = {
                "id": ident,
                "nombre": nombre,
                "mc": mc,
                "cargador": cargador,
                "cargador_version": version,
                "ram": ram,
                "puerto": puerto,
                "online_mode": bool(online_mode),
                "difficulty": difficulty,
                "max_jugadores": max_jugadores,
                "jvm_args": "",
                "instalado": False,
                "error_instalacion": "",
                "creado": datetime.now().isoformat(timespec="seconds"),
            }
            datos["servidores"].append(item)
            self._guardar(datos)
            carpeta = self.base / ident
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / "eula.txt").write_text("#Aceptado desde Vespera\neula=true\n", encoding="utf-8")
            props = dict(_PROPIEDADES_BASE)
            props.update({
                "motd": nombre,
                "server-port": str(puerto),
                "online-mode": "true" if online_mode else "false",
                "difficulty": difficulty,
                "max-players": str(max_jugadores),
            })
            _escribir_propiedades(carpeta / "server.properties", props)
            self._poner_fase(ident, "sin-instalar", "pendiente de instalar")
        return self.obtener(ident)

    def ajustar(self, ident: str, cambios: dict) -> dict:
        with self.cerrojo:
            datos = self._cargar()
            item = self._entrada(datos, ident)
            if "nombre" in cambios:
                nombre = str(cambios["nombre"] or "").strip()
                if not nombre or len(nombre) > 40:
                    raise FalloServidor("el nombre debe tener entre 1 y 40 caracteres")
                if not _sin_control(nombre):
                    raise FalloServidor("el nombre no puede tener saltos de linea ni caracteres de control")
                item["nombre"] = nombre
            if "ram" in cambios:
                if self._vivo(ident):
                    raise FalloServidor("deten el servidor antes de cambiar la RAM")
                item["ram"] = self._validar_ram(cambios["ram"])
            if "puerto" in cambios:
                if self._vivo(ident):
                    raise FalloServidor("deten el servidor antes de cambiar el puerto")
                nuevo = self._validar_puerto(datos, cambios["puerto"], ident)
                if nuevo != int(item.get("puerto", 0)) and not self._puerto_libre(nuevo):
                    raise FalloServidor(f"el puerto {nuevo} ya esta ocupado en este equipo")
                item["puerto"] = nuevo
            if "online_mode" in cambios:
                if self._vivo(ident):
                    raise FalloServidor("deten el servidor antes de cambiar el modo online")
                item["online_mode"] = bool(cambios["online_mode"])
            if "difficulty" in cambios:
                dificultad = str(cambios["difficulty"] or "").lower()
                if dificultad not in DIFICULTADES:
                    raise FalloServidor("dificultad invalida")
                item["difficulty"] = dificultad
            if "max_jugadores" in cambios:
                try:
                    maximo = int(cambios["max_jugadores"])
                except (TypeError, ValueError) as fallo:
                    raise FalloServidor("maximo de jugadores invalido") from fallo
                if not 1 <= maximo <= 100:
                    raise FalloServidor("el maximo de jugadores debe estar entre 1 y 100")
                item["max_jugadores"] = maximo
            if "jvm_args" in cambios:
                item["jvm_args"] = jvm.limpiar_args(str(cambios["jvm_args"] or ""))[:500]
            self._guardar(datos)
            carpeta = self.base / ident
            props = _leer_propiedades(carpeta / "server.properties")
            props.update({
                "server-port": str(item["puerto"]),
                "online-mode": "true" if item["online_mode"] else "false",
                "difficulty": item["difficulty"],
                "max-players": str(item["max_jugadores"]),
            })
            if "motd" in cambios and str(cambios["motd"]).strip():
                motd = str(cambios["motd"]).strip()
                if not _sin_control(motd):
                    raise FalloServidor("el motd no puede tener saltos de linea ni caracteres de control")
                props["motd"] = motd[:120]
                item["nombre"] = item["nombre"] or props["motd"]
            for clave in _BOOLEANOS_PROPIEDAD:
                if clave in cambios:
                    valor = cambios[clave]
                    if isinstance(valor, bool):
                        props[clave] = "true" if valor else "false"
                        continue
                    texto = str(valor).strip().lower()
                    if texto not in ("true", "1", "on", "si", "yes", "false", "0", "off", "no"):
                        raise FalloServidor(f"valor invalido para {clave}")
                    props[clave] = "true" if texto in ("true", "1", "on", "si", "yes") else "false"
            for clave, (minimo, maximo) in _ENTEROS_PROPIEDAD.items():
                if clave in cambios:
                    try:
                        numero = int(str(cambios[clave]).strip())
                    except (TypeError, ValueError) as fallo:
                        raise FalloServidor(f"valor invalido para {clave}") from fallo
                    if not minimo <= numero <= maximo:
                        raise FalloServidor(f"{clave} debe estar entre {minimo} y {maximo}")
                    props[clave] = str(numero)
            _escribir_propiedades(carpeta / "server.properties", props)
        return self.obtener(ident)

    def borrar(self, ident: str, a_papelera: bool = True) -> dict:
        with self.cerrojo:
            datos = self._cargar()
            item = self._entrada(datos, ident)
        self.detener(ident, forzar=True)
        time.sleep(0.2)
        with self.cerrojo:
            datos = self._cargar()
            try:
                item = self._entrada(datos, ident)
            except KeyError:
                self._jugadores.pop(ident, None)
                return {"ok": True, "id": ident}
            datos["servidores"] = [x for x in datos["servidores"] if x["id"] != ident]
            self._guardar(datos)
            origen = self.base / ident
            if origen.exists():
                if a_papelera:
                    papelera = self.datos / "papelera" / "servidores-locales"
                    papelera.mkdir(parents=True, exist_ok=True)
                    destino = papelera / f"{ident}-{int(time.time())}"
                    try:
                        shutil.move(str(origen), str(destino))
                    except OSError:
                        shutil.rmtree(origen, ignore_errors=True)
                else:
                    shutil.rmtree(origen, ignore_errors=True)
            self._procesos.pop(ident, None)
            self._fases.pop(ident, None)
            self._jugadores.pop(ident, None)
        return {"ok": True, "id": ident, "nombre": item.get("nombre", "")}

    # ------------------------------------------------------------ instalar
    def _descargar_vanilla(self, mc: str, carpeta: Path, decir=None) -> None:
        say = decir or (lambda *a, **k: None)
        say("instalando", f"buscando {mc} en Mojang")
        manifiesto = catalogo.manifiesto(self.datos)
        version = next((v for v in manifiesto.get("versions", []) if v.get("id") == mc), None)
        if not version:
            raise FalloServidor(f"Minecraft {mc} no esta en el catalogo oficial")
        datos = traer_json(version["url"])
        servidor = (datos.get("downloads") or {}).get("server")
        if not servidor or not servidor.get("url"):
            raise FalloServidor(f"{mc} no publica server.jar oficial")
        say("instalando", f"bajando server.jar de {mc}")
        traer(servidor["url"], carpeta / "server.jar", servidor.get("sha1"))
        (carpeta / "vespera-server.json").write_text(json.dumps({
            "tipo": "vanilla", "mc": mc, "jar": "server.jar",
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    def _descargar_fabric(self, mc: str, version: str, carpeta: Path, decir=None) -> None:
        say = decir or (lambda *a, **k: None)
        say("instalando", f"bajando lanzador Fabric {version} para {mc}")
        url = f"https://meta.fabricmc.net/v2/versions/loader/{mc}/{version}/{_FABRIC_LAUNCHER}/server/jar"
        traer(url, carpeta / "fabric-server-launch.jar")
        (carpeta / "vespera-server.json").write_text(json.dumps({
            "tipo": "fabric", "mc": mc, "loader": version, "jar": "fabric-server-launch.jar",
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    def _descargar_quilt(self, mc: str, version: str, carpeta: Path, decir=None) -> None:
        say = decir or (lambda *a, **k: None)
        say("instalando", f"bajando instalador Quilt {_QUILT_INSTALLER}")
        cache = self.datos / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        installer = cache / "quilt-installer.jar"
        if not installer.is_file() or installer.stat().st_size < 1024 * 1024:
            traer(_QUILT_INSTALLER_URL, installer)
        mayor = catalogo.java_para(mc)
        elegido = self._java_detector().elegir(self.datos, mayor)
        if not elegido:
            say("java", f"descargando Java {mayor}")
            self._java_detector().instalar(self.datos, mayor)
            elegido = self._java_detector().elegir(self.datos, mayor)
        if not elegido:
            raise FalloServidor(f"hace falta Java {mayor} para instalar Quilt")
        java_exe = _exe_java(Path(elegido["ruta"]))
        say("instalando", f"instalando servidor Quilt {version} para {mc}")
        orden = [
            str(java_exe), "-Djava.awt.headless=true", "-jar", str(installer),
            "install", "server", mc, version, f"--install-dir={carpeta}",
            "--download-server",
        ]
        registro = carpeta / "instalacion.log"
        try:
            with open(registro, "w", encoding="utf-8", errors="replace") as salida:
                proceso = subprocess.run(
                    orden, cwd=str(carpeta), stdout=salida, stderr=subprocess.STDOUT,
                    timeout=900, creationflags=_sin_ventana())
        except subprocess.TimeoutExpired as fallo:
            raise FalloServidor("Quilt tardo demasiado en instalarse") from fallo
        lanzador = carpeta / "quilt-server-launch.jar"
        if proceso.returncode != 0 or not lanzador.is_file():
            detalle = ""
            try:
                detalle = registro.read_text(encoding="utf-8", errors="replace")[-600:].strip()
            except OSError:
                pass
            raise FalloServidor(
                f"Quilt no pudo instalarse (codigo {proceso.returncode}): {detalle}")
        if not (carpeta / "server.jar").is_file():
            raise FalloServidor("Quilt no dejo server.jar en la carpeta")
        (carpeta / "vespera-server.json").write_text(json.dumps({
            "tipo": "quilt", "mc": mc, "loader": version, "jar": "quilt-server-launch.jar",
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    def _instalar_forge(self, mc: str, cargador: str, version: str, carpeta: Path, decir=None) -> None:
        say = decir or (lambda *a, **k: None)
        url, ident, nombre = cargadores._datos_instalador(mc, cargador, version)
        say("instalando", f"bajando instalador {cargador} {version}")
        installer = carpeta / nombre
        traer(url, installer)
        mayor = catalogo.java_para(mc)
        elegido = self._java_detector().elegir(self.datos, mayor)
        if not elegido:
            say("java", f"descargando Java {mayor}")
            self._java_detector().instalar(self.datos, mayor)
            elegido = self._java_detector().elegir(self.datos, mayor)
        if not elegido:
            raise FalloServidor(f"hace falta Java {mayor} para instalar {cargador}")
        java_exe = _exe_java(Path(elegido["ruta"]))
        registro = carpeta / "instalacion.log"
        say("instalando", f"ejecutando instalador de {cargador} (puede tardar varios minutos)")
        with open(registro, "wb") as salida:
            proceso = subprocess.run(
                [str(java_exe), "-Djava.awt.headless=true", "-jar", str(installer), "--installServer", str(carpeta)],
                cwd=str(carpeta), stdout=salida, stderr=subprocess.STDOUT,
                creationflags=_sin_ventana(), timeout=1800,
            )
        if proceso.returncode != 0:
            cola = ""
            try:
                cola = registro.read_text(encoding="utf-8", errors="replace")[-800:]
            except OSError:
                pass
            raise FalloServidor(f"el instalador de {cargador} fallo: {cola.strip() or proceso.returncode}")

        # Averiguar que archivo de argumentos genera el instalador
        if cargador == "neoforge":
            args = sorted(carpeta.glob("libraries/net/neoforged/neoforge/*/win_args.txt")) or \
                   sorted(carpeta.glob("libraries/net/neoforged/forge/*/win_args.txt"))
        else:
            args = sorted(carpeta.glob("libraries/net/minecraftforge/forge/*/win_args.txt"))
        jar = carpeta / f"{ident}.jar"
        if not jar.exists():
            todos = [p for p in carpeta.glob("*.jar") if "installer" not in p.name.lower()]
            candidatos = [p for p in todos if p.name.lower().startswith(("forge-", "neoforge-"))]
            candidatos += [p for p in todos if "server" in p.name.lower() and p not in candidatos]
            jar = candidatos[0] if candidatos else jar
        info = {"tipo": cargador, "mc": mc, "loader": version, "args": "", "jar": ""}
        if args:
            relativo = args[-1].relative_to(carpeta).as_posix()
            info["args"] = relativo
        elif jar.exists():
            info["jar"] = jar.name
        else:
            # ultimo recurso: run.bat del instalador
            run = carpeta / ("run.bat" if sys.platform == "win32" else "run.sh")
            if run.exists():
                info["run"] = run.name
            else:
                raise FalloServidor("el instalador no dejo un lanzador reconocible (run.bat / win_args.txt)")
        (carpeta / "vespera-server.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        # borrar el instalador pesado cuando ya no hace falta
        try:
            installer.unlink()
        except OSError:
            pass

    def _instalar(self, ident: str, decir=None) -> dict:
        say = decir or (lambda *a, **k: None)
        with self.cerrojo:
            datos = self._cargar()
            item = self._entrada(datos, ident)
            copia = dict(item)
        carpeta = self.base / ident
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "eula.txt").write_text("#Aceptado desde Vespera\neula=true\n", encoding="utf-8")
        (carpeta / "logs").mkdir(exist_ok=True)
        for nombre in ("server.jar", "fabric-server-launch.jar", "quilt-server-launch.jar"):
            (carpeta / nombre).unlink(missing_ok=True)
        (carpeta / "vespera-server.json").unlink(missing_ok=True)
        cargador = copia["cargador"]
        mc = copia["mc"]
        version = copia.get("cargador_version", "")
        try:
            if cargador == "vanilla":
                self._descargar_vanilla(mc, carpeta, decir)
            elif cargador == "fabric":
                self._descargar_fabric(mc, version, carpeta, decir)
            elif cargador == "quilt":
                self._descargar_quilt(mc, version, carpeta, decir)
            else:
                self._instalar_forge(mc, cargador, version, carpeta, decir)
            with self.cerrojo:
                datos = self._cargar()
                item = self._entrada(datos, ident)
                item["instalado"] = True
                item["error_instalacion"] = ""
                self._guardar(datos)
            self._poner_fase(ident, "detenido", "instalado")
            return {"ok": True}
        except Exception as fallo:  # noqa: BLE001
            mensaje = str(fallo) or type(fallo).__name__
            with self.cerrojo:
                datos = self._cargar()
                try:
                    item = self._entrada(datos, ident)
                    item["instalado"] = False
                    item["error_instalacion"] = mensaje[:500]
                    self._guardar(datos)
                except KeyError:
                    pass
            self._poner_fase(ident, "error", "no se pudo instalar", mensaje[:500])
            raise FalloServidor(mensaje) from fallo

    def _instalar_en_fondo(self, ident: str, arrancar_despues: bool = False) -> None:
        try:
            self._instalar(ident)
            if arrancar_despues:
                self._arrancar_proceso(ident)
        except FalloServidor:
            pass

    def reinstalar(self, ident: str) -> dict:
        if self._vivo(ident):
            self.detener(ident, forzar=True)
        with self.cerrojo:
            datos = self._cargar()
            item = self._entrada(datos, ident)
            item["instalado"] = False
            item["error_instalacion"] = ""
            self._guardar(datos)
        self._poner_fase(ident, "instalando", "reinstalando servidor")
        threading.Thread(target=self._instalar_en_fondo, args=(ident, False), daemon=True).start()
        return self.obtener(ident)

    def detener_todos(self) -> None:
        for ident in list(self._procesos.keys()):
            try:
                self.detener(ident, forzar=True)
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------ arrancar/detener
    def _datos_lanzamiento(self, ident: str, item: dict) -> tuple[list[str], Path]:
        carpeta = self.base / ident
        info = {}
        ruta_info = carpeta / "vespera-server.json"
        if ruta_info.is_file():
            info = json.loads(ruta_info.read_text(encoding="utf-8"))
        mayor = catalogo.java_para(item["mc"])
        elegido = self._java_detector().elegir(self.datos, mayor)
        if not elegido:
            raise FalloServidor(f"hace falta Java {mayor} para este servidor")
        java_exe = _exe_java(Path(elegido["ruta"]))
        ram = int(item.get("ram") or 4096)
        orden_jvm = [f"-Xms{min(1024, ram)}M", f"-Xmx{ram}M", "-XX:+UseG1GC"]
        extra = jvm.args_seguros(item.get("jvm_args"))
        orden_jvm += extra
        tipo = info.get("tipo", item.get("cargador", "vanilla"))
        if info.get("args"):
            orden_jvm += [f"@{info['args']}"]
            return [str(java_exe), *orden_jvm, "-nogui"], carpeta
        if info.get("jar"):
            orden_jvm += ["-jar", info["jar"], "nogui"]
            return [str(java_exe), *orden_jvm], carpeta
        if info.get("run"):
            # run.bat / run.sh: la memoria va en user_jvm_args.txt
            try:
                (carpeta / "user_jvm_args.txt").write_text(
                    f"-Xms{min(1024, ram)}M\n-Xmx{ram}M\n" + ("\n".join(extra) + "\n" if extra else ""),
                    encoding="utf-8")
            except OSError:
                pass
            if info["run"].endswith(".bat"):
                return ["cmd", "/c", str(carpeta / info["run"]), "nogui"], carpeta
            return ["sh", str(carpeta / info["run"]), "nogui"], carpeta
        if tipo == "vanilla":
            return [str(java_exe), *orden_jvm, "-jar", "server.jar", "nogui"], carpeta
        raise FalloServidor("no hay lanzador instalado")

    def _leer_hilo(self, ident: str, proceso: subprocess.Popen) -> None:
        carpeta = self.base / ident
        log = carpeta / "logs" / "vespera.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(log, "a", encoding="utf-8", errors="replace") as salida:
                if proceso.stdout is None:
                    return
                for linea in proceso.stdout:
                    texto = linea.rstrip("\r\n")
                    if not texto:
                        continue
                    try:
                        salida.write(texto + "\n")
                        salida.flush()
                    except OSError:
                        pass
                    self._analizar_linea(ident, texto)
        except (OSError, ValueError):
            pass
        finally:
            try:
                if proceso.stdout is not None:
                    proceso.stdout.close()
            except OSError:
                pass

    def _analizar_linea(self, ident: str, texto: str) -> None:
        limpio = re.sub(r"\x1b\[[0-9;]*m", "", texto)
        m = re.search(r"Done \([^)]+\)!.*?For help, type", limpio)
        if m:
            self._poner_fase(ident, "corriendo", "")
        m = re.search(r"joined the game", limpio)
        if m:
            nombre = limpio.split()[3] if limpio.startswith("[") and len(limpio.split()) > 3 else ""
            self._cambiar_jugador(ident, nombre, True)
        m = re.search(r"left the game", limpio)
        if m:
            nombre = limpio.split()[3] if limpio.startswith("[") and len(limpio.split()) > 3 else ""
            self._cambiar_jugador(ident, nombre, False)
        m = re.search(r"Stopping server", limpio)
        if m:
            self._poner_fase(ident, "deteniendo", "")

    def _cambiar_jugador(self, ident: str, nombre: str, entra: bool) -> None:
        with self.cerrojo:
            actual = self._jugadores.setdefault(ident, {"online": 0, "max": 0, "nombres": []})
            nombres = list(actual.get("nombres", []))
            if entra and nombre and nombre not in nombres:
                nombres.append(nombre)
            if not entra:
                nombres = [n for n in nombres if n != nombre]
            actual["nombres"] = nombres[-50:]
            actual["online"] = len(actual["nombres"])

    def _arrancar_proceso(self, ident: str) -> dict:
        # el RLock cubre comprobacion + Popen: dos POST simultaneos no lanzan dos procesos
        with self.cerrojo:
            return self._arrancar_proceso_lock(ident)

    def _arrancar_proceso_lock(self, ident: str) -> dict:
        datos = self._cargar()
        item = dict(self._entrada(datos, ident))
        if not item.get("instalado"):
            raise FalloServidor("el servidor todavia no esta instalado")
        if self._vivo(ident):
            return self.obtener(ident)
        if not self._puerto_libre(int(item.get("puerto", 25565))):
            raise FalloServidor(f"el puerto {item.get('puerto')} ya esta ocupado en este equipo")
        orden, carpeta = self._datos_lanzamiento(ident, item)
        (carpeta / "logs").mkdir(parents=True, exist_ok=True)
        log = carpeta / "logs" / "vespera.log"
        try:
            if log.is_file() and log.stat().st_size > 2 * 1024 * 1024:
                log.replace(carpeta / "logs" / "vespera.log.1")
            with open(log, "a", encoding="utf-8", errors="replace") as _:
                pass
        except OSError:
            pass
        self._jugadores[ident] = {"online": 0, "max": int(item.get("max_jugadores") or 0), "nombres": []}
        self._poner_fase(ident, "arrancando", "iniciando servidor")
        entorno = dict(os.environ)
        entorno["JAVA_TOOL_OPTIONS"] = ""
        try:
            proceso = subprocess.Popen(
                orden, cwd=str(carpeta), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                bufsize=1, creationflags=_sin_ventana(), env=entorno,
            )
        except OSError as fallo:
            self._poner_fase(ident, "error", "no se pudo iniciar", str(fallo)[:300])
            raise FalloServidor(f"no se pudo iniciar el servidor: {fallo}") from fallo
        self._procesos[ident] = proceso
        threading.Thread(target=self._hilo_salida, args=(ident, proceso), daemon=True).start()
        threading.Thread(target=self._hilo_lectura, args=(ident, proceso), daemon=True).start()
        return self.obtener(ident)

    def _hilo_lectura(self, ident: str, proceso: subprocess.Popen) -> None:
        self._leer_hilo(ident, proceso)

    def _hilo_salida(self, ident: str, proceso: subprocess.Popen) -> None:
        codigo = proceso.wait()
        if self._procesos.get(ident) is proceso:
            self._procesos.pop(ident, None)
        fase = self._fase_de(ident).get("fase")
        reiniciar = self._reiniciando.pop(ident, False)
        if not reiniciar and fase not in ("error", "detenido"):
            if codigo in (0, None):
                self._poner_fase(ident, "detenido", "detenido")
            else:
                self._poner_fase(ident, "error", f"el servidor se cerro (codigo {codigo})")
        self._jugadores[ident] = {"online": 0, "max": 0, "nombres": []}
        if reiniciar:
            try:
                self._arrancar_proceso(ident)
            except Exception as fallo:  # noqa: BLE001
                self._poner_fase(ident, "error", "no se pudo reiniciar", str(fallo)[:300])

    def iniciar(self, ident: str, en_fondo: bool = True) -> dict:
        with self.cerrojo:
            datos = self._cargar()
            item = dict(self._entrada(datos, ident))
        if self._vivo(ident):
            return self.obtener(ident)
        fase = self._fase_de(ident).get("fase")
        if fase in ("instalando", "arrancando", "deteniendo"):
            return self.obtener(ident)
        if not item.get("instalado"):
            if not en_fondo:
                self._instalar(ident)
                return self._arrancar_proceso(ident)
            self._poner_fase(ident, "instalando", "instalando servidor")
            threading.Thread(target=self._instalar_en_fondo, args=(ident, True), daemon=True).start()
            return self.obtener(ident)
        return self._arrancar_proceso(ident)

    def detener(self, ident: str, forzar: bool = False, luego_iniciar: bool = False) -> dict:
        proceso = self._procesos.get(ident)
        if proceso is None or proceso.poll() is not None:
            if luego_iniciar:
                self._poner_fase(ident, "arrancando", "reiniciando")
                threading.Thread(target=self._arrancar_tras_parar, args=(ident,), daemon=True).start()
            return self.obtener(ident)

        if luego_iniciar:
            self._reiniciando[ident] = True

        def _parar() -> None:
            self._poner_fase(ident, "deteniendo", "reiniciando" if luego_iniciar else "deteniendo")
            if forzar:
                _matar_arbol(proceso)
                try:
                    proceso.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            else:
                if proceso.stdin is not None:
                    try:
                        proceso.stdin.write("stop\n")
                        proceso.stdin.flush()
                    except OSError:
                        pass
                try:
                    proceso.wait(timeout=35)
                except subprocess.TimeoutExpired:
                    _matar_arbol(proceso)
                    try:
                        proceso.wait(timeout=5)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
            if self._procesos.get(ident) is proceso:
                self._procesos.pop(ident, None)
            if not luego_iniciar:
                self._poner_fase(ident, "detenido", "detenido")
                self._jugadores[ident] = {"online": 0, "max": 0, "nombres": []}
            # si luego_iniciar, _hilo_salida ve la bandera y vuelve a arrancar cuando el proceso muere

        if forzar:
            _parar()
        else:
            threading.Thread(target=_parar, daemon=True).start()
        return self.obtener(ident)

    def _arrancar_tras_parar(self, ident: str) -> None:
        # espera a que el proceso anterior termine del todo
        for _ in range(80):
            proceso = self._procesos.get(ident)
            if proceso is None or proceso.poll() is not None:
                break
            time.sleep(0.25)
        self._reiniciando.pop(ident, None)
        try:
            self._arrancar_proceso(ident)
        except Exception as fallo:  # noqa: BLE001
            self._poner_fase(ident, "error", "no se pudo reiniciar", str(fallo)[:300])

    def reiniciar(self, ident: str) -> dict:
        proceso = self._procesos.get(ident)
        if proceso is not None and proceso.poll() is None:
            return self.detener(ident, luego_iniciar=True)
        return self.iniciar(ident)

    def enviar_comando(self, ident: str, texto: str) -> dict:
        limpio = str(texto or "").strip()
        if not limpio:
            raise FalloServidor("escribe un comando")
        if len(limpio) > 500 or "\n" in limpio or "\r" in limpio:
            raise FalloServidor("comando invalido")
        proceso = self._procesos.get(ident)
        if proceso is None or proceso.poll() is not None or proceso.stdin is None:
            raise FalloServidor("el servidor no esta corriendo")
        try:
            proceso.stdin.write(limpio + "\n")
            proceso.stdin.flush()
        except OSError as fallo:
            raise FalloServidor("no se pudo enviar el comando") from fallo
        try:
            with open(self.base / ident / "logs" / "vespera.log", "a", encoding="utf-8") as f:
                f.write(f"> {limpio}\n")
        except OSError:
            pass
        return {"ok": True, "comando": limpio}

    # ------------------------------------------------------------ log / propiedades
    def log(self, ident: str, lineas: int = 160) -> dict:
        with self.cerrojo:
            datos = self._cargar()
            self._entrada(datos, ident)
        ruta = self.base / ident / "logs" / "vespera.log"
        texto = ""
        if ruta.is_file():
            try:
                with open(ruta, "rb") as f:
                    f.seek(0, os.SEEK_END)
                    tam = f.tell()
                    desde = max(0, tam - 256 * 1024)
                    f.seek(desde)
                    crudo = f.read()
                partidas = crudo.decode("utf-8", "replace").splitlines()
                if desde > 0 and partidas:
                    partidas = partidas[1:]
                texto = "\n".join(partidas[-max(20, min(int(lineas or 160), MAX_LOG)):])
            except (OSError, ValueError):
                texto = ""
        return {"ok": True, "log": texto, "estado": self.obtener(ident)}

    def propiedades(self, ident: str) -> dict:
        carpeta = self.carpeta(ident)
        props = _leer_propiedades(carpeta / "server.properties")
        return {"ok": True, "propiedades": props}

    # ------------------------------------------------------------ respaldos del mundo
    def _mundo_de(self, carpeta: Path) -> tuple[Path, str]:
        props = _leer_propiedades(carpeta / "server.properties")
        nombre = str(props.get("level-name") or "world").strip()
        if (not nombre or nombre in (".", "..") or len(nombre) > 80
                or any(c in nombre for c in "/\\") or not _sin_control(nombre)
                or not re.fullmatch(r"[A-Za-z0-9._ -]+", nombre)):
            raise FalloServidor("level-name invalido en server.properties")
        return carpeta / nombre, nombre

    def _carpeta_respaldos(self, ident: str) -> Path:
        with self.cerrojo:
            datos = self._cargar()
            self._entrada(datos, ident)
        return self.base / ident / "respaldos"

    def listar_respaldos(self, ident: str) -> dict:
        respaldos = self._carpeta_respaldos(ident)
        return {"ok": True, "respaldos": respaldo.listar(respaldos, "mundo")}

    def respaldar_mundo(self, ident: str, decir=None) -> dict:
        """Zipea el mundo del servidor en `<servidor>/respaldos/mundo-*.zip`.

        Si el servidor esta prendido, pausa el guardado con save-off y fuerza
        save-all antes de copiar; despues reactiva save-on. Conserva los
        ultimos MAX_RESPALDOS_MUNDO respaldos.
        """
        say = decir or (lambda *a, **k: None)
        respaldos = self._carpeta_respaldos(ident)
        carpeta = respaldos.parent
        mundo, nombre_mundo = self._mundo_de(carpeta)
        if not mundo.is_dir():
            raise FalloServidor("el servidor todavia no genero la carpeta del mundo")
        activo = self._vivo(ident)
        if activo:
            try:
                self.enviar_comando(ident, "save-off")
                self.enviar_comando(ident, "save-all")
            except FalloServidor:
                pass
            say("respaldando", "esperando que el servidor guarde el mundo")
            time.sleep(1.5)
        respaldos.mkdir(parents=True, exist_ok=True)
        marca = datetime.now().strftime("%Y%m%d-%H%M%S")
        nombre = f"mundo-{marca}.zip"
        contador = 2
        while (respaldos / nombre).exists():
            nombre = f"mundo-{marca}-{contador}.zip"
            contador += 1
        temporal = respaldos / (nombre + ".tmp")
        say("respaldando", nombre_mundo)
        archivos = 0
        omitidos = 0
        try:
            with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for ruta in sorted(mundo.rglob("*")):
                    if not ruta.is_file():
                        continue
                    if ruta.name == "session.lock":
                        continue
                    rel = ruta.relative_to(mundo).as_posix()
                    try:
                        z.write(ruta, f"{nombre_mundo}/{rel}")
                        archivos += 1
                    except OSError:
                        omitidos += 1
            temporal.replace(respaldos / nombre)
        except OSError as fallo:
            temporal.unlink(missing_ok=True)
            raise FalloServidor(f"no se pudo escribir el respaldo: {fallo}") from fallo
        except BaseException:
            temporal.unlink(missing_ok=True)
            raise
        finally:
            if activo:
                try:
                    self.enviar_comando(ident, "save-on")
                except FalloServidor:
                    pass
        respaldo._podar(respaldos, "mundo", MAX_RESPALDOS_MUNDO, protegido=nombre)
        if archivos == 0:
            (respaldos / nombre).unlink(missing_ok=True)
            raise FalloServidor("el mundo esta vacio o no se pudo leer ningun archivo")
        return {"ok": True, "nombre": nombre, "archivos": archivos,
                "omitidos": omitidos, "mundo": nombre_mundo,
                "respaldos": respaldo.listar(respaldos, "mundo")}

    def restaurar_mundo(self, ident: str, nombre: str) -> dict:
        """Reemplaza el mundo actual por el contenido de un respaldo del servidor."""
        respaldos = self._carpeta_respaldos(ident)
        if self._vivo(ident):
            raise FalloServidor("detene el servidor antes de restaurar un respaldo")
        nombre = str(nombre or "")
        if (not nombre or Path(nombre).name != nombre
                or not respaldo._nombre_valido(nombre, "mundo")):
            raise FalloServidor("nombre de respaldo invalido")
        archivo = (respaldos / nombre).resolve()
        if archivo.parent != respaldos.resolve() or not archivo.is_file():
            raise FalloServidor("no existe ese respaldo")
        carpeta = respaldos.parent
        mundo, nombre_mundo = self._mundo_de(carpeta)
        temporal = respaldos / f".restaurar-{os.getpid()}-{int(time.time())}"
        viejo: Path | None = None
        restaurados = 0
        shutil.rmtree(temporal, ignore_errors=True)
        temporal.mkdir(parents=True)
        try:
            try:
                with zipfile.ZipFile(archivo) as z:
                    for info in z.infolist():
                        if info.is_dir():
                            continue
                        miembro = info.filename.replace("\\", "/")
                        if miembro.startswith("/") or ".." in miembro.split("/") or Path(miembro).drive:
                            raise FalloServidor("el respaldo tiene rutas inesperadas")
                        if not miembro.startswith(nombre_mundo + "/"):
                            raise FalloServidor("el respaldo no corresponde a este mundo")
                        destino = (temporal / miembro).resolve()
                        try:
                            destino.relative_to(temporal.resolve())
                        except ValueError as fallo:
                            raise FalloServidor("el respaldo intenta salir de la carpeta") from fallo
                        destino.parent.mkdir(parents=True, exist_ok=True)
                        with z.open(info) as entrada, open(destino, "wb") as salida:
                            shutil.copyfileobj(entrada, salida)
                        restaurados += 1
            except zipfile.BadZipFile as fallo:
                raise FalloServidor("el respaldo esta danado") from fallo
            if restaurados == 0:
                raise FalloServidor("el respaldo no trae archivos del mundo")
            nuevo = temporal / nombre_mundo
            if not nuevo.is_dir():
                raise FalloServidor("el respaldo no contiene la carpeta del mundo")
            if mundo.exists():
                viejo = carpeta / f".{nombre_mundo}-viejo-{os.getpid()}-{int(time.time())}"
                mundo.replace(viejo)
            try:
                nuevo.replace(mundo)
            except OSError:
                if viejo is not None and viejo.exists() and not mundo.exists():
                    viejo.replace(mundo)
                    viejo = None
                raise
        finally:
            shutil.rmtree(temporal, ignore_errors=True)
        if viejo is not None:
            shutil.rmtree(viejo, ignore_errors=True)
        return {"ok": True, "nombre": nombre, "archivos": restaurados,
                "mundo": nombre_mundo,
                "respaldos": respaldo.listar(respaldos, "mundo")}
