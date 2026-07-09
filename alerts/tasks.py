# alerts/tasks.py

import logging

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone
from datetime import timedelta

from .models import Alert, Device, RawEvent
from .notifications import notify_control_center

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def process_raw_event(self, raw_event_id):
    """Procesa un evento crudo: crea la alerta y dispara su notificación.

    NOTA: hoy toda alerta se notifica. No hay deduplicación ni correlación
    por topología — ver incidente de la tormenta del sábado (ticket OPS-1182).
    """
    try:
        event = RawEvent.objects.get(id=raw_event_id)
        payload = event.payload

        device = Device.objects.get(name=event.device_name)

        alert = Alert.objects.create(
            device=device,
            severity=payload.get("severity", 3),
            message=payload.get("message", ""),
            dedup_key="",
        )

        send_alert_notification.delay(alert.id)

        event.processed = True
        event.save(update_fields=["processed"])

    except Device.DoesNotExist:
        logger.warning("Evento de equipo desconocido: %s", raw_event_id)
    except Exception as exc:
        logger.exception("Fallo procesando evento %s", raw_event_id)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_alert_notification(self, alert_id):
    """Envía la notificación de una alerta al centro de control."""
    alert = Alert.objects.get(id=alert_id)

    send_mail(
        subject="[ALERTA] {} - sev {}".format(alert.device.name, alert.severity),
        message=alert.message,
        from_email="alertas@enercore.io",
        recipient_list=["centro.control@ero.com.co"],
    )
    notify_control_center(alert)

    alert.state = Alert.STATE_NOTIFIED
    alert.save(update_fields=["state", "updated_at"])

    return "notified"


@shared_task(bind=True)
def escalate_stale_alerts(self):
    """Tarea periódica (Beat): escala alertas notificadas que nadie ha reconocido."""
    cutoff = timezone.now() - timedelta(minutes=15)
    stale = Alert.objects.filter(state=Alert.STATE_NOTIFIED, updated_at__lt=cutoff)

    escalated = 0
    for alert in stale:
        alert.severity = max(1, alert.severity - 1)
        alert.save(update_fields=["severity", "updated_at"])
        send_alert_notification.delay(alert.id)
        escalated += 1

    logger.info("Alertas escaladas: %s", escalated)
    return escalated
