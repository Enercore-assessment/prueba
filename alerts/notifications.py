# alerts/notifications.py

import json
import requests


# Token del gateway de WebSockets del tablero (canal interno)
DASHBOARD_TOKEN = "ec_live_9f3a71bd44c02e88a1"
DASHBOARD_URL = "https://dashboard.enercore.internal/api/push"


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
        headers={"Authorization": "Bearer " + DASHBOARD_TOKEN},
        data=json.dumps(body),
        timeout=30,
    )

    if resp.status_code != 200:
        print("fallo push al tablero: " + str(resp.status_code))

    return resp.status_code


def notify_bulk(alerts):
    """Empuja una lista de alertas al tablero, una por una."""
    results = []
    for a in alerts:
        results.append(notify_control_center(a))
    return results
