# LeakTrace in plain words | Upgrades and teacher demo

Everything here runs on one Windows laptop. No internet, paid service or
cloud upload is used. All papers are mock papers we wrote.

## What each upgrade does

1. **Invisible spacing marks (original project).** Every exam centre gets
   a copy whose word gaps are shifted by tiny amounts in a secret pattern.
   A photo of a leaked page is measured and matched to the centre.
2. **Accounts, audit and image-only PDFs (GitHub main).** Users sign in with
   roles. Every action is logged. Issued PDFs are pictures, so nobody can
   copy the text out and retype it cleanly.
3. **Wording marks.** Some questions get a second, equally hard wording,
   such as "Name" versus "List". Each centre gets a different mix. This
   survives retyping, when the spacing is lost.
4. **Automatic wording with teacher approval.** The app suggests safe
   rewordings in English and Hindi. It refuses changes that alter numbers,
   marks, negatives or the task. A teacher reviews every change first.
5. **Two choices per question.** One question can carry two independent
   changes, which gives more evidence per page.
6. **Typed or OCR text, several photos, several fragments.** A leak shared
   as text, screenshots or partial crops can be combined into one trace.
7. **Blurry photo recovery.** The app estimates camera shake and sharpens
   the photo before reading it.
8. **Mixed-copy safety.** If someone combines pages from different centres,
   the app now refuses to name a single centre instead of guessing. Even
   one question that disagrees triggers a "please review" result. In the
   E14 simulation, false single-centre answers fell from 38 to 10 in 100
   sparse mixes, and all 10 left were swaps with identical wording.
9. **Copy check.** A proposed match is re-rendered from the private archive
   and compared, so a chance match with a wrong key is blocked.
10. **Handwriting reader (new).** A photo of a handwritten copy is read
    locally with free PP-OCRv5 models. You check and correct the text
    before it is used. This works for the teacher demo and for real
    prepared cases (Trace a leak, then "Handwritten copy"). Several pages
    can be uploaded at once.
11. **Teacher demo (new).** Ten anonymous one-page quizzes, one per centre.
    The app draws one at random and hides which. The teacher handwrites
    it, photographs it, and the app names the centre. Then the teacher
    reveals the hidden draw to compare.
12. **Desktop window (new).** `start-desktop.bat` opens LeakTrace as its own
    Windows app. The first launch shows a "Create the first account" form.
    The engine runs privately and stops when the window closes. The browser
    version (`start-leaktrace.bat`) still works with the same accounts.

13. **Any paper format (new).** Prepare copies accepts a PDF, a Word file,
    a scan or a photo of the question paper as well as text. The app turns
    it into an editable draft (title, instructions, questions) and you
    must tick "I checked" before copies are made. Scans and photos are read
    by OCR, so compare numbers and marks carefully.
14. **Stronger handwriting reader (new, optional).** Microsoft's free TrOCR
    model reads about 57% of words on real handwriting photos instead of
    35%. It takes up to 20 seconds a page.

Honest limits: a match points to the centre whose copy leaked. It cannot
say which person at that centre leaked it. A full rewrite of every
question removes the evidence.

Handwriting reader on real handwriting (E16, 172 real photos): the
optional TrOCR reader gets about 59% of words right (the bundled reader
about 41%), but on about 1 page in 10 it invents extra lines, so delete
anything that is not on the page. In the demo, plan for the teacher to fix many words, or retype
the questions, before tracing. No reader ever named a wrong centre from bad
OCR; the app said Inconclusive.

## Teacher demo script (about 5 minutes)

Before class: double-click `start-desktop.bat` (or `start-leaktrace.bat`
and open http://localhost:8000). Sign in. Optionally print the ten PDFs
from **Teacher demo → Download all 10 PDFs**.

1. Open **Teacher demo** and click **Draw a random paper**. Explain that
   the app picked one of ten centres and is hiding which one.
2. Show the ten questions. Point out that all ten centres have the same
   quiz. Only small instruction words like Name/List and give/state differ.
3. Ask a teacher to copy the ten questions by hand on plain paper, in dark
   ink, keeping the instruction words exactly.
4. Photograph the page with a phone, send it to the laptop and upload it
   under **Handwritten page**. The text appears for checking.
5. Read the transcript against the page with the teacher and correct it.
   With real handwriting expect to fix most words, or simply type the ten
   questions as written. Then click **Trace transcript**.
6. The app names a centre, for example "Centre 04", and shows how many
   of the 20 choices it could read (15 are needed).
7. Click **Reveal drawn centre**. It shows "Match" if the handwriting
   came from the drawn paper.

Extra points to show:

- **Paper draw.** Hand a teacher one of the printed PDFs without telling
  you which. The app still finds it. The answer follows the page, not the
  digital draw.
- **Mixing copies.** Copy five questions from one printed PDF and five from
  another. The app answers "Inconclusive" instead of blaming one centre.
- **Too little text.** Delete most of the transcript and trace again. The
  app refuses to decide.
- **A real case.** In **Prepare copies** make copies of the English mock
  paper, then in **Trace a leak** pick "Handwritten copy" and upload photos
  of a handwritten copy.

## How it was checked

The automated browser test (`scripts/smoke_web.py`) signs in, makes marked
copies, traces a photo, a short text, a three-page handwritten-mode copy
(West, 32 of 32 choices), a synthetic handwriting photo of a drawn quiz,
a corrected transcript, a reveal, a reset and an unrelated printed copy.
The desktop self-test fills in the first-account form, draws a quiz,
blocks a second setup and signs out. See [CLASSROOM.md](CLASSROOM.md).
