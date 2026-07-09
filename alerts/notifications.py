# alerts/notifications.py

import os
import logging

import requests

logger = logging.getLogger(__name__)

DASHBOARD_TOKEN = os.environ.get("DASHBOARD_PUSH_TOKEN", "")
DASHBOARD_URL = os.environ.get(
    "DASHBOARD_PUSH_URL", "https://dashboard.enercore.internal/api/push"
)


def notify_control_center(alert):
    """Empuja la alerta al tablero en tiempo real vía el gateway de WebSockets."""
    body = {
        "alert_id": alert.id,
        "device": alert.device.name,
        "severity": alert.severity,
        "message": alert.message,
        "state": alert.state,
    }

    resp = requests.post(
        DASHBOARD_URL,
        headers={"Authorization": "Bearer {}".format(DASHBOARD_TOKEN)},
        json=body,
        timeout=5,
    )

    if resp.status_code != 200:
        logger.error("Fallo push al tablero: %s", resp.status_code)

    return resp.status_code
