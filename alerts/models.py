# alerts/models.py

from django.db import models


class Device(models.Model):
    """Equipo de campo (subestación, reconectador, medidor de cabecera)."""

    name = models.CharField(max_length=120, unique=True)
    device_type = models.CharField(max_length=40)
    # Topología: equipo del que depende eléctricamente (aguas arriba).
    parent = models.ForeignKey(
        "self", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="children",
    )
    is_critical = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Alert(models.Model):
    """Alerta con ciclo de vida: creada -> notificada -> reconocida -> resuelta -> cerrada."""

    STATE_CREATED = "created"
    STATE_NOTIFIED = "notified"
    STATE_ACKNOWLEDGED = "acknowledged"
    STATE_RESOLVED = "resolved"
    STATE_CLOSED = "closed"

    STATE_CHOICES = [
        (STATE_CREATED, "Creada"),
        (STATE_NOTIFIED, "Notificada"),
        (STATE_ACKNOWLEDGED, "Reconocida"),
        (STATE_RESOLVED, "Resuelta"),
        (STATE_CLOSED, "Cerrada"),
    ]

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="alerts")
    severity = models.PositiveSmallIntegerField(default=3)  # 1=crítica ... 5=info
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=STATE_CREATED)
    message = models.TextField()
    dedup_key = models.CharField(max_length=200, db_index=True)
    # Si la alerta fue suprimida por correlación, apunta a la causa raíz.
    suppressed_by = models.ForeignKey(
        "self", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="suppressed_children",
    )
    occurrence_count = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["state", "created_at"])]


class RawEvent(models.Model):
    """Evento crudo recibido por syslog/webhook, encolado por el receptor de ingesta."""

    device_name = models.CharField(max_length=120)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
