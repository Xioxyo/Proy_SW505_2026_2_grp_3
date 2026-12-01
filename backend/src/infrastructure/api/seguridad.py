import os
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ...application.empresas import ALTA_EMPRESA, Empresas, opcion, texto
from ...domain.entidades import EMPRESA, EVALUADOR, RESPONSABLE, SUTRAN, ErrorNegocio, UsuarioAutenticado

PORTADOR = HTTPBearer(auto_error=False)
EMISOR = "sw505-transporte"
HASH_FICTICIO = b"$2b$12$nMIep5.0Pj1.Jec./eXc9OjJtIEiastF9SvOSyHoL.AaXcB/M79De"


def protegerContrasena(contrasena):
    if not isinstance(contrasena, str) or not 12 <= len(contrasena.encode("utf-8")) <= 72:
        raise ErrorNegocio("La contraseña debe tener entre 12 y 72 bytes UTF-8.")
    return bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


class Seguridad:
    def __init__(self, unidad, clave=None):
        self.unidad = unidad
        self.clave = clave

    def secreto(self):
        clave = self.clave or os.getenv("CLAVE_JWT", "")
        if len(clave.encode("utf-8")) < 32:
            raise ErrorNegocio("Configure CLAVE_JWT con al menos 32 bytes aleatorios.", 503)
        return clave

    def autenticarUsuario(self, correoElectronico, contrasena):
        if not isinstance(correoElectronico, str) or not isinstance(contrasena, str) or len(contrasena.encode("utf-8")) > 72:
            raise ErrorNegocio("Credenciales inválidas.", 401)
        correo = correoElectronico.strip().lower()
        with self.unidad() as repositorios:
            empleados = repositorios.empleados.listar(correoInstitucional=correo)
            empresas = repositorios.empresas.listar(correoElectronico=correo)
        empleado = empleados[0] if empleados else None
        empresa = empresas[0] if empresas else None
        if empleado is not None:
            hashGuardado = empleado.contrasena
            activo = empleado.estadoEmpleado == "Activo"
            identidad = UsuarioAutenticado(empleado.idEmpleado, empleado.rol)
        elif empresa is not None and empresa.hashContrasena:
            hashGuardado = empresa.hashContrasena
            activo = empresa.estadoRegistro == "Activo"
            identidad = UsuarioAutenticado(empresa.idEmpresa, EMPRESA)
        else:
            hashGuardado = HASH_FICTICIO.decode("ascii")
            activo = False
            identidad = None
        try:
            coincide = bcrypt.checkpw(contrasena.encode("utf-8"), hashGuardado.encode("utf-8"))
        except ValueError:
            coincide = False
        if not coincide or not activo:
            raise ErrorNegocio("Credenciales inválidas.", 401)
        return {"token": self.emitir(identidad, timedelta(hours=1)), "rol": identidad.rol}

    def emitir(self, identidad, validez):
        instante = datetime.now(timezone.utc)
        return jwt.encode({
            "sub": identidad.identificador, "rol": identidad.rol, "dni": identidad.dni,
            "iat": instante, "exp": instante + validez, "iss": EMISOR,
        }, self.secreto(), algorithm="HS256")

    def invitarEmpresa(self, ruc, dni):
        if not re.fullmatch(r"[0-9]{11}", ruc) or not re.fullmatch(r"[0-9]{8}", dni):
            raise ErrorNegocio("Indique un RUC de 11 dígitos y un DNI de 8 dígitos.")
        return self.emitir(UsuarioAutenticado(ruc, ALTA_EMPRESA, dni), timedelta(minutes=30))

    def crearEmpleado(self, datos, contrasena):
        correo = Empresas.correo(datos)
        clave = protegerContrasena(contrasena)
        with self.unidad() as repositorios:
            if repositorios.empresas.listar(correoElectronico=correo):
                raise ErrorNegocio("Correo electrónico no disponible.", 409)
            empleado = repositorios.empleados.insertar(
                dni=texto(datos, "dni", 8, patron=r"[0-9]{8}"),
                nombres=texto(datos, "nombres", 50),
                apellidos=texto(datos, "apellidos", 80),
                correoInstitucional=correo, contrasena=clave, estadoEmpleado="Activo",
                rol=opcion(datos, "rol", (EVALUADOR, RESPONSABLE, SUTRAN)),
            )
        return empleado.idEmpleado

    def verificar(self, token):
        try:
            datos = jwt.decode(token, self.secreto(), algorithms=["HS256"], issuer=EMISOR,
                               options={"require": ["sub", "exp", "iat", "iss", "rol"]})
        except jwt.InvalidTokenError:
            raise ErrorNegocio("Sesión inválida o vencida.", 401) from None
        identidad = UsuarioAutenticado(datos["sub"], datos["rol"], datos.get("dni"))
        if identidad.rol == ALTA_EMPRESA:
            return identidad
        with self.unidad() as repositorios:
            if identidad.rol == EMPRESA:
                empresa = repositorios.empresas.buscar(identidad.identificador)
                autorizado = empresa and empresa.estadoRegistro == "Activo" and empresa.hashContrasena
            elif identidad.rol in (EVALUADOR, RESPONSABLE, SUTRAN):
                empleado = repositorios.empleados.buscar(identidad.identificador)
                autorizado = empleado and empleado.estadoEmpleado == "Activo" and empleado.rol == identidad.rol
            else:
                autorizado = False
        if not autorizado:
            raise ErrorNegocio("Sesión inválida o vencida.", 401)
        return identidad


def autenticarPeticion(peticion: Request, credencial: HTTPAuthorizationCredentials | None = Depends(PORTADOR)):
    if credencial is None:
        raise ErrorNegocio("Inicie sesión para continuar.", 401)
    return peticion.app.state.seguridad.verificar(credencial.credentials)
