from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo


EMPRESA = "Empresa Transportista"
EVALUADOR = "Evaluador MTC"
RESPONSABLE = "Responsable MTC"
SUTRAN = "SUTRAN"


class ErrorNegocio(Exception):
    def __init__(self, mensaje, estado=422):
        super().__init__(mensaje)
        self.estado = estado


def ahora():
    return datetime.now(ZoneInfo("America/Lima")).replace(tzinfo=None)


@dataclass(frozen=True)
class UsuarioAutenticado:
    identificador: str
    rol: str
    dni: str | None = None

    def exigirRol(self, *roles):
        if self.rol not in roles:
            raise ErrorNegocio("El rol no tiene permiso para esta operación.", 403)


@dataclass(kw_only=True)
class EmpresaTransportista:
    idEmpresa: str
    ruc: str
    razonSocial: str
    domicilioFiscal: str
    telefono: str
    correoElectronico: str
    estadoRegistro: str
    dniRepresentanteLegal: str
    nombresRepresentanteLegal: str
    apellidosRepresentanteLegal: str
    cargoRepresentanteLegal: str
    hashContrasena: str | None = field(default=None, repr=False)
    modalidadServicio: str


@dataclass(kw_only=True)
class Vehiculo:
    idVehiculo: str
    idEmpresa: str
    placa: str
    numeroChasisVin: str
    categoriaVehicular: str
    configuracionVehicular: str
    tipoCarroceria: str
    marca: str
    modelo: str
    anioFabricacion: int
    numeroEjes: int
    pesoNetoKg: Decimal
    cargaUtilKg: Decimal | None = None
    modalidadTenencia: str
    numeroSoat: str
    fechaVencimientoSoat: date
    numeroCitv: str
    fechaVencimientoCitv: date
    fechaVencimientoCitvComp: date | None = None
    estadoRegistro: str
    documentos: list | None = None


@dataclass(kw_only=True)
class Conductor:
    idConductor: str
    idEmpresa: str
    dniConductor: str
    nombres: str
    apellidos: str
    categoriaLicencia: str
    fechaVencimientoLicencia: date
    fechaVinculacion: date
    fechaDesvinculacion: date | None = None
    estadoRegistro: str
    categoriaLicenciaBase: str | None = None
    fechaVencimientoLicenciaBase: date | None = None
    documentos: list | None = None


@dataclass(kw_only=True)
class Empleado:
    idEmpleado: str
    dni: str
    nombres: str
    apellidos: str
    correoInstitucional: str
    contrasena: str = field(repr=False)
    rol: str
    estadoEmpleado: str


@dataclass(kw_only=True)
class Autorizacion:
    idAutorizacion: str
    idEmpresa: str
    numeroRegistro: str | None = None
    tipoTitulo: str
    tipoCarga: str
    fechaInicioVigencia: date
    fechaFinVigencia: date
    estadoAutorizacion: str
    flotaHabilitada: list | None = None


@dataclass(kw_only=True)
class SolicitudAdministrativa:
    idSolicitud: str
    numeroExpediente: str
    idEmpresa: str
    dniRepresentante: str
    idAutorizacion: str | None = None
    tipoTramite: str
    tipoCarga: str
    fechaPresentacion: date | None = None
    descripcionPeticion: str
    estadoSolicitud: str
    fechaConclusionEvaluacion: datetime | None = None
    archivosAdjuntos: list | None = None
    cambioSolicitado: dict | None = None


@dataclass(kw_only=True)
class SolicitudVehicular:
    idSolicitudVehicular: str
    idSolicitud: str
    idVehiculo: str
    accionSolicitada: str
    motivo: str | None = None
    resultadoEvaluacion: str
    comentarioEvaluacion: str | None = None
    idConductor: str | None = None


@dataclass(kw_only=True)
class Observacion:
    idObservacion: str
    idSolicitud: str
    idEmpleado: str
    requisitoObservado: str
    detalleObservacion: str
    fechaObservacion: datetime
    fechaLimiteSubsanacion: date
    fechaSubsanacion: datetime | None = None
    referenciaArchivoSubsanacion: str | None = None
    fechaEvaluacionSubsanacion: datetime | None = None
    comentarioEvaluacion: str | None = None
    estadoObservacion: str
    historialSubsanaciones: list | None = None


@dataclass(kw_only=True)
class Resolucion:
    idResolucion: str
    numeroResolucion: str
    idSolicitud: str | None = None
    idAutorizacion: str | None = None
    idEmpleado: str
    fechaEmision: date
    tipoDecision: str
    fundamentoDecision: str
    referenciaArchivoPdf: str
    codigoVerificacion: str
    idActa: str | None = None
    detalleCambios: dict | None = None


@dataclass(kw_only=True)
class ActaFiscalizacion:
    idActa: str
    numeroActa: str
    idEmpleado: str
    idAutorizacion: str | None = None
    idVehiculo: str | None = None
    idConductor: str | None = None
    fechaIntervencion: datetime
    lugarIntervencion: str | None = None
    descripcionHallazgos: str
    decisionActa: str
    estadoAtencion: str
    idEmpleadoDecision: str | None = None
    fechaDecision: datetime | None = None
    fundamentoDecision: str | None = None
