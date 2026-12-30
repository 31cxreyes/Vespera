// Vespera - interfaces visuales intercambiables.

const INTERFACES_INFO = Object.freeze({
  vespera: { nombre: "Vespera" },
  aurora: { nombre: "Aurora" },
  estacion: { nombre: "Estación" },
  nocturna: { nombre: "Nocturna" },
});

function normalizarInterfaz(valor) {
  return Object.prototype.hasOwnProperty.call(INTERFACES_INFO, valor) ? valor : "vespera";
}

function aplicarInterfaz(nombre) {
  const interfaz = normalizarInterfaz(nombre);
  S.interfaz = interfaz;
  S.ajustes = { ...S.ajustes, interfaz };
  document.body.dataset.interfaz = interfaz;
  if (typeof aplicarPaleta === "function") aplicarPaleta();
  document.querySelectorAll('input[name="ajuste-interfaz"]').forEach((radio) => {
    radio.checked = radio.value === interfaz;
  });
  mostrarAccesoActivo();
  return interfaz;
}

function mostrarAccesoActivo() {
  const activo = document.querySelector("#sb .sb-item.activo");
  if (activo && typeof activo.scrollIntoView === "function") {
    activo.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
}

function programarGuardadoInterfaz(nombre) {
  const elegida = normalizarInterfaz(nombre);
  if (AUTO_AJUSTES.confirmado.interfaz === undefined) {
    AUTO_AJUSTES.confirmado.interfaz = normalizarInterfaz(S.ajustes.interfaz);
  }
  aplicarInterfaz(elegida);
  pistaAjusteGlobal("ajuste-interfaz-estado", "Guardando…");
  clearTimeout(AUTO_AJUSTES.esperas.interfaz);
  AUTO_AJUSTES.esperas.interfaz = setTimeout(() => guardarInterfaz(elegida), 180);
}

async function guardarInterfaz(nombre) {
  clearTimeout(AUTO_AJUSTES.esperas.interfaz);
  const elegida = normalizarInterfaz(nombre);
  const token = (AUTO_AJUSTES.tokens.interfaz || 0) + 1;
  AUTO_AJUSTES.tokens.interfaz = token;
  try {
    const d = await enviar("/api/ajustes", { interfaz: elegida });
    if (AUTO_AJUSTES.tokens.interfaz !== token) return;
    const respuesta = d && d.ajustes && typeof d.ajustes === "object" ? d.ajustes : {};
    const confirmado = normalizarInterfaz(respuesta.interfaz !== undefined ? respuesta.interfaz : elegida);
    AUTO_AJUSTES.confirmado.interfaz = confirmado;
    S.ajustes = { ...S.ajustes, ...respuesta, interfaz: confirmado };
    aplicarInterfaz(confirmado);
    pistaAjusteGlobal("ajuste-interfaz-estado", "Guardado", false, 2600);
  } catch (e) {
    if (AUTO_AJUSTES.tokens.interfaz !== token) return;
    const anterior = AUTO_AJUSTES.confirmado.interfaz !== undefined
      ? normalizarInterfaz(AUTO_AJUSTES.confirmado.interfaz)
      : normalizarInterfaz(S.ajustes.interfaz);
    S.ajustes = { ...S.ajustes, interfaz: anterior };
    aplicarInterfaz(anterior);
    pistaAjusteGlobal("ajuste-interfaz-estado", "No se pudo guardar", true);
    aviso(String(e.message), true);
  }
}

function conectarSelectorInterfaz() {
  const caja = document.querySelector(".interfaz-opciones");
  if (!caja) return;
  caja.addEventListener("change", (e) => {
    const radio = e.target instanceof HTMLInputElement && e.target.name === "ajuste-interfaz" ? e.target : null;
    if (radio) programarGuardadoInterfaz(radio.value);
  });
}
