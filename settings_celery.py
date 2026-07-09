# settings_celery.py
# Fragmento de settings relevante a Celery

import os

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND")

CELERY_TASK_DEFAULT_QUEUE = "alerts"

# El mensaje se confirma al broker solo cuando la tarea termina:
# si un worker muere a mitad de una tarea, el evento se re-entrega.
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 4

CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

CELERY_BEAT_SCHEDULE = {
    "escalate-stale-alerts": {
        "task": "alerts.tasks.escalate_stale_alerts",
        "schedule": 60.0,
    },
}
