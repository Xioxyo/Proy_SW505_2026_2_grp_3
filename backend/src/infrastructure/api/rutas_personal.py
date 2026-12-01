from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from ...domain.entidades import RESPONSABLE
from .rutas_empresa import Identidad, leerFormulario

enrutador = APIRouter(prefix="/api/personal")


@enrutador.get("/bandeja")
def bandeja(peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.bandeja(usuario)


@enrutador.post("/solicitudes/{identificador}/observaciones", status_code=201)
def registrarObservacion(identificador: str, datos: dict, peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.registrarObservacion(identificador, datos, usuario)


@enrutador.patch("/solicitudes/{identificador}/vehiculos/{unidad}")
def evaluarVehiculo(identificador: str, unidad: str, datos: dict, peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.evaluarVehiculo(identificador, unidad, datos, usuario)


@enrutador.patch("/observaciones/{identificador}")
def evaluarSubsanacion(identificador: str, datos: dict, peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.evaluarSubsanacion(
        identificador, datos.get("resultadoRevision"), datos.get("comentarioEvaluacion"), usuario,
    )


@enrutador.post("/solicitudes/{identificador}/conclusion")
def concluirEvaluacion(identificador: str, peticion: Request, usuario: Identidad):
    return peticion.app.state.expedientes.concluirEvaluacion(identificador, usuario)


@enrutador.post("/solicitudes/{identificador}/resoluciones", status_code=201)
async def registrarResolucion(identificador: str, peticion: Request, usuario: Identidad):
    usuario.exigirRol(RESPONSABLE)
    datos, adjuntos = await leerFormulario(peticion)
    return await run_in_threadpool(peticion.app.state.autorizaciones.registrarResolucion,
                                   identificador, {**datos, "archivoPdf": adjuntos.get("archivoPdf")}, usuario)


@enrutador.get("/actas")
def listarActas(peticion: Request, usuario: Identidad):
    return peticion.app.state.fiscalizacion.listarActas(usuario)


@enrutador.post("/actas", status_code=201)
def registrarActa(datos: dict, peticion: Request, usuario: Identidad):
    return peticion.app.state.fiscalizacion.registrarActaFiscalizacion(datos, usuario)


@enrutador.post("/actas/{identificador}/decision")
async def registrarDecisionFiscalizacion(identificador: str, peticion: Request, usuario: Identidad):
    usuario.exigirRol(RESPONSABLE)
    datos, adjuntos = await leerFormulario(peticion)
    return await run_in_threadpool(peticion.app.state.fiscalizacion.registrarDecisionFiscalizacion,
                                   identificador, {**datos, "archivoPdf": adjuntos.get("archivoPdf")}, usuario)
