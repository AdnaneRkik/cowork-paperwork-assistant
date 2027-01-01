"""Checks what was read from the papers, compares it with the card statement and writes an Excel file. Fixed rules, no AI, no extra packages."""
import argparse, calendar, csv, json, re, sys, zipfile
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from itertools import combinations
from pathlib import Path
from xml.sax.saxutils import escape

SET = json.loads((Path(__file__).parent / "settings.json").read_text(encoding="utf-8")); HOME = SET["currency"]; KINDS = {"receipt", "invoice", "credit", "contract", "other"}
D = lambda x: Decimal(str(x)).quantize(Decimal("0.01")); iso = date.fromisoformat
def cash(x, cur=HOME): return f"{'-' if x < 0 else ''}{'$' if cur == 'USD' else ''}{abs(x):,.2f}{'' if cur == 'USD' else ' ' + cur}"
def day(d): return f"{d:%B} {d.day}, {d.year}"
NEED = {"vendors.csv": ["vendor", "category", "bank_account_ends_in"], "card-statement.csv": ["date", "text", "amount"]}
def rows(p):
    if not p.exists(): sys.exit(f"{p.name} is missing in {p.parent}")
    with open(p, newline="", encoding="utf-8-sig") as f: R = csv.DictReader(f); out = [{(k or "").strip().lower(): (v or "").strip() if isinstance(v, str) else v for k, v in x.items()} for x in R]; found = [(h or "").strip().lower() for h in R.fieldnames or []]
    need = NEED[p.name]; lost = [n for n in need if n not in found]
    if lost: sys.exit(f"{p.name} needs the columns {', '.join(need)}, but it has {', '.join(found) or 'none'}. Please make a copy with these names. Dates look like 2026-11-04, amounts like 1234.50")
    return out
LEGAL = set("the and of for inc llc ltd gmbh co corp company refund online".split())
# Words that many companies have in their name. On their own they never make two vendors the same.
COMMON = set("group shop store supply supplies supplier parts part service services trading bike bikes cycle cycles air gas energy water print office post property hardware food foods market international".split())
def words(s): return {x for x in re.sub(r"[^a-z0-9 ]", " ", s.lower().replace("'", "").replace("&", " ")).split() if len(x) > 1 and not x.isdigit()} - LEGAL
def alike(a, b): return bool((words(a) & words(b)) - COMMON)  # for the short texts on a card statement, where the amount has to fit too
def same(a, b): a, b = words(a), words(b); return a == b != set() or bool((a & b) - COMMON) and (a <= b or b <= a)  # the same vendor: one name holds all the words of the other
def vendor(name, known):
    """The row of vendors.csv: the exact name first, then the one closest to it. Two that fit equally well count as none."""
    if name.strip().lower() in known: return known[name.strip().lower()]
    fit = sorted(((len(words(n) ^ words(name)), n) for n in known if same(n, name))); return known[fit[0][1]] if fit and (len(fit) == 1 or fit[0][0] < fit[1][0]) else None
def when(d): n = (d - date.today()).days; return ", THIS DATE HAS PASSED" if n < 0 else f", in {n} days" if n < 61 else ""
def before(d, days, months):
    if not months: return d - timedelta(days=days)
    y, m = divmod(d.year * 12 + d.month - 1 - months, 12); return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def load(path, folder):
    try: P = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as e: sys.exit(f"papers.json cannot be read: {e}")
    bad = []
    for i, p in enumerate(P, 1):
        w = f"Record {i} ({p.get('file', 'no file')})"
        if p.get("kind") not in KINDS: bad.append(f"{w}: kind has to be one of {', '.join(sorted(KINDS))}")
        p["n"], p["look"], p["flags"], p["aside"], p["card"], p["usd"], p["unreadable"] = i, [], [], "", [], None, p.get("unreadable") or []
        try:
            for k in ("total", "tax", "tip"): p[k] = D(p[k]) if p.get(k) is not None else None
            p["lines"] = [D(x) for x in p.get("lines") or []]
            for k in ("date", "ends"): p[k] = iso(p[k]) if p.get(k) else None
        except (InvalidOperation, ValueError, TypeError): bad.append(f"{w}: an amount or a date is not written as described in fields.md")
        p["cur"] = (p.get("currency") or HOME).upper()
        if p.get("kind") == "receipt": p["account"] = None  # that is the number of our own card
        if p.get("kind") == "credit" and p.get("total") and p["total"] > 0: bad.append(f"{w}: a credit note gives money back, so write its total and lines with a minus")
        if p.get("kind") in ("receipt", "invoice", "credit"):
            for k in ("vendor", "date", "total"):
                if not p.get(k) and k not in p["unreadable"]: bad.append(f"{w}: {k} is missing. If it cannot be read, put it into unreadable")
    papers = folder / "Paperwork" if (folder / "Paperwork").is_dir() else folder
    there = {f.name for f in papers.iterdir() if f.is_file() and not f.name.startswith(".") and f.suffix.lower() not in (".csv", ".json", ".xlsx", ".ics")}; read = {p.get("file") for p in P}
    bad += [f"{f}: not in papers.json yet" for f in sorted(there - read)] + [f"{f}: there is no such file" for f in sorted(x for x in read - there if x)]
    if bad: sys.exit("Please correct papers.json first:\n" + "\n".join(bad))
    return sorted(P, key=lambda p: ("copy" in p["file"].lower(), p["file"].lower(), p["n"]))  # the same order every time, copies last


def check(P, folder, month):
    known = {r["vendor"].lower(): r for r in rows(folder / "vendors.csv")}
    card = []
    for i, r in enumerate(rows(folder / "card-statement.csv"), 2):
        try: card.append({"date": iso(r["date"]), "text": r["text"], "amount": D(r["amount"]), "papers": []})
        except (ValueError, InvalidOperation): sys.exit(f"card-statement.csv, line {i}: {r['date']} or {r['amount']} cannot be used. Dates look like 2026-11-04, amounts like 1234.50")
    first, last = iso(month + "-01"), iso(month + "-01").replace(day=calendar.monthrange(int(month[:4]), int(month[5:]))[1]); seen = []
    for p in P:
        if p["kind"] in ("contract", "other"): continue
        v = p["known"] = vendor(p.get("vendor") or "", known); p["category"] = (v or {}).get("category") or "To be decided"
        # 1. Does it belong here? Second copies, other companies and other months do not count
        # Two parking tickets of $12.00 on one day are two payments when the card shows both
        twins = [q for q in seen if not q.get("number") and not p.get("number") and p["date"] and q["date"] == p["date"] and q["total"] == p["total"] and same(p.get("vendor") or "", q.get("vendor") or "")]
        paid = [c for c in card if p["date"] and c["amount"] == p["total"] and alike(c["text"], p.get("vendor") or "") and -1 <= (c["date"] - p["date"]).days <= 3]
        # Charges that belong to the same kind of receipt of another day (daily parking) do not prove a second payment
        others = [q for q in P if q["kind"] == "receipt" and q["date"] and q["date"] != p["date"] and q["total"] == p["total"] and same(p.get("vendor") or "", q.get("vendor") or "")]
        two = bool(twins) and len(paid) - len(others) > len(twins)
        if two: p["flags"].append((2, f"Same vendor, day and amount as {twins[0]['file']}. Counted as a second payment, because the card shows {len(paid)}. Please check that it is not the same receipt"))
        for q in seen:
            if q in twins and two: continue
            same_nr = p.get("number") and q.get("number") and str(p["number"]).lower() == str(q["number"]).lower(); no_nr = not p.get("number") and not q.get("number") and p["date"] and p["date"] == q["date"] and p["total"] and p["total"] == q["total"]
            if same(p.get("vendor") or "", q.get("vendor") or "") and (same_nr or no_nr):
                p["aside"] = f"Second copy of {q['file']}"
                if p["total"] != q["total"]: p["flags"].append((1, f"Same number as {q['file']}, but another total")); p["look"].append(f"total (same number as {q['file']}, other amount)")
        if not p["aside"]: seen.append(p)
        if p.get("to") and not same(p["to"].split(",")[0], SET["company"]): p["aside"] = p["aside"] or "Addressed to somebody else"; p["flags"].append((2, f"Addressed to {p['to'].split(',')[0]}, not to {SET['company']}")); p["look"].append("to")
        if p["date"] and not first <= p["date"] <= last: p["aside"] = p["aside"] or f"Not from this month, dated {day(p['date'])}"; p["look"].append("date")
        # 2. Does the paper itself add up?
        if p["unreadable"]: p["flags"].append((2, f"Cannot be read: {', '.join(p['unreadable'])}")); p["look"].append(", ".join(p["unreadable"]))
        elif p["lines"] and p["total"] is not None:
            s = sum(p["lines"]) + (p["tax"] or 0) + (p["tip"] or 0)
            if s != p["total"]: p["flags"].append((1, f"The lines add up to {cash(s, p['cur'])}, the paper says {cash(p['total'], p['cur'])}. Difference {cash(abs(p['total'] - s), p['cur'])}")); p["look"].append("lines, tax, tip, total (they do not add up)")
        # 3. Is the bank account the one we know?
        ours = (v or {}).get("bank_account_ends_in", "").strip()
        if ours and p.get("account") and str(p["account"])[-4:] != ours.zfill(4): p["flags"].append((0, f"The bank account has changed: it ends in {p['account']}, we know {v['bank_account_ends_in']}. Call the vendor on a known number before paying")); p["look"].append("account")
    # 4. The card statement. Only papers that count, the surest pairs first
    free = [p for p in P if p["kind"] in ("receipt", "invoice", "credit") and not p["aside"]]
    def join(c, ps):
        c["papers"] = ps
        for p in ps: p["card"].append(c); free.remove(p)
    gap = lambda c, p: (c["date"] - p["date"]).days if p["date"] else 99
    pairs = sorted(((not alike(c["text"], p.get("vendor") or ""), abs(gap(c, p)), i, p["n"], c, p) for i, c in enumerate(card) for p in free if p["cur"] == HOME and p["total"] == c["amount"] and -1 <= gap(c, p) <= 45), key=lambda x: x[:4])
    for other, g, _, _, c, p in pairs:
        if not c["papers"] and p in free and (not other or g <= 3): join(c, [p])
    for c in card:  # one payment for several invoices of the same vendor
        if c["papers"]: continue
        mine = [p for p in free if p["cur"] == HOME and p["total"] and alike(c["text"], p.get("vendor") or "") and -1 <= gap(c, p) <= 45]
        hit = next((list(x) for n in (2, 3, 4) for x in combinations(mine, n) if sum(p["total"] for p in x) == c["amount"]), None)
        if hit: join(c, hit)
    for c in card:  # foreign money and unreadable totals: the vendor and the date have to fit
        if c["papers"]: continue
        p = next((p for p in free if alike(c["text"], p.get("vendor") or "") and -1 <= gap(c, p) <= 10 and (p["cur"] != HOME or p["total"] is None)), None)
        if p:
            join(c, [p]); p["usd"] = c["amount"]
            p["flags"].append((3, f"{cash(p['total'], p['cur'])} on the paper, {cash(c['amount'])} on the card statement") if p["total"] is not None else (2, f"The card statement says {cash(c['amount'])} on {day(c['date'])}. Please confirm"))
    for p in P:
        if p["kind"] not in ("receipt", "invoice", "credit") or p["aside"]: continue
        if p["cur"] == HOME and p["total"] is not None: p["usd"] = p["total"]
        if p.get("account") and not (p["known"] or {}).get("bank_account_ends_in", "").strip(): p["flags"].append((3 if p["card"] else 0, ("No bank account in vendors.csv" if p["known"] else "Not in vendors.csv") + f", so the bank account ending in {p['account']} could not be checked" + ("" if p["card"] else ". Call the vendor before paying")))
        if p in free:
            if p["kind"] == "receipt": p["flags"].append((3, "No payment on the card statement of this month")); p["look"].append("date, total (no such payment on the card)")
            if p["usd"] is None: p["flags"].append((2, "Not in the total: the amount in dollars is not known"))
    missing = [c for c in card if not c["papers"] and not any(x in c["text"].lower() for x in SET["no_receipt_needed"])]
    for p in P:
        if p["kind"] != "contract": continue
        n, m = p.get("notice_days"), p.get("notice_months"); p["deadline"] = before(p["ends"], int(n or 0), int(m or 0)) if p.get("ends") and p.get("renews") and (n or m) else None
        if not p.get("ends"): p["flags"].append((2, "No end date found, please look")); p["look"].append("ends")
        elif p.get("renews") and not p["deadline"]: p["flags"].append((2, "Renews by itself, no notice period found")); p["look"].append("notice_days")
    for p in P:
        if p.get("note"): p["flags"].append((2, f"Note: {str(p['note']).strip().rstrip('.')}"))
    return card, missing


XF = {"": 0, "head": 1, "money": 2, "date": 3, "title": 4, "wrap": 5, "bold": 6, "sum": 7, "bad": 8, "ok": 9, "soft": 10}
STYLES = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0.00_)_);-#,##0.00_)_)"/><numFmt numFmtId="165" formatCode="mmm d, yyyy"/></numFmts><fonts count="5"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="18"/><color rgb="FF1F4E5F"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font><font><sz val="11"/><color rgb="FF6B7780"/><name val="Calibri"/></font></fonts><fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F4E5F"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFFBE3E1"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFE3F2E9"/></patternFill></fill></fills><borders count="2"><border/><border><top style="thin"><color rgb="FF1F4E5F"/></top></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="11">' + "".join(f'<xf numFmtId="{n}" fontId="{f}" fillId="{b}" borderId="{r}" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"{w}/></xf>' for n, f, b, r, w in ((0, 0, 0, 0, ""), (0, 1, 2, 0, ' wrapText="1"'), (164, 0, 0, 0, ""), (165, 0, 0, 0, ' horizontal="left"'), (0, 2, 0, 0, ""), (0, 0, 0, 0, ' wrapText="1"'), (0, 3, 0, 0, ""), (164, 3, 0, 1, ""), (0, 0, 3, 0, ' wrapText="1"'), (0, 0, 4, 0, ' wrapText="1"'), (0, 4, 0, 0, ' wrapText="1"'))) + '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
class F(str): value = 0
def formula(text, value): f = F(text); f.value = value; return f


def xlsx(path, sheets):
    """sheets: (name, widths, rows, has a header row with filter). A cell is a value or (value, style)."""
    def cell(r, c, v):
        v, s = v if isinstance(v, tuple) else (v, "date" if isinstance(v, date) else "money" if isinstance(v, Decimal) else ""); ref = f"{chr(65 + c)}{r}"
        if v is None or v == "": return f'<c r="{ref}" s="{XF[s]}"/>' if s else ""
        if isinstance(v, F): return f'<c r="{ref}" s="{XF[s]}"><f>{escape(v)}</f><v>{v.value}</v></c>'
        if isinstance(v, date): return f'<c r="{ref}" s="{XF[s]}"><v>{(v - date(1899, 12, 30)).days}</v></c>'
        if isinstance(v, (int, Decimal)): return f'<c r="{ref}" s="{XF[s]}"><v>{v}</v></c>'
        return f'<c r="{ref}" s="{XF[s]}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'
    M, R = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org"; top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", f'{top}<Types xmlns="{R}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1)) + "</Types>")
        z.writestr("_rels/.rels", f'{top}<Relationships xmlns="{R}/package/2006/relationships"><Relationship Id="rId1" Type="{R}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", f'{top}<workbook xmlns="{M}" xmlns:r="{R}/officeDocument/2006/relationships"><sheets>' + "".join(f'<sheet name="{escape(s[0])}" sheetId="{i}" r:id="rId{i}"/>' for i, s in enumerate(sheets, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", f'{top}<Relationships xmlns="{R}/package/2006/relationships">' + "".join(f'<Relationship Id="rId{i}" Type="{R}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + f'<Relationship Id="rId{len(sheets) + 1}" Type="{R}/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'); z.writestr("xl/styles.xml", STYLES)
        for i, (_, widths, data, head) in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'{top}<worksheet xmlns="{M}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView showGridLines="0" workbookViewId="0">' + ('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>' if head else "") + "</sheetView></sheetViews><cols>" + "".join(f'<col min="{n}" max="{n}" width="{w}" customWidth="1"/>' for n, w in enumerate(widths, 1)) + "</cols><sheetData>" + "".join(f'<row r="{r}">' + "".join(cell(r, c, v) for c, v in enumerate(row)) + "</row>" for r, row in enumerate(data, 1)) + "</sheetData>" + (f'<autoFilter ref="A1:{chr(64 + len(widths))}{max(head, 2)}"/>' if head else "") + '<pageSetup orientation="landscape" fitToHeight="0"/></worksheet>')


def reminders(due):
    """The calendar file with the last day to cancel each contract."""
    safe = lambda x: re.sub(r"([,;])", r"\\\1", x)
    t = "".join(f"BEGIN:VEVENT\r\nUID:{p['deadline']:%Y%m%d}-{p['n']}@paperwork\r\nDTSTAMP:{p['deadline']:%Y%m%d}T000000Z\r\nDTSTART;VALUE=DATE:{p['deadline']:%Y%m%d}\r\nSUMMARY:Last day to cancel: {safe(p.get('what') or 'Contract')} ({safe(p.get('vendor') or '')})\r\nBEGIN:VALARM\r\nACTION:DISPLAY\r\nDESCRIPTION:Contract\r\nTRIGGER:-P{SET['remind_days_before']}D\r\nEND:VALARM\r\nEND:VEVENT\r\n" for p in due)
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//paperwork//EN\r\n{t}END:VCALENDAR\r\n".encode()


def write(P, card, missing, month, out):
    H = lambda *x: [(v, "head") for v in x]; book = sorted((p for p in P if p["kind"] in ("receipt", "invoice", "credit") and not p["aside"]), key=lambda p: (p["date"] or date.max, p["n"])); rest = [p for p in P if p["aside"] or p["kind"] == "other"]; deals = [p for p in P if p["kind"] == "contract"]
    why = lambda p: ". ".join(t for _, t in sorted(p["flags"])); total = sum((p["usd"] or 0 for p in book), Decimal(0)); paid = lambda p: f"Card, {day(p['card'][0]['date'])}" + (f" (together with {len(p['card'][0]['papers']) - 1} more)" if len(p["card"][0]["papers"]) > 1 else "") if p["card"] else "Not on the card statement"
    papers = [H("File", "Kind", "Vendor", "Number", "Date", "Category", "Tax", "Tip", "Total on the paper", "Currency", f"Total in {HOME}", "Paid", "Please look at")] + [[p["file"], p["kind"], p.get("vendor") or "", str(p.get("number") or ""), p["date"], p["category"], p["tax"], p["tip"], p["total"] if p["total"] is not None else ("cannot be read", "bad"), p["cur"], p["usd"], (paid(p), "wrap"), (why(p), "bad" if min(p["flags"])[0] < 3 else "wrap") if p["flags"] else ""] for p in book]
    n = len(papers); papers.append([("Total", "bold")] + [""] * 9 + [(formula(f"SUM(K2:K{n})", total), "sum")])
    todo = sorted(((r, p, t) for p in P for r, t in p["flags"]), key=lambda x: (x[0], x[1]["n"])); names = {0: "Before paying", 1: "Ask the vendor", 2: "Please check", 3: "For information"}
    look = [H("How urgent", "File", "Vendor", "What")] + [[(names[r], "bad" if r < 2 else ""), (p["file"], "wrap"), p.get("vendor") or "", (t, "wrap")] for r, p, t in todo]
    look += [["Receipt missing", "", c["text"], f"{cash(c['amount'])} on {day(c['date'])} is on the card statement, no paper found"] for c in missing]
    stat = [H("Date", "Text", "Amount", "Paper", "Result")] + [[c["date"], c["text"], c["amount"], (", ".join(p["file"] for p in c["papers"]), "wrap"), ("Receipt is missing", "bad") if c in missing else ("Found", "ok") if c["papers"] else ("No receipt needed", "soft")] for c in card]
    con = [H("File", "With", "What", "Ends", "Goes on by itself", "Cancel by", "Please look at")] + [[(p["file"], "wrap"), p.get("vendor") or "", (p.get("what") or "", "wrap"), p.get("ends"), {True: "Yes", False: "No"}.get(p.get("renews"), "?"), p["deadline"], (why(p), "bad") if p["flags"] else ""] for p in deals]
    out_ = [H("File", "Vendor", "Number", "Date", "Tax", "Total on the paper", "Currency", "Why it is not in the total")] + [[(p["file"], "wrap"), p.get("vendor") or "", str(p.get("number") or ""), p["date"], p["tax"], p["total"], p["cur"] if p["total"] else "", (p["aside"] or f"Nothing to book: {p.get('what') or 'other paper'}", "wrap")] for p in rest]
    top = [[(f"Paperwork {date(int(month[:4]), int(month[5:]), 1):%B %Y}", "title")], [(SET["company"], "soft")], [], [("Papers in the total", "bold"), len(book)], [("Total", "bold"), (formula(f"Papers!K{n + 1}", total), "money"), HOME], [("Receipts missing", "bold"), len(missing), (cash(sum((c["amount"] for c in missing), Decimal(0))), "")], [("Things to look at", "bold"), len({p["n"] for r, p, _ in todo if r < 3})], [("Papers left out", "bold"), len(rest)], [], [("By category", "bold")]]
    for c in sorted({p["category"] for p in book}): top.append([c, (formula(f'SUMIF(Papers!F2:F{n},A{len(top) + 1},Papers!K2:K{n})', sum((p["usd"] or 0 for p in book if p["category"] == c), Decimal(0))), "money"), HOME])
    xlsx(out, [("Overview", [30, 16, 14], top, 0), ("To look at", [17, 28, 26, 78], look, len(look)), ("Papers", [26, 10, 25, 13, 14, 16, 10, 9, 14, 10, 13, 27, 48], papers, n), ("Card statement", [14, 32, 12, 38, 20], stat, len(stat)), ("Contracts", [28, 22, 26, 14, 12, 14, 40], con, len(con)), ("Left out", [26, 26, 13, 14, 10, 14, 10, 48], out_, len(out_))])
    due = [p for p in deals if p["deadline"]]
    if due: (out.parent / "Contract deadlines.ics").write_bytes(reminders(due))


def main():
    a = argparse.ArgumentParser(); a.add_argument("do", choices=["check", "write"]); a.add_argument("papers"); a.add_argument("folder", type=Path); a.add_argument("month"); a.add_argument("--out", type=Path); o = a.parse_args()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", o.month): sys.exit("The month has to look like 2026-11")
    o.folder = o.folder.parent if not (o.folder / "card-statement.csv").exists() and (o.folder.parent / "card-statement.csv").exists() else o.folder; P = load(o.papers, o.folder); card, missing = check(P, o.folder, o.month)
    if o.do == "check":
        for p in P:
            if p["look"]: print(f"LOOK AGAIN {p['file']} (record {p['n']}, {p.get('vendor') or p.get('what') or '?'}): {'; '.join(dict.fromkeys(p['look']))}")
        print("Everything else is fine." if any(p["look"] for p in P) else "Nothing to look at again."); return
    out = o.out or o.folder / "Paperwork.xlsx"
    if out.resolve().parent == (o.folder / "Paperwork").resolve(): out = o.folder / out.name  # results do not belong between the papers
    write(P, card, missing, o.month, out); book = [p for p in P if p["kind"] in ("receipt", "invoice", "credit") and not p["aside"]]
    for r, p, t in sorted(((r, p, t) for p in P for r, t in p["flags"]), key=lambda x: (x[0], x[1]["n"])): print(f"{('BEFORE PAYING', 'ASK THE VENDOR', 'CHECK', 'INFO')[r]} {p['file']}, {p.get('vendor') or ''}: {t}")
    for c in missing: print(f"MISSING {c['date']} {c['text']}, {cash(c['amount'])}")
    for p in P:
        if p["kind"] == "contract": print(f"CONTRACT {p['file']}, {p.get('vendor')}: ends {day(p['ends']) if p.get('ends') else '?'}, " + (f"cancel by {day(p['deadline'])}" + when(p["deadline"]) if p["deadline"] else "does not go on by itself" if p.get("renews") is False else "please look"))
    for c in card:
        if len(c["papers"]) > 1: print(f"ONE PAYMENT FOR SEVERAL {c['date']} {c['text']}, {cash(c['amount'])}: {', '.join(p['file'] for p in c['papers'])}")
    for p in P:
        if p["aside"] or p["kind"] == "other": print(f"LEFT OUT {p['file']}: {p['aside'] or 'nothing to book, ' + (p.get('what') or 'other paper')}")
        elif p in book and not p["card"]: print(f"NOT ON THE CARD STATEMENT {p['file']}, {p.get('vendor')}: {cash(p['total'], p['cur']) if p['total'] is not None else '?'}, still open or paid in another way")
    print(f"TOTAL {len(book)} papers, {cash(sum((p['usd'] or 0 for p in book), Decimal(0)))}. {len({p['file'] for p in P})} files read. Written: {out}")


if __name__ == "__main__": main()
