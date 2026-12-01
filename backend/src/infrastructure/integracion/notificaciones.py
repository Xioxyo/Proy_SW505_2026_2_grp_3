import logging
import os
import smtplib
from email.message import EmailMessage

registro = logging.getLogger("uvicorn.error.notificaciones")


def notificar(destinatario, asunto, mensaje):
    servidor = os.getenv("SMTP_HOST")
    if not servidor:
        registro.info("Notificación registrada: %s", asunto)
        return
    try:
        correo = EmailMessage()
        correo["From"] = os.environ["SMTP_FROM"]
        correo["To"] = destinatario
        correo["Subject"] = asunto
        correo.set_content(mensaje)
        with smtplib.SMTP(servidor, int(os.getenv("SMTP_PORT", "587")), timeout=5) as cliente:
            cliente.starttls()
            if os.getenv("SMTP_USER"):
                cliente.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            cliente.send_message(correo)
    except (OSError, ValueError, KeyError):
        registro.exception("No se pudo enviar la notificación: %s", asunto)
