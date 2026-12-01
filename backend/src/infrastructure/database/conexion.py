import json
import os
import re
from contextlib import contextmanager, suppress
from dataclasses import fields
from secrets import choice
from string import ascii_uppercase, digits

import mysql.connector
from mysql.connector import IntegrityError

from ...domain.entidades import ErrorNegocio
from ...domain.repositorios import Repositorios
from ..persistence.autorizaciones_dao import crearAutorizaciones
from ..persistence.expedientes_dao import crearExpedientes
from ..persistence.padrones_dao import crearPadrones


def conectar():
    if not os.getenv("MYSQL_USER") or not os.getenv("MYSQL_DATABASE"):
        raise ErrorNegocio("Configure MYSQL_USER y MYSQL_DATABASE en backend/.env.", 503)
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.environ["MYSQL_USER"],
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.environ["MYSQL_DATABASE"],
        charset="utf8mb4",
        connection_timeout=5,
    )


def convertirColumna(campo):
    if campo == "contrasena":
        return "contraseña"
    return re.sub(r"(?<!^)(?=[A-Z])", "_", campo).lower()


class Tabla:
    def __init__(self, cursor, entidad, camposJson=()):
        self.cursor = cursor
        self.entidad = entidad
        self.tabla = convertirColumna(entidad.__name__).upper()
        self.columnas = {campo.name: convertirColumna(campo.name) for campo in fields(entidad)}
        self.clave = next(iter(self.columnas))
        self.camposJson = camposJson
        self.seleccion = ", ".join(f"`{columna}` AS `{campo}`" for campo, columna in self.columnas.items())

    def convertir(self, fila):
        for campo in self.camposJson:
            if fila[campo] is not None:
                fila[campo] = json.loads(fila[campo])
        return self.entidad(**fila)

    def valor(self, campo, valor):
        if campo in self.camposJson and valor is not None:
            return json.dumps(valor, ensure_ascii=False)
        return valor

    def listar(self, *, bloquear=False, **filtros):
        condiciones = " AND ".join(f"`{self.columnas[campo]}` <=> %s" for campo in filtros)
        consulta = f"SELECT {self.seleccion} FROM `{self.tabla}`"
        if condiciones:
            consulta += f" WHERE {condiciones}"
        if bloquear:
            consulta += " FOR UPDATE"
        self.cursor.execute(consulta, tuple(filtros.values()))
        return [self.convertir(fila) for fila in self.cursor.fetchall()]

    def buscar(self, identificador, *, bloquear=False):
        filas = self.listar(bloquear=bloquear, **{self.clave: identificador})
        return filas[0] if filas else None

    def insertar(self, **datos):
        columnas = ", ".join(f"`{self.columnas[campo]}`" for campo in (self.clave, *datos))
        marcas = ", ".join(["%s"] * (len(datos) + 1))
        valores = tuple(self.valor(campo, valor) for campo, valor in datos.items())
        for _ in range(12):
            identificador = "".join(choice(ascii_uppercase + digits) for _ in range(4))
            try:
                self.cursor.execute(
                    f"INSERT INTO `{self.tabla}` ({columnas}) VALUES ({marcas})",
                    (identificador, *valores),
                )
            except IntegrityError as error:
                if error.errno == 1062 and re.search(r"\bPRIMARY['\x60]?$", error.msg):
                    continue
                raise
            return self.buscar(identificador)
        raise ErrorNegocio("No se pudo asignar un identificador. Reintente la operación.", 503)

    def actualizar(self, identificador, **datos):
        if datos:
            columnas = ", ".join(f"`{self.columnas[campo]}` = %s" for campo in datos)
            valores = tuple(self.valor(campo, valor) for campo, valor in datos.items())
            self.cursor.execute(
                f"UPDATE `{self.tabla}` SET {columnas} WHERE `{self.columnas[self.clave]}` = %s",
                (*valores, identificador),
            )
        return self.buscar(identificador)

    def vencer(self, fechaReferencia):
        if self.tabla != "AUTORIZACION":
            raise TypeError("La operación requiere el repositorio de autorizaciones.")
        self.cursor.execute(
            """UPDATE AUTORIZACION SET estado_autorizacion = 'Vencida'
               WHERE estado_autorizacion IN ('Vigente', 'Suspendida')
                 AND fecha_fin_vigencia < %s""",
            (fechaReferencia,),
        )
        return self.cursor.rowcount


def crearUnidadTrabajo(almacen, proveedorConexion=conectar):
    @contextmanager
    def unidadTrabajo():
        conexion = proveedorConexion()
        cursor = None
        sesion = almacen.sesion()
        confirmando = False
        try:
            cursor = conexion.cursor(dictionary=True)
            crearTabla = lambda entidad, camposJson=(): Tabla(cursor, entidad, camposJson)
            yield Repositorios(
                **crearPadrones(crearTabla),
                **crearExpedientes(crearTabla),
                **crearAutorizaciones(crearTabla),
                archivos=sesion,
            )
            confirmando = True
            conexion.commit()
        except IntegrityError as error:
            with suppress(mysql.connector.Error):
                conexion.rollback()
            if not confirmando:
                sesion.revertir()
            raise ErrorNegocio("El registro está duplicado o sus relaciones ya no son válidas.", 409) from error
        except Exception:
            with suppress(mysql.connector.Error):
                conexion.rollback()
            # Si la conexión se pierde durante COMMIT, MySQL pudo confirmar los registros.
            if not confirmando:
                sesion.revertir()
            raise
        finally:
            if cursor is not None:
                with suppress(mysql.connector.Error):
                    cursor.close()
            with suppress(mysql.connector.Error):
                conexion.close()

    return unidadTrabajo
