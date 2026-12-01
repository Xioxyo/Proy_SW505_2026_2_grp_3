from datetime import timedelta
from decimal import Decimal

from .empresas import fecha, numero, objeto, opcion, texto, verificarTitularidad
from ..domain.entidades import EMPRESA, ErrorNegocio, ahora
from ..domain.repositorios import UnidadTrabajo, obtener

CATEGORIAS_VEHICULARES = ("N1", "N2", "N3", "O1", "O2", "O3", "O4")
LICENCIAS = ("A-IIb", "A-IIIa", "A-IIIb", "A-IIIc")
LICENCIA_MATPEL = "A-IV_Especial_MatPel"
CATEGORIAS_CARGA = {
    "A-IIb": {"N1", "N2", "O1", "O2"},
    "A-IIIa": {"N1", "N2", "O1", "O2"},
    "A-IIIb": {"N1", "N2", "N3", "O1", "O2", "O3", "O4"},
    "A-IIIc": set(CATEGORIAS_VEHICULARES),
}


def esLicenciaCompatible(categoriaLicencia, categoriaVehiculo, tipoCarga):
    if not isinstance(categoriaLicencia, str) or categoriaVehiculo not in CATEGORIAS_VEHICULARES:
        return False
    base, separador, especial = categoriaLicencia.partition("+")
    if separador and especial != LICENCIA_MATPEL:
        return False
    if tipoCarga not in ("Carga_General", "MatPel_Peligrosos", "Envios_Rapidos", "Dinero_Valores"):
        return False
    return categoriaVehiculo in CATEGORIAS_CARGA.get(base, ()) and (
        tipoCarga != "MatPel_Peligrosos" or especial == LICENCIA_MATPEL
    )


def validarFlota(vehiculo, conductor, tipoCarga, fechaReferencia):
    if vehiculo.estadoRegistro != "Registrado":
        raise ErrorNegocio("El vehículo debe estar registrado.")
    vencimientos = [vehiculo.fechaVencimientoSoat, vehiculo.fechaVencimientoCitv]
    if vehiculo.fechaVencimientoCitvComp:
        vencimientos.append(vehiculo.fechaVencimientoCitvComp)
    if min(vencimientos) < fechaReferencia:
        raise ErrorNegocio("El vehículo tiene documentación vencida.")
    if tipoCarga == "MatPel_Peligrosos" and not vehiculo.fechaVencimientoCitvComp:
        raise ErrorNegocio("El vehículo MatPel requiere CITV complementario vigente.")
    if conductor is None:
        return
    licencia = conductor.categoriaLicencia
    venceLicencia = conductor.fechaVencimientoLicencia
    if licencia == LICENCIA_MATPEL and conductor.categoriaLicenciaBase:
        licencia = f"{conductor.categoriaLicenciaBase}+{licencia}"
        if conductor.fechaVencimientoLicenciaBase:
            venceLicencia = min(venceLicencia, conductor.fechaVencimientoLicenciaBase) if tipoCarga == "MatPel_Peligrosos" else conductor.fechaVencimientoLicenciaBase
        elif tipoCarga == "MatPel_Peligrosos":
            raise ErrorNegocio("Registre la vigencia de la licencia base del conductor.")
    if (conductor.estadoRegistro != "Registrado" or venceLicencia < fechaReferencia
            or not esLicenciaCompatible(licencia, vehiculo.categoriaVehicular, tipoCarga)):
        raise ErrorNegocio("El conductor requiere una licencia vigente y compatible con el vehículo y la carga.")


class Flota:
    def __init__(self, unidad: UnidadTrabajo, auditar):
        self.unidad = unidad
        self.auditar = auditar

    def registrarVehiculo(self, datosVehiculo, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        datosVehiculo = objeto(datosVehiculo)
        datos = self.datosVehiculo(datosVehiculo, parcial=False)
        with self.unidad() as repositorios:
            vehiculo = repositorios.vehiculos.insertar(
                idEmpresa=usuarioAutenticado.identificador, estadoRegistro="Registrado",
                documentos=self.guardarDocumentos(repositorios, datosVehiculo), **datos,
            )
        self.auditar("registrarVehiculo", usuarioAutenticado, vehiculo.idVehiculo)
        return vehiculo

    def registrarConductor(self, datosConductor, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        datosConductor = objeto(datosConductor)
        datos = self.datosConductor(datosConductor, parcial=False)
        with self.unidad() as repositorios:
            conductor = repositorios.conductores.insertar(
                idEmpresa=usuarioAutenticado.identificador, estadoRegistro="Registrado",
                dniConductor=texto(datosConductor, "dniConductor", 8, patron=r"[0-9]{8}"),
                fechaVinculacion=ahora().date(),
                documentos=self.guardarDocumentos(repositorios, datosConductor), **datos,
            )
        self.auditar("registrarConductor", usuarioAutenticado, conductor.idConductor)
        return conductor

    def listarFlota(self, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        with self.unidad() as repositorios:
            vehiculos = repositorios.vehiculos.listar(idEmpresa=usuarioAutenticado.identificador)
            conductores = repositorios.conductores.listar(idEmpresa=usuarioAutenticado.identificador)
        alertas = []
        hoy = ahora().date()
        for entidad in [*vehiculos, *conductores]:
            for campo in ("fechaVencimientoSoat", "fechaVencimientoCitv", "fechaVencimientoCitvComp",
                          "fechaVencimientoLicencia", "fechaVencimientoLicenciaBase"):
                vencimiento = getattr(entidad, campo, None)
                if entidad.estadoRegistro == "Registrado" and vencimiento is not None and vencimiento <= hoy + timedelta(days=30):
                    alertas.append({"registro": getattr(entidad, "placa", None) or entidad.dniConductor,
                                    "documento": campo, "fechaVencimiento": vencimiento,
                                    "estado": "Vencido" if vencimiento < hoy else "Por vencer"})
        return {"vehiculos": vehiculos, "conductores": conductores, "alertas": alertas}

    def actualizarVehiculo(self, identificadorVehiculo, datosVehiculo, usuarioAutenticado):
        return self.actualizar("vehiculos", identificadorVehiculo, datosVehiculo, usuarioAutenticado)

    def actualizarConductor(self, identificadorConductor, datosConductor, usuarioAutenticado):
        return self.actualizar("conductores", identificadorConductor, datosConductor, usuarioAutenticado)

    def actualizar(self, grupo, identificadorEntidad, entrada, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        entrada = objeto(entrada)
        conVehiculo = grupo == "vehiculos"
        validar = self.datosVehiculo if conVehiculo else self.datosConductor
        cambios = validar(entrada, parcial=True)
        if "estadoRegistro" in entrada:
            estados = ("Registrado", "Retirado", "Dado de baja") if conVehiculo else ("Registrado", "Desvinculado", "Inactivo")
            cambios["estadoRegistro"] = opcion(entrada, "estadoRegistro", estados)
        with self.unidad() as repositorios:
            repositorio = getattr(repositorios, grupo)
            entidad = obtener(repositorio, identificadorEntidad, bloquear=True)
            verificarTitularidad(entidad, usuarioAutenticado)
            if conVehiculo and cambios.get("estadoRegistro") in ("Retirado", "Dado de baja"):
                hoy = ahora().date()
                autorizaciones = repositorios.autorizaciones.listar(idEmpresa=entidad.idEmpresa)
                if any(autorizacion.estadoAutorizacion in ("Vigente", "Suspendida")
                       and autorizacion.fechaFinVigencia >= hoy
                       and entidad.idVehiculo in (autorizacion.flotaHabilitada or [])
                       for autorizacion in autorizaciones):
                    raise ErrorNegocio("Solicite el retiro del vehículo de la autorización antes de cambiar su estado.", 409)
            if not conVehiculo and "estadoRegistro" in cambios:
                estado = cambios["estadoRegistro"]
                cambios["fechaDesvinculacion"] = ahora().date() if estado == "Desvinculado" else None
                if estado == "Registrado" and entidad.estadoRegistro == "Desvinculado":
                    cambios["fechaVinculacion"] = ahora().date()
            documentos = self.guardarDocumentos(repositorios, entrada)
            if documentos:
                cambios["documentos"] = (entidad.documentos or []) + documentos
            if not cambios:
                raise ErrorNegocio("Indique qué datos desea actualizar.")
            entidad = repositorio.actualizar(identificadorEntidad, **cambios)
        self.auditar("actualizarVehiculo" if conVehiculo else "actualizarConductor", usuarioAutenticado, identificadorEntidad)
        return entidad

    @staticmethod
    def guardarDocumentos(repositorios, entrada):
        archivos = entrada.get("documentos", [])
        if not isinstance(archivos, list) or len(archivos) > 8:
            raise ErrorNegocio("Adjunte hasta ocho documentos.")
        return [repositorios.archivos.guardar(archivo) for archivo in archivos]

    @staticmethod
    def datosVehiculo(entrada, *, parcial):
        textos = {"configuracionVehicular": 10, "marca": 50, "modelo": 50, "numeroSoat": 20, "numeroCitv": 30}
        if not parcial:
            textos.update(placa=6, numeroChasisVin=17)
        datos = {campo: texto(entrada, campo, maximo) for campo, maximo in textos.items() if not parcial or campo in entrada}
        for campo, patron in (("placa", r"[A-Za-z0-9]{6}"), ("numeroChasisVin", r"[A-Za-z0-9]{1,17}")):
            if campo in datos:
                datos[campo] = texto(entrada, campo, textos[campo], patron=patron).upper()
        opciones = {
            "categoriaVehicular": CATEGORIAS_VEHICULARES,
            "tipoCarroceria": ("Furgon", "Plataforma", "Cisterna", "Tolva", "Sider", "Baranda", "Bona"),
            "modalidadTenencia": ("Propiedad", "Leasing Financiero", "Arrendamiento"),
        }
        for campo, valores in opciones.items():
            if not parcial or campo in entrada:
                datos[campo] = opcion(entrada, campo, valores)
        limites = {"anioFabricacion": (1886, ahora().year + 1), "numeroEjes": (1, 100),
                   "pesoNetoKg": (Decimal("0.01"), Decimal("99999999.99")),
                   "cargaUtilKg": (0, Decimal("99999999.99"))}
        for campo, (minimo, maximo) in limites.items():
            if not parcial or campo in entrada:
                datos[campo] = numero(entrada, campo, minimo, maximo,
                                      entero=campo in ("anioFabricacion", "numeroEjes"), opcional=campo == "cargaUtilKg")
        for campo in ("fechaVencimientoSoat", "fechaVencimientoCitv", "fechaVencimientoCitvComp"):
            if not parcial or campo in entrada:
                datos[campo] = fecha(entrada, campo, opcional=campo.endswith("Comp"))
        return datos

    @staticmethod
    def datosConductor(entrada, *, parcial):
        datos = {campo: texto(entrada, campo, limite) for campo, limite in (("nombres", 50), ("apellidos", 80))
                 if not parcial or campo in entrada}
        if not parcial or "categoriaLicencia" in entrada:
            categoria = opcion(entrada, "categoriaLicencia", (*LICENCIAS, LICENCIA_MATPEL))
            datos["categoriaLicencia"] = categoria
            datos["categoriaLicenciaBase"] = opcion(entrada, "categoriaLicenciaBase", LICENCIAS) if categoria == LICENCIA_MATPEL else None
            datos["fechaVencimientoLicenciaBase"] = fecha(entrada, "fechaVencimientoLicenciaBase") if categoria == LICENCIA_MATPEL else None
        elif "fechaVencimientoLicenciaBase" in entrada or "categoriaLicenciaBase" in entrada:
            raise ErrorNegocio("Indique la categoría de la licencia al actualizar su licencia base.")
        if not parcial or "fechaVencimientoLicencia" in entrada:
            datos["fechaVencimientoLicencia"] = fecha(entrada, "fechaVencimientoLicencia")
        return datos
