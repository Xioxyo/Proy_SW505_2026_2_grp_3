import json
import logging

registro = logging.getLogger("uvicorn.error.auditoria")


def auditar(operacion, usuarioAutenticado, identificador):
    registro.info(json.dumps({
        "operacion": operacion,
        "actor": usuarioAutenticado.identificador if usuarioAutenticado else "sistema",
        "rol": usuarioAutenticado.rol if usuarioAutenticado else "sistema",
        "registro": identificador,
    }, ensure_ascii=False))
