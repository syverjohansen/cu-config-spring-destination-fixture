"""Offline checks: configurations, cited source lines and the SQL each configuration yields.

No JVM, Maven or database is used; the Java is read as text. The SQL strings are
rendered from the exact source lines named in fixture.manifest.json by substituting the
configured table for the Java field. PyYAML is required (requirements-test.txt).
Run: python -m unittest discover -s tests
"""

import json
import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "fixture.manifest.json").read_text())
JAVA = (ROOT / MANIFEST["java_file"]).read_text().splitlines()
FIELDS = {"source": "sourceTable", "destination": "destinationTable"}
_SQL = re.compile(r'"((?:SELECT|INSERT)[^"]*)"\s*\+\s*(\w+)(?:\s*\+\s*"([^"]*)")?')


def _config(relative):
    path = ROOT / (relative or MANIFEST["configuration_logical_path"])
    data = yaml.safe_load(path.read_text())
    assert isinstance(data, dict)
    return data


def _value(data, prop):
    node = data
    for key in MANIFEST["pointers"][prop].strip("/").split("/"):
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def _render(line_no, table):
    match = _SQL.search(JAVA[line_no - 1])
    assert match, line_no
    return match.group(1) + table + (match.group(3) or "")


class FixtureTests(unittest.TestCase):
    def test_manifest_lines_are_the_source_lines(self):
        for name in ("source_value", "destination_value"):
            entry = MANIFEST["lines"][name]
            self.assertEqual(JAVA[entry["line"] - 1], entry["text"])
        for entry in MANIFEST["lines"].values():
            if "property" in entry:
                line = JAVA[entry["line"] - 1]
                self.assertIn(FIELDS[entry["property"]], line)
                keyword = "INSERT INTO " if entry["role"] == "writes" else "FROM "
                self.assertIn(f'{keyword}" + {FIELDS[entry["property"]]}', line)

    def test_each_configuration_yields_its_tables(self):
        for name, expected in MANIFEST["configurations"].items():
            data = _config(expected["upload"])
            self.assertEqual(_value(data, "source"), expected["source"], name)
            self.assertEqual(_value(data, "destination"), expected["destination"], name)

    def test_sql_per_configuration(self):
        for name, expected in MANIFEST["configurations"].items():
            if expected["destination"] is None:
                continue
            rendered = {
                key: _render(entry["line"], expected[entry["property"]])
                for key, entry in MANIFEST["lines"].items()
                if "property" in entry
            }
            self.assertEqual(
                rendered["load_writer_sql"],
                f"INSERT INTO {expected['destination']} (order_id, customer_id, amount) "
                "VALUES (:orderId, :customerId, :amount)",
            )
            self.assertEqual(
                rendered["verify_destination_sql"], f"SELECT COUNT(*) FROM {expected['destination']}"
            )
            self.assertEqual(rendered["check_source_sql"], "SELECT COUNT(*) FROM raw.orders")
            self.assertEqual(
                rendered["load_reader_sql"],
                "SELECT order_id, customer_id, amount FROM raw.orders WHERE amount IS NOT NULL",
            )

    def test_only_the_destination_differs_between_configurations(self):
        configs = MANIFEST["configurations"]
        self.assertEqual({c["source"] for c in configs.values()}, {"raw.orders"})
        destinations = [configs[n]["destination"] for n in ("repository_default", "staging", "prod")]
        self.assertEqual(len(set(destinations)), 3)

    def test_missing_destination_has_no_value_and_no_default_in_code(self):
        self.assertIsNone(_value(_config(MANIFEST["configurations"]["missing_destination"]["upload"]), "destination"))
        # @Value carries no ":default", so a missing key is a startup error, never a default.
        self.assertNotIn(":", MANIFEST["lines"]["destination_value"]["text"].split("${")[1])

    def test_steps_and_order(self):
        text = "\n".join(JAVA)
        for step in MANIFEST["steps"]:
            self.assertIn(f'new StepBuilder("{step}"', text)
        self.assertIn(".start(checkSource)\n            .next(loadOrdersClean)\n            .next(verifyDestination)", text)


if __name__ == "__main__":
    unittest.main()
