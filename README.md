# Invoice Settlement Trace

Reconcile invoice amounts against local receipt exports with reproducible, auditable results. See which installments and refunds contributed to each balance and which records need review before closing a batch.

```sh
python3 settlement.py examples/demo.json
python3 settlement.py examples/demo.json --strict
python3 -B -m unittest discover -s tests -v
```

Requires Python 3.9+ and no dependencies. Runs offline. The synthetic demo settles A-01 at 8,500 minor units after a refund and deduplication; A-02 is short 500. It also demonstrates a currency mismatch and an ambiguous invoice.

## Input and matching rules

The JSON root contains two arrays: `invoices` (`id`, `currency`, `amount`) and `receipts` (`id`, `invoice`, `currency`, `amount`, `kind`). All amounts must be positive integer minor units; currencies must be three uppercase letters. IDs are case-sensitive. A receipt must explicitly name its invoice and have the same currency. Supported receipt kinds are `installment` and `refund`.

- Identical receipt IDs with identical data count once and are flagged; conflicting copies of a receipt are all excluded.
- Any invoice ID listed more than once is ambiguous and excluded, as are its receipts. Unmatched and wrong-currency receipts become findings and do not affect balances.
- `net = paid - refunded`; `variance = net - expected`. Positive variance is overpaid and negative is underpaid. Totals are not rolled up across currencies.
- The report retains receipt IDs, source receipt row numbers (one-based within the array) for flagged records, and results sorted by invoice ID. It does not infer fuzzy matches, convert currencies, or validate data against external sources.

Exit status is **0** for a valid report, **1** in strict mode for any variance or finding, and **2** for invalid input. This is a local reconciliation helper, not a billing or accounting system.
