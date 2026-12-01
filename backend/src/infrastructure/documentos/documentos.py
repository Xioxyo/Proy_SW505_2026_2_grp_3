import re
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from ...domain.entidades import ErrorNegocio

MAXIMO_ARCHIVO = 10 * 1024 * 1024
TIPOS = {
    b"%PDF-": ".pdf",
    b"\x89PNG\r\n\x1a\n": ".png",
    b"\xff\xd8\xff": ".jpg",
}


class AlmacenDocumentos:
    def __init__(self, directorio):
        self.directorio = Path(directorio).resolve()

    def sesion(self):
        return EscrituraDocumentos(self.directorio)

    def obtener(self, referencia):
        coincidencia = re.fullmatch(r"[a-f0-9]{32}(?:-([a-f0-9]{64}))?\.(pdf|png|jpg)", referencia)
        if not coincidencia:
            raise ErrorNegocio("Documento no encontrado.", 404)
        ruta = self.directorio / referencia
        if not ruta.is_file():
            raise ErrorNegocio("Documento no encontrado.", 404)
        huella = coincidencia.group(1)
        if huella and sha256(ruta.read_bytes()).hexdigest() != huella:
            raise ErrorNegocio("El documento no coincide con la huella registrada.", 409)
        return ruta


class EscrituraDocumentos:
    def __init__(self, directorio):
        self.directorio = directorio
        self.escritos = []

    def guardar(self, archivo, *, soloPdf=False):
        if not isinstance(archivo, bytes) or not archivo or len(archivo) > MAXIMO_ARCHIVO:
            raise ErrorNegocio("Cada archivo debe contener entre 1 byte y 10 MiB.")
        extension = next((extension for firma, extension in TIPOS.items() if archivo.startswith(firma)), None)
        if extension is None or (soloPdf and extension != ".pdf"):
            raise ErrorNegocio("Formato de archivo no admitido.")
        self.directorio.mkdir(parents=True, exist_ok=True)
        ruta = self.directorio / f"{uuid4().hex}-{sha256(archivo).hexdigest()}{extension}"
        with ruta.open("xb") as flujo:
            self.escritos.append(ruta)
            flujo.write(archivo)
        return ruta.name

    def revertir(self):
        for ruta in self.escritos:
            ruta.unlink(missing_ok=True)
