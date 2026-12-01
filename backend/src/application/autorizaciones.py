from dataclasses import asdict
from datetime import date, timedelta
from secrets import token_hex

from .empresas import fecha, objeto, opcion, texto, verificarTitularidad
from .expedientes import CERRADOS, validarVigente
from .flota import validarFlota
from ..domain.entidades import EMPRESA, EVALUADOR, RESPONSABLE, SUTRAN, ErrorNegocio, ahora
from ..domain.repositorios import UnidadTrabajo, obtener

TITULOS = {
    "Carga_General": "Autorizacion_Mercancias_General",
    "MatPel_Peligrosos": "Permiso_Especial_MatPel",
    "Envios_Rapidos": "Permiso_Especial_Courier",
    "Dinero_Valores": "Permiso_Especial_Valores",
}
DECISIONES = {
    "Autorizacion inicial": ("Otorgar",),
    "Renovacion": ("Renovar",),
    "Modificacion": ("Modificar", "Retirar_Habilitacion"),
    "Incremento vehicular": ("Habilitar_Vehiculo",),
    "Sustitucion vehicular": ("Habilitar_Vehiculo",),
}


def datosResolucionValidados(datos, decision, hoy):
    emision = fecha(datos, "fechaEmision")
    if emision > hoy:
        raise ErrorNegocio("La fecha de emisión no puede estar en el futuro.")
    return {
        "numeroResolucion": texto(datos, "numeroResolucion", 40),
        "fechaEmision": emision, "tipoDecision": decision,
        "fundamentoDecision": texto(datos, "fundamentoDecision", 1000),
        "codigoVerificacion": token_hex(15),
    }


class Autorizaciones:
    def __init__(self, unidad: UnidadTrabajo, auditar, notificar):
        self.unidad = unidad
        self.auditar = auditar
        self.notificar = notificar

    def registrarResolucion(self, identificadorSolicitud, datosResolucion, usuarioAutenticado):
        usuarioAutenticado.exigirRol(RESPONSABLE)
        datosResolucion = objeto(datosResolucion)
        hoy = ahora().date()
        with self.unidad() as repositorios:
            solicitud = obtener(repositorios.solicitudes, identificadorSolicitud, bloquear=True)
            if not solicitud.fechaConclusionEvaluacion or solicitud.estadoSolicitud in CERRADOS:
                raise ErrorNegocio("El expediente debe tener una evaluación concluida y estar pendiente de resolución.", 409)
            decision = opcion(datosResolucion, "tipoDecision", ("Denegar", *DECISIONES[solicitud.tipoTramite]))
            datos = datosResolucionValidados(datosResolucion, decision, hoy)
            if datos["fechaEmision"] < solicitud.fechaConclusionEvaluacion.date():
                raise ErrorNegocio("La fecha de emisión debe ser posterior o igual al cierre de evaluación.")
            empresa = obtener(repositorios.empresas, solicitud.idEmpresa)
            autorizacion = None
            cambios = None
            if decision != "Denegar":
                autorizacion, cambios = self.aplicarAprobacion(repositorios, solicitud, datosResolucion, decision, hoy)
            idAutorizacion = autorizacion.idAutorizacion if autorizacion else solicitud.idAutorizacion
            resolucion = repositorios.resoluciones.insertar(
                idSolicitud=identificadorSolicitud, idAutorizacion=idAutorizacion,
                idEmpleado=usuarioAutenticado.identificador,
                referenciaArchivoPdf=repositorios.archivos.guardar(datosResolucion.get("archivoPdf"), soloPdf=True),
                detalleCambios=cambios, **datos,
            )
            repositorios.solicitudes.actualizar(
                identificadorSolicitud, idAutorizacion=idAutorizacion,
                estadoSolicitud="Denegada" if decision == "Denegar" else "Aprobada",
            )
        self.auditar("registrarResolucion", usuarioAutenticado, resolucion.idResolucion)
        self.notificar(empresa.correoElectronico, "Resolución registrada",
                       f"Consulte la resolución del expediente {solicitud.numeroExpediente}.")
        return resolucion

    def aplicarAprobacion(self, repositorios, solicitud, datos, decision, hoy):
        observaciones = repositorios.observaciones.listar(idSolicitud=solicitud.idSolicitud)
        unidades = repositorios.solicitudesVehiculares.listar(idSolicitud=solicitud.idSolicitud)
        if any(observacion.estadoObservacion != "Subsanada" for observacion in observaciones) or any(
                unidad.resultadoEvaluacion != "Conforme" for unidad in unidades):
            raise ErrorNegocio("No se puede aprobar con observaciones o vehículos no conformes.", 409)
        autorizacion = (obtener(repositorios.autorizaciones, solicitud.idAutorizacion, bloquear=True)
                        if decision != "Otorgar" else None)
        for unidad in sorted(unidades, key=lambda fila: fila.idVehiculo):
            if unidad.accionSolicitada != "Retiro_Flota":
                vehiculo = obtener(repositorios.vehiculos, unidad.idVehiculo, bloquear=True)
                conductor = obtener(repositorios.conductores, unidad.idConductor, bloquear=True) if unidad.idConductor else None
                validarFlota(vehiculo, conductor, solicitud.tipoCarga, hoy)
        cambios = {}
        if decision in ("Otorgar", "Renovar"):
            inicio = fecha(datos, "fechaInicioVigencia")
            fin = fecha(datos, "fechaFinVigencia")
            if inicio > fin or fin < hoy:
                raise ErrorNegocio("Indique un periodo de vigencia válido.")
            cambios.update(fechaInicioVigencia=inicio, fechaFinVigencia=fin)
        if decision == "Otorgar":
            autorizacion = repositorios.autorizaciones.insertar(
                idEmpresa=solicitud.idEmpresa, tipoTitulo=TITULOS[solicitud.tipoCarga], tipoCarga=solicitud.tipoCarga,
                numeroRegistro=texto(datos, "numeroRegistro", 30), estadoAutorizacion="Vigente",
                flotaHabilitada=sorted(unidad.idVehiculo for unidad in unidades), **cambios,
            )
            return autorizacion, {"autorizacion": self.resumen(autorizacion)}
        historial = {"antes": self.resumen(autorizacion)}
        if decision == "Renovar":
            if autorizacion.estadoAutorizacion not in ("Vigente", "Vencida") or cambios["fechaFinVigencia"] <= autorizacion.fechaFinVigencia:
                raise ErrorNegocio("La renovación debe ampliar la vigencia de una autorización renovable.", 409)
            inicioRenovacion = cambios["fechaInicioVigencia"]
            historial["inicioPeriodoRenovado"] = inicioRenovacion.isoformat()
            if inicioRenovacion > hoy and autorizacion.fechaInicioVigencia <= hoy <= autorizacion.fechaFinVigencia:
                if inicioRenovacion > autorizacion.fechaFinVigencia + timedelta(days=1):
                    raise ErrorNegocio("El nuevo periodo dejaría una interrupción en la vigencia actual.", 409)
                cambios["fechaInicioVigencia"] = autorizacion.fechaInicioVigencia
            cambios["estadoAutorizacion"] = "Vigente"
        else:
            validarVigente(autorizacion, hoy)
        cambiaCarga = solicitud.cambioSolicitado and solicitud.cambioSolicitado["campo"] == "tipoCarga"
        if not cambiaCarga and autorizacion.tipoCarga != solicitud.tipoCarga:
            raise ErrorNegocio("La carga autorizada cambió después de que se presentó el expediente.", 409)
        flota = set(autorizacion.flotaHabilitada or [])
        for unidad in unidades:
            retirar = unidad.accionSolicitada == "Retiro_Flota"
            existente = unidad.idVehiculo in flota
            if retirar or unidad.accionSolicitada == "Renovacion_TUCE":
                if not existente:
                    raise ErrorNegocio("La flota cambió desde la presentación del expediente.", 409)
                if retirar:
                    flota.remove(unidad.idVehiculo)
            else:
                if existente:
                    raise ErrorNegocio("El vehículo ya fue habilitado por otro expediente.", 409)
                flota.add(unidad.idVehiculo)
        if unidades:
            cambios["flotaHabilitada"] = sorted(flota)
        if decision == "Retirar_Habilitacion" and not unidades:
            raise ErrorNegocio("Seleccione los vehículos que serán retirados.")
        if solicitud.cambioSolicitado:
            historial["cambioSolicitado"] = solicitud.cambioSolicitado
            campo = solicitud.cambioSolicitado["campo"]
            valor = solicitud.cambioSolicitado["valor"]
            empresa = obtener(repositorios.empresas, solicitud.idEmpresa, bloquear=True)
            if campo == "tipoCarga":
                for idVehiculo in sorted(flota):
                    validarFlota(obtener(repositorios.vehiculos, idVehiculo, bloquear=True), None, valor, hoy)
                cambios.update(tipoCarga=valor, tipoTitulo=TITULOS[valor])
                if empresa.modalidadServicio != "Mixto" and (valor == "MatPel_Peligrosos") != (empresa.modalidadServicio == "Mercancias_MatPel"):
                    repositorios.empresas.actualizar(empresa.idEmpresa, modalidadServicio="Mixto")
            else:
                datosEmpresa = valor if campo == "representanteLegal" else {campo: valor}
                historial["datosEmpresaAnteriores"] = {clave: getattr(empresa, clave) for clave in datosEmpresa}
                repositorios.empresas.actualizar(empresa.idEmpresa, **datosEmpresa)
        autorizacion = repositorios.autorizaciones.actualizar(autorizacion.idAutorizacion, **cambios)
        historial["despues"] = self.resumen(autorizacion)
        return autorizacion, historial

    def consultarAutorizacion(self, identificadorAutorizacion, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA, EVALUADOR, RESPONSABLE, SUTRAN)
        with self.unidad() as repositorios:
            autorizacion = obtener(repositorios.autorizaciones, identificadorAutorizacion)
            verificarTitularidad(autorizacion, usuarioAutenticado)
            resoluciones = repositorios.resoluciones.listar(idAutorizacion=identificadorAutorizacion)
        return {"autorizacion": autorizacion, "resoluciones": sorted(resoluciones, key=lambda fila: fila.fechaEmision, reverse=True)}

    def listarAutorizaciones(self, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA, EVALUADOR, RESPONSABLE, SUTRAN)
        filtros = {"idEmpresa": usuarioAutenticado.identificador} if usuarioAutenticado.rol == EMPRESA else {}
        with self.unidad() as repositorios:
            return repositorios.autorizaciones.listar(**filtros)

    def actualizarVigencias(self, fechaReferencia):
        referencia = fecha({"fechaReferencia": fechaReferencia}, "fechaReferencia")
        with self.unidad() as repositorios:
            cantidad = repositorios.autorizaciones.vencer(referencia)
        if cantidad:
            self.auditar("actualizarVigencias", None, f"{referencia.isoformat()} ({cantidad})")
        return cantidad

    @staticmethod
    def resumen(autorizacion):
        return {campo: valor.isoformat() if isinstance(valor, date) else valor
                for campo, valor in asdict(autorizacion).items()}
