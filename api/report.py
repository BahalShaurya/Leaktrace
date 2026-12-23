"""Printable investigation report (PDF) for one saved result."""
import time, html
from weasyprint import HTML
from weasyprint.urls import URLFetcher

CSS = """@page{size:A4;margin:18mm 16mm;@bottom-center{content:"LeakTrace - investigative lead, not proof - " counter(page) " / " counter(pages);font-size:8pt;color:#555}}
body{font-family:'Liberation Sans','FreeSans',sans-serif;font-size:10pt;line-height:1.45;color:#16202c}h1{font-size:18pt;margin:0 0 2mm}h2{font-size:12pt;margin:6mm 0 2mm;border-bottom:.8pt solid #c9d2dc;padding-bottom:1mm;break-after:avoid}
.verdict{border:1.2pt solid;border-radius:3mm;padding:4mm;margin:4mm 0}.ok{border-color:#1f7a4d;background:#eef8f2}.no{border-color:#8a5a00;background:#fdf6e6}.verdict b{font-size:14pt}
table{border-collapse:collapse;width:100%;font-size:9pt}td,th{border-bottom:.5pt solid #d5dce4;padding:1.6mm 2mm;text-align:left;vertical-align:top}code{font-size:7.5pt;word-break:break-all}img{max-width:100%;max-height:200mm;margin-top:2mm}.fig{break-inside:avoid}.sign td{height:12mm}"""

def build(r: dict) -> bytes:
    e = lambda x: html.escape(str(x if x is not None else "-")); x = r["result"]; when = time.strftime("%d %B %Y, %H:%M UTC", time.gmtime(r["created"]))
    if x["accept"]:
        others = [c for c in x["candidate_centres"] if c != x["best_centre"]]
        v = (f"<div class='verdict ok'><b>Possible source: {e(x['best_centre'])}</b><p>Under the unrelated-copy model for {e(x['n_centres'])} listed centres, the chance of "
             f"a match this strong would be {e(x['chance_match'])}. This is not the probability that the centre is guilty.</p>"
             + (f"<p><b>Other centres whose pattern is also present: {e(', '.join(others))}.</b> The leaked copy may have been made from several copies.</p>" if others else "") + "</div>")
    else:
        v = f"<div class='verdict no'><b>No centre identified</b><p>{e(x['reason'])}. Nothing should be inferred about any centre from this result.</p></div>"
        if r.get("advice"): v += "<h2>What to do next</h2><ul>" + "".join(f"<li><b>{e(a['title'])}{' (photo ' + ', '.join(map(str, a['photos'])) + ')' if a['photos'] else ''}.</b> {e(a['text'])}</li>" for a in r["advice"]) + "</ul>"
    rank = "".join(f"<tr><td>{i}</td><td>{e(c)}</td><td>{t:.3f}</td></tr>" for i, (c, t) in enumerate(x["ranking"] or [], 1)) if x["accept"] else ""
    ph = "".join(f"<tr><td>{i}</td><td>{e(p['name'])}</td><td>{e((p['page'] + 1) if p['page'] is not None else None)}</td><td>{e(p['n_gaps'] or 0)} gaps, {e(p['n_lines'] or 0)} lines</td>"
                 f"<td>{'matches ' + e(p['best_centre']) if p['accept'] else 'not enough on its own' if p['n_gaps'] else 'could not be read'}</td><td><code>{e(p['sha256'])}</code></td></tr>" for i, p in enumerate(r["photos"], 1))
    figs = "".join(f"<div class='fig'><h2>Photo {i}: measured shifts</h2><img src='{p['overlay']}'></div>" for i, p in enumerate(r["photos"], 1) if p["overlay"])
    details = ""
    for name, item in (x.get("evidence") or {}).items():
        measured = (f"{item['observed']} of {item['available']} choices readable, "
                    f"{item['contradictions']} contradictory" if name == "wording" else
                    f"{item['observed']} of {item['available']} questions recognised, about {item['minimum']} in order needed" if name == "order" else
                    f"{item.get('n_gaps', 0)} gaps and {item.get('n_lines', 0)} lines")
        p = item.get("p_best")
        details += (f"<p><b>{e("Question order" if name == "order" else name.title())}</b> {'Match' if item['accept'] else 'Inconclusive'}"
                    f" · {e(measured)} · adjusted p = {f'{p:.3g}' if p is not None else '-'}"
                    f" · threshold {item['threshold']:.2g}</p>")
        if item.get("matches") is not None and item["matches"] < item["observed"]:
            details += (f"<p>{item['observed'] - item['matches']} choices disagree with the closest pattern. "
                        "Check for transcription errors or mixed copies.</p>")
        if item.get("reason"):
            details += f"<p>{e(item['reason'])}</p>"
        if item.get("review"):
            details += f"<p>Check {e(', '.join('Q' + str(i) for i in item['review']))} against the source.</p>"
        if item.get("mixture"):
            details += f"<p>A combination of {e(item['mixture']['size'])} copies could explain the readings.</p>"
    for i, photo in enumerate(r["photos"], 1):
        if photo.get("recovery") == "motion":
            details += f"<p>Photo {i} used motion correction for an estimated {e(photo['motion_px'])} px blur.</p>"
        elif photo.get("recovery") == "sharpen":
            details += f"<p>Photo {i} used sharpening to improve text alignment.</p>"
    for i, digest in enumerate(r.get("transcript_sha256", []), 1):
        details += f"<p>Transcript {i} SHA-256<br><code>{e(digest)}</code></p>"
    if r.get("content"):
        c = r["content"]
        details += (f"<h2>Questions from this exam</h2><p>{len(c['rows'])} of {e(c['total'])} questions were recognised in the submitted text, including rewritten ones. "
                    "This compares content only. It does not point to a centre, and similar questions appear in other papers.</p>")
        if c["rows"]:
            details += "<table><tr><th>Exam question</th><th>Likeness</th><th>Changed</th></tr>" + "".join(
                f"<tr><td>Q{e(x['question'])}</td><td>{'Very close' if x['score'] >= .75 else 'Close' if x['score'] >= .5 else 'Partly'}</td>"
                f"<td>{e(', '.join(x['changed']) or 'no numbers or negations')}</td></tr>" for x in c["rows"]) + "</table>"
    doc = f"""<html><head><meta charset='utf-8'><title>LeakTrace report {e(r['id'])}</title><style>{CSS}</style></head><body><h1>Leak investigation report</h1>
<table><tr><th>Report</th><td>{e(r['id'])}</td><th>Date</th><td>{e(when)}</td></tr><tr><th>Case</th><td>{e(r['case_id'])}</td><th>Investigator</th><td>{e(r['by'])}</td></tr>
<tr><th>Paper</th><td colspan='3'>{e(r['case_title'])}</td></tr><tr><th>Note</th><td colspan='3'>{e(r['note'] or '-')}</td></tr></table>{v}{details}
{f"<h2>Closest centres</h2><table><tr><th>#</th><th>Centre</th><th>Score (1 = perfect match)</th></tr>{rank}</table>" if rank else ""}
{f"<h2>Photos examined</h2><table><tr><th>#</th><th>File</th><th>Page</th><th>Measured</th><th>Spacing alone</th><th>SHA-256</th></tr>{ph}</table>" if ph else ""}
<h2>How to read this</h2><p>LeakTrace compares measured spacing, wording choices and question order against centre patterns. A case with several of these layers splits the threshold across them. The overall adjusted p-value must be below {e(r['alpha'])} for the whole list,
this limit is fixed by the server. Family-wise p = {f"{x['p_best']:.2e}" if x['p_best'] is not None else '-'}.</p><p><b>Limits.</b> {e(r['disclaimer'])} Accuracy has so far been measured in simulation only. Use this result as a lead to be confirmed by other evidence.</p>
<h2>Reviewed by</h2><table class='sign'><tr><th>Name</th><td></td><th>Signature</th><td></td><th>Date</th><td></td></tr></table>{figs}</body></html>"""
    return HTML(string=doc, url_fetcher=URLFetcher(allowed_protocols=("data",))).write_pdf()      # never loads anything from outside
