"""Makes public/runs.json, the pictures, the sample result, the plugin file and the results in the README from the stored runs. Asks no AI.
Needs openpyxl; with --pictures also Pillow and pdftoppm."""
import json, re, shutil, subprocess, sys, tempfile, warnings, zipfile
from pathlib import Path
ROOT = Path(__file__).parent.parent; sys.path.insert(0, str(ROOT / "eval")); import run
from papers import MONTHS
warnings.filterwarnings("ignore"); P = ROOT / "public"; RUNS = ROOT / "eval/runs"; SHOW = "november-plugin-1"
runs = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(RUNS.glob("*.json"))}
def points(name): g = run.grade(name.split("-")[0], runs[name]); return {"papers": [sum(ok for k, _, ok, _ in g if k == "papers"), sum(k == "papers" for k, *_ in g)], "found": [sum(ok for k, _, ok, _ in g if k == "found"), sum(k == "found" for k, *_ in g)], "missed": [w for _, w, ok, _ in g if not ok], "seconds": runs[name]["seconds"]}
score = {a: {m: [points(n) for n in runs if n.startswith(f"{m}-{a}-")] for m in MONTHS} for a in run.ARMS}
import openpyxl
book = openpyxl.load_workbook(RUNS / f"{SHOW}.xlsx", data_only=True)
def sheet(n): rows = [[f"{v:%b} {v.day}, {v.year}" if hasattr(v, "year") else v for v in r] for r in book[n].iter_rows(values_only=True)]; return [dict(zip(rows[0], r)) for r in rows[1:]]
files = sorted({p["file"] for p in MONTHS["november"][0]}, key=str.lower); slug = lambda f: re.sub(r"[^a-z0-9]+", "-", f.lower()).strip("-") + ".jpg"
data = {"files": [{"file": f, "img": "papers/" + slug(f)} for f in files], **{k: sheet(n) for k, n in (("papers", "Papers"), ("look", "To look at"), ("card", "Card statement"), ("contracts", "Contracts"), ("out", "Left out"))}, "score": score, "layout": {a: [" / ".join(runs[f"november-{a}-{n}"]["sheets"]) for n in (1, 2, 3)] for a in run.ARMS}}
(P / "runs.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8"); shutil.copy(RUNS / f"{SHOW}.xlsx", P / "Paperwork.xlsx")
from datetime import datetime; sys.path.insert(0, str(ROOT / "plugin/skills/monthly-paperwork/scripts")); import paperwork
(P / "Deadlines.ics").write_bytes(paperwork.reminders([{"n": i, "vendor": c["With"], "what": c["What"], "deadline": datetime.strptime(c["Cancel by"], "%b %d, %Y").date()} for i, c in enumerate(data["contracts"]) if c["Cancel by"]]))
def pack(out, src, skip=()):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store": z.write(f, f.relative_to(src))
pack(P / "paperwork.plugin", ROOT / "plugin"); pack(P / "sample-month.zip", ROOT / "papers/november")
if "--pictures" in sys.argv:
    from PIL import Image, ImageOps
    (P / "papers").mkdir(exist_ok=True); src = ROOT / "papers/november/Paperwork"
    with tempfile.TemporaryDirectory() as t:
        for f in files:
            i = src / f
            if i.suffix == ".pdf": subprocess.run(["pdftoppm", "-r", "100", "-png", "-singlefile", str(i), f"{t}/x"]); i = Path(t) / "x.png"
            im = Image.open(i).convert("RGB")
            if src / f != i: box = ImageOps.invert(im.convert("L")).point(lambda v: 255 * (v > 60)).getbbox(); m = 45; im = im.crop((max(box[0] - m, 0), max(box[1] - m, 0), min(box[2] + m, im.width), min(box[3] + m, im.height)))  # without the empty part of the page
            else: im = im.crop((16, 16, im.width - 16, im.height - 16))
            im.thumbnail((900, 1100)); im.save(P / "papers" / slug(f), quality=78, optimize=True)
N = {"plain": "Claude alone", "plugin": "Claude with this plugin"}; show = lambda xs, k: ", ".join(str(x[k][0]) for x in xs) + (f" of {xs[0][k][1]}" if xs else "")
text = "<!-- results -->\n| | Papers read right, each run | Problems and facts found, each run |\n|---|---|---|\n" + "".join(f"| {N[a]}, {m.capitalize()}{' (rerun after one change)' if m == 'october' else ''} | {show(score[a][m], 'papers')} | {show(score[a][m], 'found')} |\n" for m in MONTHS for a in run.ARMS) + "<!-- end -->"
(ROOT / "README.md").exists() and (ROOT / "README.md").write_text(re.sub(r"<!-- results -->.*<!-- end -->", lambda m: text, (ROOT / "README.md").read_text(encoding="utf-8"), flags=re.S), encoding="utf-8"); print(text)
for a in run.ARMS:
    for m in MONTHS:
        for x in score[a][m]: print(a, m, x["seconds"], "s, missed:", x["missed"])
