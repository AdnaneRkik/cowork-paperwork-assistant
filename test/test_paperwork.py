"""python3 -m unittest discover test      Checks the script with fixed input. No AI involved."""
import csv, json, subprocess, sys, tempfile, unittest, zipfile
from datetime import date
from pathlib import Path
ROOT = Path(__file__).parent.parent; SCRIPT = ROOT / "plugin/skills/monthly-paperwork/scripts/paperwork.py"
sys.path[:0] = [str(ROOT / "eval"), str(SCRIPT.parent)]
from perfect import records
from papers import MONTHS
import paperwork as pw


def small(papers, card, vendors=(("Torvane Parts Supply", "4471", "Stock"),), month="2026-11", do="write"):
    """Runs the script on a small folder of its own and returns the exit code, the text and the folder's files."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "Paperwork").mkdir()
        for f in {p["file"] for p in papers}: (t / "Paperwork" / f).write_text("x")
        for name, head, data in (("card-statement.csv", ("date", "text", "amount"), card), ("vendors.csv", ("vendor", "bank_account_ends_in", "category"), vendors)):
            with open(t / name, "w", newline="") as f: csv.writer(f).writerows([head, *data])
        (t / "p.json").write_text(json.dumps(papers)); r = subprocess.run([sys.executable, SCRIPT, do, t / "p.json", t, month], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr, {f.name for f in t.iterdir()}
def paper(**k): return {"file": "a.pdf", "kind": "invoice", "vendor": "Torvane Parts Supply", "number": "1", "date": "2026-11-05", "lines": [100], "total": 100, **k}


class Months(unittest.TestCase):
    def month(self, m):
        with tempfile.TemporaryDirectory() as t:
            j = Path(t) / "p.json"; j.write_text(json.dumps(records(m))); r = subprocess.run([sys.executable, SCRIPT, "write", j, ROOT / "papers" / m, MONTHS[m][2], "--out", Path(t) / "P.xlsx"], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
            with zipfile.ZipFile(Path(t) / "P.xlsx") as z: self.assertIsNone(z.testzip()); self.assertEqual(sum(n.startswith("xl/worksheets/") for n in z.namelist()), 6)
            return r.stdout, (Path(t) / "Contract deadlines.ics").read_bytes().decode()
    def test_november(self):
        t, ics = self.month("november"); self.assertIn("TOTAL 15 papers, $3,305.40. 22 files", t); self.assertEqual(t.count("MISSING "), 3); self.assertTrue(t.startswith("BEFORE PAYING PW-7719.pdf")); self.assertIn("DTSTART;VALUE=DATE:20261215", ics); self.assertIn("DTSTART;VALUE=DATE:20261231", ics)
    def test_october(self):
        t, ics = self.month("october"); self.assertIn("TOTAL 11 papers, $2,596.44. 13 files", t); self.assertEqual(t.count("MISSING "), 2); self.assertNotIn("BEFORE PAYING", t); self.assertNotIn("ASK THE VENDOR", t); self.assertIn("20261128", ics)
    def test_totals_by_hand(self):
        """The same totals, added up here from the list of sample papers in another way."""
        for m, want in (("november", 3305.40), ("october", 2596.44)):
            P, card, month = MONTHS[m]; flat = [q for p in P for q in p.get("parts", [p]) if "total" in q and not q.get("again") and q["date"].startswith(month) and "Stables" not in q.get("to", "")]
            usd = {"EUR": 125.86, "CAD": 168.95}; self.assertAlmostEqual(sum(usd.get(q.get("currency"), q["total"]) for q in flat), want, 2)


class Rules(unittest.TestCase):
    def test_same_amount_other_vendor_is_no_match(self):
        _, t, _ = small([paper()], [("2026-11-20", "SOMEBODY ELSE", 100)]); self.assertIn("MISSING 2026-11-20 SOMEBODY ELSE", t); self.assertIn("NOT ON THE CARD STATEMENT a.pdf", t)
    def test_same_number_other_amount(self):
        _, t, _ = small([paper(), paper(file="b.pdf", lines=[120], total=120)], []); self.assertIn("Same number as a.pdf, but another total", t); self.assertIn("TOTAL 1 papers, $100.00", t)
    def test_same_amount_twice_with_two_numbers_counts_twice(self):
        _, t, _ = small([paper(), paper(file="b.pdf", number="2")], [("2026-11-06", "TORVANE PARTS", 100), ("2026-11-07", "TORVANE PARTS", 100)]); self.assertIn("TOTAL 2 papers, $200.00", t); self.assertNotIn("MISSING", t)
    def test_daily_parking_with_one_receipt_photographed_twice(self):
        park = lambda file, date: paper(file=file, kind="receipt", vendor="Alderway Parking", number=None, date=date, lines=[12], total=12)
        card = [("2026-11-05", "ALDERWAY PARKING", 12), ("2026-11-06", "ALDERWAY PARKING", 12)]
        _, t, _ = small([park("a.pdf", "2026-11-05"), park("b.pdf", "2026-11-05"), park("c.pdf", "2026-11-06")], card, vendors=(("Alderway Parking", "", "Travel"),)); self.assertIn("TOTAL 2 papers, $24.00", t)
        _, t, _ = small([park("a.pdf", "2026-11-05"), park("b.pdf", "2026-11-05")], [card[0], card[0]], vendors=(("Alderway Parking", "", "Travel"),)); self.assertIn("TOTAL 2 papers, $24.00", t)
    def test_reading_order_does_not_matter(self):
        out = set()
        for m in (records("november"), records("november")[::-1]):
            with tempfile.TemporaryDirectory() as t: j = Path(t) / "p.json"; j.write_text(json.dumps(m)); r = subprocess.run([sys.executable, SCRIPT, "write", j, ROOT / "papers/november", "2026-11", "--out", Path(t) / "P.xlsx"], capture_output=True, text=True); out.add("\n".join(sorted(r.stdout.split(" Written:")[0].splitlines())))
        self.assertEqual(len(out), 1); self.assertIn("LEFT OUT Invoice copy.pdf: Second copy of torvane_88120.pdf", out.pop())
    def test_one_payment_for_three(self):
        _, t, _ = small([paper(file=f"{n}.pdf", number=str(n), lines=[n], total=n) for n in (10, 20, 33)], [("2026-11-20", "TORVANE PARTS", 63)]); self.assertIn("ONE PAYMENT FOR SEVERAL", t); self.assertNotIn("MISSING", t)
    def test_one_cent_is_a_difference(self):
        _, t, _ = small([paper(total=100.01)], []); self.assertIn("Difference $0.01", t)
    def test_unreadable_total_is_never_guessed(self):
        _, t, _ = small([paper(total=None, lines=[], unreadable=["total"])], []); self.assertIn("Cannot be read: total", t); self.assertIn("Not in the total", t); self.assertIn("TOTAL 1 papers, $0.00", t)
    def test_a_shared_ordinary_word_is_not_the_same_vendor(self):
        two = (("Torvane Parts Supply", "4471", "Stock"), ("Maple Bike Supply", "1111", "Stock"))
        _, t, _ = small([paper(vendor="Maple Bike Supply", account="1111"), paper(file="b.pdf", vendor="Northwind Supply", account="2222")], [], two); self.assertNotIn("has changed", t); self.assertNotIn("Second copy", t); self.assertIn("CHECK b.pdf", t.replace("BEFORE PAYING b.pdf", "CHECK b.pdf")); self.assertIn("Not in vendors.csv", t); self.assertIn("TOTAL 2 papers, $200.00", t)
    def test_vendor_names(self):
        known = {n.lower(): n for n in ("UPS", "Dunmore Hardware", "Dunmore Water", "3M", "Post Office", "Lumenhall Energy GmbH")}
        for name, want in (("UPS", "UPS"), ("Dunmore Hardware Inc.", "Dunmore Hardware"), ("Dunmore", None), ("Dunmore Electric", None), ("Supply", None), ("Post Office", "Post Office"), ("3M", "3M"), ("LUMENHALL", "Lumenhall Energy GmbH"), ("", None)): self.assertEqual(pw.vendor(name, known), want, name)
    def test_other_column_names_get_a_clear_message(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); (t / "Paperwork").mkdir(); (t / "Paperwork/a.pdf").write_text("x"); (t / "p.json").write_text(json.dumps([paper()])); (t / "vendors.csv").write_text("Vendor,Category,Bank_account_ends_in\nTorvane Parts Supply,Stock,4471\n")
            for text, want in (("Date,Description,Amount\n2026-11-06,TORVANE,100\n", "needs the columns date, text, amount, but it has date, description, amount"), ("Date,Text,Amount\n11/06/2026,TORVANE,100\n", "line 2: 11/06/2026"), ("Date,Text,Amount\n2026-11-06,TORVANE,100\n", "TOTAL 1 papers, $100.00")):
                (t / "card-statement.csv").write_text(text); r = subprocess.run([sys.executable, SCRIPT, "write", t / "p.json", t, "2026-11"], capture_output=True, text=True); self.assertIn(want, r.stdout + r.stderr); self.assertNotIn("Traceback", r.stderr)
    def test_runs_on_older_python(self):
        """Cowork may use an older Python than ours. Before 3.12 an f-string may not hold a backslash or its own quotes."""
        import ast, re
        for f in (ROOT / "plugin").rglob("*.py"): self.assertFalse(re.search(r"^\s*(match|type) \w+.*[:=]$", f.read_text(encoding="utf-8"), re.M)); ast.parse(f.read_text(encoding="utf-8"), feature_version=(3, 9))
    def test_account(self):
        _, t, _ = small([paper(account="4471")], []); self.assertNotIn("BEFORE PAYING", t); _, t, _ = small([paper(account="9999")], []); self.assertIn("BEFORE PAYING", t)
    def test_new_vendor(self):
        new = paper(vendor="Someone New", account="1234"); _, t, _ = small([new], []); self.assertIn("BEFORE PAYING a.pdf, Someone New: Not in vendors.csv", t); _, t, _ = small([new], [("2026-11-06", "SOMEONE NEW", 100)]); self.assertIn("INFO a.pdf, Someone New: Not in vendors.csv", t); self.assertNotIn("BEFORE PAYING", t)
    def test_card_number_on_a_receipt_is_no_bank_account(self):
        for v in ("Someone New", "Torvane Parts Supply"): _, t, _ = small([paper(kind="receipt", vendor=v, account="6093")], []); self.assertNotIn("6093", t); self.assertNotIn("BEFORE PAYING", t)
    def test_passed_date(self):
        from datetime import timedelta
        t = date.today(); self.assertIn("PASSED", pw.when(t - timedelta(days=1))); self.assertEqual(pw.when(t), ", in 0 days"); self.assertEqual(pw.when(t + timedelta(days=90)), "")
    def test_deadlines(self):
        self.assertEqual(pw.before(date(2027, 3, 31), 90, 0), date(2026, 12, 31)); self.assertEqual(pw.before(date(2027, 5, 31), 0, 3), date(2027, 2, 28)); self.assertEqual(pw.before(date(2027, 1, 15), 0, 1), date(2026, 12, 15))
    def test_contract_without_end(self):
        _, t, names = small([{"file": "c.pdf", "kind": "contract", "vendor": "X", "renews": True}], []); self.assertIn("No end date found", t); self.assertNotIn("Contract deadlines.ics", names)
    def test_bad_input_stops_and_writes_nothing(self):
        for bad in (paper(date="05.11.2026"), paper(total="12,50"), paper(kind="bill"), {k: v for k, v in paper().items() if k != "total"}):
            code, t, names = small([bad], []); self.assertNotEqual(code, 0); self.assertIn("Please correct papers.json", t); self.assertNotIn("Traceback", t); self.assertNotIn("Paperwork.xlsx", names)
    def test_results_never_land_between_the_papers(self):
        import shutil
        for folder in ("m", "m/Paperwork"):
            with tempfile.TemporaryDirectory() as t:
                t = Path(t); shutil.copytree(ROOT / "papers/november", t / "m"); (t / "p.json").write_text(json.dumps(records("november"))); n = len(list((t / "m/Paperwork").iterdir()))
                r = subprocess.run([sys.executable, SCRIPT, "write", t / "p.json", t / folder, "2026-11", "--out", t / "m/Paperwork/Paperwork.xlsx"], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue((t / "m/Paperwork.xlsx").exists()); self.assertTrue((t / "m/Contract deadlines.ics").exists()); self.assertEqual(len(list((t / "m/Paperwork").iterdir())), n)
    def test_forgotten_file(self):
        with tempfile.TemporaryDirectory() as t:
            j = Path(t) / "p.json"; j.write_text(json.dumps([r for r in records("november") if r["file"] != "feed.pdf"])); r = subprocess.run([sys.executable, SCRIPT, "check", j, ROOT / "papers/november", "2026-11"], capture_output=True, text=True); self.assertNotEqual(r.returncode, 0); self.assertIn("feed.pdf: not in papers.json yet", r.stderr)


if __name__ == "__main__": unittest.main()
