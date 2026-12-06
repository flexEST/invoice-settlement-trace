import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/demo.json"


class CliTests(unittest.TestCase):
    def run_cli(self, data=None, *args):
        with tempfile.TemporaryDirectory() as directory:
            path = DEMO if data is None else Path(directory) / "input.json"
            if data is not None:
                path.write_text(json.dumps(data), encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "settlement.py"), str(path), *args],
                                  text=True, capture_output=True)

    def test_demo_balance(self):
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0)
        r = json.loads(proc.stdout)
        first, second = r["invoices"]
        self.assertEqual((first["paid"], first["refunded"], first["variance"]), (9000, 500, 0))
        self.assertEqual([x["id"] for x in first["receipts"]], ["R01", "R02", "R03"])
        self.assertEqual((second["status"], second["variance"]), ("underpaid", -500))
        self.assertEqual({x["issue"] for x in r["findings"]},
                         {"ambiguous_invoice", "duplicate_receipt", "currency_mismatch", "ambiguous_receipt"})

    def test_strict_mode(self):
        self.assertEqual(self.run_cli(None, "--strict").returncode, 1)
        self.assertEqual(self.run_cli({"invoices": [], "receipts": []}, "--strict").returncode, 0)

    def test_conflicting_copies_are_not_applied(self):
        data = json.loads(DEMO.read_text())
        data["receipts"][2]["amount"] = 3010
        r = json.loads(self.run_cli(data).stdout)
        self.assertEqual(r["invoices"][0]["net"], 5500)
        self.assertIn({"issue": "conflicting_receipt", "receipt": "R02", "rows": [2, 3]}, r["findings"])

    def test_unknown_and_overpayment(self):
        data = json.loads(DEMO.read_text())
        data["receipts"][0]["amount"] = 6500
        data["receipts"].append({"id":"Q", "invoice":"Unknown", "currency":"AZN",
                                 "amount":11, "kind":"installment"})
        r = json.loads(self.run_cli(data).stdout)
        self.assertEqual(r["invoices"][0]["status"], "overpaid")
        self.assertIn("unknown_invoice", {x["issue"] for x in r["findings"]})

    def test_numeric_validation_including_booleans(self):
        for invalid in [1.25, -1, True, "100"]:
            with self.subTest(invalid=invalid):
                data = json.loads(DEMO.read_text())
                data["receipts"][0]["amount"] = invalid
                proc = self.run_cli(data)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("positive integer", proc.stderr)
                self.assertEqual(proc.stdout, "")


if __name__ == "__main__":
    unittest.main()
