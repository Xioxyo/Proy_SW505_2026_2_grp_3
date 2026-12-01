from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re

from ..domain.entidades import EMPRESA, ErrorNegocio
from ..domain.repositorios import UnidadTrabajo, obtener

ALTA_EMPRESA = "Alta empresa"
TIPOS_CARGA = ("Carga_General", "MatPel_Peligrosos", "Envios_Rapidos", "Dinero_Valores")


def objeto(valor):
    if not isinstance(valor, dict):
        raise ErrorNegocio("Se esperaba un objeto de datos.")
    return valor


def texto(datos, campo, maximo, *, patron=None, opcional=False):
    valor = datos.get(campo)
    if opcional and valor in (None, ""):
        return None
    if not isinstance(valor, str) or not valor.strip() or len(valor.strip()) > maximo:
        raise ErrorNegocio(f"El campo {campo} requiere texto de hasta {maximo} caracteres.")
    valor = valor.strip()
    if patron and not re.fullmatch(patron, valor, flags=re.ASCII):
        raise ErrorNegocio(f"El formato de {campo} no es válido.")
    return valor


def opcion(datos, campo, opciones):
    valor = datos.get(campo)
    if valor not in opciones:
        raise ErrorNegocio(f"El campo {campo} debe ser uno de: {', '.join(opciones)}.")
    return valor


def fecha(datos, campo, *, opcional=False):
    valor = datos.get(campo)
    if opcional and valor in (None, ""):
        return None
    try:
        return valor if type(valor) is date else date.fromisoformat(valor)
    except (TypeError, ValueError):
        raise ErrorNegocio(f"El campo {campo} requiere una fecha YYYY-MM-DD.") from None


def fechaHora(datos, campo):
    valor = datos.get(campo)
    try:
        resultado = valor if isinstance(valor, datetime) else datetime.fromisoformat(valor)
        if resultado.tzinfo is not None:
            raise ValueError
        return resultado
    except (TypeError, ValueError):
        raise ErrorNegocio(f"El campo {campo} requiere fecha y hora local de Lima.") from None


def numero(datos, campo, minimo, maximo, *, entero=False, opcional=False):
    valor = datos.get(campo)
    if opcional and valor in (None, ""):
        return None
    try:
        resultado = Decimal(str(valor))
        if not minimo <= resultado <= maximo or resultado != round(resultado, 0 if entero else 2):
            raise ValueError
    except (InvalidOperation, ValueError):
        raise ErrorNegocio(f"El valor de {campo} está fuera del intervalo o precisión permitidos.") from None
    return int(resultado) if entero else resultado


def identificador(datos, campo, *, opcional=False):
    valor = texto(datos, campo, 4, patron=r"[A-Za-z0-9]{4}", opcional=opcional)
    return valor.upper() if valor else None


def verificarTitularidad(entidad, usuarioAutenticado):
    if usuarioAutenticado.rol == EMPRESA and entidad.idEmpresa != usuarioAutenticado.identificador:
        raise ErrorNegocio("Registro no encontrado.", 404)


def datosPublicosEmpresa(empresa):
    datos = asdict(empresa)
    datos.pop("hashContrasena")
    return datos


def validarRepresentante(datos):
    return {
        "dniRepresentanteLegal": texto(datos, "dniRepresentanteLegal", 8, patron=r"[0-9]{8}"),
        "nombresRepresentanteLegal": texto(datos, "nombresRepresentanteLegal", 50),
        "apellidosRepresentanteLegal": texto(datos, "apellidosRepresentanteLegal", 80),
        "cargoRepresentanteLegal": texto(datos, "cargoRepresentanteLegal", 50),
    }


class Empresas:
    def __init__(self, unidad: UnidadTrabajo, protegerContrasena, auditar):
        self.unidad = unidad
        self.protegerContrasena = protegerContrasena
        self.auditar = auditar

    def registrarEmpresa(self, datosEmpresa, usuarioAutenticado):
        usuarioAutenticado.exigirRol(ALTA_EMPRESA)
        datosEmpresa = objeto(datosEmpresa)
        ruc = texto(datosEmpresa, "ruc", 11, patron=r"[0-9]{11}")
        representante = validarRepresentante(datosEmpresa)
        if ruc != usuarioAutenticado.identificador or representante["dniRepresentanteLegal"] != usuarioAutenticado.dni:
            raise ErrorNegocio("La invitación corresponde a otro representante o RUC.", 403)
        correo = self.correo(datosEmpresa)
        clave = self.protegerContrasena(datosEmpresa.get("contrasena"))
        with self.unidad() as repositorios:
            if repositorios.empleados.listar(correoInstitucional=correo):
                raise ErrorNegocio("Correo electrónico no disponible.", 409)
            empresa = repositorios.empresas.insertar(
                ruc=ruc, razonSocial=texto(datosEmpresa, "razonSocial", 150),
                domicilioFiscal=texto(datosEmpresa, "domicilioFiscal", 200),
                telefono=texto(datosEmpresa, "telefono", 9, patron=r"[0-9]{7,9}"),
                correoElectronico=correo, estadoRegistro="Activo",
                modalidadServicio=opcion(datosEmpresa, "modalidadServicio", ("Mercancias_General", "Mercancias_MatPel", "Mixto")),
                hashContrasena=clave, **representante,
            )
        self.auditar("registrarEmpresa", usuarioAutenticado, empresa.idEmpresa)
        return datosPublicosEmpresa(empresa)

    def consultarEmpresa(self, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        with self.unidad() as repositorios:
            return datosPublicosEmpresa(obtener(repositorios.empresas, usuarioAutenticado.identificador))

    def actualizarContactoEmpresa(self, datosContacto, usuarioAutenticado):
        usuarioAutenticado.exigirRol(EMPRESA)
        datosContacto = objeto(datosContacto)
        datos = {}
        if "telefono" in datosContacto:
            datos["telefono"] = texto(datosContacto, "telefono", 9, patron=r"[0-9]{7,9}")
        if "correoElectronico" in datosContacto:
            datos["correoElectronico"] = self.correo(datosContacto)
        if not datos:
            raise ErrorNegocio("Indique el teléfono o correo electrónico para actualizar.")
        with self.unidad() as repositorios:
            if "correoElectronico" in datos and repositorios.empleados.listar(correoInstitucional=datos["correoElectronico"]):
                raise ErrorNegocio("Correo electrónico no disponible.", 409)
            empresa = repositorios.empresas.actualizar(usuarioAutenticado.identificador, **datos)
        self.auditar("actualizarContactoEmpresa", usuarioAutenticado, empresa.idEmpresa)
        return datosPublicosEmpresa(empresa)

    @staticmethod
    def correo(datos):
        return texto(datos, "correoElectronico", 100, patron=r"[^\s@]+@[^\s@]+\.[^\s@]+").lower()
