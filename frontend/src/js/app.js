"use strict";

const porId = (id) => document.getElementById(id);
const portal = document.body.dataset.portal;
const vista = porId("seccionVista");
const empresa = "Empresa Transportista";
const evaluador = "Evaluador MTC";
const responsable = "Responsable MTC";
const sutran = "SUTRAN";
const cargas = ["Carga_General", "MatPel_Peligrosos", "Envios_Rapidos", "Dinero_Valores"];
const licencias = ["A-IIb", "A-IIIa", "A-IIIb", "A-IIIc"];
const accionesTramite = {
  "Autorizacion inicial": ["Incorporar_Flota"],
  Renovacion: ["Renovacion_TUCE"],
  Modificacion: ["Retiro_Flota"],
  "Incremento vehicular": ["Incorporar_Flota"],
  "Sustitucion vehicular": ["Sustitucion_Flota", "Retiro_Flota"],
};
let sesion;
let seccion;
let revision = 0;
let temporizador;

function nodo(etiqueta, texto, clase) {
  const elemento = document.createElement(etiqueta);
  if (texto !== undefined) elemento.textContent = texto;
  if (clase) elemento.className = clase;
  return elemento;
}

function avisar(texto, error = false) {
  const aviso = porId("mensaje");
  clearTimeout(temporizador);
  aviso.textContent = texto;
  aviso.classList.toggle("error", error);
  aviso.hidden = false;
  if (!error) temporizador = setTimeout(() => { aviso.hidden = true; }, 4500);
}

async function api(ruta, metodo = "GET", datos, archivos = [], token = sesion?.token) {
  const cabeceras = token ? {Authorization: "Bearer " + token} : {};
  let cuerpo;
  if (archivos.length) {
    cuerpo = new FormData();
    cuerpo.append("datos", JSON.stringify(datos ?? {}));
    for (const [campo, archivo] of archivos) cuerpo.append(campo, archivo);
  } else if (datos !== undefined) {
    cabeceras["Content-Type"] = "application/json";
    cuerpo = JSON.stringify(datos);
  }
  const respuesta = await fetch("/api" + ruta, {method: metodo, headers: cabeceras, body: cuerpo});
  if (!respuesta.ok) {
    const error = await respuesta.json().catch(() => ({}));
    if (respuesta.status === 401 && sesion) cerrar();
    throw new Error(typeof error.detail === "string" ? error.detail : "Revise los datos ingresados.");
  }
  return ruta.includes("/documentos/") ? respuesta.blob() : respuesta.json();
}

function boton(texto, accion, clase = "secundario") {
  const elemento = nodo("button", texto, clase);
  elemento.type = "button";
  elemento.addEventListener("click", async () => {
    elemento.disabled = true;
    try { await accion(); }
    catch (error) { avisar(error.message, true); }
    finally { elemento.disabled = false; }
  });
  return elemento;
}

function panel(contenedor, titulo) {
  const caja = nodo("section", undefined, "panel");
  caja.append(nodo("h2", titulo));
  contenedor.append(caja);
  return caja;
}

function abrir(contenedor, titulo) {
  const caja = nodo("details");
  caja.append(nodo("summary", titulo));
  contenedor.append(caja);
  return caja;
}

function valor(dato) {
  return String(dato ?? "—").replaceAll("_", " ");
}

function ficha(caja, datos, campos) {
  const lista = nodo("dl");
  for (const [clave, etiqueta] of Object.entries(campos)) {
    const columna = nodo("div");
    columna.append(nodo("dt", etiqueta), nodo("dd", valor(typeof datos[clave] === "object" && datos[clave] !== null ? Object.values(datos[clave]).join(" · ") : datos[clave])));
    lista.append(columna);
  }
  caja.append(lista);
}

function tabla(caja, filas, campos, detalle) {
  if (!filas.length) {
    caja.append(nodo("p", "No hay registros.", "vacio"));
    return;
  }
  const superficie = nodo("div", undefined, "tabla");
  const elemento = nodo("table");
  const cabecera = elemento.createTHead().insertRow();
  for (const etiqueta of [...Object.values(campos), ...(detalle ? ["Acción"] : [])]) {
    const encabezado = nodo("th", etiqueta);
    encabezado.scope = "col";
    cabecera.append(encabezado);
  }
  const cuerpo = elemento.createTBody();
  for (const fila of filas) {
    const renglon = cuerpo.insertRow();
    for (const clave of Object.keys(campos)) renglon.insertCell().textContent = valor(fila[clave]);
    if (detalle) renglon.insertCell().append(boton("Ver detalle", () => detalle(fila)));
  }
  superficie.append(elemento);
  caja.append(superficie);
}

function campo(nombre, titulo, tipo = "text", opciones = {}) {
  return {nombre, titulo, tipo, ...opciones};
}
const elegir = (nombre, titulo, lista, opcional = false) => campo(nombre, titulo, "select", {lista, opcional});
const archivo = (nombre, titulo, opciones) => campo(nombre, titulo, "file", opciones);
const fechaActual = () => new Intl.DateTimeFormat("sv-SE", {timeZone: "America/Lima"}).format(new Date());

function entrada(configuracion, valores) {
  const {nombre, titulo, tipo, lista, opcional, multiple, aceptar, maximo, paso} = configuracion;
  const etiqueta = nodo("label", titulo, ["file", "textarea"].includes(tipo) ? "extenso" : "");
  const control = nodo(["select", "textarea"].includes(tipo) ? tipo : "input");
  if (control.tagName === "INPUT") control.type = tipo;
  control.name = nombre;
  control.required = !opcional;
  if (maximo) control.maxLength = maximo;
  if (paso) control.step = paso;
  if (tipo === "file") {
    control.accept = aceptar ?? ".pdf,.png,.jpg,.jpeg";
    control.multiple = Boolean(multiple);
  }
  if (tipo === "password") control.autocomplete = "new-password";
  if (lista) {
    control.append(new Option(opcional ? "Sin seleccionar" : "Seleccione", ""));
    for (const opcion of lista) {
      const [codigo, texto] = Array.isArray(opcion) ? opcion : [opcion, valor(opcion)];
      control.append(new Option(texto, codigo));
    }
  }
  if (tipo !== "file" && valores?.[nombre] != null) control.value = valores[nombre];
  etiqueta.append(control);
  return etiqueta;
}

function formulario(caja, campos, guardar, {valores, titulo = "Guardar", extra} = {}) {
  const forma = nodo("form");
  const grupo = nodo("div", undefined, "campos");
  for (const configuracion of campos) grupo.append(entrada(configuracion, valores));
  forma.append(grupo);
  if (extra) forma.append(extra);
  const enviar = nodo("button", titulo);
  enviar.type = "submit";
  forma.append(enviar);
  forma.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    enviar.disabled = true;
    try {
      const datos = {};
      const archivos = [];
      for (const {nombre, tipo} of campos) {
        const control = forma.elements[nombre];
        if (control.disabled) continue;
        if (tipo !== "file") datos[nombre] = control.value;
        else for (const elemento of control.files) {
          if (elemento.size > 10 * 1024 * 1024) throw new Error("Cada archivo admite hasta 10 MiB.");
          archivos.push([nombre, elemento]);
        }
      }
      await guardar(datos, archivos);
    } catch (error) { avisar(error.message, true); }
    finally { enviar.disabled = false; }
  });
  caja.append(forma);
  return forma;
}

function activar(forma, nombre, visible) {
  const control = forma.elements[nombre];
  control.closest("label").hidden = !visible;
  control.disabled = !visible;
  control.required = visible;
}

function descargar(caja, ruta, documentos) {
  if (!documentos.length) return;
  const acciones = nodo("div", undefined, "acciones");
  for (const [titulo, referencia] of documentos) acciones.append(boton(titulo, async () => {
    const datos = await api(ruta + "/documentos/" + encodeURIComponent(referencia));
    const direccion = URL.createObjectURL(datos);
    const enlace = nodo("a");
    enlace.href = direccion;
    enlace.download = referencia;
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(direccion), 1000);
  }));
  caja.append(acciones);
}

function cerrar() {
  sesion = null;
  revision += 1;
  vista.replaceChildren();
  porId("espacioTrabajo").hidden = true;
  porId("acceso").hidden = false;
  porId("mensaje").hidden = true;
  porId("inicioSesion").elements.correoElectronico.focus();
}

async function mostrar(nombre, detalle) {
  const turno = ++revision;
  seccion = nombre;
  porId("tituloVista").textContent = nombre;
  porId("tituloVista").focus();
  for (const enlace of porId("navegacion").children) {
    if (enlace.textContent === nombre) enlace.setAttribute("aria-current", "page");
    else enlace.removeAttribute("aria-current");
  }
  vista.replaceChildren(nodo("p", "Cargando…", "vacio"));
  const contenido = nodo("div");
  try {
    await (detalle ?? vistas[nombre])(contenido);
    if (turno === revision) vista.replaceChildren(contenido);
  } catch (error) {
    if (turno === revision) vista.replaceChildren(nodo("p", error.message), boton("Reintentar", () => mostrar(nombre, detalle)));
  }
}

function volver(caja, titulo) {
  caja.append(boton(titulo, () => mostrar(seccion)));
}

function guardar(ruta, metodo, mensaje, refrescar = () => mostrar(seccion)) {
  return async (datos, archivos) => {
    await api(ruta, metodo, datos, archivos);
    await refrescar();
    avisar(mensaje);
  };
}

const contacto = [campo("telefono", "Teléfono", "tel"), campo("correoElectronico", "Correo electrónico", "email")];
const representante = [
  campo("dniRepresentanteLegal", "DNI del representante", "text", {maximo: 8}),
  campo("nombresRepresentanteLegal", "Nombres del representante"),
  campo("apellidosRepresentanteLegal", "Apellidos del representante"),
  campo("cargoRepresentanteLegal", "Cargo del representante"),
];
const modalidad = [["Mercancias_General", "Mercancías generales"], ["Mercancias_MatPel", "Materiales peligrosos"], "Mixto"];

async function verEmpresa(contenido) {
  const datos = await api("/empresa");
  ficha(panel(contenido, datos.razonSocial), datos, {
    ruc: "RUC", domicilioFiscal: "Domicilio fiscal", modalidadServicio: "Modalidad",
    nombresRepresentanteLegal: "Representante", apellidosRepresentanteLegal: "Apellidos", estadoRegistro: "Estado",
  });
  formulario(panel(contenido, "Datos de contacto"), contacto,
    guardar("/empresa/contacto", "PATCH", "Contacto actualizado."), {valores: datos});
}

const camposVehiculo = [
  elegir("categoriaVehicular", "Categoría", ["N1", "N2", "N3", "O1", "O2", "O3", "O4"]),
  campo("configuracionVehicular", "Configuración"), elegir("tipoCarroceria", "Carrocería", ["Furgon", "Plataforma", "Cisterna", "Tolva", "Sider", "Baranda", "Bona"]),
  campo("marca", "Marca"), campo("modelo", "Modelo"), campo("anioFabricacion", "Año", "number"),
  campo("numeroEjes", "Ejes", "number"), campo("pesoNetoKg", "Peso neto (kg)", "number", {paso: ".01"}),
  campo("cargaUtilKg", "Carga útil (kg)", "number", {paso: ".01", opcional: true}),
  elegir("modalidadTenencia", "Tenencia", ["Propiedad", "Leasing Financiero", "Arrendamiento"]),
  campo("numeroSoat", "Número de SOAT o CAT"), campo("fechaVencimientoSoat", "Vencimiento SOAT o CAT", "date"),
  campo("numeroCitv", "Número de CITV"), campo("fechaVencimientoCitv", "Vencimiento CITV", "date"),
  campo("fechaVencimientoCitvComp", "Vencimiento CITV complementario", "date", {opcional: true}),
];
const camposConductor = [
  campo("nombres", "Nombres"), campo("apellidos", "Apellidos"),
  elegir("categoriaLicencia", "Licencia", [...licencias, ["A-IV_Especial_MatPel", "A-IV especial MatPel"]]),
  elegir("categoriaLicenciaBase", "Categoría base", licencias),
  campo("fechaVencimientoLicenciaBase", "Vencimiento de licencia base", "date"),
  campo("fechaVencimientoLicencia", "Vencimiento de licencia o autorización especial", "date"),
];

function editarFlota(caja, vehiculo, entidad) {
  const campos = [...(vehiculo ? camposVehiculo : camposConductor)];
  const id = entidad?.[vehiculo ? "idVehiculo" : "idConductor"];
  if (id) campos.push(elegir("estadoRegistro", "Estado", vehiculo ? ["Registrado", "Retirado", "Dado de baja"] : ["Registrado", "Desvinculado", "Inactivo"]));
  else campos.unshift(...(vehiculo ? [campo("placa", "Placa", "text", {maximo: 6}), campo("numeroChasisVin", "VIN o chasis", "text", {maximo: 17})] :
    [campo("dniConductor", "DNI", "text", {maximo: 8})]));
  campos.push(archivo("documentos", "Documentos habilitantes", {opcional: true, multiple: true}));
  const ruta = "/flota/" + (vehiculo ? "vehiculos" : "conductores") + (id ? "/" + id : "");
  const forma = formulario(caja, campos, guardar(ruta, id ? "PATCH" : "POST", "Padrón actualizado."), {valores: entidad});
  if (!vehiculo) {
    const configurar = () => {
      const matpel = forma.elements.categoriaLicencia.value === "A-IV_Especial_MatPel";
      activar(forma, "categoriaLicenciaBase", matpel);
      activar(forma, "fechaVencimientoLicenciaBase", matpel);
    };
    forma.elements.categoriaLicencia.addEventListener("change", configurar);
    configurar();
  }
}

async function verFlota(contenido) {
  const {vehiculos, conductores, alertas} = await api("/flota");
  const nombres = {fechaVencimientoSoat: "SOAT o CAT", fechaVencimientoCitv: "CITV",
    fechaVencimientoCitvComp: "CITV complementario", fechaVencimientoLicencia: "Licencia o autorización especial",
    fechaVencimientoLicenciaBase: "Licencia base"};
  tabla(panel(contenido, "Alertas de vigencia"), alertas.map((fila) => ({...fila, documento: nombres[fila.documento]})),
    {registro: "Registro", documento: "Documento", fechaVencimiento: "Vencimiento", estado: "Estado"});
  function detalle(entidad, vehiculo) {
    return mostrar(seccion, (caja) => {
      volver(caja, "Volver al padrón");
      const tarjeta = panel(caja, vehiculo ? entidad.placa : entidad.nombres + " " + entidad.apellidos);
      descargar(tarjeta, "/flota", (entidad.documentos ?? []).map((ref, indice) => ["Documento " + (indice + 1), ref]));
      editarFlota(tarjeta, vehiculo, entidad);
    });
  }
  const cajaVehiculos = panel(contenido, "Vehículos");
  tabla(cajaVehiculos, vehiculos, {placa: "Placa", categoriaVehicular: "Categoría", estadoRegistro: "Estado"}, (fila) => detalle(fila, true));
  editarFlota(abrir(cajaVehiculos, "Registrar vehículo"), true);
  const cajaConductores = panel(contenido, "Conductores");
  tabla(cajaConductores, conductores, {dniConductor: "DNI", nombres: "Nombres", apellidos: "Apellidos", categoriaLicencia: "Licencia", estadoRegistro: "Estado"},
    (fila) => detalle(fila, false));
  editarFlota(abrir(cajaConductores, "Registrar conductor"), false);
}

const columnasSolicitud = {numeroExpediente: "Expediente", tipoTramite: "Trámite", estadoSolicitud: "Estado", fechaPresentacion: "Presentación"};

async function verSolicitudes(contenido) {
  const [solicitudes, autorizaciones, flota] = await Promise.all([api("/solicitudes"), api("/autorizaciones"), api("/flota")]);
  tabla(panel(contenido, "Expedientes presentados"), solicitudes, columnasSolicitud, (fila) => verSolicitud(fila.idSolicitud));
  prepararSolicitud(abrir(panel(contenido, "Presentar solicitud"), "Nuevo trámite"), autorizaciones, flota);
}

function prepararSolicitud(caja, autorizaciones, flota) {
  const unidades = nodo("fieldset");
  const filas = nodo("div");
  unidades.append(nodo("legend", "Vehículos del trámite"), filas);
  const cambios = [["flota", "Retiro de vehículos"], ["tipoCarga", "Tipo de carga"], ["razonSocial", "Razón social"],
    ["domicilioFiscal", "Domicilio fiscal"], ["representanteLegal", "Representante legal"]];
  const opciones = autorizaciones.filter((fila) => fila.estadoAutorizacion === "Vigente")
    .map((fila) => [fila.idAutorizacion, fila.numeroRegistro ?? fila.idAutorizacion]);
  const forma = formulario(caja, [
    elegir("tipoTramite", "Trámite", Object.keys(accionesTramite)), elegir("tipoCarga", "Carga", cargas),
    elegir("idAutorizacion", "Autorización vigente", opciones), campo("descripcionPeticion", "Petición", "textarea", {maximo: 500}),
    elegir("campoCambio", "Dato que desea modificar", cambios), campo("valorCambio", "Nuevo valor"), ...representante,
    archivo("sustento", "Sustento"), archivo("planContingencia", "Plan de contingencia"), archivo("registroHidrocarburos", "Registro de hidrocarburos"),
  ], async ({campoCambio, valorCambio, ...datos}, adjuntos) => {
    datos.vehiculos = [...filas.children].map((fila) => Object.fromEntries([...fila.querySelectorAll("select")]
      .filter((control) => control.value).map((control) => [control.name, control.value])));
    if (campoCambio && campoCambio !== "flota") {
      let nuevo = valorCambio;
      if (campoCambio === "tipoCarga") nuevo = datos.tipoCarga;
      if (campoCambio === "representanteLegal") nuevo = Object.fromEntries(representante.map(({nombre}) => [nombre, datos[nombre]]));
      datos.cambioSolicitado = {campo: campoCambio, valor: nuevo};
    }
    const ruta = campoCambio ? "/autorizaciones/" + datos.idAutorizacion + "/modificaciones" : "/solicitudes";
    await guardar(ruta, "POST", "Solicitud presentada.")(datos, adjuntos);
  }, {titulo: "Presentar solicitud", extra: unidades});

  function agregarUnidad() {
    const fila = nodo("div", undefined, "campos unidad");
    fila.append(
      entrada(elegir("idVehiculo", "Vehículo", flota.vehiculos.map((unidad) => [unidad.idVehiculo, unidad.placa]))),
      entrada(elegir("accionSolicitada", "Acción", accionesTramite[forma.elements.tipoTramite.value] ?? [])),
      entrada(elegir("idConductor", "Conductor", flota.conductores.filter((persona) => persona.estadoRegistro === "Registrado")
        .map((persona) => [persona.idConductor, persona.nombres + " " + persona.apellidos]), true)),
      boton("Quitar vehículo", () => fila.remove()),
    );
    filas.append(fila);
  }
  unidades.append(boton("Añadir vehículo", agregarUnidad));
  function configurar() {
    const tramite = forma.elements.tipoTramite.value;
    const modificacion = tramite === "Modificacion";
    const cambio = forma.elements.campoCambio.value;
    const matpel = forma.elements.tipoCarga.value === "MatPel_Peligrosos";
    activar(forma, "idAutorizacion", Boolean(tramite && tramite !== "Autorizacion inicial"));
    activar(forma, "campoCambio", modificacion);
    activar(forma, "valorCambio", modificacion && ["razonSocial", "domicilioFiscal"].includes(cambio));
    for (const {nombre} of representante) activar(forma, nombre, modificacion && cambio === "representanteLegal");
    activar(forma, "planContingencia", matpel);
    activar(forma, "registroHidrocarburos", matpel);
    unidades.hidden = !tramite;
  }
  for (const nombre of ["tipoTramite", "tipoCarga", "campoCambio"]) forma.elements[nombre].addEventListener("change", configurar);
  forma.elements.tipoTramite.addEventListener("change", () => {
    filas.replaceChildren();
    if (["Autorizacion inicial", "Incremento vehicular", "Sustitucion vehicular"].includes(forma.elements.tipoTramite.value)) agregarUnidad();
  });
  configurar();
}

async function verBandeja(contenido) {
  const registros = await api("/personal/bandeja");
  const titulo = sesion.rol === responsable ? "Expedientes listos para resolución" : "Expedientes por evaluar";
  tabla(panel(contenido, titulo), registros, columnasSolicitud, (fila) => verSolicitud(fila.idSolicitud));
}

function verSolicitud(id) {
  return mostrar(seccion, async (contenido) => {
    const ruta = "/solicitudes/" + id;
    const {solicitud, vehiculos, observaciones, resoluciones} = await api(ruta);
    const refrescar = () => verSolicitud(id);
    const pendiente = !solicitud.fechaConclusionEvaluacion && !["Aprobada", "Denegada", "Borrador"].includes(solicitud.estadoSolicitud);
    volver(contenido, "Volver a expedientes");
    const caja = panel(contenido, "Expediente " + solicitud.numeroExpediente);
    ficha(caja, solicitud, {...columnasSolicitud, tipoCarga: "Carga", fechaConclusionEvaluacion: "Cierre de evaluación", descripcionPeticion: "Petición"});
    if (solicitud.cambioSolicitado) ficha(caja, solicitud.cambioSolicitado, {campo: "Dato solicitado", valor: "Nuevo valor"});
    descargar(caja, ruta, (solicitud.archivosAdjuntos ?? []).map(({tipo, referencia}) => ["Descargar " + tipo, referencia]));
    verResoluciones(caja, resoluciones, ruta);
    const unidades = panel(contenido, "Vehículos del expediente");
    tabla(unidades, vehiculos, {idVehiculo: "Código", accionSolicitada: "Acción", resultadoEvaluacion: "Resultado", comentarioEvaluacion: "Comentario"});
    if (pendiente && sesion.rol === evaluador) for (const unidad of vehiculos) {
      formulario(abrir(unidades, "Evaluar vehículo " + unidad.idVehiculo), [
        elegir("resultadoEvaluacion", "Resultado", ["Conforme", "Observado", "Rechazado"]),
        campo("comentarioEvaluacion", "Comentario", "textarea", {opcional: true}),
      ], guardar("/personal" + ruta + "/vehiculos/" + unidad.idSolicitudVehicular, "PATCH", "Evaluación guardada.", refrescar), {valores: unidad});
    }
    const cajaObservaciones = panel(contenido, "Observaciones");
    for (const observacion of observaciones) verObservacion(cajaObservaciones, observacion, ruta, pendiente, refrescar);
    if (!observaciones.length) cajaObservaciones.append(nodo("p", "No hay observaciones.", "vacio"));
    if (pendiente && sesion.rol === evaluador) {
      formulario(abrir(cajaObservaciones, "Registrar observación"), [
        campo("requisitoObservado", "Requisito observado"), campo("detalleObservacion", "Detalle", "textarea"),
        campo("fechaLimiteSubsanacion", "Fecha límite", "date"),
      ], guardar("/personal" + ruta + "/observaciones", "POST", "Observación registrada.", refrescar));
      panel(contenido, "Cierre de evaluación").append(boton("Concluir evaluación",
        () => guardar("/personal" + ruta + "/conclusion", "POST", "Evaluación concluida.", refrescar)(), ""));
    }
    if (sesion.rol === responsable && solicitud.fechaConclusionEvaluacion && !resoluciones.length) {
      prepararResolucion(panel(contenido, "Registrar resolución"), solicitud, ruta, refrescar);
    }
  });
}

function verObservacion(caja, observacion, ruta, pendiente, refrescar) {
  const detalle = abrir(caja, observacion.requisitoObservado + " · " + observacion.estadoObservacion);
  ficha(detalle, observacion, {detalleObservacion: "Detalle", fechaLimiteSubsanacion: "Plazo",
    fechaSubsanacion: "Fecha de subsanación", comentarioEvaluacion: "Respuesta del evaluador"});
  const archivos = (observacion.historialSubsanaciones ?? []).map((intento, indice) =>
    ["Subsanación anterior " + (indice + 1), intento.referenciaArchivoSubsanacion]);
  if (observacion.referenciaArchivoSubsanacion) archivos.push(["Subsanación actual", observacion.referenciaArchivoSubsanacion]);
  descargar(detalle, ruta, archivos);
  const rutaObservacion = "/observaciones/" + observacion.idObservacion;
  const porRevisar = observacion.fechaSubsanacion && !observacion.fechaEvaluacionSubsanacion;
  if (pendiente && sesion.rol === empresa && !porRevisar && observacion.estadoObservacion !== "Subsanada" && observacion.fechaLimiteSubsanacion >= fechaActual()) {
    formulario(detalle, [archivo("archivoCorrectivo", "Archivo correctivo")],
      guardar(rutaObservacion + "/subsanaciones", "POST", "Subsanación presentada.", refrescar), {titulo: "Enviar subsanación"});
  }
  if (pendiente && sesion.rol === evaluador && porRevisar) formulario(detalle, [
    elegir("resultadoRevision", "Resultado", ["Subsanada", "Mantenida"]),
    campo("comentarioEvaluacion", "Comentario", "textarea", {opcional: true}),
  ], guardar("/personal" + rutaObservacion, "PATCH", "Subsanación revisada.", refrescar));
}

const camposResolucion = [
  campo("numeroResolucion", "Número de resolución"), campo("fechaEmision", "Fecha de emisión", "date"),
  campo("fundamentoDecision", "Fundamento", "textarea"), archivo("archivoPdf", "Resolución en PDF", {aceptar: ".pdf"}),
];

function prepararResolucion(caja, solicitud, ruta, refrescar) {
  const decisiones = {"Autorizacion inicial": ["Otorgar"], Renovacion: ["Renovar"], Modificacion: ["Modificar", "Retirar_Habilitacion"],
    "Incremento vehicular": ["Habilitar_Vehiculo"], "Sustitucion vehicular": ["Habilitar_Vehiculo"]};
  const forma = formulario(caja, [
    elegir("tipoDecision", "Decisión", [...decisiones[solicitud.tipoTramite], "Denegar"]), ...camposResolucion,
    campo("numeroRegistro", "Número de registro"), campo("fechaInicioVigencia", "Inicio de vigencia", "date"),
    campo("fechaFinVigencia", "Fin de vigencia", "date"),
  ], guardar("/personal" + ruta + "/resoluciones", "POST", "Resolución registrada.", refrescar), {valores: {fechaEmision: fechaActual()}});
  function configurar() {
    const decision = forma.elements.tipoDecision.value;
    activar(forma, "numeroRegistro", decision === "Otorgar");
    for (const nombre of ["fechaInicioVigencia", "fechaFinVigencia"]) activar(forma, nombre, ["Otorgar", "Renovar"].includes(decision));
  }
  forma.elements.tipoDecision.addEventListener("change", configurar);
  configurar();
}

function verResoluciones(caja, resoluciones, ruta) {
  for (const resolucion of resoluciones) {
    const detalle = abrir(caja, "Resolución " + resolucion.numeroResolucion);
    ficha(detalle, resolucion, {tipoDecision: "Decisión", fechaEmision: "Fecha de emisión",
      fundamentoDecision: "Fundamento", codigoVerificacion: "Código de verificación"});
    if (resolucion.detalleCambios?.antes && resolucion.detalleCambios?.despues) {
      const campos = {tipoCarga: "Carga", fechaInicioVigencia: "Inicio", fechaFinVigencia: "Fin", flotaHabilitada: "Vehículos"};
      if (typeof resolucion.detalleCambios.antes === "string") {
        ficha(detalle, resolucion.detalleCambios, {antes: "Estado anterior", despues: "Estado resultante"});
      } else {
        detalle.append(nodo("h3", "Registro anterior"));
        ficha(detalle, resolucion.detalleCambios.antes, campos);
        detalle.append(nodo("h3", "Registro resultante"));
        ficha(detalle, resolucion.detalleCambios.despues, campos);
      }
    }
    descargar(detalle, ruta, [["Descargar resolución", resolucion.referenciaArchivoPdf]]);
  }
}

async function verAutorizaciones(contenido) {
  const registros = await api("/autorizaciones");
  tabla(panel(contenido, "Registro de autorizaciones"), registros, {numeroRegistro: "Registro", tipoCarga: "Carga",
    estadoAutorizacion: "Estado", fechaFinVigencia: "Vencimiento"}, ({idAutorizacion}) => mostrar(seccion, async (detalle) => {
    const ruta = "/autorizaciones/" + idAutorizacion;
    const {autorizacion, resoluciones} = await api(ruta);
    volver(detalle, "Volver a autorizaciones");
    const caja = panel(detalle, autorizacion.numeroRegistro ?? idAutorizacion);
    ficha(caja, autorizacion, {idAutorizacion: "Código", estadoAutorizacion: "Estado", tipoTitulo: "Título",
      fechaInicioVigencia: "Inicio", fechaFinVigencia: "Fin", flotaHabilitada: "Vehículos habilitados"});
    verResoluciones(caja, resoluciones, ruta);
  }));
}

async function verActas(contenido) {
  const registros = await api("/personal/actas");
  const caja = panel(contenido, "Actas registradas");
  tabla(caja, registros, {numeroActa: "Acta", fechaIntervencion: "Intervención", estadoAtencion: "Atención"}, verActa);
  if (sesion.rol !== sutran) return;
  const autorizaciones = await api("/autorizaciones");
  formulario(abrir(caja, "Registrar acta"), [
    campo("numeroActa", "Número de acta"), elegir("idAutorizacion", "Autorización",
      autorizaciones.map((fila) => [fila.idAutorizacion, fila.numeroRegistro ?? fila.idAutorizacion]), true),
    campo("idVehiculo", "Código de vehículo", "text", {maximo: 4, opcional: true}),
    campo("idConductor", "Código de conductor", "text", {maximo: 4, opcional: true}),
    campo("fechaIntervencion", "Fecha y hora en Lima", "datetime-local"), campo("lugarIntervencion", "Lugar", "text", {opcional: true}),
    campo("descripcionHallazgos", "Hallazgos", "textarea", {maximo: 1000}),
  ], guardar("/personal/actas", "POST", "Acta registrada."));
}

function verActa(acta) {
  return mostrar(seccion, (contenido) => {
    volver(contenido, "Volver a actas");
    ficha(panel(contenido, "Acta " + acta.numeroActa), {...acta, decisionActa: acta.estadoAtencion === "Atendida" ? acta.decisionActa : null},
      {estadoAtencion: "Estado", fechaIntervencion: "Fecha", lugarIntervencion: "Lugar", descripcionHallazgos: "Hallazgos",
        idAutorizacion: "Autorización", idVehiculo: "Vehículo", idConductor: "Conductor", decisionActa: "Decisión", fundamentoDecision: "Fundamento"});
    if (sesion.rol !== responsable || !["Recibida", "En evaluacion"].includes(acta.estadoAtencion)) return;
    const decisiones = acta.idAutorizacion ? ["Sin_Sancion", "Suspension", "Cancelacion"] : ["Sin_Sancion"];
    const forma = formulario(panel(contenido, "Registrar decisión"), [
      elegir("decisionActa", "Decisión", decisiones), ...camposResolucion,
    ], guardar("/personal/actas/" + acta.idActa + "/decision", "POST", "Decisión registrada."), {valores: {fechaEmision: fechaActual()}});
    function configurar() {
      const sancion = ["Suspension", "Cancelacion"].includes(forma.elements.decisionActa.value);
      for (const nombre of ["numeroResolucion", "fechaEmision", "archivoPdf"]) activar(forma, nombre, sancion);
    }
    forma.elements.decisionActa.addEventListener("change", configurar);
    configurar();
  });
}

const vistas = {
  "Mi empresa": verEmpresa, "Flota y conductores": verFlota, "Solicitudes": verSolicitudes,
  "Autorizaciones": verAutorizaciones, "Bandeja de expedientes": verBandeja, "Actas de fiscalización": verActas,
};
const menu = {
  [empresa]: ["Mi empresa", "Flota y conductores", "Solicitudes", "Autorizaciones"],
  [evaluador]: ["Bandeja de expedientes", "Autorizaciones"],
  [responsable]: ["Bandeja de expedientes", "Actas de fiscalización", "Autorizaciones"],
  [sutran]: ["Actas de fiscalización", "Autorizaciones"],
};

porId("inicioSesion").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const forma = evento.currentTarget;
  const enviar = forma.querySelector("button");
  enviar.disabled = true;
  try {
    const ingreso = await api("/sesion", "POST", Object.fromEntries(new FormData(forma)));
    if ((portal === "empresa") !== (ingreso.rol === empresa)) throw new Error("Las credenciales corresponden al otro portal.");
    sesion = ingreso;
    forma.reset();
    porId("mensaje").hidden = true;
    porId("acceso").hidden = true;
    porId("espacioTrabajo").hidden = false;
    porId("rolSesion").textContent = sesion.rol;
    const opciones = menu[sesion.rol];
    porId("navegacion").replaceChildren(...opciones.map((nombre) => boton(nombre, () => mostrar(nombre), "")));
    mostrar(opciones[0]);
  } catch (error) { avisar(error.message, true); }
  finally { enviar.disabled = false; }
});

porId("cerrarSesion").addEventListener("click", cerrar);
if (portal === "empresa") {
  const caja = porId("registroEmpresa");
  formulario(caja, [
    campo("invitacion", "Código de invitación", "password"),
    campo("ruc", "RUC", "text", {maximo: 11}), campo("razonSocial", "Razón social"), campo("domicilioFiscal", "Domicilio fiscal"),
    ...contacto, ...representante, elegir("modalidadServicio", "Modalidad", modalidad), campo("contrasena", "Nueva contraseña", "password"),
  ], async ({invitacion, ...datos}) => {
    await api("/empresas", "POST", datos, [], invitacion);
    caja.querySelector("form").reset();
    caja.closest("details").open = false;
    porId("inicioSesion").elements.correoElectronico.value = datos.correoElectronico;
    avisar("Empresa registrada. Ya puede iniciar sesión.");
  }, {titulo: "Registrar empresa"});
}
