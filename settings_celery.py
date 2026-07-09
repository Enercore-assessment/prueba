# settings_celery.py

CELERY_BROKER_URL = "amqp://enercore:enercore@rabbitmq:5672//"
CELERY_RESULT_BACKEND = "redis://redis:6379/1"

# Una sola cola para todo el módulo de alertamiento: más simple de operar
CELERY_TASK_DEFAULT_QUEUE = "alerts"

# Confirmamos el mensaje apenas el worker lo toma, para vaciar la cola
# más rápido durante las tormentas de eventos.
CELERY_TASK_ACKS_LATE = False
CELERY_WORKER_PREFETCH_MULTIPLIER = 50

CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

CELERY_BEAT_SCHEDULE = {
    "escalate-stale-alerts": {
        "task": "alerts.tasks.escalate_stale_alerts",
        "schedule": 60.0,
    },
}
