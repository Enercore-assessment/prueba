# alerts/correlation.py

from datetime import datetime, timedelta

from .models import Alert, Device

# Ventana de correlación: eventos de equipos "hijos" que lleguen dentro de esta
# ventana despues de la falla del padre se consideran consecuencia de la misma.
WINDOW_SECONDS = 120


def find_root_cause(device):
    """Sube por la topología buscando una alerta activa en algún ancestro.

    Si un ancestro (padre, abuelo, ...) tiene una alerta activa reciente,
    esa alerta es la causa raíz y la alerta actual debe suprimirse bajo ella.
    """
    window_start = datetime.now() - timedelta(seconds=WINDOW_SECONDS)

    current = device.parent
    while current is not None:
        root_alert = (
            Alert.objects.filter(
                device=current,
                state__in=[Alert.STATE_CREATED, Alert.STATE_NOTIFIED],
                created_at__gte=window_start,
            )
            .order_by("-created_at")
            .first()
        )
        if root_alert:
            return root_alert
        current = current.parent

    return None


def get_affected_children(root_device):
    """Devuelve todos los equipos aguas abajo de un equipo raíz (recursivo)."""
    affected = []
    children = Device.objects.filter(parent=root_device)
    for child in children:
        affected.append(child)
        # Recursión: por cada hijo consultamos sus propios hijos
        affected.extend(get_affected_children(child))
    return affected


def storm_summary(root_device):
    """Resumen para el tablero: cuántas alertas activas hay bajo una causa raíz."""
    total = 0
    for child in get_affected_children(root_device):
        count = Alert.objects.filter(
            device=child,
            state__in=[Alert.STATE_CREATED, Alert.STATE_NOTIFIED],
        ).count()
        total = total + count
    return {"root": root_device.name, "active_children_alerts": total}
