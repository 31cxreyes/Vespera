// Vespera - paleta de color de acento por interfaz y color personalizado.

const PALETAS_INFO = Object.freeze({
  interfaz: { nombre: "Color de la interfaz" },
  ambar: { nombre: "Ámbar" },
  "rosa-hielo": { nombre: "Rosa hielo" },
  turquesa: { nombre: "Turquesa" },
  esmeralda: { nombre: "Esmeralda" },
  brasa: { nombre: "Brasa" },
  lavanda: { nombre: "Lavanda" },
  personalizada: { nombre: "Personalizada" },
});
const PALETA_COLOR_DEF = Object.freeze({ a: "#f06cb4", b: "#a5e6ff" });
const PALETA_HEX = /^#[0-9a-f]{6}$/i;
const PALETA_PROPIO = Object.freeze([
  "--acento", "--acento-fuerte", "--acento-2", "--acento-tinta", "--acento-suave", "--acento-borde",
]);
const PALETA_ARRANQUE = { temporizador: 0, retorno: null };

function normalizarPaleta(valor) {
  return Object.prototype.hasOwnProperty.call(PALETAS_INFO, valor) ? valor : "interfaz";
}

function normalizarHex(valor, respaldo) {
  const texto = String(valor || "");
  return PALETA_HEX.test(texto) ? texto.toLowerCase() : respaldo;
}

function paletaHexRgba(hex, alfa) {
  const n = parseInt(normalizarHex(hex, PALETA_COLOR_DEF.a).slice(1), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alfa})`;
}

function paletaMezclarHex(hex, hacia, peso) {
  const a = parseInt(normalizarHex(hex, PALETA_COLOR_DEF.a).slice(1), 16);
  const b = parseInt(normalizarHex(hacia, "#000000").slice(1), 16);
  const mezcla = (c1, c2) => Math.round(c1 + (c2 - c1) * peso);
  const r = mezcla((a >> 16) & 255, (b >> 16) & 255);
  const g = mezcla((a >> 8) & 255, (b >> 8) & 255);
  const az = mezcla(a & 255, b & 255);
  return `#${((1 << 24) | (r << 16) | (g << 8) | az).toString(16).slice(1)}`;
}

function aplicarPaleta() {
  const interfaz = normalizarInterfaz(S.interfaz);
  const paleta = normalizarPaleta(S.ajustes ? S.ajustes.paleta : "interfaz");
  const cuerpo = document.body;
  cuerpo.dataset.paletaInterfaz = interfaz;
  const estilo = cuerpo.style;
  PALETA_PROPIO.forEach((prop) => estilo.removeProperty(prop));
  if (paleta === "personalizada") {
    const a = normalizarHex(S.ajustes ? S.ajustes.paleta_a : "", PALETA_COLOR_DEF.a);
    const b = normalizarHex(S.ajustes ? S.ajustes.paleta_b : "", PALETA_COLOR_DEF.b);
    cuerpo.dataset.paleta = "personalizada";
    estilo.setProperty("--acento", a);
    estilo.setProperty("--acento-fuerte", paletaMezclarHex(a, "#000000", 0.18));
    estilo.setProperty("--acento-2", b);
    estilo.setProperty("--acento-tinta", paletaMezclarHex(a, "#000000", 0.72));
    estilo.setProperty("--acento-suave", paletaHexRgba(a, 0.16));
    estilo.setProperty("--acento-borde", paletaHexRgba(a, 0.55));
  } else if (paleta === "interfaz") {
    delete cuerpo.dataset.paleta;
  } else {
    cuerpo.dataset.paleta = paleta;
  }
  pintarSelectorPaleta();
}

function pintarSelectorPaleta() {
  const interfaz = normalizarInterfaz(S.interfaz);
  const paleta = normalizarPaleta(S.ajustes ? S.ajustes.paleta : "interfaz");
  document.querySelectorAll('input[name="ajuste-paleta"]').forEach((radio) => {
    radio.checked = radio.value === paleta;
  });
  const a = normalizarHex(S.ajustes ? S.ajustes.paleta_a : "", PALETA_COLOR_DEF.a);
  const b = normalizarHex(S.ajustes ? S.ajustes.paleta_b : "", PALETA_COLOR_DEF.b);
  const campoA = $("paleta-color-a");
  const campoB = $("paleta-color-b");
  if (campoA) campoA.value = a;
  if (campoB) campoB.value = b;
  const actual = $("paleta-actual");
  if (actual) {
    const nombreInterfaz = INTERFACES_INFO[interfaz] ? INTERFACES_INFO[interfaz].nombre.toLowerCase() : interfaz;
    actual.textContent = paleta === "interfaz"
      ? `Color de acento: el propio de ${nombreInterfaz}.`
      : `Color de acento: ${PALETAS_INFO[paleta].nombre.toLowerCase()} sobre ${nombreInterfaz}.`;
  }
  const pista = $("personalizar-interfaz");
  if (pista) {
    const nombreInterfaz = INTERFACES_INFO[interfaz] ? INTERFACES_INFO[interfaz].nombre : interfaz;
    pista.textContent = `Color de acento de ${nombreInterfaz}. Botones, bordes y selección lo usan; si la interfaz lleva degradado, combina Color 1 y Color 2.`;
  }
}

async function guardarPaleta(cambios) {
  const anterior = {
    paleta: S.ajustes.paleta, paleta_a: S.ajustes.paleta_a, paleta_b: S.ajustes.paleta_b,
  };
  S.ajustes = { ...S.ajustes, ...cambios };
  aplicarPaleta();
  if (typeof pistaAjusteGlobal === "function") pistaAjusteGlobal("personalizar-estado", "Guardando.");
  try {
    await enviar("/api/ajustes", {
      paleta: S.ajustes.paleta,
      paleta_a: S.ajustes.paleta_a,
      paleta_b: S.ajustes.paleta_b,
    });
    if (typeof pistaAjusteGlobal === "function") pistaAjusteGlobal("personalizar-estado", "Guardado");
  } catch (e) {
    S.ajustes = { ...S.ajustes, ...anterior };
    aplicarPaleta();
    if (typeof pistaAjusteGlobal === "function") pistaAjusteGlobal("personalizar-estado", "No se pudo guardar", true);
    aviso(String((e && e.message) || e), true);
  }
}

function programarGuardadoColor() {
  const campoA = $("paleta-color-a");
  const campoB = $("paleta-color-b");
  const a = normalizarHex(campoA ? campoA.value : "", PALETA_COLOR_DEF.a);
  const b = normalizarHex(campoB ? campoB.value : "", PALETA_COLOR_DEF.b);
  S.ajustes = { ...S.ajustes, paleta: "personalizada", paleta_a: a, paleta_b: b };
  aplicarPaleta();
  clearTimeout(PALETA_ARRANQUE.temporizador);
  PALETA_ARRANQUE.temporizador = setTimeout(() => {
    guardarPaleta({ paleta: "personalizada", paleta_a: a, paleta_b: b });
  }, 250);
}

function personalizarAbierto() {
  const modal = $("modal-personalizar");
  return Boolean(modal && !modal.hidden);
}

function abrirPersonalizar() {
  const modal = $("modal-personalizar");
  if (!modal || !modal.hidden) return;
  if (typeof cerrarPaleta === "function" && PA.abierto) cerrarPaleta(false);
  if (typeof cerrarDescargas === "function" && DL.abierto) cerrarDescargas(false);
  if (typeof cerrarAtajos === "function" && AT.abierto) cerrarAtajos(false);
  const activo = document.activeElement;
  PALETA_ARRANQUE.retorno = activo instanceof HTMLElement && activo !== document.body ? activo : null;
  pintarSelectorPaleta();
  modal.hidden = false;
  const marcado = modal.querySelector('input[name="ajuste-paleta"]:checked');
  const destino = marcado instanceof HTMLElement ? marcado : $("personalizar-cerrar");
  if (destino) destino.focus({ preventScroll: true });
}

function cerrarPersonalizar(devolverFoco = true) {
  const modal = $("modal-personalizar");
  if (!modal || modal.hidden) return;
  modal.hidden = true;
  const retorno = PALETA_ARRANQUE.retorno;
  PALETA_ARRANQUE.retorno = null;
  if (!devolverFoco) return;
  const valido = retorno instanceof HTMLElement && retorno !== document.body
    && document.contains(retorno) && retorno.getClientRects().length > 0;
  const destino = valido ? retorno : $("abrir-personalizar");
  if (destino) destino.focus({ preventScroll: true });
}

function personalizarEnfocables() {
  const caja = document.querySelector("#modal-personalizar .personalizar-caja");
  if (!caja) return [];
  return Array.from(caja.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
  )).filter((el) => !el.disabled && !el.hidden && el.getClientRects().length > 0);
}

function trampaFocoPersonalizar(evento) {
  if (!personalizarAbierto()) return false;
  if (evento.key === "Escape") {
    evento.preventDefault();
    cerrarPersonalizar(true);
    return true;
  }
  if (evento.key !== "Tab") return false;
  const lista = personalizarEnfocables();
  if (!lista.length) return true;
  const primero = lista[0];
  const ultimo = lista[lista.length - 1];
  const activo = document.activeElement;
  if (evento.shiftKey && (activo === primero || !lista.includes(activo))) {
    evento.preventDefault();
    ultimo.focus({ preventScroll: true });
  } else if (!evento.shiftKey && (activo === ultimo || !lista.includes(activo))) {
    evento.preventDefault();
    primero.focus({ preventScroll: true });
  }
  return true;
}

function conectarPaletas() {
  const abrir = $("abrir-personalizar");
  if (abrir) abrir.addEventListener("click", abrirPersonalizar);
  const cerrar = $("personalizar-cerrar");
  if (cerrar) cerrar.addEventListener("click", () => cerrarPersonalizar(true));
  const modal = $("modal-personalizar");
  if (!modal) return;
  modal.addEventListener("click", (e) => {
    if (e.target === modal) cerrarPersonalizar(true);
  });
  modal.addEventListener("change", (e) => {
    const campo = e.target;
    if (!(campo instanceof HTMLInputElement)) return;
    if (campo.name === "ajuste-paleta") {
      const paleta = normalizarPaleta(campo.value);
      if (paleta === "personalizada") {
        const campoA = $("paleta-color-a");
        const campoB = $("paleta-color-b");
        guardarPaleta({
          paleta,
          paleta_a: normalizarHex(campoA ? campoA.value : "", PALETA_COLOR_DEF.a),
          paleta_b: normalizarHex(campoB ? campoB.value : "", PALETA_COLOR_DEF.b),
        });
      } else {
        guardarPaleta({ paleta });
      }
      return;
    }
    if (campo.id === "paleta-color-a" || campo.id === "paleta-color-b") {
      programarGuardadoColor();
    }
  });
}
