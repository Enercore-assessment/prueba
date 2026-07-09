# alerts/tests/test_correlation.py

from unittest import mock

from django.test import TestCase

from alerts.models import Alert, Device
from alerts.correlation import find_root_cause
from alerts.tasks import process_raw_event
from alerts.models import RawEvent


class CorrelationTests(TestCase):
    def setUp(self):
        self.parent = Device.objects.create(name="SUB-PRINCIPAL-01", device_type="substation", is_critical=True)
        self.child = Device.objects.create(name="RECON-014", device_type="recloser", parent=self.parent)

    def test_find_root_cause_returns_parent_alert(self):
        root_alert = Alert.objects.create(
            device=self.parent, severity=1, message="caida total", dedup_key="k1",
        )
        result = find_root_cause(self.child)
        self.assertEqual(result.id, root_alert.id)

    def test_find_root_cause_none_when_no_parent_alert(self):
        result = find_root_cause(self.child)
        self.assertIsNone(result)

    @mock.patch("alerts.tasks.find_root_cause", return_value=None)
    @mock.patch("alerts.tasks.send_alert_notification.delay")
    def test_process_event_creates_alert(self, mock_notify, mock_root):
        event = RawEvent.objects.create(
            device_name="RECON-014",
            payload={"code": "LINK_DOWN", "severity": 2, "message": "enlace caido"},
        )
        process_raw_event(event.id)
        self.assertEqual(Alert.objects.count(), 1)
        mock_notify.assert_called_once()
