from datetime import date,timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from src.application.empresas import fecha, numero, texto
from src.application.expedientes import Expedientes, validarVigente
from src.application.autorizaciones import datosResolucionValidados
from src.application.fiscalizacion import Fiscalizacion
from src.application.flota import LICENCIA_MATPEL, esLicenciaCompatible, validarFlota
from src.domain.entidades import EMPRESA, RESPONSABLE,SUTRAN, ErrorNegocio, UsuarioAutenticado
from src.infrastructure.api.seguridad import protegerContrasena
# MÓDULO: FLOTA (VEHÍCULOS Y CONDUCTORES)

# ejecutara 11 veces las acciones referentes a esLicenciaCompatible, prueba parametrizada
@pytest.mark.parametrize(("licencia", "vehiculo", "carga", "esperado"), [
    ("A-IIb", "N2", "Carga_General", True),
    ("A-IIb", "N3", "Carga_General", False),
    ("A-IIb", "O2", "Carga_General", True),
    ("A-IIIa", "O3", "Carga_General", False),
    ("A-IIIb", "N3", "Carga_General", True),
    ("A-IIIc", "O4", "Carga_General", True),

    # Apartado de MatPel, se comprueba la combinacion de licencia base y habilitacion especial
    ("A-IIIc", "N3", "MatPel_Peligrosos", False),
    (LICENCIA_MATPEL, "N3", "MatPel_Peligrosos", False),
    ("A-IIIb+" + LICENCIA_MATPEL, "N3", "MatPel_Peligrosos", True),
    ("A-IIb+" + LICENCIA_MATPEL, "N3", "MatPel_Peligrosos", False),
    # Carga general
    ("A-IIIc", "M2", "Carga_General", False),
])
def testCompatibilidad(licencia, vehiculo, carga, esperado):
    assert esLicenciaCompatible(licencia, vehiculo, carga) is esperado

# Función auxiliar: crea un vehículo de prueba con documentos vigentes.
# No es una prueba y no necesita consultar la base de datos.
def crearVehiculo(hoy):
    return SimpleNamespace(
        estadoRegistro="Registrado",
        categoriaVehicular="N2",
        fechaVencimientoSoat=hoy + timedelta(days=30),
        fechaVencimientoCitv=hoy + timedelta(days=30),
        fechaVencimientoCitvComp=None,
    )

# Valores límite: comprueba únicamente el vencimiento del SOAT.
def testVencimientoSoat():
    hoy = date(2026, 1, 1)
    vehiculo = crearVehiculo(hoy)
    vehiculo.fechaVencimientoSoat = hoy

    # Camino feliz: el SOAT sigue vigente en su último día.
    validarFlota(vehiculo, None, "Carga_General", hoy)

    # Camino negativo: mañana solo el SOAT estará vencido.
    with pytest.raises(ErrorNegocio, match="vencida"):
        validarFlota(vehiculo, None, "Carga_General", hoy + timedelta(days=1))


# Valores límite: comprueba únicamente el vencimiento del CITV regular.
def testVencimientoCitv():
    hoy = date(2026, 1, 1)
    vehiculo = crearVehiculo(hoy)
    vehiculo.fechaVencimientoCitv = hoy

    # Camino feliz: el CITV es válido el día de su vencimiento.
    validarFlota(vehiculo, None, "Carga_General", hoy)

    # Camino negativo: mañana solo el CITV estará vencido.
    with pytest.raises(ErrorNegocio, match="vencida"):
        validarFlota(vehiculo, None, "Carga_General", hoy + timedelta(days=1))


# Camino negativo: MatPel exige un CITV complementario.
def testMatPelSinCitvComplementario():
    hoy = date(2026, 1, 1)
    vehiculo = crearVehiculo(hoy)

    # El vehículo tiene SOAT y CITV regular, pero no el complementario.
    with pytest.raises(ErrorNegocio, match="complementario"):
        validarFlota(vehiculo, None, "MatPel_Peligrosos", hoy)


# Valores límite: comprueba el CITV complementario vigente y vencido.
def testVencimientoCitvComplementario():
    hoy = date(2026, 1, 1)
    vehiculo = crearVehiculo(hoy)
    vehiculo.fechaVencimientoCitvComp = hoy

    # Camino feliz: el CITV complementario todavía está vigente.
    validarFlota(vehiculo, None, "MatPel_Peligrosos", hoy)

    # Camino negativo: mañana solo vence el CITV complementario.
    # La función devuelve el mensaje general de documentación vencida.
    with pytest.raises(ErrorNegocio, match="vencida"):
        validarFlota(vehiculo, None, "MatPel_Peligrosos", hoy + timedelta(days=1))


# Camino negativo: un vehículo no registrado no puede habilitarse.
def testVehiculoNoRegistrado():
    hoy = date(2026, 1, 1)
    vehiculo = crearVehiculo(hoy)
    vehiculo.estadoRegistro = "Inactivo"

    with pytest.raises(ErrorNegocio, match="registrado"):
        validarFlota(vehiculo, None, "Carga_General", hoy)


# Valores límite: comprueba la vigencia de la licencia del conductor.
def testVencimientoLicenciaConductor():
    hoy = date(2026, 1, 1)
    vehiculo = crearVehiculo(hoy)
    conductor = SimpleNamespace(
        estadoRegistro="Registrado",
        categoriaLicencia="A-IIb",
        fechaVencimientoLicencia=hoy,
    )

    # Camino feliz: licencia compatible y vigente en su último día.
    validarFlota(vehiculo, conductor, "Carga_General", hoy)

    # Camino negativo: la licencia vence, pero los documentos del vehículo no.
    with pytest.raises(ErrorNegocio, match="licencia vigente"):
        validarFlota(vehiculo, conductor, "Carga_General", hoy + timedelta(days=1))


# MÓDULO: EXPEDIENTES (SOLICITUDES Y MODIFICACIONES)

# Prueba parametrizada negativa: comprueba cada requisito faltante de MatPel.
@pytest.mark.parametrize("faltantes", [
    ("planContingencia", "registroHidrocarburos"),
    ("planContingencia",),
    ("registroHidrocarburos",),
    ("sustento",),
])
def testRequisitosMatPel(faltantes):
    adjuntos = {
        "sustento": b"contenido",
        "planContingencia": b"contenido",
        "registroHidrocarburos": b"contenido",
    }

    # Retira únicamente los documentos que se desean comprobar.
    for documento in faltantes:
        del adjuntos[documento]

    # La validación ocurre antes de acceder al repositorio.
    with pytest.raises(ErrorNegocio) as error:
        Expedientes.guardarAdjuntos(None, adjuntos, "MatPel_Peligrosos")

    # Comprueba exactamente cuáles son los documentos faltantes.
    assert str(error.value) == f"Faltan adjuntos: {', '.join(sorted(faltantes))}."


# Camino feliz: MatPel acepta los tres requisitos documentales.
def testMatPelConDocumentosCompletos():
    adjuntos = {
        "sustento": b"sustento",
        "planContingencia": b"plan",
        "registroHidrocarburos": b"registro",
    }

    # Repositorio simulado: devuelve una referencia sin escribir archivos.
    repositorios = SimpleNamespace(
        archivos=SimpleNamespace(guardar=lambda archivo: archivo.decode())
    )
    resultado = Expedientes.guardarAdjuntos(repositorios, adjuntos, "MatPel_Peligrosos")

    # Comprueba que los tres documentos se procesaron correctamente.
    assert resultado == [
        {"tipo": tipo, "referencia": archivo.decode()}
        for tipo, archivo in adjuntos.items()
    ]


# Prueba parametrizada: comprueba los límites de la descripción de solicitud.
@pytest.mark.parametrize(("descripcion", "esperado"), [
    ("Solicitud de autorización", True),
    ("  Solicitud  ", True),
    ("A" * 499, True),
    ("A" * 500, True),
    ("A" * 501, False),
    ("", False),
    ("   ", False),
])
def testDescripcionPeticion(descripcion, esperado):
    datos = {"descripcionPeticion": descripcion}

    # Camino feliz: acepta texto válido y elimina espacios exteriores.
    if esperado:
        assert texto(datos, "descripcionPeticion", 500) == descripcion.strip()
    else:
        # Camino negativo: rechaza texto vacío o superior al límite.
        with pytest.raises(ErrorNegocio, match="descripcionPeticion"):
            texto(datos, "descripcionPeticion", 500)


# Camino feliz: el cambio coincide con el tipo de carga solicitado.
def testModificacionCargaValida():
    cambio = {"campo": "tipoCarga", "valor": "MatPel_Peligrosos"}
    assert Expedientes.validarCambio(cambio, "MatPel_Peligrosos") == cambio


# Camino negativo: el cambio contradice el tipo de carga solicitado.
def testModificacionCargaIncompatible():
    cambio = {"campo": "tipoCarga", "valor": "MatPel_Peligrosos"}
    with pytest.raises(ErrorNegocio, match="coincidir"):
        Expedientes.validarCambio(cambio, "Carga_General")


# MÓDULO: AUTORIZACIONES Y RESOLUCIONES

# Prueba parametrizada: comprueba el estado y las fechas de una autorización.
@pytest.mark.parametrize(("estado", "inicio", "fin", "esperado"), [
    ("Vigente", date(2025, 1, 1), date(2027, 1, 1), True),
    ("Vigente", date(2026, 1, 1), date(2027, 1, 1), True),
    ("Vigente", date(2025, 1, 1), date(2026, 1, 1), True),
    ("Vigente", date(2025, 1, 1), date(2025, 12, 31), False),
    ("Vigente", date(2026, 1, 2), date(2027, 1, 1), False),
    ("Vencida", date(2025, 1, 1), date(2025, 12, 31), False),
    ("Suspendida", date(2025, 1, 1), date(2027, 1, 1), False),
    ("Cancelada", date(2025, 1, 1), date(2027, 1, 1), False),
])
def testEstadoYVigenciaAutorizacion(estado, inicio, fin, esperado):
    hoy = date(2026, 1, 1)
    autorizacion = SimpleNamespace(
        estadoAutorizacion=estado,
        fechaInicioVigencia=inicio,
        fechaFinVigencia=fin,
    )

    # Camino feliz: estado vigente y fecha dentro del intervalo permitido.
    if esperado:
        validarVigente(autorizacion, hoy)
    else:
        # Camino negativo: estado o periodo de vigencia inválido.
        with pytest.raises(ErrorNegocio, match="autorización vigente") as error:
            validarVigente(autorizacion, hoy)
        assert error.value.estado == 409


# Prueba parametrizada: una resolución no puede emitirse en el futuro.
@pytest.mark.parametrize(("emision", "esperado"), [
    ("2025-12-31", True),
    ("2026-01-01", True),
    ("2026-01-02", False),
])
def testFechaEmisionResolucion(emision, esperado):
    hoy = date(2026, 1, 1)
    datos = {
        "fechaEmision": emision,
        "numeroResolucion": "RES-001",
        "fundamentoDecision": "Cumple los requisitos.",
    }

    if esperado:
        # Camino feliz: conserva la fecha y el tipo de decisión.
        resultado = datosResolucionValidados(datos, "Otorgar", hoy)
        assert resultado["fechaEmision"] == date.fromisoformat(emision)
        assert resultado["tipoDecision"] == "Otorgar"
    else:
        # Camino negativo: rechaza una fecha futura.
        with pytest.raises(ErrorNegocio, match="futuro"):
            datosResolucionValidados(datos, "Otorgar", hoy)


# MÓDULO: FISCALIZACIÓN

# Camino negativo: el acta debe relacionarse con al menos una entidad.
def testActaSinElementoFiscalizado():
    fiscalizacion = Fiscalizacion(None, None)
    usuario = UsuarioAutenticado("S001", SUTRAN)
    datosActa = {
        "idAutorizacion": None,
        "idVehiculo": None,
        "idConductor": None,
    }

    # Se rechaza antes de consultar los repositorios.
    with pytest.raises(ErrorNegocio, match="Relacione"):
        fiscalizacion.registrarActaFiscalizacion(datosActa, usuario)


# MÓDULO: VALIDACIONES DE ENTRADA (EMPRESAS Y OTROS MÓDULOS)

# Camino feliz: convierte una fecha ISO válida en un objeto date.
def testFechaValida():
    assert fecha({"valor": "2026-01-01"}, "valor") == date(2026, 1, 1)


# Prueba parametrizada negativa: rechaza texto y fechas inexistentes.
@pytest.mark.parametrize("valor", ["fecha", "2026-02-30", ""])
def testFechaInvalida(valor):
    with pytest.raises(ErrorNegocio, match="fecha"):
        fecha({"valor": valor}, "valor")


# Prueba parametrizada positiva: acepta los límites y hasta dos decimales.
@pytest.mark.parametrize("valor", ["0", "10", "1.25"])
def testNumeroValido(valor):
    assert numero({"valor": valor}, "valor", 0, 10) == Decimal(valor)


# Prueba parametrizada negativa: rechaza números fuera del rango,
# valores no finitos y valores con precisión superior a la permitida.
@pytest.mark.parametrize("valor", ["NaN", "1.111", "-1", "11"])
def testNumeroInvalido(valor):
    with pytest.raises(ErrorNegocio, match="intervalo o precisión"):
        numero({"valor": valor}, "valor", 0, 10)


# MÓDULO: CONTROL DE ACCESO

# Camino negativo: una empresa no tiene permisos del responsable MTC.
def testEmpresaNoPuedeActuarComoResponsable():
    usuario = UsuarioAutenticado("E001", EMPRESA)
    with pytest.raises(ErrorNegocio) as error:
        usuario.exigirRol(RESPONSABLE)
    assert error.value.estado == 403


# Camino feliz: el responsable tiene el rol requerido.
def testResponsableTienePermiso():
    usuario = UsuarioAutenticado("R001", RESPONSABLE)
    usuario.exigirRol(RESPONSABLE)


# Camino negativo: una contraseña de cinco caracteres no cumple el mínimo.
def testContrasenaCorta():
    from src.infrastructure.api.seguridad import protegerContrasena

    with pytest.raises(ErrorNegocio, match="12 y 72"):
        protegerContrasena("corta")


# Camino feliz: una contraseña válida se protege mediante un hash.
def testContrasenaValida():
    from src.infrastructure.api.seguridad import protegerContrasena

    contrasena = "ClavePrueba123"
    resultado = protegerContrasena(contrasena)
    assert isinstance(resultado, str)
    assert resultado != contrasena
    assert resultado.startswith("$2b$")