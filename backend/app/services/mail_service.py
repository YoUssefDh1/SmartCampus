"""Envoi d'e-mails transactionnels (réinitialisation du mot de passe).

Sans serveur SMTP configuré, le message n'est pas envoyé : en développement, il est écrit
dans le journal pour pouvoir tester le parcours ; en production, l'absence est signalée.
"""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_mail(to: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if not settings.smtp_host:
        if settings.environment == "development":
            logger.info("SMTP non configuré, e-mail non envoyé.\nÀ : %s\nObjet : %s\n\n%s", to, subject, body)
        else:
            logger.warning("SMTP non configuré : e-mail « %s » non envoyé.", subject)
        return False
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.exception("Échec de l'envoi de l'e-mail « %s ».", subject)
        return False
    return True
