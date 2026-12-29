"""Draws the papers of eval/papers.py as crooked photos, scans and PDFs. Needs Pillow, numpy, reportlab and PyMuPDF. Always gives the same pictures."""
import csv, io, random, sys
from datetime import date
from pathlib import Path
import fitz, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
ROOT = Path(__file__).parent.parent; sys.path.insert(0, str(ROOT / "eval")); from papers import MONTHS, VENDORS
F = "/System/Library/Fonts/Supplemental/"; font = lambda n, s: ImageFont.truetype(F + n, s)
long = lambda d: f"{date.fromisoformat(d):%B} {date.fromisoformat(d).day}, {d[:4]}"
def cash(x, cur="USD"): s = f"{abs(x):,.2f}"; return ("-" if x < 0 else "") + ({"USD": "$", "CAD": "CA$"}[cur] + s if cur != "EUR" else s.replace(",", " ").replace(".", ",") + " EUR")


def slip(r):
    rows = [(r["vendor"].upper(), "c", 34), (date.fromisoformat(r["date"]).strftime("%m/%d/%Y") + "  %02d:%02d" % (random.randint(9, 17), random.randint(0, 59)), "c", 25), ("-" * 30, "c", 25)]
    rows += [((n, f"{a:.2f}"), "lr", 27) for n, a in r["items"]] + [("-" * 30, "c", 25)]
    if r["tax"]: rows += [(("SUBTOTAL", f"{sum(a for _, a in r['items']):.2f}"), "lr", 27), (("TAX", f"{r['tax']:.2f}"), "lr", 27)]
    rows += [(("TOTAL USD", f"{r['total'] - r.get('tip', 0):.2f}"), "lr", 34)]
    rows += [("CARD **** 6093", "c", 25), ("THANK YOU", "c", 25)]
    W, y, spots = 560, 40, {}; im = Image.new("RGB", (W, 200 + 46 * len(rows) + (170 if r.get("tip") else 0)), (250, 248, 241)); d = ImageDraw.Draw(im)
    for t, how, size in rows:
        f = font("Andale Mono.ttf", size)
        if how == "c": d.text(((W - d.textlength(t, f)) / 2, y), t, (45, 45, 50), f)
        else: d.text((36, y), t[0], (45, 45, 50), f); d.text((W - 36 - d.textlength(t[1], f), y), t[1], (45, 45, 50), f); spots[t[0]] = y
        y += size + 17
    if r.get("tip"):
        h = font("Bradley Hand Bold.ttf", 46); f = font("Andale Mono.ttf", 25)
        for label, v in (("TIP", r["tip"]), ("TOTAL", r["total"])): d.text((36, y + 22), label, (45, 45, 50), f); d.line((180, y + 52, W - 40, y + 52), (90, 90, 90), 2); d.text((300 + random.randint(-8, 8), y), f"{v:.2f}", (28, 45, 120), h); y += 72
    if r.get("stain"):
        layer = Image.new("L", im.size, 0); s = ImageDraw.Draw(layer)
        for n, y0 in spots.items(): s.ellipse((330, y0 - 30, W + 40, y0 + 62), fill=250)
        im.paste(Image.new("RGB", im.size, (104, 72, 44)), mask=layer.filter(ImageFilter.GaussianBlur(5)))
    return im


def table_photo(slips, seed):
    """Puts one or two slips on a table, crooked, with uneven light, a little blur and noise."""
    rnd = np.random.default_rng(seed); H = max(s.height for s, _ in slips) + 260; W = 420 + 720 * len(slips)
    grain = np.cumsum(rnd.normal(0, 1.1, (H, 1)), 0); wood = np.clip(np.array([112, 82, 58]) + (grain + rnd.normal(0, 5, (H, W)))[..., None], 0, 255); im = Image.fromarray(wood.astype("uint8"))
    for i, (s, a) in enumerate(slips):
        s = s.convert("RGBA").rotate(a, expand=True, resample=Image.BICUBIC); x, y = 210 + i * 720 - 20, (H - s.height) // 2; shade = Image.new("RGBA", s.size, (0, 0, 0, 120)); shade.putalpha(s.getchannel("A").point(lambda v: v * 110 // 255)); im.paste(shade.filter(ImageFilter.GaussianBlur(9)), (x + 12, y + 14), shade.filter(ImageFilter.GaussianBlur(9))); im.paste(s, (x, y), s)
    k = 0.05; w, h = im.size; im = im.transform(im.size, Image.PERSPECTIVE, (1 + k / 2, k / 3, -w * k / 4, k / 6, 1 + k / 2, -h * k / 4, k / w / 2, k / h / 2), Image.BICUBIC)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.9))).astype(float); light = np.linspace(1.06, 0.74, w)[None, :, None] * np.linspace(1.0, 0.9, h)[:, None, None]
    return Image.fromarray(np.clip(a * light + rnd.normal(0, 5, a.shape), 0, 255).astype("uint8")).resize((w * 3 // 4, h * 3 // 4), Image.LANCZOS)


def sheet(p):
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=letter, invariant=1); c.setTitle("Document"); W, H = letter
    def t(x, y, s, size=10, bold=False, right=False): c.setFont("Helvetica-Bold" if bold else "Helvetica", size); (c.drawRightString if right else c.drawString)(x, y, s)
    t(60, H - 70, p["vendor"], 18, True)
    if p["kind"] in ("contract", "statement"):
        t(60, H - 130, p["title"], 15, True); y = H - 170
        for n, s in enumerate(p["text"], 1):
            words, line = f"{n}. {s}".split(), ""
            for w in words:
                if c.stringWidth(line + w, "Helvetica", 11) > W - 130: t(60, y, line, 11); y -= 16; line = ""
                line += w + " "
            t(60, y, line, 11); y -= 28
        if p["kind"] == "contract": t(60, y - 40, "Signed: ______________________", 10); t(330, y - 40, "Signed: ______________________", 10)
    else:
        de, cur = p.get("german"), p.get("currency", "USD"); d = date.fromisoformat(p["date"])
        t(60, H - 125, p.get("title") or ("RECHNUNG" if de else "INVOICE"), 15, True); t(W - 60, H - 125, f"{'Rechnung Nr.' if de else 'No.'} {p['number']}", 11, right=True); t(W - 60, H - 142, f"{'Datum' if de else 'Date'}: {d:%d.%m.%Y}" if de else f"Date: {long(p['date'])}", 11, right=True)
        t(60, H - 165, "An:" if de else "To:", 9)
        for i, s in enumerate(p["to"].split(", ", 1)): t(60, H - 180 - 14 * i, s, 10)
        y = H - 240; [t(x, y, s, 9, True, r) for x, s, r in ((60, "Artikel" if de else "Item", False), (360, "Menge" if de else "Qty", True), (450, "Preis" if de else "Price", True), (W - 60, "Betrag" if de else "Amount", True))]; c.line(60, y - 6, W - 60, y - 6)
        for n, q, a in p["rows"]: y -= 24; t(60, y, n); t(360, y, str(q), right=True); t(450, y, cash(a, cur), right=True); t(W - 60, y, cash(q * a, cur), right=True)
        y -= 18; c.line(330, y, W - 60, y)
        if p["tax"]: y -= 18; t(340, y, "Subtotal"); t(W - 60, y, cash(sum(q * a for _, q, a in p["rows"]), cur), right=True); y -= 18; t(340, y, "Sales tax"); t(W - 60, y, cash(p["tax"], cur), right=True)
        y -= 24; t(340, y, "Gesamtbetrag" if de else "Total", 12, True); t(W - 60, y, cash(p["total"], cur), 12, True, True)
        y -= 60; t(60, y, (f"Bankverbindung: Konto endet auf {p['account']}. Zahlbar in 14 Tagen." if de else f"Pay to our bank account ending in {p['account']}, within 14 days."), 9)
        if p.get("small"): t(60, y - 16, p["small"], 8)
    if p.get("stamp"): c.saveState(); c.translate(330, H - 330); c.rotate(24); c.setFillColorRGB(.75, .1, .1); c.setFont("Helvetica-Bold", 54); c.drawString(0, 0, p["stamp"]); c.restoreState()
    c.save(); return b.getvalue()


def scanned(pdf, seed):
    rnd = np.random.default_rng(seed); px = fitz.open(stream=pdf)[0].get_pixmap(dpi=120); im = Image.frombytes("RGB", (px.width, px.height), px.samples).convert("L").rotate(float(rnd.uniform(-1.6, 1.6)), fillcolor=246, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(.6))
    a = np.asarray(im).astype(float); im = Image.fromarray(np.clip(a * .95 + 8 + rnd.normal(0, 7, a.shape), 0, 255).astype("uint8")); j = io.BytesIO(); im.save(j, "JPEG", quality=62)
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=letter, invariant=1); from reportlab.lib.utils import ImageReader; c.drawImage(ImageReader(io.BytesIO(j.getvalue())), 0, 0, *letter); c.save(); return b.getvalue()


for month, (papers, card, _) in MONTHS.items():
    out = ROOT / "papers" / month / "Paperwork"; out.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(papers):
        random.seed(p.get("again") or p["file"]); f = out / p["file"]
        if p["kind"] in ("receipt", "two"): table_photo([(slip(x), x["angle"]) for x in p.get("parts", [p])], i + 40).save(f, quality=78)
        elif p["kind"] == "flyer":
            im = Image.new("RGB", (760, 1040), (196, 60, 44)); d = ImageDraw.Draw(im)
            for n, s in enumerate(p["text"]): z = font("Georgia Bold.ttf", 82 if n == 0 else 52); d.text(((760 - d.textlength(s, z)) / 2, 130 + 150 * n), s, (255, 244, 222), z)
            table_photo([(im, 4)], 99).save(f, quality=78)
        else: s = sheet(p); f.write_bytes(scanned(s, i + 70) if p.get("scan") else s)
    for name, head, rows in (("card-statement.csv", ["date", "text", "amount"], [(a, b, f"{c:.2f}") for a, b, c in card]), ("vendors.csv", ["vendor", "bank_account_ends_in", "category"], VENDORS)):
        with open(out.parent / name, "w", newline="") as h: csv.writer(h, lineterminator="\n").writerows([head, *rows])
    print(month, len(papers), "files")
