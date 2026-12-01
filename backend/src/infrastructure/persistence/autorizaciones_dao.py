from ...domain.entidades import ActaFiscalizacion, Autorizacion, Resolucion


def crearAutorizaciones(crearTabla):
    return {
        "autorizaciones": crearTabla(Autorizacion, ("flotaHabilitada",)),
        "resoluciones": crearTabla(Resolucion, ("detalleCambios",)),
        "actas": crearTabla(ActaFiscalizacion),
    }
