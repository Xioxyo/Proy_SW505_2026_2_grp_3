from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol, TypeVar

from .entidades import (
    ActaFiscalizacion, Autorizacion, Conductor, Empleado, EmpresaTransportista,
    Observacion, Resolucion, SolicitudAdministrativa, SolicitudVehicular, Vehiculo,
)

Entidad = TypeVar("Entidad")


class Repositorio(Protocol[Entidad]):
    def buscar(self, identificador: str, *, bloquear: bool = False) -> Entidad | None: ...
    def listar(self, *, bloquear: bool = False, **filtros) -> list[Entidad]: ...
    def insertar(self, **datos) -> Entidad: ...
    def actualizar(self, identificador: str, **datos) -> Entidad: ...


class Archivos(Protocol):
    def guardar(self, archivo: bytes, *, soloPdf: bool = False) -> str: ...


class RepositorioAutorizaciones(Repositorio[Autorizacion], Protocol):
    def vencer(self, fechaReferencia) -> int: ...


@dataclass
class Repositorios:
    empresas: Repositorio[EmpresaTransportista]
    vehiculos: Repositorio[Vehiculo]
    conductores: Repositorio[Conductor]
    empleados: Repositorio[Empleado]
    solicitudes: Repositorio[SolicitudAdministrativa]
    solicitudesVehiculares: Repositorio[SolicitudVehicular]
    observaciones: Repositorio[Observacion]
    resoluciones: Repositorio[Resolucion]
    autorizaciones: RepositorioAutorizaciones
    actas: Repositorio[ActaFiscalizacion]
    archivos: Archivos

class UnidadTrabajo(Protocol):
    def __call__(self) -> AbstractContextManager[Repositorios]: ...


def obtener(repositorio, identificador, *, bloquear=False):
    entidad = repositorio.buscar(identificador, bloquear=bloquear) if identificador else None
    if entidad is None:
        from .entidades import ErrorNegocio
        raise ErrorNegocio("Registro no encontrado.", 404)
    return entidad
