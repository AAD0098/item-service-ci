import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from service import ItemService, VersionConflict


class TestItemServiceIntegration(unittest.TestCase):
    def test_happy_path_create_and_fetch(self):
        svc = ItemService({"tester": "editor"})
        self.assertEqual(svc.health()["status"], "ok")
        created = svc.create_item("item-1", "Widget", actor="tester")
        self.assertEqual(created, {"id": "item-1", "name": "Widget", "version": 1})
        self.assertEqual(svc.get_item("item-1", actor="tester"), created)

    def test_stale_update_preserves_item_and_audit_outcome(self):
        svc = ItemService({"e": "editor"})
        original = svc.create_item("1", "one", actor="e")
        updated = svc.update_item("1", "two", actor="e", expected_version=original["version"])
        self.assertEqual(updated["version"], 2)
        with self.assertRaises(VersionConflict):
            svc.update_item("1", "stale", actor="e", expected_version=1, request_id="late")
        self.assertEqual(svc.get_item("1", actor="e"), updated)
        events = json.loads(svc.export_audit_logs())
        self.assertEqual([e["outcome"] for e in events], ["created", "updated", "conflict"])
        self.assertEqual(events[-1]["request_id"], "late")
        self.assertEqual(svc.update_item("1", "three", actor="e")["version"], 3)

    def test_concurrent_clients_cannot_both_replace_the_same_version(self):
        svc = ItemService({"a": "editor", "b": "editor"})
        svc.create_item("1", "original", actor="a")
        ready = Barrier(2, timeout=5)

        def replace(actor):
            version = svc.get_item("1", actor=actor)["version"]
            ready.wait()
            return svc.handle(actor, "PUT", "1", actor, expected_version=version)

        with ThreadPoolExecutor(max_workers=2) as pool:
            success, conflict = sorted(pool.map(replace, ["a", "b"]), key=lambda r: r[0])
        self.assertEqual(success[0], 200)
        self.assertEqual(success[1]["version"], 2)
        self.assertEqual(conflict, (409, {"error": "version_conflict"}))
        self.assertEqual(svc.get_item("1", actor="a"), success[1])

    def test_version_check_respects_permissions_and_rejects_boolean(self):
        svc = ItemService({"e": "editor", "v": "viewer"})
        item = svc.create_item("1", "one", actor="e")
        self.assertEqual(svc.handle("v", "PATCH", "1", "two", expected_version=9)[0], 403)
        self.assertEqual(svc.handle("e", "PATCH", "1", "two", expected_version=True)[0], 400)
        self.assertEqual(svc.get_item("1", actor="e"), item)

    def test_duplicate_and_missing_item_errors(self):
        svc = ItemService({"tester": "editor"})
        svc.create_item("item-1", "Widget", actor="tester")
        with self.assertRaises(KeyError):
            svc.create_item("item-1", "Duplicate", actor="tester")
        with self.assertRaises(KeyError):
            svc.get_item("does-not-exist", actor="tester")
        with self.assertRaises(ValueError):
            svc.create_item("", "Empty ID", actor="tester")


if __name__ == "__main__":
    unittest.main()
