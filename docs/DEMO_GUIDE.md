# LeakTrace in plain words | Upgrades and demo

> **18 December 2026 · Teacher demo tab removed** from the web and desktop app at the
> owner's request. The classroom exercise and its /api/classroom routes stay in the
> backend (tests and the E15–E18 handwriting experiments use them).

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
    before it is used. This works for prepared cases (Trace a leak, then "Handwritten copy"). Several pages
    can be uploaded at once.
11. **Teacher demo (removed 18 December).** The tab that drew one of ten
    quizzes at random is no longer in the app.
12. **Desktop window (new).** `start-desktop.bat` opens LeakTrace as its own
    Windows app. On a fresh install sign in as **admin / 1234** (created
    automatically when no account exists; both roles).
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
15. **Best-quality handwriting reader (new, optional).** After uploading a
    handwritten page press **Best-quality read**. Qwen3.5 4B read 93% of words
    on 19 real photos and takes 1 to 2 minutes a page. It can swap in a
    believable wrong word ("buildings" became "bridges"), so compare every
    line with the photo. Start it before you talk, not while people wait.

Honest limits: a match points to the centre whose copy leaked. It cannot
say which person at that centre leaked it. A full rewrite of every
question removes the wording evidence; question order can still remain.

Handwriting reader on real handwriting (E16, 172 real photos): the
optional TrOCR reader gets about 59% of words right (the bundled reader
about 41%), but on about 1 page in 10 it invents extra lines, so delete
anything that is not on the page. In the demo, plan for the teacher to fix many words, or retype
the questions, before tracing. No reader ever named a wrong centre from bad
OCR; the app said Inconclusive.

## Demo script (about 5 minutes)

Before class: double-click `start-desktop.bat` (or `start-leaktrace.bat`
and open http://localhost:8000). Sign in.

1. In **Prepare copies** make marked copies of the English mock paper.
2. In **Trace a leak** pick "Handwritten copy" and upload photos of a
   handwritten copy of one centre's paper. Check and correct the text.
3. Click **Analyse**. The app names the centre, or says Inconclusive.
4. Rewrite the questions in your own words, keep their order, paste them under **Transcribed text** and analyse.
   The app shows which questions match and can still name the centre from their order.
5. Show **Too little text**: delete most of the transcript and analyse
   again. The app refuses to decide.

## How it was checked

The automated browser test (`scripts/smoke_web.py`) signs in, makes marked
copies, traces a photo, a short text, a three-page handwritten-mode copy
(West, 32 of 32 choices), and checks a PDF paper draft. The desktop self-test signs in as
the default admin, opens Past results, blocks a second setup and signs out. See [CLASSROOM.md](CLASSROOM.md).
