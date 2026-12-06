"""Trace invoice settlements from offline JSON exports."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys


def records(value, field):
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise ValueError(f"{field} must be an array of objects")
    return value


def string(row, key):
    value = row.get(key)
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{key} must be a nonempty string without outer whitespace")
    return value


def currency(row):
    value = string(row, "currency")
    if not re.fullmatch(r"[A-Z]{3}", value):
        raise ValueError("currency must be a three-letter uppercase code")
    return value


def amount(row):
    value = row.get("amount")
    if type(value) is not int or value <= 0:
        raise ValueError("amount must be a positive integer in minor units")
    return value


def trace(data):
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    invoices = defaultdict(list)
    for row in records(data.get("invoices"), "invoices"):
        invoices[string(row, "id")].append((currency(row), amount(row)))
    receipts = defaultdict(list)
    for ix, row in enumerate(records(data.get("receipts"), "receipts"), 1):
        kind = string(row, "kind")
        if kind not in ("installment", "refund"):
            raise ValueError("kind must be installment or refund")
        receipts[string(row, "id")].append(
            (ix, string(row, "invoice"), currency(row), amount(row), kind)
        )
    findings = []
    applied = defaultdict(list)
    for invoice_id, rows in sorted(invoices.items()):
        if len(rows) != 1:
            findings.append({"issue": "ambiguous_invoice", "invoice": invoice_id, "count": len(rows)})
    for receipt_id, rows in sorted(receipts.items()):
        if len(rows) > 1:
            if len({row[1:] for row in rows}) > 1:
                findings.append({"issue": "conflicting_receipt", "receipt": receipt_id,
                                 "rows": [row[0] for row in rows]})
                continue
            findings.append({"issue": "duplicate_receipt", "receipt": receipt_id,
                             "rows": [row[0] for row in rows]})
        ix, invoice_id, code, value, kind = rows[0]
        invoice = invoices.get(invoice_id, [])
        if len(invoice) != 1 or invoice[0][0] != code:
            issue = "unknown_invoice" if not invoice else (
                "ambiguous_receipt" if len(invoice) != 1 else "currency_mismatch")
            findings.append({"issue": issue, "receipt": receipt_id,
                             "invoice": invoice_id, "row": ix})
            continue
        applied[invoice_id].append({"id": receipt_id, "kind": kind, "amount": value})
    results = []
    for invoice_id, entries in sorted(invoices.items()):
        if len(entries) != 1:
            continue
        code, expected = entries[0]
        rows = applied[invoice_id]
        paid = sum(row["amount"] for row in rows if row["kind"] == "installment")
        refunded = sum(row["amount"] for row in rows if row["kind"] == "refund")
        net = paid - refunded
        variance = net - expected
        results.append({"invoice": invoice_id, "currency": code, "expected": expected,
                        "paid": paid, "refunded": refunded, "net": net, "variance": variance,
                        "status": "settled" if variance == 0 else (
                            "underpaid" if variance < 0 else "overpaid"),
                        "receipts": rows})
    return {"invoices": results, "findings": findings}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--strict", action="store_true", help="exit 1 for any variance or finding")
    args = parser.parse_args(argv)
    try:
        report = trace(json.loads(args.file.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(args.strict and bool(report["findings"] or any(row["variance"] for row in report["invoices"])))


if __name__ == "__main__":
    sys.exit(main())
