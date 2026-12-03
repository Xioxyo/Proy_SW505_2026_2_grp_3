from datetime import timedelta
from types import SimpleNamespace

import pytest

from src.application.empresas import fecha, numero
from src.application.expedientes import Expedientes
from src.application.flota import LICENCIA_MATPEL, esLicenciaCompatible, validarFlota
from src.domain.entidades import EMPRESA, RESPONSABLE, ErrorNegocio, UsuarioAutenticado, ahora
from src.infrastructure.api.seguridad import Seguridad, protegerContrasena
from src.infrastructure.documentos.documentos import AlmacenDocumentos

# ejecutara 11 veces las acciones referentes a esLicenciaCompatible, prueba parametrizada
@pytest.mark.parametrize(("licencia", "vehiculo", "carga", "esperado"), [
    ("A-IIb", "N2", "Carga_General", True),
    ("A-IIb", "N3", "Carga_General", False),
    ("A-IIb", "O2", "Carga_General", True),
    ("A-IIIa", "O3", "Carga_General", False),
    ("A-IIIb", "N3", "Carga_General", True),
    ("A-IIIc", "O4", "Carga_General", True),
    ("A-IIIc", "N3", "MatPel_Peligrosos", False),
    (LICENCIA_MATPEL, "N3", "MatPel_Peligrosos", False),
    ("A-IIIb+" + LICENCIA_MATPEL, "N3", "MatPel_Peligrosos", True),
    ("A-IIb+" + LICENCIA_MATPEL, "N3", "MatPel_Peligrosos", False),
    ("A-IIIc", "M2", "Carga_General", False),
])
def testCompatibilidad(licencia, vehiculo, carga, esperado):
    assert esLicenciaCompatible(licencia, vehiculo, carga) is esperado

# Caso limite, el dia exacto del vencimiento el documento es aceptado
#el dia siguiente del vencimiento el documento es rechazado 
def testDocumentosVehicularesVencenTrasUltimoDia():
    #fija una fecha de referencia 
    hoy = ahora().date()
    # Se creo un vehiculo de prueba "SimpleNamespace" con los atributos que la funcion
    # que necesita leer
    vehiculo = SimpleNamespace(
        estadoRegistro="Registrado",
        categoriaVehicular="N2",
        fechaVencimientoSoat=hoy, 
        fechaVencimientoCitv=hoy, 
        fechaVencimientoCitvComp=None)
    
    #Para el caso de cargas generales

    # El SOAT y el CITV siguen vigentes el día de su vencimiento.
    validarFlota(vehiculo, None, "Carga_General", hoy)

    # Al día siguiente, la documentación ya está vencida.
    with pytest.raises(ErrorNegocio, match="vencida"):
        validarFlota(vehiculo, None, "Carga_General", hoy + timedelta(days=1))
    

def testMatPelRechazaVehiculoSinCitvComplementario():
    hoy = ahora().date()
    fechaVigente = hoy + timedelta(days=30)

    vehiculo = SimpleNamespace(
        estadoRegistro="Registrado",
        categoriaVehicular="N2",
        fechaVencimientoSoat=fechaVigente,
        fechaVencimientoCitv=fechaVigente,
        fechaVencimientoCitvComp=None,
    )

    # Para MatPel, la ausencia del CITV complementario debe generar un error.
    with pytest.raises(ErrorNegocio, match="complementario"):
        validarFlota(vehiculo, None, "MatPel_Peligrosos", hoy)


def testRequisitosMatPel():
    with pytest.raises(ErrorNegocio, match="planContingencia, registroHidrocarburos"):
        Expedientes.guardarAdjuntos(None, {"sustento": b"contenido"}, "MatPel_Peligrosos")


def testValidacionDeTipos():
    with pytest.raises(ErrorNegocio):
        fecha({"valor": "fecha"}, "valor")
    with pytest.raises(ErrorNegocio):
        numero({"valor": "NaN"}, "valor", 0, 10)
    with pytest.raises(ErrorNegocio):
        numero({"valor": "1.111"}, "valor", 0, 10)
    with pytest.raises(ErrorNegocio):
        protegerContrasena("corta")


def testRolYTokenDeInvitacion():
    usuario = UsuarioAutenticado("E001", EMPRESA)
    with pytest.raises(ErrorNegocio) as error:
        usuario.exigirRol(RESPONSABLE)
    assert error.value.estado == 403
    seguridad = Seguridad(None, "clave-de-prueba-larga-no-usar-en-produccion")
    token = seguridad.invitarEmpresa("20123456789", "01234567")
    identidad = seguridad.verificar(token)
    assert (identidad.identificador, identidad.dni) == ("20123456789", "01234567")
    with pytest.raises(ErrorNegocio) as error:
        seguridad.verificar(token + "alterado")
    assert error.value.estado == 401


def testArchivosPrivadosYReversion(tmp_path):
    almacen = AlmacenDocumentos(tmp_path)
    sesion = almacen.sesion()
    with pytest.raises(ErrorNegocio):
        sesion.guardar(b"<html>documento</html>")
    with pytest.raises(ErrorNegocio):
        almacen.obtener("../fuera.pdf")
    referencia = sesion.guardar(b"%PDF-1.4\n%%EOF", soloPdf=True)
    ruta = almacen.obtener(referencia)
    assert ruta.read_bytes().startswith(b"%PDF-")
    ruta.write_bytes(b"alterado")
    with pytest.raises(ErrorNegocio, match="huella"):
        almacen.obtener(referencia)
    sesion.revertir()
    with pytest.raises(ErrorNegocio):
        almacen.obtener(referencia)
