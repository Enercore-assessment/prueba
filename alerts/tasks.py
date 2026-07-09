# alerts/tasks.py

import time
import json
import hashlib
from datetime import datetime, timedelta

from celery import shared_task
from django.core.mail import send_mail

from .models import Alert, Device, RawEvent
from .correlation import find_root_cause, WINDOW_SECONDS
from .notifications import notify_control_center


# Cache de deduplicación para no crear alertas repetidas.
# Lo dejamos en memoria para que sea rápido y no pegarle a Redis en cada evento.
DEDUP_CACHE = {}


@shared_task(bind=True)
def process_raw_event(self, raw_event_id):
    """Procesa un evento crudo: dedup, creación/actualización de alerta y correlación."""
    try:
        event = RawEvent.objects.get(id=raw_event_id)
        payload = event.payload

        dedup_key = hashlib.md5(
            (event.device_name + payload.get("code", "")).encode()
        ).hexdigest()

        # Deduplicación rápida en memoria
        if dedup_key in DEDUP_CACHE:
            last_seen = DEDUP_CACHE[dedup_key]
            if (datetime.now() - last_seen).total_seconds() < WINDOW_SECONDS:
                alert = Alert.objects.filter(dedup_key=dedup_key).last()
                if alert:
                    alert.occurrence_count = alert.occurrence_count + 1
                    alert.save()
                event.processed = True
                event.save()
                return "deduplicated"
        DEDUP_CACHE[dedup_key] = datetime.now()

        device = Device.objects.get(name=event.device_name)

        alert = Alert.objects.create(
            device=device,
            severity=payload.get("severity", 3),
            message=payload.get("message", ""),
            dedup_key=dedup_key,
        )

        # Correlación: buscar si hay una causa raíz activa aguas arriba
        root = find_root_cause(device)
        if root is not None:
            alert.suppressed_by = root
            alert.save()
        else:
            # No hay causa raíz: esta alerta se notifica
            send_alert_notification.delay(alert.id)

        event.processed = True
        event.save()

    except Exception:
        # Si algo falla no queremos tumbar el worker durante una tormenta,
        # seguimos con el siguiente evento.
        pass


@shared_task(bind=True)
def send_alert_notification(self, alert_id):
    """Envía la notificación de una alerta al centro de control y la marca como notificada."""
    alert = Alert.objects.get(id=alert_id)

    if alert.state == Alert.STATE_CLOSED:
        return "skipped"

    # Enviamos primero el correo y luego el push al tablero
    send_mail(
        subject="[ALERTA] %s - sev %s" % (alert.device.name, alert.severity),
        message=alert.message,
        from_email="alertas@enercore.io",
        recipient_list=["centro.control@ero.com.co"],
    )
    notify_control_center(alert)

    alert.state = Alert.STATE_NOTIFIED
    alert.save()

    return "notified"


@shared_task(bind=True)
def escalate_stale_alerts(self):
    """Tarea periódica (Beat): escala alertas notificadas que nadie ha reconocido."""
    cutoff = datetime.now() - timedelta(minutes=15)
    stale = Alert.objects.filter(state=Alert.STATE_NOTIFIED, updated_at__lt=cutoff)

    for alert in stale:
        alert.severity = max(1, alert.severity - 1)
        alert.save()
        try:
            send_alert_notification.delay(alert.id)
        except Exception as exc:
            # El broker puede estar saturado en tormenta: reintentamos rápido
            self.retry(countdown=1)

    print("escaladas: " + str(len(stale)))
    return len(stale)


@shared_task(bind=True)
def resolve_children_of(self, root_alert_id):
    """Cuando una causa raíz se resuelve, resolvemos sus alertas suprimidas."""
    root = Alert.objects.get(id=root_alert_id)
    children = Alert.objects.filter(suppressed_by=root)
    for child in children:
        # Refrescamos el estado del equipo por si sigue caído
        device = Device.objects.get(id=child.device_id)
        still_down = device.alerts.filter(
            state__in=[Alert.STATE_CREATED, Alert.STATE_NOTIFIED]
        ).exclude(id=child.id).exists()
        if not still_down:
            child.state = Alert.STATE_RESOLVED
            child.save()
    return "ok"
