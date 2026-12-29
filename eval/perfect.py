"""Writes the papers.json a perfect reader would write. Used to test the script without AI."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from papers import MONTHS
def records(month):
    out = []
    for p in MONTHS[month][0]:
        if p["kind"] in ("flyer", "statement"): out.append({"file": p["file"], "kind": "other", "what": p["kind"]}); continue
        if p["kind"] == "contract":
            days, months, ends = {"2026-12-31": (90, 0, "2027-03-31"), "2026-12-15": (30, 0, "2027-01-14"), "2026-11-28": (0, 3, "2027-02-28"), "": (0, 0, p.get("ends"))}[p["deadline"]]
            out.append({"file": p["file"], "kind": "contract", "vendor": p["vendor"], "what": p["title"], "ends": ends, "renews": bool(p["deadline"]), "notice_days": days, "notice_months": months}); continue
        for x in p.get("parts", [p]):
            r = {"file": p["file"], "kind": "credit" if x["total"] < 0 else x["kind"], "vendor": x["vendor"], "number": x.get("number"), "date": x["date"], "currency": x.get("currency", "USD"), "lines": [a for _, a in x["items"]] if "items" in x else [round(q * a, 2) for _, q, a in x["rows"]], "tax": x["tax"] or None, "tip": x.get("tip"), "total": x["total"], "to": x.get("to"), "account": x.get("account")}
            if x.get("stain"): r["unreadable"] = ["total"]; del r["total"], r["lines"]
            out.append({k: v for k, v in r.items() if v is not None})
    return out
if __name__ == "__main__": print(json.dumps(records(sys.argv[1])))
