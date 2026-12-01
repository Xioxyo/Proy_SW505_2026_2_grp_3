from ...domain.entidades import Observacion, SolicitudAdministrativa, SolicitudVehicular


def crearExpedientes(crearTabla):
    return {
        "solicitudes": crearTabla(SolicitudAdministrativa, ("archivosAdjuntos", "cambioSolicitado")),
        "solicitudesVehiculares": crearTabla(SolicitudVehicular),
        "observaciones": crearTabla(Observacion, ("historialSubsanaciones",)),
    }
