import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.responses import FileResponse

from ...application.empresas import objeto
from ...domain.entidades import EMPRESA, ErrorNegocio, UsuarioAutenticado
from ..documentos.documentos import MAXIMO_ARCHIVO
from .seguridad import autenticarPeticion

enrutador = APIRouter(prefix="/api")
Identidad = Annotated[UsuarioAutenticado, Depends(autenticarPeticion)]


async def leerArchivo(archivo):
    if not isinstance(archivo, UploadFile) or not archivo.filename:
        raise ErrorNegocio("Adjunte un archivo válido.")
    datos = await archivo.read(MAXIMO_ARCHIVO + 1)
    if len(datos) > MAXIMO_ARCHIVO:
        raise ErrorNegocio("El archivo supera los 10 MiB.")
    return datos


async def leerFormulario(peticion, *, repetidos=False):
    if peticion.headers.get("content-type", "").split(";")[0].lower() == "application/json":
        try:
            return objeto(await peticion.json()), [] if repetidos else {}
        except ValueError:
            raise ErrorNegocio("El cuerpo de la petición debe ser JSON válido.") from None
    async with peticion.form(max_files=10, max_fields=2, max_part_size=128 * 1024) as formulario:
        try:
            datos = objeto(json.loads(formulario.get("datos", "{}")))
        except (TypeError, ValueError):
            raise ErrorNegocio("El campo datos debe contener un objeto JSON.") from None
        adjuntos = [] if repetidos else {}
        for campo, archivo in formulario.multi_items():
            if campo == "datos" or isinstance(archivo, UploadFile) and not archivo.filename:
                continue
            contenido = await leerArchivo(archivo)
            if repetidos:
                adjuntos.append(contenido)
            else:
                if campo in adjuntos:
                    raise ErrorNegocio(f"Se recibió más de un adjunto para {campo}.")
                adjuntos[campo] = contenido
        return datos, adjuntos


def descargar(peticion, referencia, referencias):
    if referencia not in referencias:
        raise ErrorNegocio("Documento no encontrado.", 404)
    return FileResponse(peticion.app.state.almacen.obtener(referencia), filename=referencia,
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@enrutador.post("/sesion")
def iniciarSesion(datos: dict, peticion: Request):
    return peticion.app.state.seguridad.autenticarUsuario(datos.get("correoElectronico"), datos.get("contrasena"))


@enrutador.post("/empresas", status_code=201)
def registrarEmpresa(datos: dict, peticion: Request, usuario: Identidad):
    return peticion.app.state.empresas.registrarEmpresa(datos, usuario)


@enrutador.get("/empresa")
def consultarEmpresa(peticion: Request, usuario: Identidad):
    return peticion.app.state.empresas.consultarEmpresa(usuario)


@enrutador.patch("/empresa/contacto")
def actualizarContacto(datos: dict, peticion: Request, usuario: Identidad):
    return peticion.app.state.empresas.actualizarContactoEmpresa(datos, usuario)


@enrutador.get("/flota")
def listarFlota(peticion: Request, usuario: Identidad):
    return peticion.app.state.flota.listarFlota(usuario)


@enrutador.post("/flota/vehiculos", status_code=201)
async def registrarVehiculo(peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    datos, documentos = await leerFormulario(peticion, repetidos=True)
    return await run_in_threadpool(peticion.app.state.flota.registrarVehiculo, {**datos, "documentos": documentos}, usuario)


@enrutador.patch("/flota/vehiculos/{identificador}")
async def actualizarVehiculo(identificador: str, peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    datos, documentos = await leerFormulario(peticion, repetidos=True)
    return await run_in_threadpool(peticion.app.state.flota.actualizarVehiculo, identificador, {**datos, "documentos": documentos}, usuario)


@enrutador.post("/flota/conductores", status_code=201)
async def registrarConductor(peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    datos, documentos = await leerFormulario(peticion, repetidos=True)
    return await run_in_threadpool(peticion.app.state.flota.registrarConductor, {**datos, "documentos": documentos}, usuario)


@enrutador.patch("/flota/conductores/{identificador}")
async def actualizarConductor(identificador: str, peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    datos, documentos = await leerFormulario(peticion, repetidos=True)
    return await run_in_threadpool(peticion.app.state.flota.actualizarConductor, identificador, {**datos, "documentos": documentos}, usuario)


@enrutador.get("/flota/documentos/{referencia}")
def descargarDocumentoFlota(referencia: str, peticion: Request, usuario: Identidad):
    flota = peticion.app.state.flota.listarFlota(usuario)
    referencias = {documento for entidad in [*flota["vehiculos"], *flota["conductores"]] for documento in entidad.documentos or []}
    return descargar(peticion, referencia, referencias)


@enrutador.post("/solicitudes", status_code=201)
async def presentarSolicitud(peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    datos, adjuntos = await leerFormulario(peticion)
    return await run_in_threadpool(peticion.app.state.expedientes.presentarSolicitud, datos, adjuntos, usuario)


@enrutador.get("/solicitudes")
def listarSolicitudes(peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.listarSolicitudesEmpresa(usuario)


@enrutador.get("/solicitudes/{identificador}")
def consultarSolicitud(identificador: str, peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.consultarSolicitud(identificador, usuario)


@enrutador.get("/solicitudes/{identificador}/documentos/{referencia}")
def descargarDocumentoSolicitud(identificador: str, referencia: str, peticion: Request, usuario: Identidad):
    detalle = peticion.app.state.expedientes.consultarSolicitud(identificador, usuario)
    referencias = {archivo["referencia"] for archivo in detalle["solicitud"].archivosAdjuntos or []}
    referencias.update(resolucion.referenciaArchivoPdf for resolucion in detalle["resoluciones"])
    for observacion in detalle["observaciones"]:
        referencias.add(observacion.referenciaArchivoSubsanacion)
        referencias.update(intento["referenciaArchivoSubsanacion"] for intento in observacion.historialSubsanaciones or [])
    return descargar(peticion, referencia, referencias)


@enrutador.post("/autorizaciones/{identificador}/modificaciones", status_code=201)
async def solicitarModificacion(identificador: str, peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    datos, adjuntos = await leerFormulario(peticion)
    return await run_in_threadpool(peticion.app.state.expedientes.solicitarModificacion,
                                   identificador, {**datos, "archivosAdjuntos": adjuntos}, usuario)


@enrutador.post("/observaciones/{identificador}/subsanaciones")
async def presentarSubsanacion(identificador: str, peticion: Request, usuario: Identidad):
    usuario.exigirRol(EMPRESA)
    _, adjuntos = await leerFormulario(peticion)
    return await run_in_threadpool(peticion.app.state.expedientes.presentarSubsanacion,
                                   identificador, adjuntos.get("archivoCorrectivo"), usuario)


@enrutador.get("/autorizaciones")
def listarAutorizaciones(peticion: Request, usuario: Identidad):
    return peticion.app.state.autorizaciones.listarAutorizaciones(usuario)


@enrutador.get("/autorizaciones/{identificador}")
def consultarAutorizacion(identificador: str, peticion: Request, usuario: Identidad):
    return peticion.app.state.autorizaciones.consultarAutorizacion(identificador, usuario)


@enrutador.get("/autorizaciones/{identificador}/documentos/{referencia}")
def descargarDocumentoAutorizacion(identificador: str, referencia: str, peticion: Request, usuario: Identidad):
    detalle = peticion.app.state.autorizaciones.consultarAutorizacion(identificador, usuario)
    return descargar(peticion, referencia, {resolucion.referenciaArchivoPdf for resolucion in detalle["resoluciones"]})
