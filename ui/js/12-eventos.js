// Vespera - conexion de eventos de la interfaz.
// ------------------------------------------------------------------ eventos
function conectarEventos() {
  $("jugar").addEventListener("click", jugarMenu);

  const cajaJugar = $("jugar-caja");
  cajaJugar.addEventListener("pointerenter", (e) => {
    if (e.pointerType === "mouse") abrirMenuJugar();
  });
  cajaJugar.addEventListener("pointermove", (e) => {
    if (e.pointerType === "mouse") cancelarCierreMenuJugar();
  });
  cajaJugar.addEventListener("pointerleave", (e) => {
    if (e.pointerType === "mouse") programarCierreMenuJugar();
  });
  cajaJugar.addEventListener("pointerdown", (e) => {
    if (e.pointerType !== "mouse" && e.target.closest("#jugar-flecha")) abrirMenuJugar();
  });
  $("jugar-flecha").addEventListener("click", (e) => {
    e.stopPropagation();
    if (cajaJugar.classList.contains("abierto")) cerrarMenuJugar();
    else abrirMenuJugar();
  });
  cajaJugar.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && cajaJugar.classList.contains("abierto")) {
      cerrarMenuJugar();
      $("jugar-flecha").focus();
    }
  });
  document.addEventListener("pointerdown", (e) => {
    if (!(e.target instanceof Element) || !e.target.closest("#jugar-caja")) {
      cerrarMenuJugar();
    }
  });

  document.querySelectorAll(".sb-item[data-vista]").forEach((b) => {
    b.addEventListener("click", () => alternarDrawer(b.dataset.vista));
  });

  $("nueva").addEventListener("click", () => abrirWizard("nueva"));
  if ($("nueva-inicio")) $("nueva-inicio").addEventListener("click", () => abrirWizard("nueva"));
  $("buscar").addEventListener("input", (e) => {
    S.filtro = e.target.value;
    pintarRail();
  });
  conectarPreferenciasInstancias();

  $("mundo-importar").addEventListener("click", () => $("archivo-mundo").click());
  $("archivo-mundo").addEventListener("change", async (e) => {
    const archivo = e.target.files && e.target.files[0];
    if (!archivo || !S.activa) return;
    try {
      aviso("importando mundo…");
      const r = await fetch(
        `/api/mundos/subir?instancia=${encodeURIComponent(S.activa.id)}`,
        { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
      );
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
      aviso(`mundo importado: ${(d.mundo || {}).nombre || "listo"}`);
      await cargarMundos();
    } catch (err) {
      aviso(String(err.message).toUpperCase(), true);
    } finally {
      e.target.value = "";
    }
  });

  $("mundo-nuevo").addEventListener("click", async () => {
    if (!S.activa) return;
    try {
      aviso("crea el mundo en el juego y aparecerá aquí");
      cerrarDrawer();
      await jugarMenu();
    } catch (e) { aviso(String(e.message), true); }
  });

  $("servidor-nuevo").addEventListener("click", () => $("form-servidor").classList.toggle("oculto"));
  $("form-servidor").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!S.activa) return;
    try {
      await enviar("/api/servidores/agregar", {
        instancia: S.activa.id,
        nombre: $("servidor-nombre").value,
        ip: $("servidor-ip").value,
      });
      $("servidor-nombre").value = "";
      $("servidor-ip").value = "";
      $("form-servidor").classList.add("oculto");
      await cargarServidores();
    } catch (err) { aviso(String(err.message), true); }
  });

  if ($("form-mods")) $("form-mods").addEventListener("submit", buscarMods);
  if (typeof conectarDetalleMods === "function") conectarDetalleMods();
  if ($("mods-actualizaciones")) $("mods-actualizaciones").addEventListener("click", cargarActualizacionesMods);
  if ($("mods-actualizar-todo")) $("mods-actualizar-todo").addEventListener("click", actualizarTodosMods);
  $("mods-carpeta").addEventListener("click", async () => {
    if (!S.activa) return;
    try {
      await enviar("/api/abrir", { instancia: S.activa.id, que: "mods" });
    } catch (e) { aviso(String(e.message), true); }
  });

  $("log-refrescar").addEventListener("click", () => cargarLog());
  $("log-fuente").addEventListener("change", () => cargarLog());
  $("log-filtro").addEventListener("input", pintarLog);
  $("log-auto").addEventListener("change", arrancarRelojLog);

  $("ajuste-modo-interfaz").addEventListener("change", () => guardarModoInterfaz());
  $("ajuste-cristal").addEventListener("change", programarGuardadoCristal);
  conectarAjustesSecciones();
  conectarSelectorInterfaz();
  conectarPaletas();
  $("shader-importar").addEventListener("click", () => $("archivo-shader").click());
  if ($("recursos-refrescar")) $("recursos-refrescar").addEventListener("click", cargarRecursos);
  if ($("telefono-crear")) $("telefono-crear").addEventListener("click", crearTelefono);
  if ($("telefono-copiar")) $("telefono-copiar").addEventListener("click", copiarEnlaceTelefono);
  if ($("telefono-nombre")) {
    $("telefono-nombre").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        crearTelefono();
      }
    });
  }
  if ($("form-recursos-buscar")) $("form-recursos-buscar").addEventListener("submit", buscarRecursos);
  if ($("shaders-usar")) $("shaders-usar").addEventListener("click", usarPackShaders);
  if ($("form-shaders-buscar")) $("form-shaders-buscar").addEventListener("submit", buscarShaders);
  $("archivo-shader").addEventListener("change", async (e) => {
    const archivo = e.target.files && e.target.files[0];
    if (!archivo || !S.activa) return;
    const boton = $("shader-importar");
    boton.disabled = true;
    boton.textContent = "Importando…";
    try {
      aviso("importando shader…");
      const r = await fetch(
        `/api/shaders/importar?instancia=${encodeURIComponent(S.activa.id)}&nombre=${encodeURIComponent(archivo.name)}`,
        { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
      );
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
      const estado = { ...S.activa, shaders: Boolean(d.activado) };
      S.activa = estado;
      S.instancias = S.instancias.map((i) => (i.id === estado.id ? estado : i));
      $("ajuste-shaders").checked = Boolean(d.activado);
      $("shaders-estado").textContent = d.activado ? "activados" : "apagados";
      $("shaders-pista").textContent = d.pack ? `shader activo · ${d.pack}` : "shader importado";
      aviso(`shader importado: ${d.pack || archivo.name}`);
      if (typeof mirarShadersPista === "function") await mirarShadersPista();
    } catch (err) {
      aviso(String(err.message).toUpperCase(), true);
    } finally {
      boton.disabled = false;
      boton.textContent = "Importar shader (.zip)";
      e.target.value = "";
    }
  });
  $("reabrir-asistente").addEventListener("click", () => {
    cerrarDrawer();
    abrirWizard("primera");
  });
  $("probar-usuario-nuevo").addEventListener("click", async () => {
    try {
      const d = await enviar("/api/ajustes", { configurado: false });
      S.ajustes = d.ajustes || S.ajustes;
      S.configurado = false;
      cerrarDrawer();
      abrirWizard("primera");
    } catch (e) { aviso(String(e.message), true); }
  });

  $("fondo-elegir").addEventListener("click", elegirFondo);
  $("fondo-quitar").addEventListener("click", quitarFondo);
  $("fondo-oscuro-mando").addEventListener("input", (e) => {
    aplicarOscuridadFondo(e.target.value);
    clearTimeout(esperaOscuridad);
    esperaOscuridad = setTimeout(guardarOscuridadFondo, 350);
  });
  $("fondo-oscuro-mando").addEventListener("change", guardarOscuridadFondo);

  $("ajuste-ram").addEventListener("input", (e) => {
    $("ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
    actualizarBotonRam();
  });
  if ($("ram-usar")) $("ram-usar").addEventListener("click", usarRamRecomendada);
  $("ajuste-guardar").addEventListener("click", guardarAjustes);
  $("ajuste-borrar").addEventListener("click", borrarInstancia);
  if ($("ajuste-respaldo")) $("ajuste-respaldo").addEventListener("click", respaldarInstancia);
  if ($("jvm-usar")) $("jvm-usar").addEventListener("click", usarPresetJvm);
  if ($("ajuste-duplicar")) $("ajuste-duplicar").addEventListener("click", duplicarInstancia);
  if ($("ajuste-exportar")) $("ajuste-exportar").addEventListener("click", () => exportarInstancia());
  if ($("ajuste-exportar-mrpack")) $("ajuste-exportar-mrpack").addEventListener("click", exportarMrpack);
  if ($("crash-log")) $("crash-log").addEventListener("click", () => mostrarDrawer("registro"));
  if ($("hero-crear")) $("hero-crear").addEventListener("click", () => abrirWizard("primera"));
  if ($("hero-importar")) $("hero-importar").addEventListener("click", () => {
    mostrarDrawer("instancias");
    mostrarTabInstancias("mis");
    if ($("pack-importar")) $("pack-importar").focus();
  });
  if ($("instancias-tabs")) {
    $("instancias-tabs").addEventListener("click", (e) => {
      const boton = e.target instanceof Element ? e.target.closest("[data-itab]") : null;
      if (boton) mostrarTabInstancias(boton.dataset.itab);
    });
    $("instancias-tabs").addEventListener("keydown", (e) => {
      const tabs = Array.from(document.querySelectorAll("#instancias-tabs [data-itab]"));
      const actual = tabs.findIndex((b) => b.dataset.itab === S.instanciasTab);
      if (actual < 0) return;
      let destino = -1;
      if (e.key === "ArrowRight") destino = (actual + 1) % tabs.length;
      else if (e.key === "ArrowLeft") destino = (actual - 1 + tabs.length) % tabs.length;
      else if (e.key === "Home") destino = 0;
      else if (e.key === "End") destino = tabs.length - 1;
      if (destino < 0) return;
      e.preventDefault();
      mostrarTabInstancias(tabs[destino].dataset.itab, true);
    });
  }
  if ($("mods-crear")) $("mods-crear").addEventListener("click", () => abrirWizard("nueva"));
  if ($("pack-importar")) $("pack-importar").addEventListener("click", () => $("archivo-pack").click());
  if ($("archivo-pack")) $("archivo-pack").addEventListener("change", importarPack);
  if ($("form-pack-buscar")) $("form-pack-buscar").addEventListener("submit", buscarPacksCatalogo);
  if ($("pack-confirmar")) $("pack-confirmar").addEventListener("click", confirmarPackZip);
  if ($("pack-mc")) $("pack-mc").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); confirmarPackZip(); }
  });
  if ($("cf-guardar")) $("cf-guardar").addEventListener("click", guardarClaveCurseForge);
  if ($("cf-borrar")) $("cf-borrar").addEventListener("click", quitarClaveCurseForge);
  $("ajuste-shaders").addEventListener("change", alternarShaders);
  $("ajuste-gpu").addEventListener("change", guardarGpu);
  $("gpu-detectar").addEventListener("click", () => cargarGpu(true));
  $("ajuste-version-buscar").addEventListener("click", validarVersionAjuste);
  $("ajuste-cargador").addEventListener("click", reinstalarCargador);

  $("cuenta-entrar").addEventListener("click", alternarCuenta);
  $("wz-cuenta-entrar").addEventListener("click", alternarCuenta);
  $("cuenta-modo").addEventListener("change", (e) => cambiarCuentaModo(e.target.value));
  $("wz-cuenta-modo").addEventListener("change", (e) => cambiarCuentaModo(e.target.value));

  const nombreJugador = $("jugador-nombre");
  nombreJugador.addEventListener("input", () => pintarAvatarJugador(nombreJugador.value));
  nombreJugador.addEventListener("change", async () => {
    try {
      const d = await enviar("/api/ajustes", { jugador: nombreJugador.value });
      S.ajustes = d.ajustes;
      nombreJugador.value = d.ajustes.jugador;
      pintarAvatarJugador(d.ajustes.jugador);
    } catch (e) { aviso(String(e.message), true); }
  });

  // asistente
  $("wizard-atras").addEventListener("click", wzAtras);
  $("wizard-siguiente").addEventListener("click", wzSiguiente);
  if ($("wizard-solo-crear")) $("wizard-solo-crear").addEventListener("click", () => finalizarWizard(false));
  $("wizard-cerrar").addEventListener("click", wzCancelar);
  document.querySelectorAll("#wz-modos .wz-opcion").forEach((b) => {
    b.addEventListener("click", () => {
      if (W.ocupado) return;
      W.d.modo = b.dataset.wmodo === "experto" ? "experto" : "guiado";
      document.querySelectorAll("#wz-modos .wz-opcion").forEach((x) => {
        const activo = x === b;
        x.classList.toggle("elegida", activo);
        x.setAttribute("aria-pressed", activo ? "true" : "false");
      });
      $("wizard").classList.toggle("modo-experto", W.d.modo === "experto");
    });
  });
  $("wz-jugador").addEventListener("input", wzActualizarPie);
  $("wz-nombre").addEventListener("input", wzActualizarPie);
  $("wz-ram").addEventListener("input", (e) => {
    $("wz-ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
    W.ramTocada = true;
  });
  let esperaVersiones;
  $("wz-version-buscar").addEventListener("input", () => {
    clearTimeout(esperaVersiones);
    esperaVersiones = setTimeout(cargarVersiones, 250);
  });
  $("wz-version-tipo").addEventListener("click", () => {
    S.tipo = S.tipo === "release" ? "snapshot" : "release";
    $("wz-version-tipo").textContent = S.tipo === "release" ? "Solo estables" : "Con snapshots";
    cargarVersiones();
  });
  document.querySelectorAll("#wz-java-botones button").forEach((b) => {
    b.addEventListener("click", () => bajarJavaWizard(Number(b.dataset.java)));
  });
  $("wz-java-refrescar").addEventListener("click", () => {
    W.javaListo = false;
    refrescarJavaWizard();
  });

  document.querySelectorAll("[data-accion]").forEach((b) => {
    b.addEventListener("click", async () => {
      const que = b.dataset.accion;
      if (que === "ver-mundos") { mostrarDrawer("mundos"); return; }
      if (que === "ver-ajustes") { mostrarDrawer("ajustes"); return; }
      if (!S.activa) return;
      try {
        if (que === "abrir-juego") await enviar("/api/abrir", { instancia: S.activa.id, que: "juego" });
        if (que === "abrir-mundos") await enviar("/api/abrir", { instancia: S.activa.id, que: "mundos" });
      } catch (e) { aviso(String(e.message), true); }
    });
  });

  conectarMusica();
  if (typeof conectarServidorLocal === "function") conectarServidorLocal();
  if (typeof conectarActualizador === "function") conectarActualizador();
  if (typeof conectarMenuInstancias === "function") conectarMenuInstancias();
  if (typeof conectarDescargas === "function") conectarDescargas();
  if (typeof conectarPaleta === "function") conectarPaleta();
  if (typeof conectarAtajos === "function") conectarAtajos();
  if (typeof conectarBarraNuevaVersion === "function") conectarBarraNuevaVersion();

  document.addEventListener("keydown", (e) => {
    if (MD.abierto) return;
    if (W.abierto) wzTrampaFoco(e);
    const enCampo = e.target instanceof Element
      && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
    const meta = e.ctrlKey || e.metaKey;
    if (meta && !e.altKey && !e.shiftKey && (e.key === "k" || e.key === "K") && !W.abierto) {
      e.preventDefault();
      if (PA.abierto) cerrarPaleta(true);
      else abrirPaleta();
      return;
    }
    if (e.key === "?" && !enCampo && !meta && !W.abierto && !PA.abierto) {
      e.preventDefault();
      if (AT.abierto) cerrarAtajos(true);
      else abrirAtajos();
      return;
    }
    if (trampaFocoPaleta(e)) return;
    if (trampaFocoDescargas(e)) return;
    if (trampaFocoAtajos(e)) return;
    if (CM.abierto && trampaFocoMenuInstancia(e)) return;
    if (trampaFocoPersonalizar(e)) return;
    if (e.key === "Escape") {
      if ($("jugar-caja").classList.contains("abierto")) cerrarMenuJugar();
      else if (W.abierto) wzCancelar();
      else if (S.drawer) cerrarDrawer();
      return;
    }
    if (enCampo) return;
    if (PA.abierto || AT.abierto || DL.abierto || personalizarAbierto()
      || ($("modal-descargas") && !$("modal-descargas").hidden)) return;
    if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)
        && !W.abierto && !S.drawer && !$("jugar").disabled) {
      e.preventDefault();
      jugarMenu();
    }
  });
}
