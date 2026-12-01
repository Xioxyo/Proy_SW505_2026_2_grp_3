from ...domain.entidades import Conductor, Empleado, EmpresaTransportista, Vehiculo


def crearPadrones(crearTabla):
    return {
        "empresas": crearTabla(EmpresaTransportista),
        "vehiculos": crearTabla(Vehiculo, ("documentos",)),
        "conductores": crearTabla(Conductor, ("documentos",)),
        "empleados": crearTabla(Empleado),
    }
