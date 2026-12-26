/* Fragua · interfaz (JS sin dependencias) */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n, d = 0) => (n == null || isNaN(n) ? "—" : Number(n).toLocaleString("es-ES", { maximumFractionDigits: d, minimumFractionDigits: 0 }));
const COLOR_ELEM = { fuego: "var(--fuego)", agua: "var(--agua)", tierra: "var(--tierra)", aire: "var(--aire)" };
const ICONO_ELEM = { fuego: "🔥", agua: "💧", tierra: "🪨", aire: "🌪" };

const S = {
  meta: null,
  pet: {
    clase: "yopuka", nivel: 200, elementos: ["fuego", "tierra", "aire"], rol: "dano", estilo: "melee",
    prioridad: "equilibrado", modo: "pve", opti: false, blancos: false, nivel_pergamino: 3, arquetipo: "auto",
    minimos: { pa: 11, pm: 5 }, maximos: {}, permitir_reliquia: true, permitir_epico: true, excluir: [], fijar: {},
    incluir_ocultos: false, puntos_extra: 0, uso_espalda: null, uso_berserker: null, uso_indirecto: null, ind_auto: true, tiempo_max: null,
    combate_corto: null, excluir_sublis: [], res_auto: true, perfil_clase: true,
  },
  res: null,          // último resultado mostrado
  modificado: false,
  notas: "",          // notas del build mostrado
  guardado: null,     // nombre con el que está guardado (null = sin guardar)
  comparar: [],
};

// ---------------------------------------------------------------- utilidades
async function api(ruta, cuerpo, metodo) {
  const r = await fetch(ruta, {
    method: metodo || (cuerpo ? "POST" : "GET"),
    headers: cuerpo ? { "Content-Type": "application/json" } : {},
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || d.detail || `Error ${r.status}`);
  return d;
}
function toast(t, ms = 2600) {
  const e = $("#toast"); e.textContent = t; e.classList.add("ver");
  clearTimeout(toast._t); toast._t = setTimeout(() => e.classList.remove("ver"), ms);
}
function guardarLocal() { try { localStorage.setItem("fragua.pet", JSON.stringify(S.pet)); } catch (_) { /* sin almacenamiento */ } }
function leerLocal() { try { return JSON.parse(localStorage.getItem("fragua.pet") || "null"); } catch (_) { return null; } }
const b64 = {
  enc: (o) => btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""),
  dec: (s) => JSON.parse(decodeURIComponent(escape(atob(s.replace(/-/g, "+").replace(/_/g, "/"))))),
};
function dialogo(titulo, html, onOk) {
  $("#dlgTitulo").textContent = titulo; $("#dlgCuerpo").innerHTML = html;
  const d = $("#dlg");
  d.onclose = () => { if (d.returnValue === "ok" && onOk) onOk(d); };
  d.showModal();
}
const rc = (r) => `var(--r${r})`;
function icono(gfx, nombre, rareza, cls = "") {
  const letra = esc((nombre || "?")[0]);
  return `<span class="icono ${cls}" style="--rc:${rc(rareza)}"><img loading="lazy" src="/icono/${gfx}.png" alt="" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'letra',textContent:'${letra}'}))"></span>`;
}

// ---------------------------------------------------------------- controles
function segmentado(id, opciones, valor, alCambiar) {
  const el = $(id);
  el.innerHTML = Object.entries(opciones).map(([k, v]) => `<button data-v="${k}" class="${String(k) === String(valor) ? "activo" : ""}">${esc(v)}</button>`).join("");
  el.onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    $$("button", el).forEach((x) => x.classList.toggle("activo", x === b));
    alCambiar(b.dataset.v);
  };
}

// Lo que se ajustó pensando en otra clase (a mano o al abrir un build guardado) no vale para la nueva
function reiniciarAvanzados() {
  const p = S.pet, auto = { arquetipo: "auto", uso_espalda: null, uso_berserker: null, uso_indirecto: null, combate_corto: null };
  const habia = Object.keys(auto).some((k) => p[k] !== auto[k]) || p.excluir_sublis.length > 0 || Object.keys(p.maximos).length > 0;
  Object.assign(p, auto, { excluir_sublis: [], maximos: {} });
  return habia;
}
function pintarControles() {
  const m = S.meta, p = S.pet;
  $("#selClase").innerHTML = m.clases.map((c) => `<option value="${c.clave}" ${c.clave === p.clase ? "selected" : ""}>${esc(c.nombre)}</option>`).join("");
  $("#selClase").onchange = (e) => {
    p.clase = e.target.value;
    p.elementos = [...claseActual().elementos];
    const perfil = p.perfil_clase ? claseActual().perfil : null, sug = [];
    if (reiniciarAvanzados()) sug.push("ajustes avanzados en automático");
    if (perfil && perfil.estilo && perfil.estilo !== p.estilo) { p.estilo = perfil.estilo; pintarEstilo(); sug.push(`estilo ${S.meta.estilos[p.estilo].toLowerCase()}`); }
    if (perfil && perfil.pw_min && !p.minimos.pw) { p.minimos.pw = perfil.pw_min; pintarMinimos(); sug.push(`mínimo de ${perfil.pw_min} PW`); }
    if (sug.length) toast(`Sugerido para ${claseActual().nombre}: ${sug.join(", ")}`);
    pintarControles(); pintarElementos(); guardarLocal();
  };
  pintarClase(); pintarElementos();
  segmentado("#segRol", m.roles, p.rol, (v) => { p.rol = v; pintarUsos(); guardarLocal(); });
  pintarEstilo();
  $("#chkPerfil").checked = p.perfil_clase; $("#chkPerfil").onchange = (e) => { p.perfil_clase = e.target.checked; pintarClase(); pintarElementos(); guardarLocal(); };
  segmentado("#segPrioridad", m.prioridades, p.prioridad, (v) => { p.prioridad = v; ayudaPrioridad(); guardarLocal(); });
  segmentado("#segModo", m.modos, p.modo, (v) => { p.modo = v; pintarUsos(); guardarLocal(); });
  const valCombate = p.combate_corto === true ? "corto" : p.combate_corto === false ? "largo" : "auto";
  segmentado("#segCombate", { auto: "Automático", corto: "Cortos", largo: "Largos" }, valCombate, (v) => {
    p.combate_corto = v === "corto" ? true : v === "largo" ? false : null; ayudaCombate(); guardarLocal();
  });
  ayudaCombate();
  $("#listaSublis").innerHTML = (m.sublimaciones || []).map((n) => `<option value="${esc(n)}">`).join("");
  $("#btnVeto").onclick = () => { const v = $("#txtVeto").value.trim(); if (v && !p.excluir_sublis.includes(v)) p.excluir_sublis.push(v); $("#txtVeto").value = ""; pintarVetos(); guardarLocal(); };
  pintarVetos();
  segmentado("#segPergamino", { 1: "I", 2: "II", 3: "III" }, p.nivel_pergamino, (v) => { p.nivel_pergamino = +v; guardarLocal(); });
  ayudaPrioridad();
  $$(".modo").forEach((b) => {
    b.classList.toggle("activo", (+b.dataset.opti === 1) === p.opti);
    b.onclick = () => { p.opti = b.dataset.opti === "1"; $$(".modo").forEach((x) => x.classList.toggle("activo", x === b)); $("#opcionesOpti").classList.toggle("oculto", !p.opti); guardarLocal(); };
  });
  $("#opcionesOpti").classList.toggle("oculto", !p.opti);
  $("#chkBlancos").checked = p.blancos; $("#chkBlancos").onchange = (e) => { p.blancos = e.target.checked; guardarLocal(); };
  $("#selArquetipo").value = p.arquetipo; $("#selArquetipo").onchange = (e) => { p.arquetipo = e.target.value; avisoArquetipo(); guardarLocal(); };
  avisoArquetipo();
  $("#chkReliquia").checked = p.permitir_reliquia; $("#chkReliquia").onchange = (e) => { p.permitir_reliquia = e.target.checked; guardarLocal(); };
  $("#chkEpico").checked = p.permitir_epico; $("#chkEpico").onchange = (e) => { p.permitir_epico = e.target.checked; guardarLocal(); };
  $("#chkOcultos").checked = p.incluir_ocultos; $("#chkOcultos").onchange = (e) => { p.incluir_ocultos = e.target.checked; guardarLocal(); };
  const numCampo = (id, campo, factor = 1) => {
    const el = $(id); const v = p[campo];
    el.value = v == null ? "" : Math.round(v * factor);
    el.onchange = () => { p[campo] = el.value === "" ? null : +el.value / factor; guardarLocal(); };
  };
  numCampo("#numExtra", "puntos_extra"); numCampo("#numEspalda", "uso_espalda", 100); numCampo("#numBerserker", "uso_berserker", 100);
  numCampo("#numIndirecto", "uso_indirecto", 100); numCampo("#numTiempo", "tiempo_max");
  resEstandar(true);
  pintarMinimos(); pintarNivel(); pintarFijados();
}
function avisoArquetipo() {
  $("#avisoArquetipo").classList.toggle("oculto", S.pet.arquetipo !== "elemental");
}
function pintarEstilo() {
  segmentado("#segEstilo", S.meta.estilos, S.pet.estilo, (v) => { S.pet.estilo = v; guardarLocal(); });
}
// valores automáticos (según clase, rol y enfoque) que se usarán si dejas vacíos los campos avanzados
function pintarUsos() {
  const p = S.pet, u = S.meta.usos, perfil = (p.perfil_clase && claseActual().perfil) || {};
  const bers = (perfil.uso_berserker || {})[p.rol] ?? u.berserker;
  const esp = (perfil.uso_espalda || {})[p.modo] ?? u.espalda[p.modo];
  $("#numBerserker").placeholder = Math.round(bers * 100);
  $("#numIndirecto").placeholder = Math.round((perfil.uso_indirecto || 0) * 100);
  $("#numEspalda").placeholder = Math.round(esp * 100);
}
function claseActual() { return S.meta.clases.find((c) => c.clave === S.pet.clase) || S.meta.clases[0]; }
function ayudaCombate() {
  const c = S.pet.combate_corto, auto = c == null, corto = auto ? S.pet.nivel >= 200 : c;
  $("#ayudaCombate").textContent = (auto ? `Automático: ${corto ? "cortos" : "largos"} a nivel ${S.pet.nivel}. ` : "") +
    (corto ? "Se busca matar desde el turno 1: los bonus «para el turno siguiente» o que se acumulan por turno (Juicio, Temporización…) apenas puntúan."
           : "Los bonus que se activan en turnos siguientes cuentan con su uso estimado normal.");
}
function pintarVetos() {
  const p = S.pet;
  $("#vetos").innerHTML = p.excluir_sublis.map((v, i) => `<span class="chip">⛔ ${esc(v)} <button type="button" class="mini-btn" data-veto="${i}">✕</button></span>`).join("");
  $$("[data-veto]").forEach((b) => b.onclick = () => { p.excluir_sublis.splice(+b.dataset.veto, 1); pintarVetos(); guardarLocal(); });
}
function pintarClase() {
  const c = claseActual();
  const img = $("#iconoClase");
  img.style.visibility = "visible";
  img.src = c.icono ? `/icono/clase/${c.icono}.png` : "";
  img.onerror = () => { img.style.visibility = "hidden"; };
  $("#ayudaClase").textContent = `Elementos de la clase (según wakfu.com): ${c.elementos.map((e) => e).join(", ")}.`;
  const perfil = c.perfil || null;
  $("#cajaPerfil").classList.toggle("oculto", !perfil);
  if (perfil) $("#perfilClase").textContent = S.pet.perfil_clase ? `${c.nombre}: ${perfil.nota}.`
    : `Desactivado: se usan los mismos pesos para todas las clases.`;
  pintarUsos();
}
function pintarElementos() {
  const c = claseActual(), p = S.pet;
  $("#elementos").innerHTML = S.meta.elementos.map((e) => `
    <button class="elem ${p.elementos.includes(e.clave) ? "on" : ""} ${c.elementos.includes(e.clave) ? "" : "no-clase"}" data-e="${e.clave}" style="--c:${COLOR_ELEM[e.clave]}">
      <span class="punto"></span>${ICONO_ELEM[e.clave]} ${esc(e.nombre)}</button>`).join("");
  $$("#elementos .elem").forEach((b) => b.onclick = () => {
    const e = b.dataset.e;
    if (p.elementos.includes(e)) { if (p.elementos.length > 1) p.elementos = p.elementos.filter((x) => x !== e); }
    else p.elementos.push(e);
    pintarElementos(); guardarLocal();
  });
  const k = p.elementos.length;
  $("#contElementos").textContent = `${k} de 4`;
  const frac = { 1: "toda", 2: "la mitad", 3: "un tercio", 4: "un cuarto" }[k];
  const mono = p.perfil_clase && (claseActual().perfil || {}).mono;
  $("#ayudaElementos").textContent = mono ? "Solo cuenta tu elemento más alto: la maestría «en N elementos» vale entera si lo incluye."
    : k === 1
    ? "Monoelemento: toda maestría elemental cuenta entera."
    : `Usas ${k} elementos: la maestría de 1 elemento vale ${frac}; la de ${k - 1 > 1 ? k - 1 + " elementos" : "2 elementos"} vale ${k - 1}/${k}.`;
}
function ayudaPrioridad() {
  const l = S.meta.lambdas[S.pet.prioridad];
  $("#ayudaPrioridad").textContent = `1 % más de PV efectivos vale un ${Math.round(l * 100)} % de 1 % de daño (×2 en tanque, ×1,6 en PvP, ×1,25 en melé).`;
}
const MINIMOS = [["pa", "PA", "Puntos de acción"], ["pm", "PM", "Puntos de movimiento"], ["alcance", "Alcance", "Alcance de hechizos"],
  ["pw", "PW", "Puntos de wakfu"], ["critico", "% Crítico", "Golpe crítico mínimo"], ["res_pct", "% Res. (cada elem.)", "% de resistencia en cada elemento, p. ej. 80"],
  ["res_media", "Res. media", "Resistencia elemental media (plana)"]];
function pintarMinimos() {
  const p = S.pet;
  $("#minimos").innerHTML = MINIMOS.map(([k, n, d]) => `
    <div class="min-fila"><div>${n}<small>${d}</small></div>
      <div class="stepper" data-k="${k}"><button data-d="-1" type="button">−</button>
      <input type="number" value="${p.minimos[k] ?? ""}" placeholder="—"><button data-d="1" type="button">+</button></div></div>`).join("") + `
    <div class="min-fila"><div>Máx. % crítico<small>útil para sublimaciones como Constancia</small></div>
      <div class="stepper" data-k="max_critico"><button data-d="-1" type="button">−</button>
      <input type="number" value="${p.maximos.critico ?? ""}" placeholder="—"><button data-d="1" type="button">+</button></div></div>`;
  $$("#minimos .stepper").forEach((st) => {
    const k = st.dataset.k, inp = $("input", st);
    const paso = k === "res_media" ? 25 : k === "res_pct" ? 5 : k.includes("critico") ? 5 : 1;
    const set = (v) => {
      const dest = k === "max_critico" ? p.maximos : p.minimos, clave = k === "max_critico" ? "critico" : k;
      if (v === "" || v == null || (+v <= 0 && k !== "max_critico")) { delete dest[clave]; inp.value = ""; } else { dest[clave] = +v; inp.value = +v; }
      if (k === "res_pct") p.res_auto = false;
      guardarLocal();
    };
    inp.onchange = () => set(inp.value);
    $$("button", st).forEach((b) => b.onclick = () => set(Math.max(0, (+inp.value || 0) + paso * +b.dataset.d)));
  });
}
function pintarNivel() {
  const p = S.pet;
  $("#niveles").innerHTML = S.meta.niveles.map((n) => `<button data-n="${n}" class="${n === p.nivel ? "activo" : ""}">${n}</button>`).join("");
  $("#rngNivel").value = p.nivel; $("#numNivel").value = p.nivel;
  const set = (n) => { p.nivel = Math.max(1, Math.min(245, +n || 1)); resEstandar(); $("#rngNivel").value = p.nivel; $("#numNivel").value = p.nivel;
    $$("#niveles button").forEach((b) => b.classList.toggle("activo", +b.dataset.n === p.nivel)); ayudaCombate(); guardarLocal(); };
  $("#niveles").onclick = (e) => { const b = e.target.closest("button"); if (b) set(b.dataset.n); };
  $("#rngNivel").oninput = (e) => set(e.target.value);
  $("#numNivel").onchange = (e) => set(e.target.value);
}
function pintarFijados() {
  const p = S.pet, c = $("#listaFijados");
  const fij = Object.entries(p.fijar), exc = p.excluir;
  if (!fij.length && !exc.length) { c.innerHTML = ""; return; }
  const nombre = (id) => (S.nombres && S.nombres[id]) || `#${id}`;
  c.innerHTML = `<div class="etq">Fijados y excluidos</div>` +
    fij.map(([h, id]) => `<div class="fijado">📌 ${esc(h)}: ${esc(nombre(id))}<button data-f="${h}">✕</button></div>`).join("") +
    exc.map((id) => `<div class="fijado">⛔ ${esc(nombre(id))}<button data-x="${id}">✕</button></div>`).join("");
  $$("button[data-f]", c).forEach((b) => b.onclick = () => { delete p.fijar[b.dataset.f]; pintarFijados(); guardarLocal(); refrescarBotonesHueco(); });
  $$("button[data-x]", c).forEach((b) => b.onclick = () => { p.excluir = p.excluir.filter((x) => x !== +b.dataset.x); pintarFijados(); guardarLocal(); });
  $(".avanzado").open = true;
}

// ---------------------------------------------------------------- optimizar / evaluar
async function optimizar() {
  const btn = $("#btnOptimizar");
  btn.disabled = true; btn.classList.add("cargando");
  const t0 = performance.now();
  const reloj = setInterval(() => { $(".txt", btn).textContent = `Forjando… ${((performance.now() - t0) / 1000).toFixed(0)} s`; }, 500);
  try {
    const pet = { ...S.pet }; for (const k of Object.keys(pet)) if (pet[k] === null) delete pet[k];
    const d = await api("/api/optimizar", pet);
    S.modificado = false;
    ponerNotas("", null);
    mostrar(d);
    activarPestana("equipo");
  } catch (e) {
    toast(e.message, 6000);
  } finally {
    clearInterval(reloj); btn.disabled = false; btn.classList.remove("cargando"); $(".txt", btn).textContent = "Forjar set";
  }
}
async function reevaluar(build, motivo) {
  try {
    $("#resultado").classList.add("cargando-vel");
    const pet = { ...S.res.peticion, em_ref: S.res.em_ref };
    const d = await api("/api/evaluar", { peticion: pet, build });
    d.motor = S.res.motor; d.em_ref = S.res.em_ref;
    S.modificado = true;
    mostrar(d);
    if (motivo) toast(motivo);
  } catch (e) { toast(e.message, 5000); } finally { $("#resultado").classList.remove("cargando-vel"); }
}

// ---------------------------------------------------------------- render
function mostrar(d) {
  S.res = d;
  S.nombres = S.nombres || {};
  d.huecos.forEach((h) => { if (h.objeto) S.nombres[h.objeto.id] = h.objeto.nombre; });
  $("#vacio").classList.add("oculto"); $("#resultado").classList.remove("oculto");
  const ev = d.evaluacion, p = d.peticion;
  const clase = S.meta.clases.find((c) => c.clave === p.clase);
  const motor = d.motor || {};
  const optimo = (motor.estado || "").startsWith("óptimo");
  $("#lineaResumen").innerHTML = `
    <span>Nivel <b>${p.nivel}</b> · ${esc(clase ? clase.nombre : p.clase)} · ${esc(S.meta.roles[p.rol])} · ${p.elementos.join(", ")} · ${esc(S.meta.estilos[p.estilo])} · prioridad ${esc(S.meta.prioridades[p.prioridad].toLowerCase())} · ${esc(S.meta.modos[p.modo])} · <b>${p.opti ? "Set opti" : "Mejor set"}</b></span>
    ${S.modificado ? `<span class="insignia aviso">✎ Modificado a mano (puntuación exacta)</span>` : motor.estado ? `<span class="insignia ${optimo ? "ok" : "aviso"}">${optimo ? "✓ Óptimo demostrado por el solver" : esc(motor.estado)}</span>` : ""}
    ${motor.tiempo ? `<span class="tenue">${fmt(motor.tiempo, 1)} s · ${fmt(motor.candidatos?.despues)} candidatos de ${fmt(motor.candidatos?.antes)}${motor.arquetipo && p.opti ? " · arquetipo " + esc(motor.arquetipo) : ""}${motor.mejoras_busqueda_local ? ` · ${motor.mejoras_busqueda_local} mejora(s) en búsqueda local` : ""}</span>` : ""}
    <span class="tenue">datos ${esc(d.version_datos)}</span>`;
  pintarAvisos(d);
  pintarTarjetas(d);
  pintarElementosRes(ev, p);
  pintarOtras(ev);
  pintarSublis(d);
  pintarHuecos(d);
  pintarCaracs(d);
}

// Estándar de la comunidad: a nivel 200+ se juega con al menos 80 % de resistencia en cada elemento.
const RES_ESTANDAR = { nivel: 200, pct: 80 };
function resEstandar(silencioso) {
  const p = S.pet;
  if (p.res_auto === false) return;
  const antes = p.minimos.res_pct;
  if (p.nivel >= RES_ESTANDAR.nivel) p.minimos.res_pct = RES_ESTANDAR.pct;
  else if (p.res_auto) delete p.minimos.res_pct;
  p.res_auto = true;
  if (antes !== p.minimos.res_pct) {
    if (!silencioso) {
      pintarMinimos();
      toast(p.minimos.res_pct ? `Nivel ${p.nivel}: mínimo de ${RES_ESTANDAR.pct} % de resistencia en cada elemento (estándar). Puedes cambiarlo.` : "Mínimo de resistencia quitado (por debajo de nivel 200).");
    }
  }
}
function pintarAvisos(d) {
  const a = [];
  const peor = Math.min(...Object.values(d.evaluacion.elementos).map((e) => e.res_pct_firme ?? e.res_pct));
  if (d.peticion.nivel >= RES_ESTANDAR.nivel && peor < RES_ESTANDAR.pct) {
    a.push(`<div class="info">La resistencia más baja es ${fmt(peor, 1)} %: por debajo del ${RES_ESTANDAR.pct} % habitual a nivel ${RES_ESTANDAR.nivel}+. Pon «% Res.» = ${RES_ESTANDAR.pct} en los mínimos para exigirlo.</div>`);
  }
  d.errores.forEach((e) => a.push(`<div class="aviso">⚠ Regla del juego: ${esc(e)}</div>`));
  d.minimos.forEach((e) => a.push(`<div class="aviso">⚠ No cumple tu mínimo: ${esc(e)}</div>`));
  const inact = d.evaluacion.sublimaciones.filter((s) => s.modelada && !s.activa);
  inact.forEach((s) => a.push(`<div class="info">La sublimación <b>${esc(s.nombre)}</b> no está activa: ${esc(s.motivo)}.</div>`));
  const nomod = d.evaluacion.sublimaciones.filter((s) => !s.modelada);
  if (nomod.length) a.push(`<div class="info">Sin modelo numérico (efecto situacional; se muestra su texto pero no puntúa): ${nomod.map((s) => esc(s.nombre)).join(", ")}.</div>`);
  if (d.motor?.arquetipos?.length > 1) {
    a.push(`<div class="info">Arquetipos probados: ${d.motor.arquetipos.map((x) => `${esc(x.nombre)} → ${x.puntuacion == null ? "sin solución" : fmt(x.puntuacion) + " pts"}`).join(" · ")}.</div>`);
  }
  $("#avisos").innerHTML = a.join("");
}

function pintarTarjetas(d) {
  const ev = d.evaluacion, p = d.peticion, des = ev.desglose, c = ev.componentes;
  const tot = Math.max(1, Object.values(c).reduce((s, v) => s + Math.max(0, v), 0));
  const col = { dano: "#f59e0b", cura: "#34d399", supervivencia: "#60a5fa", utilidades: "#c084fc" };
  const nom = { dano: "daño", cura: "cura", supervivencia: "supervivencia", utilidades: "utilidades" };
  const caja = (cls, t, v, s, extra = "") => `<div class="tarjeta ${cls}"><div class="t">${t}${extra}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
  const fila = (k, cls, nombre) => {
    const x = des[k], mn = p.minimos[k];
    const ok = mn ? ` <span class="ok-min">${x.total >= mn ? "✓" : "✗"} mín. ${mn}</span>` : "";
    const sub = x.sublimaciones ? ` + ${fmt(x.sublimaciones)} subl.` : "";
    return caja(cls, nombre, fmt(x.total), `${fmt(x.base)} base + ${fmt(x.mayor)} Mayor + ${fmt(x.equipo)} equipo${sub}`, ok);
  };
  const rel = d.huecos.filter((h) => h.objeto && (h.objeto.reliquia || h.objeto.epico));
  $("#tarjetasResumen").innerHTML =
    `<div class="tarjeta punt" title="${Object.entries(c).map(([k, v]) => `${nom[k]}: ${fmt(v)}`).join("\n")}">
       <div class="t">Puntuación</div><div class="v">${fmt(ev.puntuacion)}</div>
       <div class="s">1 pt ≈ 1 de dominio útil · daño ef. ${fmt(ev.em.dano)}${ev.pesos.cura ? " · cura ef. " + fmt(ev.em.cura) : ""}</div>
       <div class="barra-comp">${Object.entries(c).filter(([, v]) => v > 0).map(([k, v]) => `<i style="width:${(v / tot) * 100}%;background:${col[k]}" title="${nom[k]} ${fmt(v)}"></i>`).join("")}</div>
     </div>` +
    fila("pa", "pa", "PA") + fila("pm", "pm", "PM") + fila("alcance", "al", "Alcance") + fila("pw", "pw", "PW") +
    `<div class="tarjeta"><div class="t">Reliquia · Épico</div>
       ${rel.length ? rel.map((h) => `<div style="color:${rc(h.objeto.rareza)};font-weight:700">${esc(h.etiqueta)}: ${esc(h.objeto.nombre)}</div>`).join("") : `<div class="v" style="font-size:16px">—</div>`}
       <div class="s">máximo 1 de cada</div></div>`;
}

function barraElem(e, valor, max, txtValor, sub, apagado) {
  return `<div class="fila-elem ${apagado ? "apagado" : ""}" style="--c:${COLOR_ELEM[e]}">
    <span class="nom">${ICONO_ELEM[e]} ${e[0].toUpperCase() + e.slice(1)}</span>
    <div class="barra"><i style="width:${Math.max(0, Math.min(100, (valor / max) * 100))}%"></i></div>
    <div class="val">${txtValor}<small>${sub}</small></div></div>`;
}
// Desenlace: dominio crítico convertido en elemental al empezar el combate
function conversionCritico(ev) {
  const s = (ev.sublimaciones || []).find((x) => x.activa && x.stats && x.stats.dom_critico < 0 && x.stats.dom_elem > 0);
  return s ? { nombre: s.nombre, valor: s.stats.dom_elem } : null;
}
function pintarElementosRes(ev, p) {
  const els = ev.elementos, maxD = Math.max(1, ...Object.values(els).map((e) => e.dominio));
  const conv = conversionCritico(ev);
  const est = ev.dominio_estilo;
  const nomEst = { melee: "melé", distancia: "distancia", ambos: "melé/dist." }[p.estilo];
  const suma = p.perfil_clase && (S.meta.clases.find((c) => c.clave === p.clase)?.perfil || {}).suma_estilos;
  $("#panelDominios").innerHTML = `<h3>Dominios <small>equipo + características (como en la ficha del juego)</small></h3>` +
    (conv ? `<div class="conv-nota">Incluye <b>+${fmt(conv.valor)}</b> de dominio crítico convertido en elemental por <b>${esc(conv.nombre)}</b> al empezar el combate.</div>` : "") +
    (ev.elemento_principal ? `<div class="conv-nota">Todo a <b>${esc(ev.elemento_principal)}</b>: con Corazón de Luz activo, ese dominio (+20 % = <b>${fmt(ev.dominio_medio)}</b>) se copia al elemento que elijas. Los objetos «en N elementos» llevan siempre ${esc(ev.elemento_principal)}.</div>` : "") +
    Object.entries(els).map(([e, x]) => barraElem(e, x.dominio, maxD, `<b>${fmt(x.dominio)}</b> dominio`,
      `+${fmt(est)} ${suma ? "melé + distancia" : nomEst} · daño ×${x.mult_dano}${ev.pesos.cura ? ` · cura ×${x.mult_cura}` : ""}`, !x.elegido)).join("");
  $("#panelRes").innerHTML = `<h3>Resistencias <small>% (valor) · tope 90 %</small></h3>` +
    Object.entries(els).map(([e, x]) => barraElem(e, x.res_pct, 90, `<b>${fmt(x.res_pct, 1)} %</b> (${fmt(x.res)})`, "menos daño recibido", false)).join("") +
    `<div class="tenue" style="font-size:12px;margin-top:8px">PV efectivos medios: <b style="color:var(--texto)">${fmt(ev.pv_efectivos)}</b> (PV / ((1 − %res) × (1 − 0,2 × %anticipación)))</div>`;
}
function pintarOtras(ev) {
  const f = ev.firmes, c = ev.condicionales;
  const lista = [
    ["pv", `${fmt(ev.pv)} Puntos de vida`], ["critico", `${fmt(f.critico || 0)} % Golpe crítico`], ["anticipacion", `${fmt(f.anticipacion || 0)} % Anticipación`],
    ["dom_critico", `${fmt(f.dom_critico || 0)} Dominio crítico`], ["dom_espalda", `${fmt(f.dom_espalda || 0)} Dominio espalda`],
    ["dom_berserker", `${fmt(f.dom_berserker || 0)} Dominio berserker`], ["dom_cura", `${fmt(f.dom_cura || 0)} Dominio de cura`],
    ["di", `${fmt(f.di || 0)} % Daños infligidos`], ["indirecto", `${fmt(f.indirecto || 0)} % Daño indirecto`], ["curas", `${fmt(f.curas || 0)} % Curas realizadas`],
    ["placaje", `${fmt(f.placaje || 0)} Placaje`], ["esquiva", `${fmt(f.esquiva || 0)} Esquiva`], ["iniciativa", `${fmt(f.iniciativa || 0)} Iniciativa`],
    ["voluntad", `${fmt(f.voluntad || 0)} Voluntad`], ["res_critica", `${fmt(f.res_critica || 0)} Res. crítica`], ["res_espalda", `${fmt(f.res_espalda || 0)} Res. espalda`],
    ["armadura_dada", `${fmt(f.armadura_dada || 0)} % Armadura dada`], ["armadura_recibida", `${fmt(f.armadura_recibida || 0)} % Armadura recibida`],
  ].filter(([k]) => k === "pv" || f[k]);
  const conv = conversionCritico(ev);
  if (conv) lista.push(["dom_critico_conv", `<span title="Al empezar el combate, ${esc(conv.nombre)} convierte el 100 % del dominio crítico en dominio elemental (ya sumado en los dominios de arriba)">${fmt(conv.valor)} Dominio crítico → elemental (${esc(conv.nombre)})</span>`]);
  const conds = Object.entries(c).map(([k, v]) => `<span class="chip cond" title="sublimación situacional, ya multiplicada por su uso estimado">${v > 0 ? "+" : ""}${fmt(v, 1)} ${esc(S.meta.stats[k]?.nombre || k)} (condicional)</span>`);
  $("#panelOtras").innerHTML = `<h3>Otras estadísticas <small>sin pasivas, comida ni bonus de gremio; crítico efectivo ${fmt(ev.critico_efectivo)} %</small></h3>
    <div class="chips">${lista.map(([, t]) => `<span class="chip">${t}</span>`).join("")}${conds.join("")}</div>`;
}
function pintarSublis(d) {
  const s = d.evaluacion.sublimaciones;
  if (!s.length) { $("#panelSublis").innerHTML = ""; return; }
  const tipo = { clasica: "Clásica", epica: "Épica", reliquia: "Reliquia" };
  $("#panelSublis").innerHTML = `<div class="seccion-titulo"><h3>Sublimaciones</h3><span>nivel acumulado / máximo · los efectos situacionales se cuentan por su uso estimado</span></div>
    <div class="lista-sub">${s.map((x) => `<div class="sub-it ${x.activa ? "" : "inactiva"}">
      <div class="cab"><b>${esc(x.nombre)}</b><span class="tipo">${tipo[x.tipo]} · nv ${x.nivel}${x.tipo === "clasica" ? ` / ${x.nivel_max}` : ""}${x.nivel_acumulado > x.nivel_max ? ` (${x.nivel_acumulado} puestos)` : ""}</span></div>
      <div>${(x.fuente === "curada" ? [x.texto] : (x.texto_wiki && x.texto_wiki.length ? x.texto_wiki : [x.texto])).map(textoEfecto).join("<br>")}</div>
      <div class="fuente-ef">${{ curada: "efecto curado (MethodWakfu/wiki)", wiki: x.parcial ? "modelo automático desde la wiki (parcial)" : "modelo automático desde la wiki" }[x.fuente] || "solo texto (wiki)"}</div>
      <div class="tenue" style="font-size:11.5px">${x.activa ? (x.uptime < 0.999 ? `uso estimado ${Math.round(x.uptime * 100)} %` : "permanente") : "inactiva: " + esc(x.motivo || "")} · en ${esc(x.huecos.join(", "))}</div>
    </div>`).join("")}</div>`;
}

function textoEfecto(t) {
  const en = t.startsWith("(EN) ");
  return en ? `<span class="en" title="Texto original de la wiki (inglés)">${esc(t.slice(5))}</span>` : esc(t);
}
function claseStat(st) {
  if (st.valor < 0) return "neg";
  if (["pa", "pm", "alcance", "pw"].includes(st.stat)) return st.stat;
  if (st.stat === "dom_multi" || st.stat === "dom_elem") return "multi";
  if (st.stat === "dom_cura" || st.stat === "curas") return "cura";
  return "";
}
function pintarHuecos(d) {
  const p = S.pet;
  $("#huecos").innerHTML = d.huecos.map((h) => {
    const o = h.objeto;
    if (!o) return `<div class="hueco vacio-h"><div class="h-tipo">${esc(h.etiqueta)}</div><div class="tenue">Vacío${h.hueco === "segunda_mano" ? " (arma a dos manos o no compensa)" : ""}</div></div>`;
    const ex = h.explicacion || {};
    const runas = (h.runas || []).map((r) => `<span class="runa" title="${esc(r.nombre)} nivel ${r.nivel}${r.doble ? " (doble en este hueco)" : ""}"><span class="forma ${r.color}"></span>${fmt(r.valor)} ${esc(S.meta.stats[r.stat]?.corto || r.stat)}${r.doble ? ' <span class="x2">×2</span>' : ""}</span>`).join("");
    const sub = h.sublimacion ? `<div class="subli">📜 <b>${esc(h.sublimacion.nombre)}</b><span class="patron">${h.sublimacion.patron.map((c) => `<span class="forma ${c}"></span>`).join("")}</span><span class="tenue">${esc(h.sublimacion.texto)}</span></div>` : "";
    const elec = h.elementos_elegidos ? `<div class="elec">Elige al identificar: ${h.elementos_elegidos.dominio.length ? "dominio en " + h.elementos_elegidos.dominio.map((e) => `<i style="--c:${COLOR_ELEM[e]}">${e}</i>`).join(", ") : ""}${h.elementos_elegidos.resistencia.length ? " · resistencia en " + h.elementos_elegidos.resistencia.map((e) => `<i style="--c:${COLOR_ELEM[e]}">${e}</i>`).join(", ") : ""}</div>` : "";
    const alts = (ex.alternativas || []).map((a) => `<button class="alt" style="--rc:${rc(a.rareza)}" data-h="${h.hueco}" data-id="${a.id}" data-eng="${a.engarces}" title="${esc(a.nombre)} [${esc(a.rareza_nombre)}, nv ${a.nivel}] · ${fmt(a.puntos)} pts (${a.delta >= 0 ? "+" : ""}${fmt(a.delta)} en el total)${a.motivo ? " · " + esc(a.motivo) : ""}\nClic para probarlo en tu build"><img src="/icono/${a.gfx}.png" alt="" onerror="this.remove()"></button>`).join("");
    const texto = esc(ex.texto || "").replace(/^Destaca por/, "<b>Destaca por</b>").replace(/\((\d[\d.]*) pts\)/, "(<b>$1 pts</b>)");
    const fijado = p.fijar[h.hueco] === o.id;
    return `<div class="hueco ${S.modificado ? "" : ""}" style="--rc:${rc(o.rareza)}">
      <div class="h-cab">${icono(o.gfx, o.nombre, o.rareza)}
        <div><div class="h-tipo">${esc(h.etiqueta)}</div><div class="h-nombre">${esc(o.nombre)}</div>
          <div class="h-meta"><span class="rareza">${esc(o.rareza_nombre)}</span>Nivel ${o.nivel} · ${esc(o.tipo)}${o.engarces ? ` · ${o.engarces} engarces máx.` : ""}</div></div>
        <div class="h-pts"><b>${fmt(ex.aporte)}</b><small>puntos</small>
          <div class="h-botones"><button class="mini-btn ${fijado ? "on" : ""}" data-fijar="${h.hueco}" data-id="${o.id}" title="Fijar esta pieza en la próxima optimización">📌</button>
          <button class="mini-btn" data-excluir="${o.id}" title="Excluir esta pieza en la próxima optimización">⛔</button>
          <button class="mini-btn" data-comp="${o.id}" title="Añadir al comparador">⚖</button></div></div>
      </div>
      <div class="chips">${o.stats.map((st) => `<span class="stat ${claseStat(st)}">${esc(st.texto)}</span>`).join("")}</div>
      ${(o.condiciones || []).length ? `<div class="condicion">🔒 Condición para equipar: ${o.condiciones.map(esc).join(" · ")}</div>` : ""}
      ${(o.especial || []).map((e) => `<div class="especial ${e.puntuado ? "" : "no-punt"}"><b>✦ ${esc(e.nombre)}</b>
        <span class="fuente-ef">${e.puntuado ? (e.uptime && e.uptime < 1 ? `puntuado · uso ${Math.round(e.uptime * 100)} %` : "puntuado") : "no puntuado"}</span>
        ${e.texto.length ? `<div>${e.texto.map((t) => textoEfecto(t)).join("<br>")}</div>` : `<div class="tenue">sin descripción en la wiki (suele ser cosmético)</div>`}</div>`).join("")}
      ${elec}
      ${runas ? `<div class="runas">${runas}</div>` : ""}
      ${sub}
      ${texto ? `<div class="explic">${texto}</div>` : ""}
      ${alts ? `<div class="alts">Alternativas: ${alts}</div>` : ""}
    </div>`;
  }).join("") + sublisEspeciales(d);
  $$(".alt").forEach((b) => b.onclick = () => {
    const build = structuredClone(S.res.build);
    build.objetos[b.dataset.h] = +b.dataset.id;
    if (+b.dataset.eng <= 0) { delete build.runas[b.dataset.h]; delete build.sublimaciones[b.dataset.h]; }
    reevaluar(build, "Pieza cambiada: puntuación recalculada con las mismas reglas.");
  });
  $$("[data-fijar]").forEach((b) => b.onclick = () => {
    const h = b.dataset.fijar, id = +b.dataset.id;
    if (S.pet.fijar[h] === id) delete S.pet.fijar[h]; else S.pet.fijar[h] = id;
    guardarLocal(); pintarFijados(); refrescarBotonesHueco();
    toast(S.pet.fijar[h] ? "Fijado: se mantendrá al volver a forjar." : "Ya no está fijado.");
  });
  $$("[data-excluir]").forEach((b) => b.onclick = () => {
    const id = +b.dataset.excluir;
    if (!S.pet.excluir.includes(id)) S.pet.excluir.push(id);
    Object.keys(S.pet.fijar).forEach((h) => { if (S.pet.fijar[h] === id) delete S.pet.fijar[h]; });
    guardarLocal(); pintarFijados(); toast("Excluido: vuelve a forjar para ver la alternativa.");
  });
  $$("[data-comp]").forEach((b) => b.onclick = () => { anadirComparar(+b.dataset.comp); activarPestana("comparador"); });
}
function refrescarBotonesHueco() {
  $$("[data-fijar]").forEach((b) => b.classList.toggle("on", S.pet.fijar[b.dataset.fijar] === +b.dataset.id));
}
function sublisEspeciales(d) {
  const partes = [];
  if (d.sub_epica) partes.push(`<div class="subli">💜 <b>Sublimación épica: ${esc(d.sub_epica.nombre)}</b> <span class="tenue">en ${esc(d.sub_epica.en || "")} · ${esc(d.sub_epica.texto)}</span></div>`);
  if (d.sub_reliquia) partes.push(`<div class="subli">🩷 <b>Sublimación de reliquia: ${esc(d.sub_reliquia.nombre)}</b> <span class="tenue">en ${esc(d.sub_reliquia.en || "")} · ${esc(d.sub_reliquia.texto)}</span></div>`);
  return partes.length ? `<div class="hueco" style="--rc:var(--r7)"><div class="h-tipo">Sublimaciones épica y de reliquia</div>${partes.join("")}</div>` : "";
}
function pintarCaracs(d) {
  $("#panelCaracs").innerHTML = `<div class="seccion-titulo"><h3>Características recomendadas</h3><span>para nivel ${d.peticion.nivel}, optimizadas junto con el equipo</span></div>
    <div class="ramas">${d.caracteristicas.map((r) => `<div class="rama"><div class="cab"><b>${esc(r.nombre)}</b><span class="pts">${r.usados} / ${r.disponibles} pts</span></div>
      ${r.opciones.length ? r.opciones.map((o) => `<div class="opc"><div class="fila-esp"><span>${esc(o.nombre)}</span><span>${o.puntos}${o.maximo ? " / " + o.maximo : ""}</span></div>
        <div class="barra"><i style="width:${o.maximo ? (o.puntos / o.maximo) * 100 : Math.min(100, (o.puntos / Math.max(1, r.disponibles)) * 100)}%"></i></div><small>${esc(o.texto)}</small></div>`).join("") : `<small class="tenue">sin puntos útiles para este perfil</small>`}
    </div>`).join("")}</div>`;
}

// ---------------------------------------------------------------- exportar / compartir / guardar
function paquete() {
  return { app: "fragua", formato: 1, version_datos: S.res.version_datos, peticion: S.res.peticion, build: S.res.build,
    em_ref: S.res.em_ref, puntuacion: S.res.evaluacion.puntuacion, ...(S.notas.trim() ? { notas: S.notas } : {}) };
}
// Notas: en un build guardado se guardan solas al escribir; si no, viajan con él al guardarlo o exportarlo
function ponerNotas(texto, guardado) {
  S.notas = String(texto || ""); S.guardado = guardado || null;
  $("#txtNotas").value = S.notas;
  estadoNotas();
}
function estadoNotas(texto) {
  $("#txtNotas").disabled = !S.res;
  $("#ayudaNotas").textContent = texto || (S.guardado ? `Notas de «${S.guardado}». Se guardan solas al escribir.`
    : S.res ? "Este build aún no está guardado: las notas se guardarán con él cuando pulses «Guardar»." : "Forja o abre un build para escribir sus notas.");
}
const notasPendientes = {};   // nombre -> temporizador: cada build guarda lo suyo aunque abras otro enseguida
function escribirNotas() {
  S.notas = $("#txtNotas").value;
  const nombre = S.guardado, notas = S.notas;
  if (!nombre) return;
  estadoNotas("Guardando…");
  clearTimeout(notasPendientes[nombre]);
  notasPendientes[nombre] = setTimeout(async () => {
    delete notasPendientes[nombre];
    let aviso = `Notas de «${nombre}» guardadas.`;
    try { await api(`/api/builds/${encodeURIComponent(nombre)}/notas`, { notas }, "PUT"); }
    catch (e) { aviso = "No se han podido guardar las notas: " + e.message; toast(aviso, 5000); }
    if (S.guardado === nombre && !notasPendientes[nombre]) estadoNotas(aviso);
  }, 500);
}
async function cargarPaquete(pk, aviso, guardado) {
  if (!pk || !pk.build) throw new Error("JSON no válido: falta 'build'");
  // em_ref es la escala de puntos de ESE build: heredarla estropearía el siguiente set que se forje
  const { em_ref: _ref, tiempo_max: _t, ...ajustes } = pk.peticion || {};
  S.pet = { ...S.pet, ...ajustes, excluir_sublis: ajustes.excluir_sublis || [], maximos: ajustes.maximos || {}, fijar: S.pet.fijar, excluir: S.pet.excluir };
  pintarControles();
  const d = await api("/api/evaluar", { peticion: { ...pk.peticion, em_ref: pk.em_ref }, build: pk.build });
  d.em_ref = pk.em_ref || d.em_ref;
  S.modificado = false;
  mostrar(d);
  ponerNotas(pk.notas, guardado);
  activarPestana("equipo");
  if (aviso) toast(aviso);
}
function textoResumen() {
  const d = S.res, ls = [`Fragua · ${d.peticion.clase} nivel ${d.peticion.nivel} · ${d.peticion.opti ? "Set opti" : "Mejor set"} · ${fmt(d.evaluacion.puntuacion)} pts`];
  d.huecos.forEach((h) => {
    if (!h.objeto) return;
    let l = `${h.etiqueta}: ${h.objeto.nombre} [${h.objeto.rareza_nombre}, nv ${h.objeto.nivel}]`;
    if (h.runas?.length) l += ` · runas: ${h.runas.map((r) => `${r.valor} ${S.meta.stats[r.stat]?.corto || r.stat} (${r.color})`).join(", ")}`;
    if (h.sublimacion) l += ` · subl.: ${h.sublimacion.nombre}`;
    ls.push(l);
  });
  if (d.sub_epica) ls.push(`Sublimación épica: ${d.sub_epica.nombre}`);
  if (d.sub_reliquia) ls.push(`Sublimación de reliquia: ${d.sub_reliquia.nombre}`);
  ls.push("Características: " + d.caracteristicas.map((r) => `${r.nombre} (${r.opciones.map((o) => `${o.nombre} ${o.puntos}`).join(", ") || "—"})`).join(" · "));
  return ls.join("\n");
}
function engancharAcciones() {
  $("#btnEnlace").onclick = async () => {
    const url = `${location.origin}${location.pathname}#b=${b64.enc(paquete())}`;
    history.replaceState(null, "", url);
    try { await navigator.clipboard.writeText(url); toast("Enlace copiado: ábrelo en cualquier Fragua local."); } catch (_) { toast("Enlace en la barra de direcciones."); }
  };
  $("#btnExportar").onclick = () => {
    const blob = new Blob([JSON.stringify(paquete(), null, 2)], { type: "application/json" });
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `fragua-${S.res.peticion.clase}-${S.res.peticion.nivel}.json` });
    a.click(); URL.revokeObjectURL(a.href);
  };
  $("#btnImportar").onclick = () => dialogo("Importar build", `<p class="ayuda">Pega el JSON exportado o elige un archivo.</p><textarea id="txtImport"></textarea><p><button type="button" class="boton" id="btnArchivo">Elegir archivo…</button></p>`, async () => {
    try { await cargarPaquete(JSON.parse($("#txtImport").value), "Build importado."); } catch (e) { toast(e.message, 5000); }
  });
  document.addEventListener("click", (e) => { if (e.target.id === "btnArchivo") { $("#dlg").close(); $("#fileImport").click(); } });
  $("#fileImport").onchange = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    try { await cargarPaquete(JSON.parse(await f.text()), "Build importado."); } catch (err) { toast(err.message, 5000); }
    e.target.value = "";
  };
  $("#btnGuardar").onclick = () => dialogo("Guardar build", `<label>Nombre<input type="text" id="txtNombre" value="${esc(S.guardado || `${S.res.peticion.clase} ${S.res.peticion.nivel}${S.res.peticion.opti ? " opti" : ""}`)}"></label>`, async () => {
    const nombre = $("#txtNombre").value.trim();
    try { await api("/api/builds", { nombre, ...paquete() }); S.guardado = nombre; estadoNotas(); toast("Guardado."); cargarBuilds(); } catch (e) { toast(e.message); }
  });
  $("#btnTexto").onclick = async () => { try { await navigator.clipboard.writeText(textoResumen()); toast("Resumen copiado al portapapeles."); } catch (_) { toast("No se pudo copiar."); } };
}

// ---------------------------------------------------------------- comparador
let tBuscar;
async function buscar() {
  const q = $("#txtBuscar").value.trim(), g = $("#selGrupo").value;
  if (q.length < 2 && !g) { $("#resBusqueda").innerHTML = ""; return; }
  const nivel = $("#chkHastaNivel").checked ? S.pet.nivel : 245;
  const d = await api(`/api/objetos?q=${encodeURIComponent(q)}&grupo=${g}&nivel_max=${nivel}&limite=60`);
  $("#resBusqueda").innerHTML = d.objetos.map((o) => `<div class="res-it" style="--rc:${rc(o.rareza)}" data-id="${o.id}"><img src="/icono/${o.gfx}.png" alt="" onerror="this.remove()">
    <div>${esc(o.nombre)}<small>${esc(o.rareza_nombre)} · nv ${o.nivel} · ${esc(o.tipo)}</small></div></div>`).join("") || `<p class="tenue">Sin resultados.</p>`;
  $$(".res-it").forEach((e) => e.onclick = () => anadirComparar(+e.dataset.id));
}
function anadirComparar(id) {
  if (!S.comparar.includes(id)) S.comparar.push(id);
  if (S.comparar.length > 4) S.comparar.shift();
  pintarComparador();
}
async function pintarComparador() {
  if (!S.comparar.length) { $("#tablaComparar").innerHTML = ""; return; }
  const cuerpo = { peticion: S.res ? { ...S.res.peticion, em_ref: S.res.em_ref } : S.pet, build: S.res ? S.res.build : {}, ids: S.comparar };
  const d = await api("/api/comparar", cuerpo);
  const objs = d.objetos;
  const claves = [];
  objs.forEach((o) => o.stats.forEach((s) => { const k = s.stat === "dom_multi" || s.stat === "res_multi" ? `${s.stat}_${s.n}` : s.stat; if (!claves.includes(k)) claves.push(k); }));
  const valor = (o, k) => { const s = o.stats.find((s) => (s.stat === "dom_multi" || s.stat === "res_multi" ? `${s.stat}_${s.n}` : s.stat) === k); return s ? s.valor : null; };
  const nombreClave = (k) => { const m = k.match(/^(dom|res)_multi_(\d)$/); return m ? `${m[1] === "dom" ? "Dominio" : "Resistencia"} en ${m[2]} elem.` : S.meta.stats[k]?.nombre || k; };
  const filas = claves.map((k) => {
    const vals = objs.map((o) => valor(o, k)); const mx = Math.max(...vals.filter((v) => v != null));
    return `<tr><td>${esc(nombreClave(k))}</td>${vals.map((v) => `<td class="${v != null && v === mx && vals.filter((x) => x != null).length > 1 ? "mejor" : ""}">${v == null ? "—" : fmt(v)}</td>`).join("")}</tr>`;
  }).join("");
  const enBuild = objs.map((o) => {
    const e = o.en_tu_build; if (!e) return `<td class="tenue">carga un set</td>`;
    const cls = e.delta >= 0 ? "delta-pos" : "delta-neg";
    const notas = [...(e.errores || []), ...(e.minimos || [])];
    return `<td><span class="${cls}">${e.delta >= 0 ? "+" : ""}${fmt(e.delta)}</span><br><small class="tenue">${e.reemplaza ? "en lugar de " + esc(e.reemplaza) : "hueco libre"}</small>${notas.length ? `<br><small style="color:var(--mal)">${esc(notas[0])}</small>` : ""}</td>`;
  }).join("");
  $("#tablaComparar").innerHTML = `<table class="tabla-comp"><thead><tr><th></th>${objs.map((o) => `<th>${icono(o.gfx, o.nombre, o.rareza)}<div style="color:${rc(o.rareza)};font-weight:700">${esc(o.nombre)}</div><small class="tenue">${esc(o.rareza_nombre)} · nv ${o.nivel}</small><br><button class="mini-btn" data-quitar="${o.id}">quitar</button></th>`).join("")}</tr></thead>
    <tbody>${filas}<tr><td><b>Puntos en tu set</b><br><small class="tenue">exacto, con reglas</small></td>${enBuild}</tr></tbody></table>`;
  $$("[data-quitar]").forEach((b) => b.onclick = () => { S.comparar = S.comparar.filter((x) => x !== +b.dataset.quitar); pintarComparador(); });
}

// ---------------------------------------------------------------- builds guardados
async function cargarBuilds() {
  const d = await api("/api/builds");
  $("#listaBuilds").innerHTML = d.builds.length ? d.builds.map((b) => `<div class="build-it"><div><b>${esc(b.nombre)}</b>${b.con_notas ? ` <span title="Tiene notas">📝</span>` : ""}<br>
    <small>${esc(b.clase || "")} · nivel ${b.nivel || "?"} · ${b.opti ? "Set opti" : "Mejor set"} · ${fmt(b.puntuacion)} pts · ${esc((b.guardado || "").replace("T", " "))}</small></div>
    <div><button class="boton" data-cargar="${esc(b.nombre)}">Abrir</button> <button class="boton" data-borrar="${esc(b.nombre)}">Borrar</button></div></div>`).join("")
    : `<p class="tenue">Aún no has guardado ningún build.</p>`;
  $$("[data-cargar]").forEach((b) => b.onclick = async () => {
    try { await cargarPaquete(await api(`/api/builds/${encodeURIComponent(b.dataset.cargar)}`), "Build cargado.", b.dataset.cargar); } catch (e) { toast(e.message); }
  });
  $$("[data-borrar]").forEach((b) => b.onclick = () => dialogo("Borrar build", `<p>¿Borrar «${esc(b.dataset.borrar)}»? No se puede deshacer.</p>`, async () => {
    await api(`/api/builds/${encodeURIComponent(b.dataset.borrar)}`, null, "DELETE");
    if (S.guardado === b.dataset.borrar) { S.guardado = null; estadoNotas(); }
    cargarBuilds();
  }));
}

// ---------------------------------------------------------------- datos del juego
async function estadoDatos() {
  const btn = $("#btnDatos");
  try {
    const d = await api("/api/datos/estado");
    const nuevo = d.remota && d.local && d.remota !== d.local;
    btn.textContent = nuevo ? `⬆ Nueva versión ${d.remota}` : `Datos ${d.local || "—"}${d.remota ? " · al día" : ""}`;
    btn.classList.toggle("nuevo", !!nuevo);
    btn.onclick = () => dialogo("Datos del juego", `<p>Versión local: <b>${esc(d.local || "—")}</b><br>Versión en el CDN de Ankama: <b>${esc(d.remota || "no disponible")}</b></p>
      ${d.error ? `<p class="tenue">No se pudo consultar el CDN: ${esc(d.error)}</p>` : ""}
      <p class="ayuda">${esc(S.meta.resumen.objetos)} objetos · ${esc(S.meta.resumen.sublimaciones)} sublimaciones: ${esc(S.meta.resumen.sublimaciones_con_texto)} con texto de efecto y ${esc(S.meta.resumen.sublimaciones_modeladas)} con modelo numérico (${esc(S.meta.resumen.sublimaciones_curadas)} curadas + ${esc(S.meta.resumen.sublimaciones_wiki)} automáticas desde la wiki) · ${esc(S.meta.resumen.objetos_con_especial)} objetos con efecto especial (${esc(S.meta.resumen.objetos_especial_puntuado)} puntuados).</p>
      <p class="ayuda">Pulsa Aceptar para descargar y regenerar el catálogo (equivale a <code>python -m fragua.datos.descargar</code>).</p>`, actualizarDatos);
  } catch (_) { btn.textContent = "Datos: sin conexión"; }
}
async function actualizarDatos() {
  await api("/api/datos/actualizar", {});
  toast("Actualizando datos…", 4000);
  const t = setInterval(async () => {
    const d = await api("/api/datos/estado");
    if (!d.actualizacion.en_curso) { clearInterval(t); toast(d.actualizacion.mensaje, 5000); S.meta = await api("/api/meta"); estadoDatos(); }
  }, 1500);
}

// ---------------------------------------------------------------- pestañas y ayuda
function activarPestana(p) {
  $$(".pestana").forEach((b) => b.classList.toggle("activa", b.dataset.p === p));
  $$(".vista").forEach((v) => v.classList.toggle("oculto", v.id !== `p-${p}`));
  if (p === "builds") cargarBuilds();
  if (p === "comparador") pintarComparador();
}
function pintarComo() {
  $("#panelComo").innerHTML = `
  <h3>Cómo puntúa Fragua</h3>
  <p>La puntuación está en <b>puntos ≈ dominio útil</b>. Todo lo que ves sale de un evaluador exacto; el optimizador es un modelo de programación entera (OR-Tools + SCIP) que prueba todas las combinaciones válidas.</p>
  <h4>Daño efectivo (EM)</h4>
  <span class="formula">EM normal  = (D + 100) × (1 + %DI/100) − 100
EM crítico = (D + Dcrít + 100) × (1 + (%DI + %DIcrít)/100) × 1,25 − 100
EM         = EM normal + %crítico × (EM crítico − EM normal)</span>
  <p>D = media del dominio de tus elementos + dominio de tu estilo (melé, distancia o la media) + espalda × % de golpes por la espalda + berserker × % de tiempo con PV &lt; 50 %. La maestría «en N elementos» vale N/k si usas k elementos.</p>
  <h4>Supervivencia</h4>
  <span class="formula">PV efectivos = PV / ((1 − %res) × (1 − 0,2 × %anticipación))     con  %res = 1 − 0,8^(res/100), tope 90 %
puntos = λ × R × ln(PV efectivos / PV base)</span>
  <p>R es tu daño efectivo de referencia (se fija con el primer set encontrado y se ajusta hasta que coincide con el del set final). Con λ = 0,6 (Equilibrado), un 1 % más de PV efectivos vale lo mismo que un 0,6 % más de daño. Tanque ×2, PvP ×1,6, estilo melé ×1,25 (recibes más golpes).</p>
  <h4>Condiciones y perfil de clase</h4>
  <p>Las condiciones de equipo de los objetos (p. ej. «PW máx. ≤ 4») se respetan sobre la ficha fuera de combate. Con «combates cortos» (automático desde nivel 200) los bonus del turno siguiente valen un 20 %. El Belíade gasta mucho PW: Temporización no le suma y Fuerza bruta sí (limitada a nivel 2).</p>
  <p>Con «Adaptar el set a la clase» cada clase tiene sus pesos: ${S.meta.clases.filter((c) => c.perfil).map((c) => `<b>${esc(c.nombre)}</b>, ${esc(c.perfil.nota)}`).join("; ")}. Feca, Osamodas, Zurcarák, Pandawa y Zobal usan los pesos generales.</p>
  <h4>Utilidades</h4>
  <p>PA, PM, alcance y PW por encima de tu mínimo, placaje, esquiva, iniciativa, voluntad y armadura dada/recibida valen una fracción de R por punto (p. ej. 1 PA ≈ 8 % de R). A partir de 1,5 veces tu nivel de placaje y 3 de esquiva (3 y 5 en tanque y PvP), cada punto vale solo un 10 %. Los pesos exactos están en <code>fragua/reglas/perfiles.py</code>.</p>
  <h4>Set opti</h4>
  <p>Cada pieza con engarces lleva 4 runas. Sin blancos, los colores de las runas tienen que contener el patrón de la sublimación clásica (rojo ■, verde ⬟, azul ▲); con blancos vale cualquiera. Las runas valen el doble en ciertos huecos (p. ej. dominio de melé en casco y capa). Las sublimaciones del mismo efecto se acumulan hasta su nivel máximo; las épicas y de reliquia van en el objeto épico y de reliquia. Se prueban dos arquetipos: <b>estándar</b> y <b>elemental puro</b> (dominios secundarios ≤ 0, para Inflexibilidad II, Neutralidad…).</p>
  <h4>Lo que no se modela</h4>
  <ul><li>Sublimaciones y efectos especiales situacionales (al matar, al recibir daño, cada X hechizos…): se muestra su texto (de la Wakfu Wiki) pero no puntúan. Los textos que no se pueden pasar enteros al español aparecen en inglés con la etiqueta «EN».</li>
  <li>Pasivas de clase, comida, bonus de gremio y crítico base. (Los conjuntos no tienen bonus en la versión actual.)</li>
  <li>Dominio «objetivo único» y «zona» de las runas nuevas (el JSON las publica como efecto vacío).</li></ul>
  <p class="ayuda">Detalle completo y fuentes: <code>docs/REGLAS.md</code>.</p>`;
}

// ---------------------------------------------------------------- inicio
async function iniciar() {
  try { S.meta = await api("/api/meta"); }
  catch (e) { $("#vacio").innerHTML = `<h3>No hay datos del juego</h3><p>${esc(e.message)}</p>`; return; }
  const guardado = leerLocal();
  // antes el daño indirecto vacío se guardaba como 0: ahora vacío = automático según la clase
  if (guardado && !guardado.ind_auto && !guardado.uso_indirecto) guardado.uso_indirecto = null;
  // hasta la 1.4.1 se heredaban la escala y el arquetipo del último build abierto
  if (guardado && "em_ref" in guardado) { delete guardado.em_ref; guardado.arquetipo = "auto"; guardado.tiempo_max = null; }
  if (guardado) S.pet = { ...S.pet, ...guardado, ind_auto: true };
  if (!S.meta.clases.some((c) => c.clave === S.pet.clase)) S.pet.clase = "yopuka";
  $("#verApp").textContent = S.meta.version_app ? `v${S.meta.version_app}` : "";
  pintarControles();
  pintarComo();
  $("#selGrupo").innerHTML += [...new Set(S.meta.huecos.map((h) => h.grupo))].map((g) => `<option value="${g}">${esc(S.meta.huecos.find((h) => h.grupo === g).etiqueta.replace(/ \d$/, ""))}</option>`).join("");
  $("#btnOptimizar").onclick = optimizar;
  $("#txtNotas").oninput = escribirNotas; estadoNotas();
  $("#pestanas").onclick = (e) => { const b = e.target.closest(".pestana"); if (b) activarPestana(b.dataset.p); };
  $("#txtBuscar").oninput = () => { clearTimeout(tBuscar); tBuscar = setTimeout(buscar, 250); };
  $("#selGrupo").onchange = buscar; $("#chkHastaNivel").onchange = buscar;
  engancharAcciones();
  estadoDatos();
  const m = location.hash.match(/#b=([\w-]+)/);
  if (m) { try { await cargarPaquete(b64.dec(m[1]), "Build cargado desde el enlace."); } catch (e) { toast("Enlace no válido: " + e.message, 5000); } }
}
iniciar();
