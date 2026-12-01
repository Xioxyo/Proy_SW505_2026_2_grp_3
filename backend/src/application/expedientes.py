from secrets import token_hex

from .empresas import TIPOS_CARGA, fecha, identificador, objeto, opcion, texto, validarRepresentante, verificarTitularidad
from .flota import validarFlota
from ..domain.entidades import EMPRESA, EVALUADOR, RESPONSABLE, ErrorNegocio, ahora
from ..domain.repositorios import UnidadTrabajo, obtener

TRAMITES = ("Autorizacion inicial", "Renovacion", "Modificacion", "Incremento vehicular", "Sustitucion vehicular")
ACCIONES = {
    "Autorizacion inicial": ("Incorporar_Flota",),
    "Renovacion": ("Renovacion_TUCE",),
    "Modificacion": ("Retiro_Flota",),
    "Incremento vehicular": ("Incorporar_Flota",),
    "Sustitucion vehicular": ("Sustitucion_Flota", "Retiro_Flota"),
}
CERRADOS = ("Aprobada", "Denegada", "Borrador")


def validarVigente(autorizacion, hoy):
    if autorizacion.estadoAutorizacion != "Vigente" or not autorizacion.fechaInicioVigencia <= hoy <= autorizacion.fechaFinVigencia:
        raise ErrorNegocio("Se requiere una autorización vigente.", 409)


class Expedientes:
    def __init__(self, unidad: UnidadTrabajo, notificar, auditar):
        self.unidad = unidad
        self.notificar = notificar
        self.auditar = auditar

    def presentarSolicitud(self, datosSolicitud, archivosAdjuntos, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        datosSolicitud = objeto(datosSolicitud)
        tipo = opcion(datosSolicitud, "tipoTramite", TRAMITES)
        carga = opcion(datosSolicitud, "tipoCarga", TIPOS_CARGA)
        hoy = ahora().date()
        titulo = texto(datosSolicitud, "descripcionPeticion", 500)
        cambio = (self.validarCambio(datosSolicitud["cambioSolicitado"], carga)
                  if tipo == "Modificacion" and datosSolicitud.get("cambioSolicitado") is not None else None)
        conAutorizacion = identificador(datosSolicitud, "idAutorizacion", opcional=tipo == "Autorizacion inicial")
        if tipo == "Autorizacion inicial" and conAutorizacion:
            raise ErrorNegocio("El trámite inicial no admite una autorización previa.")
        unidades = datosSolicitud.get("vehiculos", [])
        if not isinstance(unidades, list) or len(unidades) > 100:
            raise ErrorNegocio("Seleccione hasta cien unidades.")
        if tipo in ("Autorizacion inicial", "Incremento vehicular", "Sustitucion vehicular") and not unidades:
            raise ErrorNegocio("Seleccione los vehículos del trámite.")
        if tipo == "Modificacion" and not cambio and not unidades:
            raise ErrorNegocio("Indique el cambio solicitado o los vehículos que desea retirar.")

        with self.unidad() as repositorios:
            empresa = obtener(repositorios.empresas, usuarioAutenticado.identificador)
            if empresa.modalidadServicio == "Mercancias_General" and carga == "MatPel_Peligrosos" and tipo != "Modificacion":
                raise ErrorNegocio("La modalidad registrada no cubre MatPel.")
            if empresa.modalidadServicio == "Mercancias_MatPel" and carga != "MatPel_Peligrosos" and tipo != "Modificacion":
                raise ErrorNegocio("La modalidad registrada solo cubre MatPel.")
            autorizacion = obtener(repositorios.autorizaciones, conAutorizacion, bloquear=True) if conAutorizacion else None
            if autorizacion:
                verificarTitularidad(autorizacion, usuarioAutenticado)
                validarVigente(autorizacion, hoy)
                cambiaCarga = cambio and cambio["campo"] == "tipoCarga"
                if not cambiaCarga and autorizacion.tipoCarga != carga:
                    raise ErrorNegocio("La carga debe coincidir con la de la autorización.")
            vehiculos = self.validarUnidades(repositorios, unidades, tipo, carga, autorizacion, usuarioAutenticado, hoy)
            referencias = self.guardarAdjuntos(repositorios, archivosAdjuntos, carga)
            solicitud = repositorios.solicitudes.insertar(
                numeroExpediente=f"{hoy.year}-{token_hex(7).upper()}",
                idEmpresa=empresa.idEmpresa, dniRepresentante=empresa.dniRepresentanteLegal,
                idAutorizacion=conAutorizacion, tipoTramite=tipo, tipoCarga=carga, fechaPresentacion=hoy,
                descripcionPeticion=titulo, estadoSolicitud="Presentada",
                archivosAdjuntos=referencias, cambioSolicitado=cambio,
            )
            for unidad in vehiculos:
                repositorios.solicitudesVehiculares.insertar(
                    idSolicitud=solicitud.idSolicitud, resultadoEvaluacion="Pendiente", **unidad,
                )
        self.auditar("presentarSolicitud", usuarioAutenticado, solicitud.idSolicitud)
        return solicitud

    def solicitarModificacion(self, identificadorAutorizacion, cambioSolicitado, usuarioAutenticado):
        cambioSolicitado = objeto(cambioSolicitado)
        return self.presentarSolicitud(
            {**cambioSolicitado, "tipoTramite": "Modificacion", "idAutorizacion": identificadorAutorizacion,
             "cambioSolicitado": cambioSolicitado.get("cambioSolicitado")},
            cambioSolicitado.get("archivosAdjuntos"), usuarioAutenticado,
        )

    def listarSolicitudesEmpresa(self, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        with self.unidad() as repositorios:
            return repositorios.solicitudes.listar(idEmpresa=usuarioAutenticado.identificador)

    def bandeja(self, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EVALUADOR, RESPONSABLE)
        with self.unidad() as repositorios:
            solicitudes = repositorios.solicitudes.listar()
        if usuarioAutenticado.rol == RESPONSABLE:
            return [solicitud for solicitud in solicitudes if solicitud.fechaConclusionEvaluacion and solicitud.estadoSolicitud not in CERRADOS]
        return [solicitud for solicitud in solicitudes if not solicitud.fechaConclusionEvaluacion and solicitud.estadoSolicitud not in CERRADOS]

    def consultarSolicitud(self, identificadorSolicitud, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA, EVALUADOR, RESPONSABLE)
        with self.unidad() as repositorios:
            solicitud = obtener(repositorios.solicitudes, identificadorSolicitud)
            verificarTitularidad(solicitud, usuarioAutenticado)
            return {
                "solicitud": solicitud,
                "vehiculos": repositorios.solicitudesVehiculares.listar(idSolicitud=identificadorSolicitud),
                "observaciones": repositorios.observaciones.listar(idSolicitud=identificadorSolicitud),
                "resoluciones": repositorios.resoluciones.listar(idSolicitud=identificadorSolicitud),
            }

    def registrarObservacion(self, identificadorSolicitud, detalleObservacion, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EVALUADOR)
        detalleObservacion = objeto(detalleObservacion)
        instante = ahora()
        limite = fecha(detalleObservacion, "fechaLimiteSubsanacion")
        if limite < instante.date():
            raise ErrorNegocio("El plazo de subsanación debe ser de hoy en adelante.")
        with self.unidad() as repositorios:
            solicitud = self.solicitudAbierta(repositorios, identificadorSolicitud)
            observacion = repositorios.observaciones.insertar(
                idSolicitud=identificadorSolicitud, idEmpleado=usuarioAutenticado.identificador,
                requisitoObservado=texto(detalleObservacion, "requisitoObservado", 150),
                detalleObservacion=texto(detalleObservacion, "detalleObservacion", 500),
                fechaObservacion=instante, fechaLimiteSubsanacion=limite, estadoObservacion="Pendiente",
            )
            repositorios.solicitudes.actualizar(identificadorSolicitud, estadoSolicitud="Observada")
            empresa = obtener(repositorios.empresas, solicitud.idEmpresa)
        self.auditar("registrarObservacion", usuarioAutenticado, observacion.idObservacion)
        self.notificar(empresa.correoElectronico, "Observación registrada",
                       f"Consulte las observaciones del expediente {solicitud.numeroExpediente}.")
        return observacion

    def presentarSubsanacion(self, identificadorObservacion, archivoCorrectivo, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        instante = ahora()
        with self.unidad() as repositorios:
            solicitud, observacion = self.bloquearObservacion(repositorios, identificadorObservacion, usuarioAutenticado)
            if observacion.estadoObservacion == "Subsanada" or observacion.fechaLimiteSubsanacion < instante.date():
                raise ErrorNegocio("La observación está cerrada o su plazo venció.", 409)
            if observacion.fechaSubsanacion and not observacion.fechaEvaluacionSubsanacion:
                raise ErrorNegocio("Ya existe una subsanación pendiente de revisión.", 409)
            historial = observacion.historialSubsanaciones or []
            if observacion.fechaSubsanacion:
                historial = [*historial, {
                    "fechaSubsanacion": observacion.fechaSubsanacion.isoformat(),
                    "referenciaArchivoSubsanacion": observacion.referenciaArchivoSubsanacion,
                    "fechaEvaluacionSubsanacion": observacion.fechaEvaluacionSubsanacion.isoformat(),
                    "comentarioEvaluacion": observacion.comentarioEvaluacion,
                    "estadoObservacion": observacion.estadoObservacion,
                }]
            observacion = repositorios.observaciones.actualizar(
                identificadorObservacion, referenciaArchivoSubsanacion=repositorios.archivos.guardar(archivoCorrectivo),
                fechaSubsanacion=instante, estadoObservacion="Pendiente", fechaEvaluacionSubsanacion=None,
                comentarioEvaluacion=None, historialSubsanaciones=historial,
            )
            self.actualizarEstado(repositorios, solicitud.idSolicitud)
        self.auditar("presentarSubsanacion", usuarioAutenticado, identificadorObservacion)
        return observacion

    def evaluarSubsanacion(self, identificadorObservacion, resultadoRevision, comentarioEvaluacion, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EVALUADOR)
        resultado = opcion({"resultadoRevision": resultadoRevision}, "resultadoRevision", ("Subsanada", "Mantenida"))
        comentario = texto({"comentarioEvaluacion": comentarioEvaluacion}, "comentarioEvaluacion", 500, opcional=resultado == "Subsanada")
        with self.unidad() as repositorios:
            solicitud, observacion = self.bloquearObservacion(repositorios, identificadorObservacion, usuarioAutenticado)
            if not observacion.fechaSubsanacion or observacion.fechaEvaluacionSubsanacion:
                raise ErrorNegocio("No hay una subsanación pendiente de revisión.", 409)
            observacion = repositorios.observaciones.actualizar(
                identificadorObservacion, estadoObservacion=resultado,
                fechaEvaluacionSubsanacion=ahora(), comentarioEvaluacion=comentario,
            )
            self.actualizarEstado(repositorios, solicitud.idSolicitud)
            empresa = obtener(repositorios.empresas, solicitud.idEmpresa)
        self.auditar("evaluarSubsanacion", usuarioAutenticado, identificadorObservacion)
        self.notificar(empresa.correoElectronico, "Subsanación evaluada",
                       f"Consulte el resultado de la revisión del expediente {solicitud.numeroExpediente}.")
        return observacion

    def evaluarVehiculo(self, identificadorSolicitud, identificadorUnidad, datos, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EVALUADOR)
        resultado = opcion(datos, "resultadoEvaluacion", ("Conforme", "Observado", "Rechazado"))
        comentario = texto(datos, "comentarioEvaluacion", 500, opcional=resultado == "Conforme")
        with self.unidad() as repositorios:
            self.solicitudAbierta(repositorios, identificadorSolicitud)
            unidad = obtener(repositorios.solicitudesVehiculares, identificadorUnidad, bloquear=True)
            if unidad.idSolicitud != identificadorSolicitud:
                raise ErrorNegocio("Unidad no encontrada en el expediente.", 404)
            unidad = repositorios.solicitudesVehiculares.actualizar(
                identificadorUnidad, resultadoEvaluacion=resultado, comentarioEvaluacion=comentario,
            )
            self.actualizarEstado(repositorios, identificadorSolicitud)
        self.auditar("evaluarVehiculo", usuarioAutenticado, identificadorUnidad)
        return unidad

    def concluirEvaluacion(self, identificadorSolicitud, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EVALUADOR)
        instante = ahora()
        with self.unidad() as repositorios:
            self.solicitudAbierta(repositorios, identificadorSolicitud)
            observaciones = repositorios.observaciones.listar(idSolicitud=identificadorSolicitud, bloquear=True)
            for observacion in observaciones:
                if observacion.estadoObservacion == "Pendiente":
                    if observacion.fechaSubsanacion or observacion.fechaLimiteSubsanacion >= instante.date():
                        raise ErrorNegocio("Hay observaciones con plazo vigente o subsanaciones por revisar.", 409)
                    repositorios.observaciones.actualizar(
                        observacion.idObservacion, estadoObservacion="Mantenida",
                        fechaEvaluacionSubsanacion=instante, comentarioEvaluacion="Plazo agotado sin subsanación.",
                    )
            unidades = repositorios.solicitudesVehiculares.listar(idSolicitud=identificadorSolicitud, bloquear=True)
            if any(unidad.resultadoEvaluacion in ("Pendiente", "Observado") for unidad in unidades):
                raise ErrorNegocio("Complete la evaluación de todos los vehículos.", 409)
            solicitud = repositorios.solicitudes.actualizar(
                identificadorSolicitud, fechaConclusionEvaluacion=instante, estadoSolicitud="En evaluacion",
            )
        self.auditar("concluirEvaluacion", usuarioAutenticado, identificadorSolicitud)
        return solicitud

    @staticmethod
    def solicitudAbierta(repositorios, identificadorSolicitud):
        solicitud = obtener(repositorios.solicitudes, identificadorSolicitud, bloquear=True)
        if solicitud.fechaConclusionEvaluacion or solicitud.estadoSolicitud in CERRADOS:
            raise ErrorNegocio("El expediente no admite cambios de evaluación.", 409)
        return solicitud

    def bloquearObservacion(self, repositorios, identificadorObservacion, usuarioAutenticado):
        observacion = obtener(repositorios.observaciones, identificadorObservacion)
        solicitud = self.solicitudAbierta(repositorios, observacion.idSolicitud)
        verificarTitularidad(solicitud, usuarioAutenticado)
        return solicitud, obtener(repositorios.observaciones, identificadorObservacion, bloquear=True)

    @staticmethod
    def actualizarEstado(repositorios, identificadorSolicitud):
        observaciones = repositorios.observaciones.listar(idSolicitud=identificadorSolicitud, bloquear=True)
        estado = "En evaluacion"
        if any(observacion.estadoObservacion == "Pendiente" and observacion.fechaSubsanacion
               and not observacion.fechaEvaluacionSubsanacion for observacion in observaciones):
            estado = "Subsanacion presentada"
        elif any(observacion.estadoObservacion != "Subsanada" for observacion in observaciones):
            estado = "Observada"
        repositorios.solicitudes.actualizar(identificadorSolicitud, estadoSolicitud=estado)

    @staticmethod
    def validarCambio(cambio, carga):
        cambio = objeto(cambio)
        campo = opcion(cambio, "campo", ("tipoCarga", "razonSocial", "domicilioFiscal", "representanteLegal"))
        if campo == "representanteLegal":
            return {"campo": campo, "valor": validarRepresentante(objeto(cambio.get("valor")))}
        limites = {"tipoCarga": 25, "razonSocial": 150, "domicilioFiscal": 200}
        valor = texto(cambio, "valor", limites[campo])
        if campo == "tipoCarga" and valor != carga:
            raise ErrorNegocio("El cambio de carga debe coincidir con el tipo de carga solicitado.")
        return {"campo": campo, "valor": valor}

    @staticmethod
    def guardarAdjuntos(repositorios, adjuntos, tipoCarga):
        adjuntos = objeto(adjuntos)
        requisitos = {"sustento"}
        if tipoCarga == "MatPel_Peligrosos":
            requisitos.update(("planContingencia", "registroHidrocarburos"))
        if not requisitos <= adjuntos.keys():
            raise ErrorNegocio(f"Faltan adjuntos: {', '.join(sorted(requisitos - adjuntos.keys()))}.")
        if len(adjuntos) > 10:
            raise ErrorNegocio("Adjunte un máximo de diez documentos.")
        return [{"tipo": texto({"tipo": tipo}, "tipo", 50), "referencia": repositorios.archivos.guardar(archivo)}
                for tipo, archivo in adjuntos.items()]

    @staticmethod
    def validarUnidades(repositorios, unidades, tipo, carga, autorizacion, usuarioAutenticado, hoy):
        resultado = []
        seleccionados = set()
        flota = set(autorizacion.flotaHabilitada or []) if autorizacion else set()
        for unidad in unidades:
            unidad = objeto(unidad)
            idVehiculo = identificador(unidad, "idVehiculo")
            if idVehiculo in seleccionados:
                raise ErrorNegocio("Un vehículo aparece más de una vez en la solicitud.")
            seleccionados.add(idVehiculo)
            vehiculo = obtener(repositorios.vehiculos, idVehiculo)
            verificarTitularidad(vehiculo, usuarioAutenticado)
            accion = opcion(unidad, "accionSolicitada", ACCIONES[tipo])
            if (accion in ("Retiro_Flota", "Renovacion_TUCE")) != (idVehiculo in flota):
                raise ErrorNegocio("La acción no corresponde a la flota habilitada de la autorización.")
            idConductor = identificador(unidad, "idConductor", opcional=True)
            conductor = obtener(repositorios.conductores, idConductor) if idConductor else None
            if conductor:
                verificarTitularidad(conductor, usuarioAutenticado)
            if accion != "Retiro_Flota":
                validarFlota(vehiculo, conductor, carga, hoy)
            resultado.append({"idVehiculo": idVehiculo, "accionSolicitada": accion,
                              "idConductor": idConductor, "motivo": texto(unidad, "motivo", 300, opcional=True)})
        if tipo == "Sustitucion vehicular":
            acciones = [unidad["accionSolicitada"] for unidad in resultado]
            if not acciones.count("Retiro_Flota") or acciones.count("Retiro_Flota") != acciones.count("Sustitucion_Flota"):
                raise ErrorNegocio("La sustitución requiere un retiro por cada vehículo sustituto.")
        return resultado
