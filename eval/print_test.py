"""Print test: does LeakTrace work on real paper?
   python -m eval.print_test pack      # makes a 10-centre case and the folder print_kit/
   python -m eval.print_test run       # checks every photo in print_kit/photos/<sheet name>/ and writes results.csv + summary.txt
print_kit/ is git-ignored because it holds the secret key of its case."""
import sys, os, json, csv, glob, secrets, uuid, zipfile
import cv2, pymupdf

KIT = os.environ.get("LEAKTRACE_PRINT_KIT", "print_kit"); CENTRES = [f"Centre-{i:02d}" for i in range(1, 11)]; PRINT = ["Centre-02", "Centre-05", "Centre-07", "Centre-09"]; PLAIN = "Unmarked"

GUIDE = """LEAKTRACE PRINT TEST

1. PRINT  "PRINT THESE 5 SHEETS.pdf"
   - Laser printer, A4, single-sided.
   - Scale 100% or "Actual size". NEVER "Fit to page".
   - Check: the long line under the title must be 170 mm wide. If it is not, the scale is wrong.

2. LABEL the BACK of each sheet in pencil, in the order they come out:
{order}

3. PHOTOGRAPH each sheet at least 3 times, flat and in focus:
   a) the whole page in good light
   b) the whole page in ordinary room light, at a slight angle
   c) only 6 to 8 lines, close up
   iPhone: choose Settings > Camera > Formats > Most Compatible, so photos are saved as JPG.

4. COPY the photos by USB, or send them as documents, into the folder with the sheet's name inside "photos".
   Photos sent as normal WhatsApp pictures are a useful extra test: put "wa" in the file name.

5. RUN  check-print-test.bat  in the LeakTrace folder. It fills in results.csv and summary.txt.

Keep every photo, including failures: an honest result needs all of them.

The same case ({case}) is in the app under "Trace a leak". Its secret key is in "SECRET KEY.txt".
"""

def pack():
    from api import main
    if os.path.exists(f"{KIT}/case.json"): raise SystemExit(f"{KIT}/ already exists. Rename it first if you want a new one.")
    paper = json.load(open("data/mock_papers/english.json", encoding="utf-8")); paper["title"] = "MOCK PAPER — Print Test"
    key, case = secrets.token_urlsafe(24), uuid.uuid4().hex[:10]
    main.build_case(case, "print-test", paper, CENTRES, key, .30, .30); main.log("print-test", "prepare_done", case=case, centres=len(CENTRES))
    sheets = PRINT[:2] + [PLAIN] + PRINT[2:]; out = pymupdf.open(); z = zipfile.ZipFile(f"{main.DATA}/{case}/copies.zip")
    for s in sheets:
        os.makedirs(f"{KIT}/photos/{s}", exist_ok=True)
        pdf = main.to_image_pdf(open(f"{main.DATA}/{case}/master.pdf", "rb").read()) if s == PLAIN else z.read(f"copies/{s}.pdf")
        out.insert_pdf(pymupdf.open(stream=pdf, filetype="pdf"), from_page=0, to_page=0)
    out.save(f"{KIT}/PRINT THESE 5 SHEETS.pdf", deflate=True)
    open(f"{KIT}/READ ME FIRST.txt", "w", encoding="utf-8-sig", newline="\r\n").write(GUIDE.format(case=case, order="\n".join(f"      sheet {i}: {s}" for i, s in enumerate(sheets, 1))))
    open(f"{KIT}/SECRET KEY.txt", "w").write(key + "\n"); json.dump(dict(case=case, sheets=sheets), open(f"{KIT}/case.json", "w")); print("ready:", KIT, "case", case)

def run():
    from api import main
    from eval.harness import wilson
    kit = json.load(open(f"{KIT}/case.json")); key = open(f"{KIT}/SECRET KEY.txt").read().strip(); dec, _ = main._decoder(kit["case"], key); rows = []
    for s in kit["sheets"]:
        for f in sorted(glob.glob(f"{KIT}/photos/{s}/*")):
            img = cv2.imread(f); r = dict(sheet=s, photo=os.path.basename(f))
            if img is None: rows.append(dict(r, outcome="file could not be opened (use JPG or PNG)", named="", chance="", gaps=0)); print(rows[-1]); continue
            o = dec.decode(img, ocr_scales=(1.5, 3.0, 4.5), deskew=True); named = o["best_centre"] if o["accept"] else ""
            good = (named == "") if s == PLAIN else (named == s)
            rows.append(dict(r, outcome="correct" if good else "WRONG CENTRE" if named else "missed (no centre named)", named=named, chance=o.get("chance_match", ""), gaps=o.get("n_gaps", 0))); print(rows[-1], flush=True)
    if not rows: raise SystemExit(f"No photos yet. Put them in {KIT}/photos/<sheet name>/ and run this again.")
    with open(f"{KIT}/results.csv", "w", newline="", encoding="utf-8-sig") as f: w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    m = [r for r in rows if r["sheet"] != PLAIN and "opened" not in r["outcome"]]; p = [r for r in rows if r["sheet"] == PLAIN and "opened" not in r["outcome"]]; k = sum(r["outcome"] == "correct" for r in m); L = []
    if m: lo, hi = wilson(k, len(m)); L.append(f"Marked sheets: {k} of {len(m)} photos matched to the right centre (95% range {100*lo:.0f}-{100*hi:.0f}%).")
    L.append(f"Wrong centre named: {sum(r['outcome'] == 'WRONG CENTRE' for r in m + p)}."); L.append(f"Unmarked sheet: {sum(r['outcome'] == 'correct' for r in p)} of {len(p)} photos correctly rejected.")
    open(f"{KIT}/summary.txt", "w").write("\n".join(L) + "\n"); print("\n" + "\n".join(L))

if __name__ == "__main__": dict(pack=pack, run=run).get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
