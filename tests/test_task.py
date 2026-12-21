"""The task format: the closed key set, the types, the defaults and
the file loading."""

import json
import tempfile
import unittest
from pathlib import Path

from sieve_work import task

_GOOD = {
    "schema": 1,
    "goal": "confirm the sample work",
    "allowed_paths": ["src/**"],
}


class TestValidate(unittest.TestCase):

    def _rejected_key(self, payload) -> str:
        with self.assertRaises(task.TaskError) as caught:
            task.validate(payload)
        return caught.exception.key

    def test_the_minimal_task_passes(self):
        task.validate(_GOOD)

    def test_the_full_task_passes(self):
        task.validate({
            "schema": 1,
            "goal": "g",
            "allowed_paths": ["src/**"],
            "forbidden_paths": ["src/secrets/**"],
            "verify": [{"name": "unit", "argv": ["python", "-m",
                                                "pytest", "-q"],
                        "expect_rc": 0, "timeout_seconds": 600}],
            "base": "main",
            "stop_on_fail": False,
            "text_paths": ["README.md"],
        })

    def test_an_unknown_key_names_the_key(self):
        self.assertEqual(self._rejected_key(dict(_GOOD, extra=1)),
                         "task.unknown_key")

    def test_a_schema_other_than_one_is_rejected(self):
        self.assertEqual(self._rejected_key(dict(_GOOD, schema=2)),
                         "task.schema")
        self.assertEqual(self._rejected_key(dict(_GOOD, schema=True)),
                         "task.schema")
        self.assertEqual(self._rejected_key(
            dict(_GOOD, schema="1")), "task.schema")

    def test_a_missing_required_key_names_the_key(self):
        for key in ("schema", "goal", "allowed_paths"):
            with self.subTest(key=key):
                payload = {name: value for name, value
                           in _GOOD.items() if name != key}
                self.assertEqual(self._rejected_key(payload),
                                 "task.required")

    def test_wrong_types_name_the_key(self):
        cases = [
            (dict(_GOOD, goal=3), "task.type"),
            (dict(_GOOD, allowed_paths="src/**"), "task.type"),
            (dict(_GOOD, base=3), "task.type"),
            (dict(_GOOD, stop_on_fail=1), "task.type"),
            (dict(_GOOD, verify={}), "task.type"),
        ]
        for payload, key in cases:
            with self.subTest(payload=payload):
                self.assertEqual(self._rejected_key(payload), key)

    def test_an_empty_allowed_list_is_rejected(self):
        self.assertEqual(self._rejected_key(
            dict(_GOOD, allowed_paths=[])), "task.empty")

    def test_a_bad_pattern_names_the_key(self):
        for pattern in ("src/../x", "/etc", "C:/x", ""):
            with self.subTest(pattern=pattern):
                self.assertEqual(self._rejected_key(
                    dict(_GOOD, allowed_paths=[pattern])),
                    "task.pattern")

    def test_the_verify_element_rules(self):
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a"}])), "task.required")
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a", "argv": []}])),
            "task.argv")
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a", "argv": [""]}])),
            "task.argv")
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a", "argv": ["x"],
                                 "timeout_seconds": 0}])),
            "task.timeout")
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a", "argv": ["x"],
                                 "expect_rc": True}])),
            "task.type")
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a", "argv": ["x"],
                                 "mode": "fast"}])),
            "task.unknown_key")

    def test_the_limits_ride_along(self):
        task.validate(dict(_GOOD, limits={}))
        task.validate(dict(_GOOD, limits={
            "max_changed_files": 2, "max_added_lines": 10,
            "max_deleted_lines": 0}))

    def test_an_unknown_limit_key_names_the_key(self):
        with self.assertRaises(task.TaskError) as caught:
            task.validate(dict(_GOOD, limits={"max_files": 2}))
        self.assertEqual(caught.exception.key, "task.unknown_key")
        self.assertEqual(caught.exception.detail, "max_files")

    def test_a_negative_limit_is_rejected(self):
        with self.assertRaises(task.TaskError) as caught:
            task.validate(dict(_GOOD, limits={"max_added_lines": -1}))
        self.assertEqual(caught.exception.key, "task.limits")
        self.assertEqual(caught.exception.detail, "max_added_lines")

    def test_a_wrong_typed_limit_is_rejected(self):
        for value in ("2", True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(task.TaskError) as caught:
                    task.validate(dict(
                        _GOOD, limits={"max_added_lines": value}))
                self.assertEqual(caught.exception.key, "task.limits")

    def test_a_wrong_limits_shape_is_rejected(self):
        with self.assertRaises(task.TaskError) as caught:
            task.validate(dict(_GOOD, limits=[1]))
        self.assertEqual(caught.exception.key, "task.type")
        self.assertEqual(caught.exception.detail, "limits")

    def test_a_duplicated_name_is_rejected(self):
        self.assertEqual(self._rejected_key(
            dict(_GOOD, verify=[{"name": "a", "argv": ["x"]},
                                {"name": "b", "argv": ["x"]},
                                {"name": "a", "argv": ["y"]}])),
            "task.name_dup")

    def test_a_non_object_task_is_rejected(self):
        self.assertEqual(self._rejected_key([1, 2]), "task.object")


class TestWithDefaults(unittest.TestCase):

    def test_the_defaults_fill_in(self):
        plan = task.with_defaults(_GOOD)
        self.assertEqual(plan["forbidden_paths"], [])
        self.assertEqual(plan["verify"], [])
        self.assertEqual(plan["base"], "HEAD")
        self.assertTrue(plan["stop_on_fail"])
        self.assertNotIn("text_paths", plan)

    def test_the_given_values_survive(self):
        payload = dict(_GOOD,
                       verify=[{"name": "unit", "argv": ["x"]}],
                       stop_on_fail=False, base="main")
        plan = task.with_defaults(payload)
        self.assertEqual(plan["verify"], [
            {"name": "unit", "argv": ["x"], "expect_rc": 0,
             "timeout_seconds": 600}])
        self.assertFalse(plan["stop_on_fail"])
        self.assertEqual(plan["base"], "main")

    def test_the_limits_copy_when_present(self):
        plan = task.with_defaults(
            dict(_GOOD, limits={"max_added_lines": 1}))
        self.assertEqual(plan["limits"], {"max_added_lines": 1})
        self.assertNotIn("limits", task.with_defaults(_GOOD))


class TestLoad(unittest.TestCase):

    def test_the_file_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task.json"
            path.write_text(json.dumps(_GOOD), encoding="utf-8")
            loaded = task.load(path)
            self.assertEqual(loaded["goal"], _GOOD["goal"])

    def test_an_unreadable_file_names_the_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(task.TaskError) as caught:
                task.load(Path(tmp) / "no-such.json")
            self.assertEqual(caught.exception.key, "task.unreadable")

    def test_a_broken_json_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task.json"
            path.write_text("{ not json", encoding="utf-8")
            with self.assertRaises(task.TaskError) as caught:
                task.load(path)
            self.assertEqual(caught.exception.key, "task.json")


if __name__ == "__main__":
    unittest.main(verbosity=2)
