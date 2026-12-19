import json
import unittest
from datetime import datetime

from service import ItemService


class AccessTests(unittest.TestCase):
    def test_permissions_and_audit(self):
        svc = ItemService({"a": "admin", "v": "viewer", "e": "editor"})
        with self.assertLogs("items.audit", level="INFO") as logs:
            self.assertEqual(svc.handle("v", "POST", "1", "x")[0], 403)
            self.assertEqual(svc.handle("e", "POST", "1", "x")[0], 201)
            self.assertEqual(svc.handle("e", "DELETE", "1")[0], 403)
            self.assertEqual(svc.handle("v", "GET", "1")[1]["name"], "x")
            self.assertEqual(svc.handle("a", "DELETE", "1")[0], 204)
        self.assertEqual(
            [r.outcome for r in logs.records], ["denied", "created", "denied", "deleted"]
        )
        record = logs.records[-1]
        self.assertEqual((record.actor, record.action, record.target), ("a", "delete", "1"))
        self.assertIsNotNone(datetime.fromisoformat(record.timestamp).tzinfo)
        self.assertEqual(svc.handle("unknown", "GET", "1")[0], 403)
        self.assertEqual(svc.handle("v", "GET", "1")[0], 404)

    def test_probes(self):
        now = 5
        svc = ItemService(clock=lambda: now, version="1.2")
        now += 7
        self.assertEqual(
            svc.readiness(), {"status": "ready", "version": "1.2", "uptime_seconds": 7}
        )
        svc._items = None
        self.assertEqual(svc.health()["status"], "ok")
        self.assertEqual(json.loads(json.dumps(svc.readiness()))["status"], "not_ready")

    def test_crud_and_export(self):
        svc = ItemService({"a": "admin", "v": "viewer", "e": "editor"})
        self.assertEqual(svc.handle("unknown", "GET")[0], 403)
        self.assertEqual(svc.handle("e", "POST", "1", "one")[0], 201)
        self.assertEqual(svc.handle("v", "PUT", "1", "two")[0], 403)
        self.assertEqual(svc.handle("e", "PUT", "1", " ")[0], 400)
        self.assertEqual(svc.handle("a", "DELETE", " ")[0], 400)
        self.assertEqual(svc.handle("e", "PATCH", "missing", "two")[0], 404)
        with self.assertLogs("items.audit") as logs:
            result = svc.handle(
                "e",
                "PUT",
                "1",
                "two",
                request_id="abc",
                metadata={"nested": [{"api_key": "private"}], "tag": "ok"},
            )
        self.assertEqual(result[0], 200)
        self.assertEqual(logs.records[0].request_id, "abc")
        self.assertNotIn("private", str(logs.records[0].metadata))
        self.assertEqual(svc.handle("v", "GET")[1], [{"id": "1", "name": "two", "version": 2}])
        data = svc.export_audit_logs()
        self.assertEqual(data, svc.export_audit_logs())
        self.assertNotIn("private", data)
        last = json.loads(data)[-1]
        self.assertEqual(
            (last["request_id"], last["action"], last["target"]), ("abc", "update", "1")
        )
        self.assertEqual(last["metadata"]["tag"], "ok")
        with self.assertRaises(ValueError):
            svc.export_audit_logs("xml")
