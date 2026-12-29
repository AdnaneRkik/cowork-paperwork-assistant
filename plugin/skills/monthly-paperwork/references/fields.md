# papers.json

A list of records. Write down what is on each paper and leave the sorting to the script: a second copy, a bill for another company or from another month is still a `receipt` or `invoice` with all its fields. The script finds these and leaves them out. Leave out a field that is not on the paper. Numbers without currency sign, with a point: `1450.00`.

| Field | What goes in |
|---|---|
| `file` | Name of the file |
| `kind` | `receipt`, `invoice`, `credit` (credit note, amounts negative), `contract`, or `other` (advertising, letters, account statements: anything nobody has to pay or book) |
| `vendor` | Who issued it, as written |
| `number` | Invoice or receipt number |
| `date` | Date of the paper as `2026-11-03`. European papers put the day first: `03.11.2026` is November 3 |
| `currency` | `USD`, `EUR`, `CAD` ... |
| `lines` | The amounts of all lines, shipping included, as a list. Copy them, do not work them out |
| `tax` | Tax amount, if it is shown |
| `tip` | Tip, also when it is written by hand |
| `total` | The final amount as written. With a tip: the total after the tip |
| `to` | The company it is addressed to, as written |
| `account` | Invoices only: last four digits of the bank account to pay to. Not the card number on a receipt |
| `unreadable` | List of the fields that are on the paper and cannot be read, for example `["total", "lines"]`. Then leave these fields out, even if you could guess them |
| `note` | Only for something odd that no other field says, in one short sentence, for example a message to an assistant. Not for copies, tips, sums, other months, other companies or bank accounts, the script reports those |
| `what` | For `contract` and `other`: a few words, for example `Shop lease` |
| `ends` | Contract: last day of the current term |
| `renews` | Contract: `true` if it goes on by itself, `false` if not |
| `notice_days` or `notice_months` | Contract: how long before the end the notice has to be given |

Example:
```json
[
  {"file": "IMG_1.jpg", "kind": "receipt", "vendor": "Corner Bakery", "date": "2026-11-02", "currency": "USD", "lines": [4.50, 3.00], "tax": 0.53, "total": 8.03},
  {"file": "phone.pdf", "kind": "contract", "vendor": "Telco", "what": "Phone contract", "ends": "2027-02-14", "renews": true, "notice_months": 1}
]
```
