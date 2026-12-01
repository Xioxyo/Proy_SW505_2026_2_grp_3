from .autorizaciones import datosResolucionValidados
from .empresas import fechaHora, identificador, objeto, opcion, texto
from ..domain.entidades import RESPONSABLE, SUTRAN, ErrorNegocio, ahora
from ..domain.repositorios import UnidadTrabajo, obtener


class Fiscalizacion:
    def __init__(self, unidad: UnidadTrabajo, auditar):
        self.unidad = unidad
        self.auditar = auditar

    def registrarActaFiscalizacion(self, datosActa, usuarioAutenticado):
        usuarioAutenticado.exigirRol(SUTRAN)
        datosActa = objeto(datosActa)
        idAutorizacion = identificador(datosActa, "idAutorizacion", opcional=True)
        idVehiculo = identificador(datosActa, "idVehiculo", opcional=True)
        idConductor = identificador(datosActa, "idConductor", opcional=True)
        if not any((idAutorizacion, idVehiculo, idConductor)):
            raise ErrorNegocio("Relacione al menos una autorización, vehículo o conductor.")
        intervencion = fechaHora(datosActa, "fechaIntervencion")
        if intervencion > ahora():
            raise ErrorNegocio("La intervención no puede estar fechada en el futuro.")
        with self.unidad() as repositorios:
            sujetos = [
                obtener(getattr(repositorios, tabla), codigo)
                for tabla, codigo in (("autorizaciones", idAutorizacion), ("vehiculos", idVehiculo), ("conductores", idConductor))
                if codigo
            ]
            if len({sujeto.idEmpresa for sujeto in sujetos}) > 1:
                raise ErrorNegocio("Los sujetos fiscalizados deben corresponder a la misma empresa.")
            acta = repositorios.actas.insertar(
                numeroActa=texto(datosActa, "numeroActa", 30), idEmpleado=usuarioAutenticado.identificador,
                idAutorizacion=idAutorizacion, idVehiculo=idVehiculo, idConductor=idConductor,
                fechaIntervencion=intervencion, lugarIntervencion=texto(datosActa, "lugarIntervencion", 200, opcional=True),
                descripcionHallazgos=texto(datosActa, "descripcionHallazgos", 1000),
                decisionActa="Sin_Sancion", estadoAtencion="Recibida",
            )
        self.auditar("registrarActaFiscalizacion", usuarioAutenticado, acta.idActa)
        return acta

    def registrarDecisionFiscalizacion(self, identificadorActa, datosDecision, usuarioAutenticado):
        usuarioAutenticado.exigirRol(RESPONSABLE)
        datosDecision = objeto(datosDecision)
        decision = opcion(datosDecision, "decisionActa", ("Sin_Sancion", "Suspension", "Cancelacion"))
        fundamento = texto(datosDecision, "fundamentoDecision", 1000)
        instante = ahora()
        with self.unidad() as repositorios:
            acta = obtener(repositorios.actas, identificadorActa, bloquear=True)
            if acta.estadoAtencion not in ("Recibida", "En evaluacion"):
                raise ErrorNegocio("El acta ya tiene una decisión.", 409)
            resolucion = None
            if decision != "Sin_Sancion":
                if not acta.idAutorizacion:
                    raise ErrorNegocio("La sanción requiere una autorización vinculada al acta.", 409)
                autorizacion = obtener(repositorios.autorizaciones, acta.idAutorizacion, bloquear=True)
                estado = "Suspendida" if decision == "Suspension" else "Cancelada"
                if autorizacion.estadoAutorizacion == "Cancelada" or (
                        estado == "Suspendida" and (autorizacion.estadoAutorizacion != "Vigente"
                        or not autorizacion.fechaInicioVigencia <= instante.date() <= autorizacion.fechaFinVigencia)):
                    raise ErrorNegocio("El estado de la autorización no permite aplicar esta sanción.", 409)
                datos = datosResolucionValidados(datosDecision, "Suspender" if estado == "Suspendida" else "Cancelar", instante.date())
                if datos["fechaEmision"] < acta.fechaIntervencion.date():
                    raise ErrorNegocio("La resolución debe ser posterior o del mismo día de la intervención.")
                resolucion = repositorios.resoluciones.insertar(
                    idActa=acta.idActa, idAutorizacion=acta.idAutorizacion, idEmpleado=usuarioAutenticado.identificador,
                    referenciaArchivoPdf=repositorios.archivos.guardar(datosDecision.get("archivoPdf"), soloPdf=True),
                    detalleCambios={"antes": autorizacion.estadoAutorizacion, "despues": estado}, **datos,
                )
                repositorios.autorizaciones.actualizar(acta.idAutorizacion, estadoAutorizacion=estado)
            acta = repositorios.actas.actualizar(
                identificadorActa, decisionActa=decision, estadoAtencion="Atendida",
                idEmpleadoDecision=usuarioAutenticado.identificador, fechaDecision=instante, fundamentoDecision=fundamento,
            )
        self.auditar("registrarDecisionFiscalizacion", usuarioAutenticado, identificadorActa)
        return {"acta": acta, "resolucion": resolucion}

    def listarActas(self, usuarioAutenticado):
        usuarioAutenticado.exigirRol(RESPONSABLE, SUTRAN)
        filtros = {"idEmpleado": usuarioAutenticado.identificador} if usuarioAutenticado.rol == SUTRAN else {}
        with self.unidad() as repositorios:
            return repositorios.actas.listar(**filtros)
