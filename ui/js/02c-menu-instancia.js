// Vespera - menu contextual por instancia (clic derecho, Shift+F10 o tecla Menu).
const CM = {
  abierto: false,
  instancia: null,
  retorno: null,
  clave: "",
  abiertoEn: 0,
};

function menuInstanciaItems() {
  const menu = $("menu-instancia");
  if (!menu) return [];
  return Array.from(menu.querySelectorAll("[role='menuitem']"));
}

function tarjetaInstanciaPorClave(clave) {
  const nodos = document.querySelectorAll(".item-instancia[data-id]");
  return Array.from(nodos).find((n) => n.dataset.id === clave) || null;
}

function cerrarMenuInstancia(devolverFoco = false) {
  const menu = $("menu-instancia");
  if (!CM.abierto && (!menu || menu.hidden)) return;
  CM.abierto = false;
  const retorno = CM.retorno;
  const clave = CM.instancia;
  CM.retorno = null;
  if (menu) {
    menu.hidden = true;
    menu.textContent = "";
  }
  if (!devolverFoco) return;
  const tarjeta = clave ? tarjetaInstanciaPorClave(clave) : null;
  const destino = (retorno instanceof HTMLElement && document.contains(retorno))
    ? retorno
    : (tarjeta && tarjeta.querySelector(".item-instancia-principal")) || null;
  if (destino) destino.focus({ preventScroll: true });
}

function trampaFocoMenuInstancia(evento) {
  const items = menuInstanciaItems();
  if (evento.key === "Escape") {
    evento.preventDefault();
    cerrarMenuInstancia(true);
    return true;
  }
  if (evento.key === "Tab") {
    evento.preventDefault();
    cerrarMenuInstancia(true);
    return true;
  }
  if (!items.length) return true;
  const activo = items.indexOf(document.activeElement);
  let destino = -1;
  if (evento.key === "ArrowDown") destino = activo < 0 ? 0 : (activo + 1) % items.length;
  else if (evento.key === "ArrowUp") destino = activo < 0 ? items.length - 1 : (activo - 1 + items.length) % items.length;
  else if (evento.key === "Home") destino = 0;
  else if (evento.key === "End") destino = items.length - 1;
  if (destino >= 0) {
    evento.preventDefault();
    items[destino].focus({ preventScroll: true });
  }
  return true;
}

function colocarMenuInstancia(menu, x, y) {
  const margen = 8;
  menu.style.left = "0px";
  menu.style.top = "0px";
  const caja = menu.getBoundingClientRect();
  const ancho = caja.width || 220;
  const alto = caja.height || 260;
  const vw = window.innerWidth || 1024;
  const vh = window.innerHeight || 720;
  let izquierda = Number.isFinite(x) ? x : margen;
  let arriba = Number.isFinite(y) ? y : margen;
  if (izquierda + ancho > vw - margen) izquierda = Math.max(margen, vw - ancho - margen);
  if (arriba + alto > vh - margen) arriba = Math.max(margen, arriba - alto);
  if (izquierda < margen) izquierda = margen;
  if (arriba < margen) arriba = margen;
  menu.style.left = `${Math.round(izquierda)}px`;
  menu.style.top = `${Math.round(arriba)}px`;
}

function ejecutarAccionInstancia(accion, id) {
  const clave = claveInstanciaSegura(id) === id ? id : claveInstanciaSegura(id);
  const inst = (S.instancias || []).find((i) => claveInstanciaSegura(i.id) === clave || i.id === id);
  if (!inst) return;
  const idReal = inst.id;
  const esActiva = () => Boolean(S.activa && S.activa.id === idReal);
  const asegurarActiva = async () => {
    if (!esActiva()) await seleccionar(idReal);
    // Otra selección concurrente pudo cambiar la activa durante el await.
    return esActiva();
  };
  const ejecutar = async () => {
    try {
      if (accion === "jugar") {
        if (!(await asegurarActiva())) return;
        await jugar();
      } else if (accion === "carpeta") {
        await enviar("/api/abrir", { instancia: idReal, que: "juego" });
      } else if (accion === "favorita") {
        alternarFavoritaInstancia(clave);
        pintarRail();
        const tarjeta = tarjetaInstanciaPorClave(clave);
        const foco = tarjeta && (tarjeta.querySelector(".item-instancia-principal") || tarjeta.querySelector(".item-fav"));
        if (foco) foco.focus({ preventScroll: true });
      } else if (accion === "ajustes") {
        if (!(await asegurarActiva())) return;
        mostrarDrawer("ajustes");
        mostrarSeccionAjustes("instancia", true);
      } else if (accion === "duplicar") {
        if (!(await asegurarActiva())) return;
        await duplicarInstancia();
      } else if (accion === "exportar") {
        if (!(await asegurarActiva())) return;
        await exportarMrpack();
      } else if (accion === "eliminar") {
        if (!(await asegurarActiva())) return;
        await borrarInstancia();
      }
    } catch (e) {
      aviso(String(e.message), true);
    }
  };
  ejecutar();
}

function abrirMenuInstancia(id, x, y, origen) {
  const clave = claveInstanciaSegura(id);
  const inst = (S.instancias || []).find((i) => claveInstanciaSegura(i.id) === clave);
  const menu = $("menu-instancia");
  if (!inst || !menu) return;
  if (CM.abierto && CM.clave === clave && Date.now() - CM.abiertoEn < 150) return;
  cerrarMenuInstancia(false);
  const favorita = esFavoritaInstancia(clave);
  CM.abierto = true;
  CM.instancia = clave;
  CM.clave = clave;
  CM.abiertoEn = Date.now();
  CM.retorno = origen instanceof HTMLElement ? origen : (document.activeElement instanceof HTMLElement ? document.activeElement : null);
  menu.textContent = "";
  menu.dataset.instancia = clave;
  const agregar = (accion, texto, peligro = false) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `menu-item${peligro ? " menu-item-peligro" : ""}`;
    b.setAttribute("role", "menuitem");
    b.dataset.accion = accion;
    b.textContent = texto;
    b.addEventListener("click", () => {
      cerrarMenuInstancia(true);
      ejecutarAccionInstancia(accion, clave);
    });
    menu.appendChild(b);
  };
  const separar = () => {
    const sep = document.createElement("div");
    sep.className = "menu-sep";
    sep.setAttribute("role", "separator");
    menu.appendChild(sep);
  };
  agregar("jugar", "Jugar");
  agregar("carpeta", "Abrir carpeta");
  agregar("favorita", favorita ? "Quitar de favoritas" : "Marcar como favorita");
  agregar("ajustes", "Ajustes de la instancia");
  separar();
  agregar("duplicar", "Duplicar instancia");
  agregar("exportar", "Exportar .mrpack");
  separar();
  agregar("eliminar", "Eliminar instancia", true);
  menu.hidden = false;
  colocarMenuInstancia(menu, x, y);
  const primero = menu.querySelector("[role='menuitem']");
  if (primero) primero.focus({ preventScroll: true });
}

function conectarMenuInstancias() {
  const menu = $("menu-instancia");
  if (!menu) return;
  document.addEventListener("pointerdown", (e) => {
    if (!CM.abierto) return;
    if (e.target instanceof Node && menu.contains(e.target)) return;
    cerrarMenuInstancia(false);
  });
  window.addEventListener("resize", () => { if (CM.abierto) cerrarMenuInstancia(false); });
  window.addEventListener("blur", () => { if (CM.abierto) cerrarMenuInstancia(false); });
}

// Para las capturas visuales: cerrar el menu contextual sin dejar estado.
function reiniciarMenuInstancias() {
  cerrarMenuInstancia(false);
  CM.abiertoEn = 0;
}
