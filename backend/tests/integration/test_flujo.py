import json
import os
from datetime import timedelta
from pathlib import Path
from secrets import token_hex

import mysql.connector
import pytest
from fastapi.testclient import TestClient

from src.domain.entidades import ahora
from src.main import crearAplicacion

PDF = b"%PDF-1.4\n%%EOF"
CONTRASENA = "PruebaSW505!2026"


@pytest.fixture(scope="module")
def baseDePrueba():
    if not os.getenv("SW505_TEST_MYSQL_USER"):
        pytest.skip("Configure SW505_TEST_MYSQL_USER para ejecutar MySQL real.")
    opciones = dict(
        host=os.getenv("SW505_TEST_MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("SW505_TEST_MYSQL_PORT", "3306")),
        user=os.environ["SW505_TEST_MYSQL_USER"],
        password=os.getenv("SW505_TEST_MYSQL_PASSWORD", ""),
        charset="utf8mb4",
    )
    nombre = "sw505_test_" + token_hex(8)
    carpeta = Path(__file__).resolve().parents[3] / "database"
    with mysql.connector.connect(**opciones, autocommit=True) as administrador:
        with administrador.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{nombre}` CHARACTER SET utf8mb4")
            try:
                cursor.execute(f"USE `{nombre}`")
                for archivo in ("01_esquema.sql", "02_datos_prueba.sql"):
                    contenido = (carpeta / archivo).read_text(encoding="utf-8")
                    for resultado in cursor.execute(contenido, multi=True):
                        if resultado.with_rows:
                            resultado.fetchall()
                cursor.execute("SHOW TABLES")
                assert len(cursor.fetchall()) == 10
                yield lambda: mysql.connector.connect(**opciones, database=nombre)
            finally:
                cursor.execute(f"DROP DATABASE `{nombre}`")


def obtenerResultado(respuesta, esperado):
    assert respuesta.status_code == esperado, respuesta.text
    return respuesta.json()


def probarSesion(cliente, nombre):
    datos = obtenerResultado(cliente.post("/api/sesion", json={
        "correoElectronico": nombre + "@ejemplo.test", "contrasena": CONTRASENA,
    }), 200)
    return {"Authorization": "Bearer " + datos["token"]}


def adjuntar(cliente, ruta, actor, datos, campo="sustento", estado=201):
    return obtenerResultado(cliente.post(ruta, headers=actor, data={"datos": json.dumps(datos)},
                                         files={campo: ("prueba.pdf", PDF, "application/pdf")}), estado)


def testFlujoCompleto(baseDePrueba, tmp_path):
    avisos = []
    aplicacion = crearAplicacion(proveedorConexion=baseDePrueba, directorioDocumentos=tmp_path,
                                 clave="clave-de-prueba-larga-y-aleatoria-en-produccion", intervaloVigencias=0,
                                 notificador=lambda *aviso: avisos.append(aviso))
    instante = ahora()
    hoy = instante.date()
    futuro = (hoy + timedelta(days=90)).isoformat()
    hoyIso = hoy.isoformat()
    assert aplicacion.state.autorizaciones.actualizarVigencias(hoy) == 1
    with TestClient(aplicacion) as cliente:
        assert cliente.get("/empresa").status_code == 200
        assert cliente.get("/personal").status_code == 200
        assert cliente.get("/js/app.js").status_code == 200
        assert cliente.get("/css/estilos.css").status_code == 200
        assert cliente.get("/openapi.json").status_code == 200
        assert cliente.get("/api/flota").status_code == 401
        empresa = probarSesion(cliente, "empresa")
        evaluador = probarSesion(cliente, "evaluador")
        responsable = probarSesion(cliente, "responsable")
        sutran = probarSesion(cliente, "sutran")
        perfil = obtenerResultado(cliente.get("/api/empresa", headers=empresa), 200)
        assert "hashContrasena" not in perfil

        invitacion = aplicacion.state.seguridad.invitarEmpresa("20123456789", "01234567")
        alta = {"Authorization": "Bearer " + invitacion}
        datosEmpresa = {"ruc": "20123456789", "razonSocial": "Otra Empresa SAC", "domicilioFiscal": "Lima",
                        "correoElectronico": "otra@ejemplo.test", "telefono": "900123456",
                        "dniRepresentanteLegal": "01234567", "nombresRepresentanteLegal": "Ana",
                        "apellidosRepresentanteLegal": "Arias", "cargoRepresentanteLegal": "Gerente",
                        "modalidadServicio": "Mercancias_General", "contrasena": CONTRASENA}
        assert cliente.post("/api/empresas", headers=empresa, json=datosEmpresa).status_code == 403
        obtenerResultado(cliente.post("/api/empresas", headers=alta, json=datosEmpresa), 201)
        assert cliente.post("/api/empresas", headers=alta, json=datosEmpresa).status_code == 409
        otra = probarSesion(cliente, "otra")
        assert obtenerResultado(cliente.patch("/api/empresa/contacto", headers=empresa,
                                               json={"telefono": "900000002", "idEmpresa": "otro"}), 200)["telefono"] == "900000002"

        vehiculo = {"placa": "TST002", "numeroChasisVin": "PRUEBA00000000002", "categoriaVehicular": "N2",
                    "configuracionVehicular": "C2", "tipoCarroceria": "Furgon", "marca": "Prueba", "modelo": "Carga",
                    "anioFabricacion": 2024, "numeroEjes": 2, "pesoNetoKg": "2300.50", "modalidadTenencia": "Leasing Financiero",
                    "numeroSoat": "SOAT22", "fechaVencimientoSoat": futuro, "numeroCitv": "CITV22", "fechaVencimientoCitv": futuro}
        flota = adjuntar(cliente, "/api/flota/vehiculos", empresa, vehiculo, "documentos")
        rutaVehiculo = "/api/flota/vehiculos/" + flota["idVehiculo"]
        assert cliente.patch(rutaVehiculo, headers=otra, json={"marca": "Ajena"}).status_code == 404
        assert cliente.post("/api/flota/vehiculos", headers=empresa, json=vehiculo).status_code == 409
        conductor = obtenerResultado(cliente.post("/api/flota/conductores", headers=empresa, json={
            "dniConductor": "00000009", "nombres": "José", "apellidos": "Prueba", "categoriaLicencia": "A-IIb",
            "fechaVencimientoLicencia": futuro,
        }), 201)
        rutaDoc = "/api/flota/documentos/" + flota["documentos"][0]
        assert cliente.get(rutaDoc, headers=empresa).content == PDF
        assert cliente.get(rutaDoc, headers=otra).status_code == 404

        datosSolicitud = {"tipoTramite": "Autorizacion inicial", "tipoCarga": "Carga_General",
                          "descripcionPeticion": "Autorización de prueba",
                          "vehiculos": [{"idVehiculo": flota["idVehiculo"], "idConductor": conductor["idConductor"],
                                         "accionSolicitada": "Incorporar_Flota"}]}
        assert cliente.post("/api/solicitudes", headers=empresa, json=datosSolicitud).status_code == 422
        solicitud = adjuntar(cliente, "/api/solicitudes", empresa, datosSolicitud)
        ruta = "/api/solicitudes/" + solicitud["idSolicitud"]
        personal = ruta.replace("/api/", "/api/personal/")
        detalle = obtenerResultado(cliente.get(ruta, headers=evaluador), 200)
        assert cliente.get(ruta, headers=otra).status_code == 404
        assert cliente.get(ruta + "/documentos/" + solicitud["archivosAdjuntos"][0]["referencia"], headers=otra).status_code == 404
        assert cliente.post(personal + "/conclusion", headers=empresa).status_code == 403
        assert cliente.post(personal + "/conclusion", headers=evaluador).status_code == 409
        observacion = obtenerResultado(cliente.post(personal + "/observaciones", headers=evaluador, json={
            "requisitoObservado": "Sustento", "detalleObservacion": "Aclare la información.", "fechaLimiteSubsanacion": futuro,
        }), 201)
        observacionRuta = "/observaciones/" + observacion["idObservacion"]
        adjuntar(cliente, "/api" + observacionRuta + "/subsanaciones", otra, {}, "archivoCorrectivo", 404)
        for resultado in ("Mantenida", "Subsanada"):
            adjuntar(cliente, "/api" + observacionRuta + "/subsanaciones", empresa, {}, "archivoCorrectivo", 200)
            assert cliente.post(personal + "/conclusion", headers=evaluador).status_code == 409
            obtenerResultado(cliente.patch("/api/personal" + observacionRuta, headers=evaluador, json={
                "resultadoRevision": resultado, "comentarioEvaluacion": "Evidencia revisada.",
            }), 200)
        unidad = detalle["vehiculos"][0]["idSolicitudVehicular"]
        obtenerResultado(cliente.patch(personal + "/vehiculos/" + unidad, headers=evaluador,
                                       json={"resultadoEvaluacion": "Conforme"}), 200)

        decision = {"tipoDecision": "Otorgar", "numeroResolucion": "RES-PRUEBA", "fechaEmision": hoyIso,
                    "fundamentoDecision": "Expediente conforme.", "numeroRegistro": "REG-PRUEBA",
                    "fechaInicioVigencia": hoyIso, "fechaFinVigencia": futuro}
        adjuntar(cliente, personal + "/resoluciones", responsable, decision, "archivoPdf", 409)
        concluida = obtenerResultado(cliente.post(personal + "/conclusion", headers=evaluador), 200)
        assert concluida["fechaConclusionEvaluacion"]
        assert cliente.post(
            personal + "/resoluciones", headers=responsable, data={"datos": json.dumps(decision)},
            files={"archivoPdf": ("invalido.pdf", b"sin firma PDF", "application/pdf")},
        ).status_code == 422
        assert not any(autorizacion["numeroRegistro"] == "REG-PRUEBA" for autorizacion in
                       obtenerResultado(cliente.get("/api/autorizaciones", headers=empresa), 200))
        resolucion = adjuntar(cliente, personal + "/resoluciones", responsable, decision, "archivoPdf")
        adjuntar(cliente, personal + "/resoluciones", responsable, decision, "archivoPdf", 409)
        idAutorizacion = resolucion["idAutorizacion"]
        rutaAutorizacion = "/api/autorizaciones/" + idAutorizacion
        autorizacion = obtenerResultado(cliente.get(rutaAutorizacion, headers=empresa), 200)["autorizacion"]
        assert autorizacion["flotaHabilitada"] == [flota["idVehiculo"]]
        assert cliente.get(rutaAutorizacion, headers=otra).status_code == 404
        assert cliente.patch(rutaVehiculo, headers=empresa, json={"estadoRegistro": "Retirado"}).status_code == 409

        modificacion = adjuntar(cliente, rutaAutorizacion + "/modificaciones", empresa, {
            "tipoCarga": "Carga_General", "descripcionPeticion": "Actualización de domicilio",
            "cambioSolicitado": {"campo": "domicilioFiscal", "valor": "Nuevo domicilio"},
        })
        evaluar = "/api/personal/solicitudes/" + modificacion["idSolicitud"]
        obtenerResultado(cliente.post(evaluar + "/conclusion", headers=evaluador), 200)
        adjuntar(cliente, evaluar + "/resoluciones", responsable,
                 {**decision, "tipoDecision": "Modificar", "numeroResolucion": "RES-MOD"}, "archivoPdf")
        assert obtenerResultado(cliente.get("/api/empresa", headers=empresa), 200)["domicilioFiscal"] == "Nuevo domicilio"

        acta = obtenerResultado(cliente.post("/api/personal/actas", headers=sutran, json={
            "numeroActa": "ACTA-PRUEBA", "idAutorizacion": idAutorizacion,
            "fechaIntervencion": (instante - timedelta(seconds=1)).isoformat(timespec="seconds"),
            "descripcionHallazgos": "Hallazgo de prueba.",
        }), 201)
        sancion = {"decisionActa": "Suspension", "numeroResolucion": "RES-SANCION", "fechaEmision": hoyIso,
                   "fundamentoDecision": "Decisión simulada de prueba."}
        rutaActa = "/api/personal/actas/" + acta["idActa"] + "/decision"
        adjuntar(cliente, rutaActa, sutran, sancion, "archivoPdf", 403)
        resultado = adjuntar(cliente, rutaActa, responsable, sancion, "archivoPdf", 200)
        assert resultado["resolucion"]["idActa"] == acta["idActa"]
        assert obtenerResultado(cliente.get(rutaAutorizacion, headers=empresa), 200)["autorizacion"]["estadoAutorizacion"] == "Suspendida"
        assert aplicacion.state.autorizaciones.actualizarVigencias(hoy + timedelta(days=91)) == 1
        assert aplicacion.state.autorizaciones.actualizarVigencias(hoy + timedelta(days=91)) == 0
        assert obtenerResultado(cliente.get(rutaAutorizacion, headers=empresa), 200)["autorizacion"]["estadoAutorizacion"] == "Vencida"
        assert [asunto for _, asunto, _ in avisos] == [
            "Observación registrada", "Subsanación evaluada", "Subsanación evaluada", "Resolución registrada", "Resolución registrada",
        ]
