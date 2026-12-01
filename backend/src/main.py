import asyncio
import logging
import os
from argparse import ArgumentParser
from contextlib import asynccontextmanager, suppress
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from mysql.connector import Error as ErrorMySQL

from .application.autorizaciones import Autorizaciones
from .application.empresas import Empresas
from .application.expedientes import Expedientes
from .application.fiscalizacion import Fiscalizacion
from .application.flota import Flota
from .domain.entidades import EVALUADOR, RESPONSABLE, SUTRAN, ErrorNegocio, ahora
from .infrastructure.api import rutas_empresa, rutas_personal
from .infrastructure.api.seguridad import Seguridad, protegerContrasena
from .infrastructure.database.conexion import conectar, crearUnidadTrabajo
from .infrastructure.documentos.documentos import AlmacenDocumentos
from .infrastructure.integracion.notificaciones import notificar
from .infrastructure.observabilidad.auditoria import auditar

RUTA_BACKEND = Path(__file__).resolve().parents[1]
RUTA_FRONTEND = RUTA_BACKEND.parent / "frontend"
load_dotenv(RUTA_BACKEND / ".env")
registro = logging.getLogger("uvicorn.error")


async def programarVigencias(autorizaciones, intervalo):
    while True:
        try:
            await asyncio.to_thread(autorizaciones.actualizarVigencias, ahora().date())
        except (ErrorMySQL, ErrorNegocio, ValueError):
            registro.warning("No se pudo actualizar la vigencia de las autorizaciones.")
        await asyncio.sleep(intervalo)


def crearAplicacion(*, proveedorConexion=conectar, directorioDocumentos=None, clave=None,
                   intervaloVigencias=None, notificador=notificar):
    directorio = directorioDocumentos or os.getenv("DIRECTORIO_DOCUMENTOS") or RUTA_BACKEND / "documentos_guardados"
    almacen = AlmacenDocumentos(directorio)
    unidad = crearUnidadTrabajo(almacen, proveedorConexion)
    autorizaciones = Autorizaciones(unidad, auditar, notificador)
    intervalo = int(os.getenv("INTERVALO_VIGENCIAS_SEGUNDOS", "3600")) if intervaloVigencias is None else intervaloVigencias

    @asynccontextmanager
    async def cicloVida(aplicacion):
        tarea = asyncio.create_task(programarVigencias(autorizaciones, intervalo)) if intervalo > 0 else None
        try:
            yield
        finally:
            if tarea:
                tarea.cancel()
                with suppress(asyncio.CancelledError):
                    await tarea

    aplicacion = FastAPI(title="Autorizaciones de transporte terrestre", lifespan=cicloVida)
    aplicacion.state.almacen = almacen
    aplicacion.state.seguridad = Seguridad(unidad, clave)
    aplicacion.state.empresas = Empresas(unidad, protegerContrasena, auditar)
    aplicacion.state.flota = Flota(unidad, auditar)
    aplicacion.state.expedientes = Expedientes(unidad, notificador, auditar)
    aplicacion.state.autorizaciones = autorizaciones
    aplicacion.state.fiscalizacion = Fiscalizacion(unidad, auditar)
    aplicacion.include_router(rutas_empresa.enrutador)
    aplicacion.include_router(rutas_personal.enrutador)
    aplicacion.mount("/css", StaticFiles(directory=RUTA_FRONTEND / "public" / "css", check_dir=False), name="css")
    aplicacion.mount("/js", StaticFiles(directory=RUTA_FRONTEND / "src" / "js", check_dir=False), name="js")

    @aplicacion.exception_handler(ErrorNegocio)
    async def errorNegocio(peticion: Request, error: ErrorNegocio):
        cabeceras = {"WWW-Authenticate": "Bearer"} if error.estado == 401 else None
        return JSONResponse({"detail": str(error)}, status_code=error.estado, headers=cabeceras)

    @aplicacion.exception_handler(ErrorMySQL)
    async def errorBaseDatos(peticion: Request, error: ErrorMySQL):
        registro.error("Error MySQL %s durante %s %s", error.errno, peticion.method, peticion.url.path)
        estado = 409 if error.errno in (1205, 1213) else 503
        return JSONResponse({"detail": "No se pudo completar la operación. Intente nuevamente."}, status_code=estado)

    @aplicacion.middleware("http")
    async def evitarCachePrivada(peticion, continuar):
        respuesta = await continuar(peticion)
        if peticion.url.path.startswith("/api/"):
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @aplicacion.get("/", include_in_schema=False)
    @aplicacion.get("/empresa", include_in_schema=False)
    def portalEmpresa():
        return FileResponse(RUTA_FRONTEND / "src" / "views" / "empresa.html")

    @aplicacion.get("/personal", include_in_schema=False)
    def portalPersonal():
        return FileResponse(RUTA_FRONTEND / "src" / "views" / "personal.html")

    return aplicacion


app = crearAplicacion()


if __name__ == "__main__":
    analizador = ArgumentParser()
    opciones = analizador.add_subparsers(dest="comando", required=True)
    invitacion = opciones.add_parser("invitar-empresa")
    invitacion.add_argument("ruc")
    invitacion.add_argument("dni")
    vigencias = opciones.add_parser("actualizar-vigencias")
    vigencias.add_argument("fecha")
    empleado = opciones.add_parser("crear-empleado")
    empleado.add_argument("rol", choices=(EVALUADOR, RESPONSABLE, SUTRAN))
    empleado.add_argument("dni")
    empleado.add_argument("nombres")
    empleado.add_argument("apellidos")
    empleado.add_argument("correoElectronico")
    argumentos = analizador.parse_args()
    try:
        if argumentos.comando == "invitar-empresa":
            print(app.state.seguridad.invitarEmpresa(argumentos.ruc, argumentos.dni))
        elif argumentos.comando == "crear-empleado":
            contrasena = getpass("Contraseña del empleado: ")
            if contrasena != getpass("Repita la contraseña: "):
                raise ErrorNegocio("Las contraseñas no coinciden.")
            identificador = app.state.seguridad.crearEmpleado(vars(argumentos), contrasena)
            auditar("crearEmpleado", None, identificador)
            print(identificador)
        else:
            print(app.state.autorizaciones.actualizarVigencias(argumentos.fecha))
    except ErrorNegocio as error:
        analizador.error(str(error))
    except ErrorMySQL as error:
        analizador.error(f"Error MySQL {error.errno}. Verifique la configuración de la base de datos.")
