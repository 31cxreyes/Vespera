// Capturas visuales de Vespera con Edge headless por CDP.
// Uso: node pruebas/capturas_ui.mjs <url> <carpeta-salida> [ruta-edge]
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync, existsSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const URL_BASE = process.argv[2] || "http://127.0.0.1:8811";
const SALIDA = resolve(process.argv[3] || "pruebas/capturas-salida");
const EDGE = process.argv[4] || process.env.EDGE_PATH
  || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";

const AQUI = dirname(fileURLToPath(import.meta.url));
let AXE_RESUELTO = "";
try {
  AXE_RESUELTO = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
} catch {
  AXE_RESUELTO = "";
}
const AXE = [
  process.env.VESPERA_AXE,
  AXE_RESUELTO,
  join(AQUI, "..", "node_modules", "axe-core", "axe.min.js"),
].filter(Boolean).find((p) => existsSync(p)) || "";

const TAMANOS = [
  { id: "escritorio", width: 1320, height: 820 },
  { id: "compacto", width: 980, height: 640 },
  { id: "angosto", width: 720, height: 860 },
];

// Los iconos/galeria del mock apuntan a CDN https; se interceptan con Fetch y
// se responden con el favicon local para que la captura no dependa de internet.
const ICONO_LOCAL = readFileSync(join(AQUI, "..", "ui", "favicon.png")).toString("base64");
const HOSTS_MEDIA_MOCK = ["https://cdn.modrinth.com/*", "https://media.forgecdn.net/*", "https://mediafilez.forgecdn.net/*"];

const PERFIL = join(tmpdir(), `vespera-capturas-${process.pid}-${Date.now()}`);
const PUERTO = 9300 + Math.floor(Math.random() * 500);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

mkdirSync(SALIDA, { recursive: true });
const edge = spawn(EDGE, [
  "--headless=new", "--disable-gpu", "--mute-audio", "--hide-scrollbars",
  "--disable-extensions", "--no-first-run", "--no-default-browser-check",
  `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`,
  "--window-size=1320,820", "about:blank",
], { stdio: "ignore" });

let ws;
let cmd;
let evalJs;
let id = 0;
const pendientes = new Map();
const erroresJs = [];
const peticionesFallidas = [];

function rechazarPendientes(motivo) {
  for (const [i, p] of pendientes) {
    clearTimeout(p.timer);
    pendientes.delete(i);
    p.rej(new Error(motivo));
  }
}

async function conectar() {
  for (let i = 0; i < 80; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/version`, { signal: AbortSignal.timeout(2000) });
      if (r.ok) break;
    } catch { /* todavia arrancando */ }
    await sleep(200);
  }
  const t = await (await fetch(`http://127.0.0.1:${PUERTO}/json/new?about:blank`, {
    method: "PUT", signal: AbortSignal.timeout(5000),
  })).json();
  ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  ws.onclose = () => rechazarPendientes("conexion con Edge cerrada");
  ws.onerror = () => rechazarPendientes("conexion con Edge con error");
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pendientes.has(m.id)) {
      const p = pendientes.get(m.id);
      clearTimeout(p.timer);
      pendientes.delete(m.id);
      p.res(m);
    } else if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails;
      erroresJs.push((d.exception?.description || d.text || "error").split("\n")[0]);
    } else if (m.method === "Fetch.requestPaused") {
      cmd("Fetch.fulfillRequest", {
        requestId: m.params.requestId,
        responseCode: 200,
        responseHeaders: [
          { name: "Content-Type", value: "image/png" },
          { name: "Cache-Control", value: "no-store" },
        ],
        body: ICONO_LOCAL,
      }).catch(() => {});
    } else if (m.method === "Network.loadingFailed" && !m.params.canceled) {
      peticionesFallidas.push(m.params.errorText || "fallo de red");
    }
  };
  cmd = (method, params = {}, ms = 60000) => new Promise((res, rej) => {
    const i = ++id;
    const timer = setTimeout(() => {
      if (pendientes.has(i)) {
        pendientes.delete(i);
        rej(new Error(`CDP sin respuesta: ${method} (${ms} ms)`));
      }
    }, ms);
    pendientes.set(i, { res, rej, timer });
    try {
      ws.send(JSON.stringify({ id: i, method, params }));
    } catch (e) {
      clearTimeout(timer);
      pendientes.delete(i);
      rej(e);
    }
  });
  evalJs = async (expression) => {
    const r = await cmd("Runtime.evaluate", {
      expression, awaitPromise: true, returnByValue: true,
    });
    if (r.result?.exceptionDetails) {
      throw new Error(r.result.exceptionDetails.exception?.description
        || r.result.exceptionDetails.text || "excepcion en evaluate");
    }
    return r.result?.result?.value;
  };
  await cmd("Page.enable");
  await cmd("Runtime.enable");
  await cmd("Network.enable");
  await cmd("Fetch.enable", {
    patterns: HOSTS_MEDIA_MOCK.map((urlPattern) => ({ urlPattern, requestStage: "Request" })),
  });
}

const DEMO = {
  canciones: [
    { id: "demo1", titulo: "Brasas de medianoche", canal: "Vespera Sessions", duracion: 213, miniatura: "" },
    { id: "demo2", titulo: "Cristal y polvo", canal: "Aurora Boreal", duracion: 187, miniatura: "" },
    { id: "demo3", titulo: "Un titulo bastante largo para probar como se corta en la lista", canal: "Colectivo Norte", duracion: 264, miniatura: "" },
  ],
  versiones: [
    { id: "26.3", fecha: "2026-12-01", java: 25 },
    { id: "1.21.11", fecha: "2026-10-12", java: 21 },
    { id: "1.21.1", fecha: "2024-08-08", java: 21 },
    { id: "1.20.1", fecha: "2023-06-12", java: 17 },
  ],
  modsBuscar: [
    { slug: "lithium", id: "gvQqBUqZ", titulo: "Lithium", autor: "CaffeineMC", descargas: 92000000, origen: "modrinth",
      icono: "https://cdn.modrinth.com/data/lithium/icon.png",
      descripcion: "Optimiza la logica del juego sin cambiar su comportamiento." },
    { slug: "ferrite-core", id: "uXXizFIs", titulo: "FerriteCore", autor: "malte0811", descargas: 41000000, origen: "modrinth",
      icono: "",
      descripcion: "Reduce el uso de memoria de la instancia." },
  ],
};

const BASE = `(() => {
  const w = document.getElementById("wizard");
  if (w) w.hidden = true;
  if (typeof cerrarDetalleMod === "function" && typeof MD !== "undefined" && MD.abierto) cerrarDetalleMod();
  const mm = document.getElementById("modal-mod");
  if (mm) mm.hidden = true;
  if (typeof cerrarMenuJugar === "function") cerrarMenuJugar();
  const p = document.getElementById("player-bar");
  if (p) p.hidden = true;
  document.body.classList.remove("con-player");
  const av = document.getElementById("aviso");
  if (av) { av.textContent = ""; av.classList.remove("mal"); }
  const cajaCrash = document.getElementById("crash-caja");
  if (cajaCrash) cajaCrash.classList.add("oculto");
  if (typeof W !== "undefined") { W.abierto = false; W.ocupado = false; }
  if (typeof reiniciarMenuInstancias === "function") reiniciarMenuInstancias();
  if (typeof reiniciarDescargas === "function") reiniciarDescargas();
  if (typeof reiniciarPaletaAtajos === "function") reiniciarPaletaAtajos();
  if (typeof reiniciarBarraNuevaVersion === "function") reiniciarBarraNuevaVersion();
  if (typeof REV_MODS !== "undefined") {
    clearTimeout(REV_MODS.temporizador);
    REV_MODS.firma = ""; REV_MODS.temporizador = 0; REV_MODS.ultima = {}; REV_MODS.cache = {};
  }
  S.tiraFase = null;
  if (typeof AZ !== "undefined") {
    AZ.datos = null; AZ.cargando = false; AZ.descargando = false; AZ.autoHecho = false;
    AZ.descarga = null; AZ.error = ""; AZ.notasVisibles = false;
    if (typeof pintarActualizador === "function") pintarActualizador();
  }
  if (typeof S !== "undefined") {
    S.jugando = false;
    S.faltaJava = null;
    S.actualizacionesMods = [];
    S.fijadosMods = [];
    if (typeof pintarBadgesMods === "function") pintarBadgesMods();
    const jb = document.getElementById("jugar");
    if (jb) { jb.disabled = false; jb.classList.remove("corriendo"); }
    S.ajustes.modo = "experto";
    S.ajustesSeccion = null;
    S.ajustes.paleta = "interfaz";
    S.ajustes.paleta_a = "#f06cb4";
    S.ajustes.paleta_b = "#a5e6ff";
    if (typeof aplicarPaleta === "function") aplicarPaleta();
    if (typeof AUTO_AJUSTES !== "undefined") {
      clearTimeout(AUTO_AJUSTES.esperas.interfaz);
      AUTO_AJUSTES.confirmado.interfaz = "vespera";
    }
    if (typeof aplicarInterfaz === "function") aplicarInterfaz("vespera");
    if (typeof reiniciarPreferenciasInstancias === "function") reiniciarPreferenciasInstancias();
    if (typeof aplicarModoInterfaz === "function") aplicarModoInterfaz();
    if (window.__demoInstancias) S.instancias = JSON.parse(JSON.stringify(window.__demoInstancias));
    if (S.instancias.length) {
      S.activa = S.instancias[0];
      if (typeof pintarHero === "function") pintarHero();
      if (typeof pintarRail === "function") pintarRail();
    }
    const b = document.getElementById("buscar");
    if (b) { b.value = ""; S.filtro = ""; }
  }
  if (typeof M !== "undefined") {
    M.canciones = []; M.buscado = false; M.cola = []; M.sugerencias = [];
    M.spotify = { buscando: false, preparando: false, error: "", resultado: null };
    M.actual = null; M.sonando = false;
    if (typeof pintarMusica === "function") pintarMusica();
    if (typeof pintarSpotify === "function") pintarSpotify();
  }
  if (typeof mostrarTabInstancias === "function") mostrarTabInstancias("mis");
  if (typeof mostrarDrawer === "function") mostrarDrawer("inicio");
  return true;
})()`;

const INTERFACES_CAPTURA = [
  { variante: "aurora", inicio: "interfaz-aurora", ajustes: "interfaz-aurora-ajustes" },
  { variante: "estacion", inicio: "interfaz-estacion", ajustes: "interfaz-estacion-ajustes" },
  { variante: "nocturna", inicio: "interfaz-nocturna", ajustes: "interfaz-nocturna-ajustes" },
];

const ESTADOS = [
  { nombre: "inicio", js: BASE },
  {
    nombre: "inicio-menu",
    js: `(async () => { ${BASE}; document.getElementById("jugar-flecha").click(); await new Promise(r => setTimeout(r, 120)); return true; })()`,
  },
  {
    nombre: "inicio-aviso-error",
    js: `(async () => { ${BASE}; aviso("no se pudo preparar la instancia · falta Java 25", true); document.getElementById("crash-caja").classList.remove("oculto"); document.getElementById("crash-texto").textContent = "El proceso termino con codigo 1. Revisa el registro para mas detalle."; return true; })()`,
  },
  { nombre: "instancias", js: `(async () => { ${BASE}; mostrarDrawer("instancias"); await new Promise(r => setTimeout(r, 150)); return true; })()` },
  {
    nombre: "instancias-favoritos",
    js: `(async () => { ${BASE}; mostrarDrawer("instancias"); mostrarTabInstancias("mis");
      marcarRecienteInstancia("creativo"); marcarRecienteInstancia("aventura");
      alternarFavoritaInstancia("creativo"); pintarRail();
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
    prueba: async () => {
      const r = await evalJs(`(async () => {
        reiniciarPreferenciasInstancias(); pintarRail();
        const sel = document.getElementById("instancias-orden");
        const nombres = () => [...document.querySelectorAll("#lista-instancias .item-instancia .item-nombre")].map(n => n.textContent);
        const cambiarOrden = (valor) => { sel.value = valor; sel.dispatchEvent(new Event("change", { bubbles: true })); };
        const out = {};
        out.opciones = [...sel.options].map(o => o.value + ":" + o.textContent);
        out.etiqueta = sel.getAttribute("aria-label");
        cambiarOrden("nombre");
        out.porNombre = nombres();
        const activaAntes = S.activa && S.activa.id;
        const estrella = document.querySelector('#lista-instancias .item-fav[data-fav-id="creativo"]');
        out.estrellaNombre = estrella ? estrella.getAttribute("aria-label") : null;
        out.estrellaAntes = estrella ? estrella.getAttribute("aria-pressed") : null;
        estrella.focus(); estrella.click();
        await new Promise(r => setTimeout(r, 60));
        const fav = document.querySelector('#lista-instancias .item-fav[data-fav-id="creativo"]');
        out.fav = {
          pressed: fav ? fav.getAttribute("aria-pressed") : null,
          foco: document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.favId : null,
          activa: S.activa && S.activa.id,
          activaAntes,
          orden: nombres(),
          storage: localStorage.getItem("vespera.instancias.favoritas"),
        };
        const buscar = document.getElementById("buscar");
        buscar.value = "o"; buscar.dispatchEvent(new Event("input", { bubbles: true }));
        out.filtro = { valor: S.filtro, orden: nombres() };
        buscar.value = ""; buscar.dispatchEvent(new Event("input", { bubbles: true }));
        out.trasFiltro = nombres();
        S.preferenciasInstanciasListas = false; S.favoritas = []; S.recientes = {};
        cargarPreferenciasInstancias();
        out.recargado = [...S.favoritas];
        localStorage.setItem("vespera.instancias.favoritas", "{roto");
        S.preferenciasInstanciasListas = false; cargarPreferenciasInstancias();
        out.invalido = [...S.favoritas];
        localStorage.setItem("vespera.instancias.favoritas", JSON.stringify(out.recargado));
        S.preferenciasInstanciasListas = false; S.favoritas = []; S.recientes = {}; S.instanciasOrden = "recientes";
        localStorage.removeItem("vespera.instancias.favoritas"); localStorage.removeItem("vespera.instancias.recientes");
        cargarPreferenciasInstancias();
        marcarRecienteInstancia("creativo");
        await seleccionar("aventura");
        await new Promise(r => setTimeout(r, 250));
        cambiarOrden("recientes");
        out.recientes = { orden: nombres(), activa: S.activa && S.activa.id, storage: localStorage.getItem("vespera.instancias.recientes") };
        const favOtra = document.querySelector('#lista-instancias .item-fav[data-fav-id="creativo"]');
        if (favOtra) favOtra.click();
        await new Promise(r => setTimeout(r, 60));
        out.final = nombres();
        return out;
      })()`);
      if (r.etiqueta !== "Ordenar instancias") throw new Error("falta aria-label del orden: " + JSON.stringify(r));
      if (r.opciones.join("|") !== "recientes:Recientes|nombre:Nombre|version:Versión") {
        throw new Error("opciones de orden inesperadas: " + JSON.stringify(r.opciones));
      }
      if (r.porNombre.join("|") !== "Aventura con amigos|Creativo|Vespera") {
        throw new Error("orden por nombre incorrecto: " + JSON.stringify(r.porNombre));
      }
      if (r.estrellaNombre !== "Favorita" || r.estrellaAntes !== "false") {
        throw new Error("estrella sin nombre o aria-pressed inicial: " + JSON.stringify(r));
      }
      if (r.fav.pressed !== "true" || r.fav.storage !== '["creativo"]') {
        throw new Error("favorita no persistida/aria-pressed: " + JSON.stringify(r.fav));
      }
      if (r.fav.activa !== r.fav.activaAntes) throw new Error("alternar favorita cambió S.activa: " + JSON.stringify(r.fav));
      if (r.fav.foco !== "creativo") throw new Error("el foco no volvió a la estrella: " + JSON.stringify(r.fav));
      if (r.fav.orden.join("|") !== "Creativo|Aventura con amigos|Vespera") {
        throw new Error("la favorita no quedó primera: " + JSON.stringify(r.fav.orden));
      }
      if (r.filtro.valor !== "o" || r.filtro.orden.join("|") !== "Creativo|Aventura con amigos") {
        throw new Error("filtro + orden/favoritas incorrecto: " + JSON.stringify(r.filtro));
      }
      if (r.trasFiltro.join("|") !== "Creativo|Aventura con amigos|Vespera") {
        throw new Error("no se restauró la lista al limpiar la búsqueda: " + JSON.stringify(r.trasFiltro));
      }
      if (r.recargado.join("|") !== "creativo" || r.invalido.length !== 0) {
        throw new Error("persistencia/lectura defensiva falló: " + JSON.stringify({ rec: r.recargado, inv: r.invalido }));
      }
      if (r.recientes.activa !== "aventura" || r.recientes.orden.join("|") !== "Aventura con amigos|Creativo|Vespera") {
        throw new Error("recientes no respetaron selección: " + JSON.stringify(r.recientes));
      }
      if (!r.recientes.storage.includes('"aventura"') || !r.recientes.storage.includes('"creativo"')) {
        throw new Error("recientes no se guardaron: " + JSON.stringify(r.recientes.storage));
      }
      if (r.final.join("|") !== "Creativo|Aventura con amigos|Vespera") {
        throw new Error("favorita final no quedó primera: " + JSON.stringify(r.final));
      }
      return true;
    },
  },
  {
    nombre: "instancias-catalogo",
    js: `(async () => { ${BASE}; mostrarDrawer("instancias"); mostrarTabInstancias("catalogo");
      S.packsCatalogo = [{ slug: "fabulously-optimized", titulo: "Fabulously Optimized", autor: "robotkoer", descargas: 12000000, descripcion: "Optimizacion y calidad de vida para Fabric." }];
      pintarPacksCatalogo();
      document.getElementById("pack-busca-estado").textContent = "1 packs encontrados";
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  { nombre: "mundos", js: `(async () => { ${BASE}; mostrarDrawer("mundos"); await new Promise(r => setTimeout(r, 150)); return true; })()` },
  { nombre: "servidores", js: `(async () => { ${BASE}; mostrarDrawer("servidores"); await new Promise(r => setTimeout(r, 350)); return true; })()` },
  { nombre: "local", js: `(async () => { ${BASE}; mostrarDrawer("local"); await new Promise(r => setTimeout(r, 500)); seleccionarLocal("mi-mundo"); await new Promise(r => setTimeout(r, 350)); return true; })()` },
  {
    nombre: "mods",
    js: `(async () => { ${BASE}; mostrarDrawer("mods"); await new Promise(r => setTimeout(r, 250));
      S.busquedaMods = ${JSON.stringify(DEMO.modsBuscar)}; pintarBusquedaMods(); return true; })()`,
  },
  {
    nombre: "mods-detalle",
    js: `(async () => { ${BASE}; mostrarDrawer("mods");
      await cargarMods(); await new Promise(r => setTimeout(r, 200));
      S.busquedaMods = ${JSON.stringify(DEMO.modsBuscar)}; pintarBusquedaMods();
      for (let i = 0; i < 30 && !document.querySelector('#lista-mods [data-a="detalle"]'); i += 1) {
        await new Promise(r => setTimeout(r, 100));
      }
      await new Promise(r => setTimeout(r, 100));
      const boton = document.querySelector('#lista-mods-busqueda .mod-card [data-a="detalle"]');
      window.__modDetalleDisparador = boton;
      boton.click();
      await new Promise(r => setTimeout(r, 450));
      return true; })()`,
    prueba: async () => {
      const r = await evalJs(`(async () => {
        const esperar = (ms) => new Promise((res) => setTimeout(res, ms));
        const modal = document.getElementById("modal-mod");
        const caja = modal.querySelector('[role="dialog"]');
        const disparador = window.__modDetalleDisparador;
        const cuerpo = () => document.getElementById("mod-detalle-cuerpo");
        const out = {};
        // El foco debe volver al disparador o, si la lista se repinto, al boton equivalente.
        const mismoDetalle = (ref, lista) => {
          const a = document.activeElement;
          if (!a) return false;
          if (a === ref) return true;
          return Boolean(ref && a.matches('[data-a="detalle"]') && a.dataset.slug === ref.dataset.slug
            && a.closest(lista));
        };
        out.tarjetas = [...document.querySelectorAll("#lista-mods-busqueda .mod-card")].map((t) => ({
          icono: Boolean(t.querySelector(".mod-card-icono img")),
          monograma: (t.querySelector(".mod-card-icono.mod-icono-texto") || {}).textContent || "",
          titulo: t.querySelector(".mod-card-titulo").textContent,
          autor: t.querySelector(".mod-card-autor").textContent,
          desc: t.querySelector(".mod-card-desc").textContent,
          meta: t.querySelector(".mod-card-meta").textContent,
          botones: [...t.querySelectorAll("button")].map((b) => b.textContent),
          acciones: [...t.querySelectorAll(".mod-card-acciones button")].map((b) => b.textContent),
        }));
        out.abierto = !modal.hidden && caja.getAttribute("aria-modal") === "true";
        out.labellado = caja.getAttribute("aria-labelledby") === "mod-detalle-titulo";
        out.titulo = document.getElementById("mod-detalle-titulo").textContent;
        out.autor = document.getElementById("mod-detalle-autor").textContent;
        out.icono = Boolean(document.querySelector("#mod-detalle-icono img"));
        out.chips = [...document.querySelectorAll("#mod-detalle-chips .mod-chip")].map((c) => c.textContent);
        out.tieneH3 = Boolean(cuerpo().querySelector(".mod-detalle-desc h3"));
        out.tieneFuerte = Boolean(cuerpo().querySelector(".mod-detalle-desc strong"));
        out.tieneLista = cuerpo().querySelectorAll(".mod-detalle-desc ul li").length;
        out.tieneCodigo = Boolean(cuerpo().querySelector(".mod-detalle-desc pre code"));
        const enlaces = [...cuerpo().querySelectorAll(".mod-detalle-desc a")];
        out.enlaces = enlaces.map((a) => ({
          href: a.getAttribute("href"), rel: a.getAttribute("rel"), target: a.getAttribute("target"),
        }));
        out.htmlCrudo = cuerpo().querySelectorAll("script, img[src='x'], [onerror]").length;
        out.textoScript = cuerpo().textContent.includes("<script>window.__xssMod = 1;</script>");
        out.xss = typeof window.__xssMod;
        const galeria = [...cuerpo().querySelectorAll(".mod-galeria img")];
        out.galeria = galeria.length;
        out.galeriaSegura = galeria.length > 0 && galeria.every((i) =>
          i.src.startsWith("https://") && i.referrerPolicy === "no-referrer" && i.loading === "lazy");
        const aExt = document.getElementById("mod-detalle-enlace");
        out.enlaceExterno = {
          hidden: aExt.hidden, href: aExt.getAttribute("href"), rel: aExt.getAttribute("rel"),
          target: aExt.getAttribute("target"), texto: aExt.textContent,
        };
        out.instalarVisible = !document.getElementById("mod-detalle-instalar").hidden
          && !document.getElementById("mod-detalle-instalar").disabled;
        out.focoInicial = caja.contains(document.activeElement) ? document.activeElement.id : "fuera";
        const foc = mdEnfocables();
        out.enfocables = foc.length;
        foc[foc.length - 1].focus();
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true }));
        out.tabAlInicio = document.activeElement === foc[0];
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", shiftKey: true, bubbles: true, cancelable: true }));
        out.tabAlFinal = document.activeElement === foc[foc.length - 1];
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
        out.escapeCierra = modal.hidden;
        out.drawerSigue = S.drawer === "mods" && document.getElementById("vista-mods").classList.contains("activa");
        out.focoVuelve = mismoDetalle(disparador, "#lista-mods-busqueda");

        // Boton Detalle en un mod instalado (Sodium) abre el mismo modal.
        const bInstalado = document.querySelector('#lista-mods [data-a="detalle"]');
        out.hayDetalleInstalado = Boolean(bInstalado);
        if (bInstalado) {
          bInstalado.click();
          await esperar(450);
          out.tituloInstalado = document.getElementById("mod-detalle-titulo").textContent;
          out.chipInstalado = [...document.querySelectorAll("#mod-detalle-chips .mod-chip")].some((c) => c.textContent === "instalado");
          document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
          out.focoVuelveInstalado = mismoDetalle(bInstalado, "#lista-mods");
        }

        // Reabrir y probar Instalar: cierra el modal y delega en instalarMod.
        const botonDeLaLista = () => document.querySelector('#lista-mods-busqueda .mod-card [data-a="detalle"]');
        const bReabrir = botonDeLaLista();
        bReabrir.click();
        await esperar(450);
        let llamado = null;
        const original = window.instalarMod;
        window.instalarMod = (slug, origen) => { llamado = { slug, origen }; };
        document.getElementById("mod-detalle-instalar").click();
        window.instalarMod = original;
        out.instalarLlamado = llamado;
        out.instalarCierra = modal.hidden;
        out.instalarFoco = mismoDetalle(bReabrir, "#lista-mods-busqueda");

        // Dejar el modal abierto para la captura y axe.
        botonDeLaLista().click();
        await esperar(450);
        out.reabierto = !modal.hidden && !document.getElementById("mod-detalle-instalar").disabled;
        return out;
      })()`);
      const fallos = [];
      const ok = (cond, nombre) => { if (!cond) fallos.push(nombre); };
      ok(r.abierto && r.labellado, "modal abierto con role=dialog/aria-modal/aria-labelledby");
      ok(r.titulo === "Lithium" && r.autor.includes("CaffeineMC") && r.icono, "cabecera con titulo, autor e icono");
      ok(r.chips.some((c) => c.includes("92 M")) && r.chips.includes("optimization"), "chips de descargas/categorias");
      ok(r.tieneH3 && r.tieneFuerte && r.tieneLista >= 2 && r.tieneCodigo, "markdown renderizado a nodos");
      ok(r.enlaces.length === 1 && r.enlaces[0].href === "https://example.com/lithium"
        && r.enlaces[0].rel === "noopener noreferrer" && r.enlaces[0].target === "_blank", "enlaces solo http(s) y seguros");
      ok(r.htmlCrudo === 0 && r.textoScript && r.xss === "undefined", "HTML remoto se muestra como texto");
      ok(r.galeria === 2 && r.galeriaSegura, "galeria https lazy no-referrer");
      ok(r.enlaceExterno.hidden === false && r.enlaceExterno.href === "https://modrinth.com/mod/lithium"
        && r.enlaceExterno.rel === "noopener noreferrer" && r.enlaceExterno.target === "_blank", "enlace externo seguro");
      ok(r.instalarVisible, "boton instalar visible");
      ok(r.focoInicial === "mod-detalle-cerrar" && r.enfocables >= 3, "foco inicial dentro del modal");
      ok(r.tabAlInicio && r.tabAlFinal, "trampa de foco Tab/Shift+Tab");
      ok(r.escapeCierra && r.drawerSigue && r.focoVuelve, "Escape cierra solo el modal y devuelve el foco");
      ok(r.hayDetalleInstalado && r.tituloInstalado === "Sodium" && r.chipInstalado && r.focoVuelveInstalado,
        "Detalle en instalados reutiliza el modal");
      ok(r.instalarLlamado && r.instalarLlamado.slug === "lithium" && r.instalarLlamado.origen === "modrinth"
        && r.instalarCierra && r.instalarFoco, "Instalar del modal reutiliza instalarMod y cierra");
      ok(r.reabierto, "modal reabierto para captura");
      ok(r.tarjetas.length === 2 && r.tarjetas[0].icono && r.tarjetas[1].monograma === "F"
        && r.tarjetas[0].meta === "92 M descargas"
        && r.tarjetas[0].botones.length === 3
        && r.tarjetas[0].acciones.join("|") === "Detalle|Instalar", "tarjetas de busqueda con icono, monograma y botones");
      if (fallos.length) {
        throw new Error("mods-detalle: " + fallos.join("; ") + " | " +
          JSON.stringify({ tarjetas: r.tarjetas, focoVuelve: r.focoVuelve,
            focoVuelveInstalado: r.focoVuelveInstalado, escapeCierra: r.escapeCierra }));
      }
    },
  },
  { nombre: "registro", js: `(async () => { ${BASE}; mostrarDrawer("registro"); await new Promise(r => setTimeout(r, 300)); return true; })()` },
  {
    nombre: "musica-buscar",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.canciones = ${JSON.stringify(DEMO.canciones)}; M.buscado = true; seleccionarTabMusica("buscar"); pintarMusica();
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-cola",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.cola = ${JSON.stringify(DEMO.canciones)}; M.sugerencias = ${JSON.stringify(DEMO.canciones.slice(1))};
      seleccionarTabMusica("cola"); pintarMusica(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-listas",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      seleccionarTabMusica("listas"); pintarMusica(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-spotify-vacio",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.spotify = { buscando: false, preparando: false, error: "", resultado: null };
      seleccionarTabMusica("spotify"); pintarSpotify(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-spotify-error",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.spotify = { buscando: false, preparando: false, error: "No se pudo resolver el enlace de Spotify en modo de prueba.", resultado: null };
      seleccionarTabMusica("spotify"); pintarSpotify(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  { nombre: "ajustes", js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("cuenta"); await new Promise(r => setTimeout(r, 500)); return true; })()` },
  {
    nombre: "ajustes-apariencia",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("apariencia"); await new Promise(r => setTimeout(r, 250)); return true; })()`,
    prueba: async () => {
      const cristal = await evalJs(`(async () => {
        const esperarPista = async (id, ms = 3000) => {
          const t0 = Date.now();
          while (Date.now() - t0 < ms) {
            const p = document.getElementById(id).textContent;
            if (p === "Guardado" || p.startsWith("No se pudo")) return p;
            await new Promise(r => setTimeout(r, 40));
          }
          return document.getElementById(id).textContent;
        };
        const caja = document.getElementById("ajuste-cristal");
        const antes = caja.checked;
        caja.click();
        const inmediato = {
          checked: caja.checked,
          claseCristal: document.body.classList.contains("cristal"),
          pista: document.getElementById("ajuste-cristal-estado").textContent,
        };
        const pistaApagado = await esperarPista("ajuste-cristal-estado");
        const apagado = {
          checked: caja.checked,
          claseCristal: document.body.classList.contains("cristal"),
          pista: pistaApagado,
          guardado: S.ajustes.cristal,
        };
        caja.click();
        const pistaEncendido = await esperarPista("ajuste-cristal-estado");
        const encendido = {
          checked: caja.checked,
          claseCristal: document.body.classList.contains("cristal"),
          pista: pistaEncendido,
          guardado: S.ajustes.cristal,
        };
        return { antes, inmediato, apagado, encendido };
      })()`);
      if (!cristal.antes || cristal.inmediato.checked || cristal.inmediato.claseCristal) {
        throw new Error("el cristal no se aplicó al instante: " + JSON.stringify(cristal));
      }
      if (cristal.apagado.pista !== "Guardado" || cristal.apagado.guardado !== false) {
        throw new Error("el cristal no se autoguardó al apagarlo: " + JSON.stringify(cristal));
      }
      if (!cristal.encendido.checked || !cristal.encendido.claseCristal || cristal.encendido.pista !== "Guardado"
          || cristal.encendido.guardado !== true) {
        throw new Error("el cristal no se autoguardó al encenderlo: " + JSON.stringify(cristal));
      }
      const modo = await evalJs(`(async () => {
        const esperarPista = async (id, ms = 3000) => {
          const t0 = Date.now();
          while (Date.now() - t0 < ms) {
            const p = document.getElementById(id).textContent;
            if (p === "Guardado" || p.startsWith("No se pudo")) return p;
            await new Promise(r => setTimeout(r, 40));
          }
          return document.getElementById(id).textContent;
        };
        const sel = document.getElementById("ajuste-modo-interfaz");
        sel.value = "guiado";
        sel.dispatchEvent(new Event("change", { bubbles: true }));
        const pistaBasico = await esperarPista("ajuste-modo-estado");
        const visibles = () => [...document.querySelectorAll("#ajustes-tabs [role='tab']")]
          .filter((b) => !b.classList.contains("oculto")).map((b) => b.dataset.ajustesSeccion);
        const basico = {
          modo: S.ajustes.modo,
          bodyBasico: document.body.classList.contains("modo-basico"),
          pista: pistaBasico,
          avanzadoOculto: document.getElementById("ajustes-tab-avanzado").classList.contains("oculto"),
          telefonoVisible: !document.getElementById("ajustes-tab-telefono").classList.contains("oculto"),
          visibles: visibles(),
        };
        sel.value = "experto";
        sel.dispatchEvent(new Event("change", { bubbles: true }));
        const pistaExperto = await esperarPista("ajuste-modo-estado");
        const experto = {
          modo: S.ajustes.modo,
          bodyExperto: document.body.classList.contains("modo-experto"),
          pista: pistaExperto,
          avanzadoOculto: document.getElementById("ajustes-tab-avanzado").classList.contains("oculto"),
          visibles: visibles(),
        };
        return { basico, experto };
      })()`);
      if (modo.basico.modo !== "guiado" || !modo.basico.bodyBasico || modo.basico.pista !== "Guardado"
          || !modo.basico.avanzadoOculto || !modo.basico.telefonoVisible
          || modo.basico.visibles.join(",") !== "cuenta,apariencia,instancia,telefono") {
        throw new Error("el modo básico no se autoguardó u ocultó Avanzado: " + JSON.stringify(modo));
      }
      if (modo.experto.modo !== "experto" || !modo.experto.bodyExperto || modo.experto.pista !== "Guardado"
          || modo.experto.avanzadoOculto
          || modo.experto.visibles.join(",") !== "cuenta,apariencia,instancia,telefono,avanzado") {
        throw new Error("el modo experto no se autoguardó: " + JSON.stringify(modo));
      }
      const teclado = await evalJs(`(() => {
        const foco = () => (document.activeElement && document.activeElement.dataset
          ? document.activeElement.dataset.ajustesSeccion : null);
        const tecla = (k) => document.activeElement.dispatchEvent(
          new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
        mostrarSeccionAjustes("apariencia", true);
        const inicio = { foco: foco(), seccion: S.ajustesSeccion };
        tecla("ArrowRight");
        const derecha = { foco: foco(), seccion: S.ajustesSeccion };
        tecla("ArrowRight");
        const derecha2 = { foco: foco(), seccion: S.ajustesSeccion };
        tecla("End");
        const fin = { foco: foco(), seccion: S.ajustesSeccion };
        tecla("ArrowRight");
        const vuelta = { foco: foco(), seccion: S.ajustesSeccion };
        tecla("Home");
        const casa = { foco: foco(), seccion: S.ajustesSeccion };
        tecla("ArrowLeft");
        const izquierda = { foco: foco(), seccion: S.ajustesSeccion };
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        mostrarSeccionAjustes("apariencia");
        return { inicio, derecha, derecha2, fin, vuelta, casa, izquierda };
      })()`);
      const esperado = [
        ["inicio", "apariencia"], ["derecha", "instancia"], ["derecha2", "telefono"],
        ["fin", "avanzado"], ["vuelta", "cuenta"], ["casa", "cuenta"], ["izquierda", "avanzado"],
      ];
      for (const [paso, seccion] of esperado) {
        if (teclado[paso].seccion !== seccion || teclado[paso].foco !== seccion) {
          throw new Error(`teclado en pestañas falló en ${paso}: ${JSON.stringify(teclado)}`);
        }
      }
      return true;
    },
  },
  {
    nombre: "ajustes-shaders",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("instancia"); await new Promise(r => setTimeout(r, 700));
      const c = document.getElementById("shaders-pack"); if (c) c.closest(".campo").scrollIntoView({ block: "center" });
      await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "ajustes-actualizacion",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("cuenta"); await new Promise(r => setTimeout(r, 500));
      const b = document.getElementById("actualizador-notas-toggle"); if (b && !b.classList.contains("oculto")) b.click();
      document.getElementById("actualizador-bloque").scrollIntoView({ block: "center" });
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "ajustes-descarga",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("cuenta"); await new Promise(r => setTimeout(r, 500));
      const b = document.getElementById("actualizador-descargar"); if (b && !b.classList.contains("oculto")) b.click();
      await new Promise(r => setTimeout(r, 350));
      document.getElementById("actualizador-bloque").scrollIntoView({ block: "center" });
      return true; })()`,
  },
  {
    nombre: "ajustes-actualizador-error",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("cuenta"); await new Promise(r => setTimeout(r, 500));
      AZ.error = "sin conexion con GitHub, proba de nuevo"; AZ.cargando = false; pintarActualizador();
      document.getElementById("actualizador-bloque").scrollIntoView({ block: "center" });
      await new Promise(r => setTimeout(r, 100)); return true; })()`,
  },
  {
    nombre: "ajustes-respaldos",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); mostrarSeccionAjustes("instancia"); await new Promise(r => setTimeout(r, 700));
      document.getElementById("respaldo-lista").scrollIntoView({ block: "center" });
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "ajustes-basico",
    js: `(async () => { ${BASE}; S.ajustes.modo = "guiado"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); await new Promise(r => setTimeout(r, 200)); return true; })()`,
    prueba: async () => {
      const estado = await evalJs(`(() => {
        const avanzado = document.getElementById("ajustes-tab-avanzado");
        const telefono = document.getElementById("ajustes-tab-telefono");
        const r = avanzado.getBoundingClientRect();
        const rt = telefono.getBoundingClientRect();
        const activos = [...document.querySelectorAll("#ajustes-tabs [role='tab']")]
          .filter((b) => b.getAttribute("aria-selected") === "true");
        const paneles = [...document.querySelectorAll("#vista-ajustes [role='tabpanel']")]
          .filter((p) => p.classList.contains("activa"));
        const visibles = [...document.querySelectorAll("#ajustes-tabs [role='tab']")]
          .filter((b) => !b.classList.contains("oculto")).map((b) => b.dataset.ajustesSeccion);
        return {
          avanzadoVisible: r.width > 0 && r.height > 0 && !avanzado.classList.contains("oculto"),
          telefonoVisible: rt.width > 0 && rt.height > 0 && !telefono.classList.contains("oculto"),
          visibles,
          activo: activos.map((b) => b.dataset.ajustesSeccion),
          panel: paneles.map((p) => p.id),
          seccion: S.ajustesSeccion,
        };
      })()`);
      if (estado.avanzadoVisible) throw new Error("Avanzado debería ocultarse en modo básico");
      if (!estado.telefonoVisible) throw new Error("Teléfono debería verse en modo básico");
      if (estado.visibles.join(",") !== "cuenta,apariencia,instancia,telefono") {
        throw new Error("pestañas visibles en modo básico inesperadas: " + JSON.stringify(estado.visibles));
      }
      if (estado.activo.join(",") !== "cuenta" || estado.panel.join(",") !== "ajustes-panel-cuenta"
          || estado.seccion !== "cuenta") {
        throw new Error("Ajustes en modo básico no arrancó en Cuenta: " + JSON.stringify(estado));
      }
      return true;
    },
  },
  {
    nombre: "ajustes-telefono",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes");
      mostrarSeccionAjustes("telefono"); await new Promise(r => setTimeout(r, 500));
      const nombre = document.getElementById("telefono-nombre");
      if (nombre) nombre.value = "Pixel de captura";
      const crear = document.getElementById("telefono-crear");
      if (crear && !crear.disabled) crear.click();
      await new Promise(r => setTimeout(r, 600));
      document.getElementById("telefono-bloque").scrollIntoView({ block: "start" });
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
    prueba: async () => {
      const r = await evalJs(`(() => {
        const tab = document.getElementById("ajustes-tab-telefono");
        const panel = document.getElementById("ajustes-panel-telefono");
        const caja = document.getElementById("telefono-estado-caja");
        const enlace = document.getElementById("telefono-enlace");
        const pasos = [...panel.querySelectorAll(".telefono-paso")].map((li) => li.id);
        const visibles = [...document.querySelectorAll("#ajustes-tabs [role='tab']")]
          .filter((b) => !b.classList.contains("oculto")).map((b) => b.dataset.ajustesSeccion);
        return {
          tabVisible: !!(tab && tab.getBoundingClientRect().width > 0 && !tab.classList.contains("oculto")),
          panelActivo: panel.classList.contains("activa"),
          estado: caja ? caja.dataset.estado : "",
          titulo: (document.getElementById("telefono-estado") || {}).textContent || "",
          pasos,
          visibles,
          lista: document.querySelectorAll("#lista-telefonos .telefono-item").length,
          enlaceVisible: !!(enlace && enlace.value && !document.getElementById("telefono-enlace-caja").classList.contains("oculto")),
          enlace: enlace ? enlace.value : "",
          qr: document.querySelectorAll("#telefono-qr-lienzo svg").length,
        };
      })()`);
      if (!r.tabVisible || !r.panelActivo) throw new Error("la pestaña Teléfono no quedó activa: " + JSON.stringify(r));
      if (r.visibles.join(",") !== "cuenta,apariencia,instancia,telefono,avanzado") {
        throw new Error("pestañas visibles en experto inesperadas: " + JSON.stringify(r.visibles));
      }
      if (r.estado !== "red" || !r.titulo) throw new Error("el estado de red local no se pintó: " + JSON.stringify(r));
      if (r.pasos.join(",") !== "telefono-paso-1,telefono-paso-2,telefono-paso-3") {
        throw new Error("faltan los pasos 01/02/03 del teléfono: " + JSON.stringify(r.pasos));
      }
      if (r.lista < 1) throw new Error("la lista de teléfonos no se pintó: " + JSON.stringify(r));
      if (!r.enlaceVisible || !r.enlace.includes("token=demo-") || r.qr !== 1) {
        throw new Error("el enlace de un solo uso o su QR no aparecieron: " + JSON.stringify(r));
      }
      return true;
    },
  },
  {
    nombre: "asistente-modo",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); abrirWizard("nueva"); await new Promise(r => setTimeout(r, 180)); return true; })()`,
  },
  {
    nombre: "asistente-version",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); abrirWizard("nueva");
      S.versiones = ${JSON.stringify(DEMO.versiones)}; const i = W.pasos.indexOf("version");
      if (i >= 0) { irPasoWizard(i); pintarVersiones(); } await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "asistente-instalar",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); abrirWizard("nueva");
      W.d.nombre = "Vespera"; W.d.version = "26.3"; W.d.java = 25; W.d.ram = 6144; W.d.cargador = "fabric"; W.d.cargador_version = "0.16.9";
      const i = W.pasos.indexOf("instalar"); if (i >= 0) irPasoWizard(i);
      pintarResumenWizard(); filaProgreso("descarga", "Descargando archivos", "142 MB de 320 MB"); filaProgreso("cargador", "Instalando Fabric", "listo"); filaProgreso("java", "Java 25", "no se pudo descargar", "error");
      await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "reproductor",
    js: `(async () => { ${BASE}; mostrarDrawer("inicio"); M.actual = ${JSON.stringify(DEMO.canciones[2])}; M.cola = ${JSON.stringify(DEMO.canciones)}; M.sonando = true; M.indice = 2;
      document.getElementById("player-bar").hidden = false; document.body.classList.add("con-player");
      if (typeof actualizarPlayerUI === "function") actualizarPlayerUI(); await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "inicio-vacio",
    js: `(async () => { ${BASE}; S.instancias = []; S.activa = null; pintarRail(); pintarHero(); mostrarDrawer("inicio"); await new Promise(r => setTimeout(r, 120)); return true; })()`,
  },
  {
    // El cursor baja de Jugar al acceso rápido con eventos reales de mouse:
    // el menú tiene que seguir abierto mientras cruza el hueco y al llegar
    // a una opción, y cerrarse recién al salir de la caja.
    nombre: "inicio-menu-hover",
    js: `(async () => { ${BASE}; if (typeof pintarHero === "function") pintarHero(); cerrarMenuJugar(); abrirMenuJugar(); await new Promise(r => setTimeout(r, 80)); return true; })()`,
    prueba: async () => {
      const g = await evalJs(`(() => {
        const caja = document.getElementById("jugar-caja").getBoundingClientRect();
        const menu = document.getElementById("jugar-menu");
        const panel = menu.querySelector(".jugar-menu-caja");
        const m = (panel || menu).getBoundingClientRect();
        const item = menu.querySelector(".jugar-menu-item");
        const it = item ? item.getBoundingClientRect() : null;
        const x = caja.left + caja.width / 2;
        const y = (caja.bottom + m.top) / 2;
        const enHueco = document.elementFromPoint(Math.round(x), Math.round(y));
        return {
          centroBoton: { x: caja.left + caja.width / 2, y: caja.top + caja.height / 2 },
          hueco: { x, y, bottom: caja.bottom, top: m.top },
          item: it ? { x: it.left + 24, y: it.top + it.height / 2 } : null,
          puente: !!(enHueco && enHueco.closest && enHueco.closest("#jugar-menu")),
          abierto: document.getElementById("jugar-caja").classList.contains("abierto"),
          enHueco: enHueco ? enHueco.tagName + "#" + enHueco.id + "." + enHueco.className : "null",
          medidas: { caja: [caja.top, caja.bottom], menu: [m.top, m.bottom], panel: [menu.getBoundingClientRect().top, menu.getBoundingClientRect().bottom], vh: innerHeight },
        };
      })()`);
      if (!g.puente) throw new Error("el hueco entre Jugar y el menú no tiene puente: " + JSON.stringify(g));
      if (!g.item) throw new Error("el menú de Jugar no tiene opciones");
      const mover = (p) => cmd("Input.dispatchMouseEvent", {
        type: "mouseMoved", x: Math.round(p.x), y: Math.round(p.y), button: "none",
      });
      await mover(g.centroBoton);
      await sleep(50);
      const pasos = 6;
      for (let i = 1; i <= pasos; i++) {
        await mover({ x: g.hueco.x, y: g.hueco.bottom + (g.hueco.top - g.hueco.bottom) * i / (pasos + 1) });
        await sleep(20);
      }
      await mover(g.hueco);
      await sleep(50);
      await mover(g.item);
      await sleep(140);
      const sobreItem = await evalJs(`({
        abierto: document.getElementById("jugar-caja").classList.contains("abierto"),
        hover: !![...document.querySelectorAll(".jugar-menu-item")].find((b) => b.matches(":hover")),
        texto: (document.querySelector(".jugar-menu-item") || {}).innerText || "",
      })`);
      if (!sobreItem.abierto) throw new Error("el menú de Jugar se cerró al bajar al acceso rápido");
      if (!sobreItem.hover) throw new Error("el cursor no quedó sobre una opción del acceso rápido");
      await mover({ x: 6, y: 600 });
      await sleep(450);
      const cerrado = await evalJs(`!document.getElementById("jugar-caja").classList.contains("abierto")`);
      if (!cerrado) throw new Error("el menú de Jugar no se cerró al salir de la caja");
      await evalJs(`abrirMenuJugar(); true`);
      return true;
    },
  },
  {
    nombre: "instancias-menu",
    js: `(async () => {
      ${BASE};
      mostrarDrawer("instancias");
      await new Promise((r) => setTimeout(r, 140));
      const tarjeta = document.querySelector("#lista-instancias .item-instancia[data-id]");
      const r = tarjeta.getBoundingClientRect();
      abrirMenuInstancia(tarjeta.dataset.id, r.left + 48, r.top + 26, tarjeta.querySelector(".item-instancia-principal"));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const menu = document.getElementById("menu-instancia");
        const r = menu.getBoundingClientRect();
        const items = [...menu.querySelectorAll("[role='menuitem']")];
        return {
          abierto: !menu.hidden && CM.abierto,
          rol: menu.getAttribute("role"),
          items: items.length,
          acciones: items.map((b) => b.dataset.accion),
          focoEnMenu: menu.contains(document.activeElement),
          dentro: r.left >= 0 && r.top >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1,
        };
      })()`);
      if (!e.abierto || e.rol !== "menu" || e.items < 6) throw new Error("menu contextual incompleto: " + JSON.stringify(e));
      if (!e.focoEnMenu) throw new Error("el menu contextual no recibe foco");
      if (!e.dentro) throw new Error("el menu contextual se sale de la ventana: " + JSON.stringify(e));
      for (const accion of ["jugar", "carpeta", "favorita", "ajustes", "duplicar", "exportar", "eliminar"]) {
        if (!e.acciones.includes(accion)) throw new Error("falta accion en el menu: " + accion);
      }
      return true;
    },
  },
  {
    nombre: "descargas-panel",
    js: `(async () => {
      ${BASE};
      mostrarDrawer("inicio");
      const t1 = dlCrear("mod", "Instalar Sodium", { detalle: "en cola" });
      dlActualizar(t1, "descargando sodium-fabric-0.6.13.jar");
      const t2 = dlCrear("pack", "Instalar pack Fabulously Optimized", { detalle: "en cola" });
      dlActualizar(t2, "descargando mods (23/48)");
      const t3 = dlCrear("java", "Instalar Java 21", { detalle: "en cola", reintentar: () => {} });
      dlCerrar(t3, "error", "no se pudo conectar con Adoptium");
      const t4 = dlCrear("shader", "Instalar shader Complementary Reimagined", { detalle: "en cola" });
      dlCerrar(t4, "ok", "ComplementaryReimagined_r5.5.1.zip");
      abrirDescargas();
      await new Promise((r) => setTimeout(r, 80));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const modal = document.getElementById("modal-descargas");
        const activas = modal.querySelectorAll("#dl-activas .dl-item").length;
        const hist = modal.querySelectorAll("#dl-historial .dl-item").length;
        const reintentar = modal.querySelector("#dl-historial [data-reintentar]");
        const tira = document.getElementById("abrir-descargas");
        return {
          abierto: !modal.hidden && DL.tareas.filter((t) => t.estado === "activa").length === 2,
          activas, hist,
          reintentar: !!reintentar && !reintentar.disabled,
          expandido: tira.getAttribute("aria-expanded"),
          activaTira: tira.classList.contains("tira-descargas-activa"),
          focoDentro: modal.contains(document.activeElement),
          estadoTira: document.getElementById("estado-descarga").textContent,
        };
      })()`);
      if (!e.abierto || e.activas !== 2 || e.hist !== 2) throw new Error("panel de descargas incompleto: " + JSON.stringify(e));
      if (!e.reintentar) throw new Error("falta el boton Reintentar en una descarga con error");
      if (e.expandido !== "true" || !e.activaTira) throw new Error("la tira no refleja descargas activas: " + JSON.stringify(e));
      if (!e.focoDentro) throw new Error("el panel de descargas no atrapa el foco");
      if (e.estadoTira.includes("Sin descargas")) throw new Error("la tira no muestra el progreso activo");
      return true;
    },
  },
  {
    nombre: "inicio-badges",
    js: `(async () => {
      ${BASE};
      await fetch("/api/_mock/actualizaciones?activas=1");
      await seleccionar("aventura");
      await cargarMods();
      await cargarActualizacionesMods(true);
      await fetch("/api/_mock/actualizaciones?activas=0");
      mostrarDrawer("inicio");
      pintarHero();
      pintarBadgesMods();
      await new Promise((r) => setTimeout(r, 80));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const item = document.querySelector('.sb-item[data-vista="mods"]');
        const badge = item.querySelector(".sb-badge");
        const chip = document.getElementById("hero-mods-actualizaciones");
        return {
          n: (S.actualizacionesMods || []).length,
          badge: badge && !badge.classList.contains("oculto") ? badge.textContent : "",
          etiqueta: item.getAttribute("aria-label"),
          chip: !chip.classList.contains("oculto") ? chip.textContent : "",
        };
      })()`);
      if (e.n !== 2 || e.badge !== "2") throw new Error("badge de mods incorrecto: " + JSON.stringify(e));
      if (!e.etiqueta.includes("2 actualizaciones")) throw new Error("aria-label del badge incorrecto: " + e.etiqueta);
      if (!e.chip.includes("2 actualizaciones")) throw new Error("chip del hero incorrecto: " + e.chip);
      return true;
    },
  },
  {
    nombre: "barra-version",
    js: `(async () => {
      ${BASE};
      await fetch("/api/_mock/version?nueva=1");
      AZ.datos = await (await fetch("/api/actualizacion")).json();
      await fetch("/api/_mock/version?nueva=0");
      AZ.cargando = false; AZ.error = "";
      pintarActualizador();
      mostrarDrawer("inicio");
      await new Promise((r) => setTimeout(r, 80));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const barra = document.getElementById("barra-nueva-version");
        const r = barra.getBoundingClientRect();
        const sup = document.querySelector(".barra-superior").getBoundingClientRect();
        const cont = document.getElementById("contenido").getBoundingClientRect();
        const ver = document.getElementById("barra-nueva-version-ver");
        return {
          visible: !barra.hidden && document.body.classList.contains("con-barra-version"),
          texto: document.getElementById("barra-nueva-version-texto").textContent,
          debajoBarra: r.top >= sup.bottom - 1 && r.bottom <= cont.top + 1,
          rol: barra.getAttribute("role"),
          ver: !!ver && ver.textContent.trim().length > 0,
        };
      })()`);
      if (!e.visible || !e.texto.includes("0.3.0")) throw new Error("barra de nueva version ausente: " + JSON.stringify(e));
      if (!e.debajoBarra) throw new Error("la barra de version tapa el contenido: " + JSON.stringify(e));
      if (e.rol !== "region" || !e.ver) throw new Error("barra de version sin region o boton: " + JSON.stringify(e));
      return true;
    },
  },
  {
    nombre: "paleta-command",
    js: `(async () => {
      ${BASE};
      mostrarDrawer("inicio");
      await new Promise((r) => setTimeout(r, 100));
      abrirPaleta();
      await new Promise((r) => setTimeout(r, 90));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const modal = document.getElementById("modal-paleta");
        const input = document.getElementById("paleta-q");
        const lista = document.getElementById("paleta-lista");
        const opciones = [...lista.querySelectorAll("[role='option']")];
        return {
          abierto: !modal.hidden && PA.abierto,
          foco: document.activeElement === input,
          rol: input.getAttribute("role"),
          expandido: input.getAttribute("aria-expanded"),
          activo: input.getAttribute("aria-activedescendant"),
          opciones: opciones.length,
          seleccionada: opciones.filter((o) => o.getAttribute("aria-selected") === "true").length,
          grupos: new Set(opciones.map((o) => o.querySelector(".paleta-item-grupo")?.textContent)).size,
        };
      })()`);
      if (!e.abierto || !e.foco) throw new Error("la paleta no abre enfocando el buscador: " + JSON.stringify(e));
      if (e.rol !== "combobox" || e.expandido !== "true") throw new Error("buscador de paleta sin combobox: " + JSON.stringify(e));
      if (e.opciones < 8 || e.seleccionada !== 1) throw new Error("lista de paleta incompleta: " + JSON.stringify(e));
      if (!e.activo || e.grupos < 3) throw new Error("paleta sin aria-activedescendant o sin grupos: " + JSON.stringify(e));
      return true;
    },
  },
  {
    nombre: "atajos-hoja",
    js: `(async () => {
      ${BASE};
      mostrarDrawer("inicio");
      await new Promise((r) => setTimeout(r, 80));
      abrirAtajos();
      await new Promise((r) => setTimeout(r, 80));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const modal = document.getElementById("modal-atajos");
        const filas = modal.querySelectorAll(".atajos-fila").length;
        const kbd = modal.querySelectorAll("kbd").length;
        return {
          abierto: !modal.hidden && AT.abierto,
          filas, kbd,
          focoDentro: modal.contains(document.activeElement),
          rotulo: modal.getAttribute("aria-labelledby"),
        };
      })()`);
      if (!e.abierto || !e.focoDentro) throw new Error("la hoja de atajos no abre o no enfoca: " + JSON.stringify(e));
      if (e.filas < 8 || e.kbd < 4) throw new Error("hoja de atajos incompleta: " + JSON.stringify(e));
      if (!e.rotulo) throw new Error("hoja de atajos sin aria-labelledby");
      return true;
    },
  },
  {
    nombre: "paleta-color",
    js: `(async () => {
      ${BASE};
      S.ajustes.paleta = "rosa-hielo";
      if (typeof aplicarPaleta === "function") aplicarPaleta();
      mostrarDrawer("ajustes");
      mostrarSeccionAjustes("apariencia");
      abrirPersonalizar();
      await new Promise((r) => setTimeout(r, 120));
      return true;
    })()`,
    prueba: async () => {
      const e = await evalJs(`(() => {
        const modal = document.getElementById("modal-personalizar");
        const caja = modal.querySelector(".personalizar-caja").getBoundingClientRect();
        const marcado = modal.querySelector('input[name="ajuste-paleta"]:checked');
        const estilo = getComputedStyle(document.body);
        return {
          oculto: modal.hidden,
          radios: modal.querySelectorAll('input[name="ajuste-paleta"]').length,
          marcado: marcado ? marcado.value : null,
          paleta: document.body.dataset.paleta || "",
          acento: estilo.getPropertyValue("--acento").trim().toLowerCase(),
          acento2: estilo.getPropertyValue("--acento-2").trim().toLowerCase(),
          dentro: caja.left >= -1 && caja.right <= window.innerWidth + 1,
          pista: document.getElementById("paleta-actual").textContent,
        };
      })()`);
      if (e.oculto || e.radios !== 8 || e.marcado !== "rosa-hielo" || e.paleta !== "rosa-hielo") {
        throw new Error("paleta personalizada incompleta: " + JSON.stringify(e));
      }
      if (e.acento !== "#f06cb4" || e.acento2 !== "#a5e6ff") {
        throw new Error("la paleta no pinta los acentos: " + JSON.stringify(e));
      }
      if (!e.dentro || !e.pista.toLowerCase().includes("rosa hielo")) {
        throw new Error("dialogo de paleta fuera de sitio o sin pista: " + JSON.stringify(e));
      }
      return true;
    },
  },
  ...estadosInterfaz(),
];

async function comprobarInterfaz(variante, conAjustes, recargada = false) {
  if (recargada) {
    const t0 = Date.now();
    while (Date.now() - t0 < 9000) {
      try {
        // S.drawer === null solo lo deja el mostrarDrawer("inicio") del final de
        // iniciar(): asi se espera a que el arranque no pise la vista que abrimos.
        const listo = await evalJs(`typeof S !== "undefined" && Boolean(S.instanciasCargadas) && document.querySelectorAll(".sb-item").length > 0 && S.drawer === null && document.readyState === "complete" && window.__recargaInterfaz !== true`);
        if (listo) break;
      } catch { /* la pagina se esta recargando */ }
      await sleep(120);
    }
    await evalJs(`(async () => {
      const listo = () => typeof S !== "undefined" && Boolean(S.instanciasCargadas) && document.querySelectorAll(".sb-item").length > 0 && S.drawer === null;
      const t0 = Date.now();
      while (!listo() && Date.now() - t0 < 6000) await new Promise((r) => setTimeout(r, 50));
      await new Promise((r) => setTimeout(r, 260));
      window.__demoInstancias = JSON.parse(JSON.stringify(S.instancias));
      mostrarDrawer("ajustes");
      mostrarSeccionAjustes("apariencia");
      await new Promise((r) => setTimeout(r, 160));
      return true;
    })()`);
  }
  const datos = await evalJs(`(async () => {
    const variante = ${JSON.stringify(variante)};
    const conAjustes = ${conAjustes ? "true" : "false"};
    const body = document.body;
    const nav = document.getElementById("sb");
    const tira = document.getElementById("estado-tira");
    const cabecera = document.querySelector(".barra-superior");
    const cuenta = document.getElementById("jugador-caja");
    const vistaAjustes = document.getElementById("vista-ajustes");
    const panel = document.getElementById("ajustes-panel-apariencia");
    const nr = nav.getBoundingClientRect();
    const tr = tira.getBoundingClientRect();
    const hr = cabecera.getBoundingClientRect();
    const cr = cuenta.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const stNav = getComputedStyle(nav);
    const items = [...nav.querySelectorAll(".sb-item")].filter((b) => getComputedStyle(b).display !== "none");
    const activo = nav.querySelector(".sb-item.activo");
    const ar = activo ? activo.getBoundingClientRect() : null;
    const radios = [...document.querySelectorAll('input[name="ajuste-interfaz"]')];
    const radioMarcado = document.querySelector('input[name="ajuste-interfaz"]:checked');
    const pista = document.getElementById("ajuste-interfaz-estado").textContent;
    const enAjustes = vistaAjustes.classList.contains("activa") && panel.classList.contains("activa");
    const destino = nav.querySelector('.sb-item[data-vista="instancias"]');
    if (!destino) return { error: "sin acceso a Instancias en la navegacion" };
    destino.click();
    const vistaTrasClick = S.vista;
    if (conAjustes) {
      mostrarDrawer("ajustes");
      mostrarSeccionAjustes("apariencia");
    } else {
      mostrarDrawer("inicio");
    }
    return {
      declarado: body.dataset.interfaz,
      S: S.ajustes && S.ajustes.interfaz,
      Sinterfaz: S.interfaz,
      radioMarcado: radioMarcado ? radioMarcado.value : null,
      radios: radios.length,
      navVisible: stNav.display !== "none" && stNav.visibility !== "hidden" && nr.width > 0 && nr.height > 0,
      navDentro: nr.left >= -1 && nr.top >= -1 && nr.right <= vw + 1 && nr.bottom <= vh + 1,
      navSobreTira: nr.bottom <= tr.top + 1,
      navBajoCabecera: nr.top >= hr.bottom - 1,
      navZ: Number(stNav.zIndex) || 0,
      items: items.length,
      itemsConCaja: items.every((b) => {
        const r = b.getBoundingClientRect();
        return r.width >= 24 && r.height >= 24;
      }),
      activoVisible: Boolean(ar && ar.width > 0 && ar.height > 0 && ar.left >= -1 && ar.right <= vw + 1 && ar.top >= -1 && ar.bottom <= vh + 1),
      cuentaVisible: cr.width > 0 && cr.left >= -1 && cr.right <= vw + 1 && cr.top >= -1 && cr.bottom <= vh + 1,
      sinScrollX: document.documentElement.scrollWidth <= vw + 1,
      vistaTrasClick,
      error: null,
      enAjustes,
      enAjustesTrasClick: vistaAjustes.classList.contains("activa") && panel.classList.contains("activa"),
      pista,
    };
  })()`);
  const fallo = (motivo) => {
    throw new Error(`interfaz ${variante}: ${motivo} :: ${JSON.stringify(datos)}`);
  };
  if (datos.error) fallo(datos.error);
  if (datos.declarado !== variante) fallo("data-interfaz incorrecto");
  if (datos.S !== variante || datos.Sinterfaz !== variante) fallo("estado S.interfaz incorrecto");
  if (!datos.navVisible || !datos.navDentro) fallo("navegacion fuera de pantalla");
  if (!datos.navSobreTira) fallo("la navegacion tapa la tira de estado");
  if (!datos.navBajoCabecera) fallo("la navegacion tapa la cabecera");
  if (datos.navZ >= 30) fallo("la navegacion queda sobre los modales");
  if (datos.items < 5 || !datos.itemsConCaja) fallo("faltan accesos de navegacion utilizables");
  if (!datos.activoVisible) fallo("el acceso activo no se ve");
  if (!datos.cuentaVisible) fallo("la cuenta no se ve en la cabecera");
  if (!datos.sinScrollX) fallo("hay scroll horizontal");
  if (datos.vistaTrasClick !== "instancias") fallo("la navegacion no cambio de vista");
  if (conAjustes) {
    if (!datos.enAjustes) fallo("no quedo abierta Ajustes > Apariencia");
    if (datos.radios !== 4) fallo("faltan radios de interfaz");
    if (datos.radioMarcado !== variante) fallo("el radio de la interfaz no esta marcado");
    if (!datos.enAjustesTrasClick) fallo("no se pudo volver a Ajustes > Apariencia");
    if (recargada) {
      if (datos.pista !== "") fallo("la pista deberia arrancar vacia tras recargar");
    } else if (datos.pista !== "Guardado") {
      fallo("la pista no confirmo Guardado");
    }
    let restaurado = false;
    for (let intento = 0; intento < 3 && !restaurado; intento++) {
      try {
        const r = await fetch(`${URL_BASE}/api/ajustes`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ interfaz: "vespera" }),
        });
        restaurado = r.ok;
      } catch { /* conexion local rechazada en rafaga: reintentar */ }
      if (!restaurado) await sleep(120);
    }
    if (!restaurado) throw new Error("no se pudo restaurar la interfaz del mock");
  }
}

function estadosInterfaz() {
  const lista = [];
  for (const caso of INTERFACES_CAPTURA) {
    const variante = caso.variante;
    lista.push({
      nombre: caso.inicio,
      variante,
      js: `(async () => { ${BASE}; aplicarInterfaz(${JSON.stringify(variante)}); await new Promise((r) => setTimeout(r, 120)); return true; })()`,
      prueba: () => comprobarInterfaz(variante, false),
    });
    lista.push({
      nombre: caso.ajustes,
      variante,
      js: `(async () => {
        ${BASE};
        mostrarDrawer("ajustes");
        mostrarSeccionAjustes("apariencia");
        const radio = document.querySelector('input[name="ajuste-interfaz"][value=' + JSON.stringify(${JSON.stringify(variante)}) + ']');
        const antes = { marcado: document.querySelector('input[name="ajuste-interfaz"]:checked').value, dato: document.body.dataset.interfaz };
        radio.click();
        const inmediato = { dato: document.body.dataset.interfaz, pista: document.getElementById("ajuste-interfaz-estado").textContent };
        const pista = document.getElementById("ajuste-interfaz-estado");
        const t0 = Date.now();
        while (Date.now() - t0 < 4000 && pista.textContent !== "Guardado") await new Promise((r) => setTimeout(r, 40));
        if (antes.marcado !== "vespera" || antes.dato !== "vespera") throw new Error("el selector no arranco en vespera: " + JSON.stringify(antes));
        if (inmediato.dato !== ${JSON.stringify(variante)} || inmediato.pista !== "Guardando…") throw new Error("la interfaz no se aplico al instante: " + JSON.stringify(inmediato));
        if (pista.textContent !== "Guardado") throw new Error("la interfaz no se autoguardo: " + pista.textContent);
        ${variante === "nocturna" ? "window.__recargaInterfaz = true; setTimeout(() => location.reload(), 40);" : ""}
        return true;
      })()`,
      prueba: () => comprobarInterfaz(variante, true, variante === "nocturna"),
    });
  }
  return lista;
}

async function metricas() {
  return evalJs(`(() => {
    const raiz = document.documentElement;
    const contenido = document.getElementById("contenido");
    const vista = document.querySelector(".vista.activa");
    const botones = [...document.querySelectorAll("button")]
      .filter((b) => {
        const r = b.getBoundingClientRect();
        const st = getComputedStyle(b);
        return r.width > 0 && r.height > 0 && st.visibility !== "hidden" && st.display !== "none";
      });
    const sinNombre = botones.filter((b) => !(b.innerText || b.getAttribute("aria-label") || b.title || "").trim()).length;
    const chicos = botones.filter((b) => {
      const r = b.getBoundingClientRect();
      return b.closest(".contenido") && (r.height < 24 || r.width < 24);
    }).length;
    return {
      overflowX: raiz.scrollWidth > window.innerWidth + 1,
      overflowContenido: contenido ? contenido.scrollWidth > contenido.clientWidth + 1 : false,
      vista: vista ? vista.id : null,
      altoVista: vista ? Math.round(vista.getBoundingClientRect().height) : 0,
      botonesVisibles: botones.length,
      botonesSinNombre: sinNombre,
      botonesChicos: chicos,
    };
  })()`);
}

async function main() {
  await conectar();
  await cmd("Page.navigate", { url: `${URL_BASE}/` });
  let lista = false;
  for (let i = 0; i < 80; i++) {
    await sleep(150);
    try {
      lista = await evalJs(`document.querySelectorAll("#lista-instancias-inicio .item-instancia").length > 0`);
      if (lista) break;
    } catch { /* cargando */ }
  }
  if (!lista) throw new Error("la interfaz no termino de cargar las instancias");
  await evalJs(`window.__demoInstancias = JSON.parse(JSON.stringify(S.instancias)); true`);

  let axeListo = false;
  if (AXE) {
    await evalJs(`${readFileSync(AXE, "utf8")}\n;typeof axe !== "undefined"`);
    axeListo = Boolean(await evalJs(`typeof axe !== "undefined" && typeof axe.run === "function"`));
    if (!axeListo) throw new Error(`axe-core no se pudo inicializar desde ${AXE}`);
  }

  const reporte = {
    url: URL_BASE, axe: axeListo, estados: [], errores: [], tamanos: TAMANOS.map((t) => t.id),
  };

  for (const tamano of TAMANOS) {
    await cmd("Emulation.setDeviceMetricsOverride", {
      width: tamano.width, height: tamano.height, deviceScaleFactor: 1, mobile: false,
    });
    mkdirSync(join(SALIDA, tamano.id), { recursive: true });
    for (const estado of ESTADOS) {
      const antesErrores = erroresJs.length;
      const antesRed = peticionesFallidas.length;
      let metrica;
      let axe = [];
      try {
        await evalJs(estado.js);
        if (estado.prueba) await estado.prueba();
        await sleep(220);
        metrica = await metricas();
        if (axeListo) {
          axe = await evalJs(`(async () => {
            const r = await axe.run(document, {
              resultTypes: ["violations"],
              runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
            });
            return r.violations.map((v) => ({
              id: v.id, impacto: v.impact || "minor", nodos: v.nodes.length,
              ejemplos: v.nodes.slice(0, 3).map((n) => String((n.target || []).join(" ")).slice(0, 120)),
            }));
          })()`);
        }
      } catch (e) {
        metrica = metrica || { error: String(e.message || e) };
      }
      const shot = await cmd("Page.captureScreenshot", { format: "png", fromSurface: true });
      const archivo = join(SALIDA, tamano.id, `${estado.nombre}.png`);
      writeFileSync(archivo, Buffer.from(shot.result.data, "base64"));
      reporte.estados.push({
        estado: estado.nombre, variante: estado.variante || "vespera", tamano: tamano.id, archivo, ...metrica,
        axe: Array.isArray(axe) ? axe : [],
        erroresNuevos: erroresJs.slice(antesErrores),
        redFallidaNueva: peticionesFallidas.slice(antesRed),
      });
    }
  }

  reporte.errores = [...new Set(erroresJs)];
  reporte.redFallida = [...new Set(peticionesFallidas)];
  writeFileSync(join(SALIDA, "reporte.json"), JSON.stringify(reporte, null, 2));
  const totalAxe = reporte.estados.reduce((n, e) => n + (e.axe || []).length, 0);
  console.log(`capturas=${reporte.estados.length} errores=${reporte.errores.length} axe=${axeListo ? totalAxe : "apagado"}`);
}

try {
  await main();
} catch (e) {
  console.error("FALLO_CAPTURAS:", e.message || e);
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch { /* nada */ }
  try { edge.kill(); } catch { /* nada */ }
  await sleep(300);
  for (let i = 0; i < 3; i++) {
    try { if (existsSync(PERFIL)) rmSync(PERFIL, { recursive: true, force: true }); break; } catch { await sleep(200); }
  }
}
