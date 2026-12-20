# WikiPortraits Eval

**Paste a list of Wikimedia Commons photos → get a ranked table of which ones work as a Wikipedia portrait,
with the reasons, and a report you can download as a PDF or as data (JSON/CSV).**

WikiPortraits events produce thousands of photographs, and the hard part is not taking or uploading
them — it is choosing. This tool puts every photo in front of **Clef**, Cloudflare's open-weight
**decision model**, served by the Wikimedia Foundation on
[LiftWing](https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing/Large_Language_Models).
Clef writes no prose: it returns a probability for each of seven specific questions about the picture,
and the tool sorts the photos so the strongest candidates are at the top.

**Live:** <https://wikiportraits-eval.toolforge.org> · code:
<https://github.com/fuzheado/wikiportraits-eval> · all model calls are made by the server
(a Toolforge pod on the Wikimedia network), never by your browser.

It does not edit, tag or upload anything. It reads photos and tells you what a model thinks of them,
with the model's exact questions shown to you.

![The composite-by-photo chart above the ranked results: every thumbnail labelled with its rank and
score, then one result card showing the score bars for composite, P(publish), infobox-readiness, face
visibility, whether the face is obstructed, eye contact, pose and quality](docs/screenshot.png)

*A 12-photo run on the sample list. The chart places every photo on one axis; the cards below it
show why each one scored as it did. The same run also exports as Markdown, JSON, CSV and PDF.*

## What you get

- **A ranking**, not a verdict: photos are ordered by a **composite** we compute from the answers
  (face visible, eyes to camera, pose) — with the model's own **P(publish)** and **P(infobox)** shown
  beside it, so you can see all three and disagree with our weighting.
- **The reasoning**: face visibility, eye contact, pose and photographic quality (0–4) — each with its
  probability, so you can see *why* something ranked where it did.
- **A report** in Markdown, JSON, CSV or PDF — downloadable mid-run, and each one shows the photo
  next to its evaluations.
- **Candidate spread** for the run: how many photos are real candidates, how far apart they are, and
  how many sit in the uninformative 0.35–0.65 band.
- **Full transparency**: press **About** to see the exact request sent to the model, every question
  word for word, what each answer type means, and what the tool deliberately does not do.

## What it is not

- Not a notability, licence or consent check.
- Not a replacements for your eyes — it is a prioritisation aid, and the scores are model estimates.
- Not an identifier of people: it never names anyone and nothing about a person is sent.
- Not a wiki editor: nothing is written to any wiki.

## Using it

1. **Paste your list** — one photo per line, in almost any form (see below). The box starts **empty**
   with the accepted formats shown as a grey placeholder, so there is nothing runnable in it by
   accident. Press **Load sample list** to fill it with the 12 real Commons portraits from
   **`default_list.txt`** (replace that file to change what everyone gets), or paste your own list —
   the placeholder disappears as soon as you click into the box.
   **Clicking the title** starts a new session: it asks first, then clears the list and the run on
   screen (your chart view, thumbnail size and row order are kept).
   **Or drop image files in** — drag them onto the box, use **Add image files**, or paste a screenshot.
   They are scored in the same run as the pasted list (a run can mix both), resized to 960 px wide in
   your browser before upload, and held in the server's memory only. See *Images from your own
   computer* below.
2. **Validate files** — the tool resolves each line against Commons and shows you what it understood
   (`Foo.jpg` → `File:Foo.jpg` → 4000×6000, CC BY-SA 4.0). Fix or delete anything flagged. If a
   previous run's results are on screen, you are asked first — starting a new run clears them. Once
   the list resolves, the blue highlight moves off this button and onto **Score them**, so the next
   step is the obvious one; editing the list moves it back. The pill also states the cost —
   *12 of 12 resolved · up to 12 model calls* — and the budget line beside it shows the hour's
   running total. If the list is longer than one run accepts (`MAX_INPUT_ITEMS`, 200), the pill says so
   here and there — *over the 200-per-run limit* — and **Score them** refuses with the same sentence, so
   the limit costs no round trip and no lost results. The number comes from the server
   (`/api/config`), not from a copy in the page. Two remedies then appear beside the pill — **keep the
   first 200** (deterministic, in the order you pasted) and **keep 200 at random** (an unbiased sample,
   written back in pasted order). Both rewrite the box, so the list you can see is the list that runs
   and *Copy share link* carries exactly it, and entries that failed to resolve are kept at the end
   rather than deleted. **A sample is a fair picture of a batch, not the best 200 of it** — nothing has
   been scored yet, so to find the strongest photos, score all of them in parts instead.
   **Click any thumbnail — in the chart or on a card — to open that photo's detail**, which names its
   **rank** (`rank 12 of 40`) and lets you walk the ranking without closing it: **◀ prev** / **next ▶**,
   or the **←** / **→** keys. The step order is the ranking wherever you opened from, the ends stop
   rather than wrap, and a photo that has not been scored says so instead of showing a rank.
3. **Score them** — tick **run fresh** if you want the answers re-computed instead of reusing the
   ones already saved (that is the honest way to judge speed: one model call per photo). The app
   first sends a **tiny text-only pre-flight question** to the endpoint
   and shows its verdict in the progress card ("endpoint check ✓ …"). If the endpoint does not
   answer, the run stops there instead of burning the queue on failing calls. One request per
   photo after that, cached, with live progress. A photo already scored shows instantly and costs
   nothing.
4. **Read the field at a glance** — a chart under the stats plots every photo's composite on one
   axis, thumbnails stacked where they would overlap, each labelled with its rank and score. **It is
   drawn as the run happens**, not only at the end: photos appear the moment they are scored, and the
   caption carries the running count (“9 of 12 scored so far”), so the chart doubles as the progress
   display. Nothing is re-created to do that — a photo that is already plotted *moves* when the axis
   stretches, which is why the change is a slide rather than a flash. Two smaller controls sit under
   it: **view** switches between the default *combined* axis and
   **by pose**, which gives each pose its own labelled stratum on the same scale — that is how you see
   the best and worst photo *within* a pose rather than only across the whole run (rank numbers stay
   global, so #3 means the same photo in both views). **axis** switches between **whole field**
   (0 → the best score) and **candidates**, which fits the axis to the top 12 photos instead. That is
   worth knowing about on a big set: the photos you can actually use are usually the most crowded,
   because everything below them is squeezed into the same stretch of axis. Measured on 100 photos,
   the top 9 spanned 0.052 of composite — 52 px wide and **9 deep** on the whole-field axis, and **one
   row** once fitted. If a stack still goes deeper than 8, the rest is summarised in a `+N` chip rather
   than drawn on top of itself; hovering the chip names the best of the photos it stands for, and every
   one of them still has a card in the ranked list. **scale** is *linear* (even spacing) or
   **top-weighted**, which bends the placement to `x = t²` so the upper range gets most of the width;
   the caption says so, because an unlabelled bent axis misreads the spacing. Note that a *logarithmic*
   axis is the opposite of this and is deliberately not offered — on 0→1 it hands the **lower** half
   74 % of the width, which is the crowding it sounds like it would cure. **thumbnail size** scales the
   chart for a projector or a phone. The PDF export follows the view, the axis and the scale.
   **The PDF export follows this choice** — with *by pose* selected, the
   report's chart is the same labelled strata rather than the combined axis.

   The list is ordered by the composite, best first. **Order: ranked / as pasted** switches to the
   order you typed the lines in — the order they were evaluated — and in that view each row's badge
   is its list position with the composite rank named beside it, so the two numbers stay distinct.
   Neither view changes any score, and switching does not reload a single thumbnail.

   **Click any thumbnail — in the chart or in a result card — to see that photo's determinations
   in place**, without leaving the page: the exact image the model saw, its size, licence and
   cache state, every probability, and links out to the Commons page and the full-resolution file.
   Escape or a click outside closes it.

   The run's own numbers are two one-line strips under the title — **Scores** (including mean quality)
   and **Time & tokens** — and the **candidate spread** panel is a one-line summary you can expand when
   you want the ranges, dead-zone shares and leading file names.
5. **Keep or hand on the result** — download the Markdown/JSON/CSV/PDF report, read the cards on
   screen, or use the two buttons under them: **Copy share link** (one URL that reproduces this run
   from saved answers) and **Copy API link** (a `curl` command that evaluates the same list through
   the HTTP API).

### Forms you can paste

```
Foo.jpg
File:Foo.jpg
[[File:Foo.jpg|thumb|caption]]
commons.wikimedia.org/wiki/File:Foo.jpg
https://commons.wikimedia.org/w/index.php?title=File:Foo.jpg
https://commons.wikimedia.org/wiki/Special:FilePath/Foo.jpg
https://upload.wikimedia.org/wikipedia/commons/0/06/Foo.jpg
https://upload.wikimedia.org/wikipedia/commons/thumb/0/06/Foo.jpg/640px-Foo.jpg
```

Bullets, numbering and quotes are stripped; upper/lower case, underscores and `%20` are tolerated;
duplicates merge. **File names containing commas are safe** — the tool only splits on commas when
another entry clearly follows (`Foo.jpg, Bar.jpg` splits; `…(In die Sonne schauen, Cannes 2025).jpg`
does not). Files hosted on other Wikimedia wikis work too and are labelled with their wiki.

Non-photo media (SVG, PDF, video) also resolve, because Commons renders a raster preview.

Not supported yet: `Category:` listings — paste the file names instead.

### Images from your own computer

You do not have to use Commons files. **Drag image files onto the input box**, use **Add image files**,
or paste a screenshot — they are scored in the same run as any pasted list, and appear in the same
chart, cards, detail popup and reports. A run can mix both.

Because the model only ever sees 640 px wide (the vision encoder normalises whatever you send), **your
browser resizes each file to 960 px wide before uploading** — the same size the Commons thumbnails are
fetched at, so a local photo and a Commons photo stay directly comparable. A 5000-pixel photo therefore
costs a few hundred kilobytes to upload, and the resize re-encodes the image, **dropping the camera's
EXIF metadata (including GPS) before it leaves your machine**. Rotation is applied first, so a portrait
photo is not judged sideways.

Two things worth knowing:

- **Your image is not stored.** It is held in the server's memory only — never written to disk, never
  in a cache on disk, gone the moment the service restarts — and no answer for it is cached either.
  Nothing lists what has been uploaded, and uploads are dropped after a few hours idle or when the
  in-memory store fills up (≈64 MB, and uploads are capped by `local.max_upload_bytes` — smaller than
  the request-body ceiling). Only this server and the model endpoint ever see the image.
- **Identity is the content, not the name.** The upload is keyed by the sha256 of its bytes, so adding
  the same file twice is *one* image, while two different photos both called `IMG_0001.jpg` stay two.
  The filename is only a label — and **an uploaded image cannot travel in a share link or an API
  command**, because it exists only in the session that uploaded it. Both buttons say so and export a
  report instead.

JPEG, PNG, GIF and WebP are accepted. A HEIC straight from an iPhone works only in a browser that can
decode it (Safari can; Chrome and Firefox cannot) — where it cannot, the file is refused with that
explanation rather than guessed at; converting to JPEG always works.

### Linking to a list you already have

A list can also arrive in the URL, which is handy for a workshop, an event page, or a report that
links straight into the tool:

```
https://wikiportraits-eval.toolforge.org/?list=File:A.jpg%0AFile:B.jpg
https://wikiportraits-eval.toolforge.org/?list=File:A.jpg%0AFile:B.jpg&check=1
https://wikiportraits-eval.toolforge.org/?list=File:A.jpg%0AFile:B.jpg&run=1&view=pose
```

- **`?list=`** fills the box. Entries are separated by `%0A` (a newline) — **deliberately the only
  separator**: a comma occurs in real Commons file names and `|` occurs in the wikitext form above, so
  those characters must never be treated as delimiters here.
- **`&check=1`** additionally presses **Validate files**, so the link lands showing "12 of 12 resolved"
  and an armed Score button.
- **`&run=1`** replays the run from **saved answers only** — the same list, so the chart appears at
  once for whoever opens it, and **no model call is ever made**. Anything this server has not scored
  is left in the list marked *"not scored yet — press Score them"*, with Score them armed and blue, so
  spending remains a deliberate act by the person looking at it.
- **`&view=pose`** (or `view=combined`) reproduces the chart view, so a link can point at the strata
  rather than the single axis.
- **`GET /api/eval?list=…`** is the readable twin of a share link: it returns the same ranked JSON
  with **no model calls at all** (anything unscored comes back marked `uncached`), which is what
  makes it safe to put in a link. `POST /api/eval` is the one that scores, and it is a POST for
  exactly that reason.
- **`Copy API link`** writes the same run as a ready-to-paste `curl` command against `POST`
  `/api/eval`, which returns the ranked JSON in one blocking call. It is deliberately a *command
  you run* rather than a URL that runs on `GET`: a `GET` with a spending side effect fires from link
  previews, crawlers and refreshes. Over 25 files it emits one command per 25 (the server's
  `EVAL_MAX`) and says why.
- **The simplest way to get a shareable link is the app's own `Copy share link` button**, which appears under the
  results after a run and builds exactly this URL for the run you are looking at.
- Build links with `encodeURIComponent` in your language (`encodeURIComponent('File:A.jpg\nFile:B.jpg')`).
  Percent-encode a literal `+` as `%2B`, or it will arrive as a space.
- **A link can never spend.** `&check=1` and `&run=1` are bounded to *reading* — Commons lookups
  (cached, and one batched call per wiki) and saved answers. Scoring, one model call per photo, always
  takes a click from a person looking at the page.
- The parameters are dropped from the address bar as soon as they are read, so a reload or a copied
  link cannot replay them.
- Caps: links longer than ~4,000 characters are refused, and the input check is never run
automatically for more than 50 entries. The server keeps its own limits regardless of the URL.

## HTTP API

Everything the page does is also available programmatically (also documented in the **About**
panel, generated live from the code):

```bash
POST /api/parse  '{"text": "Foo.jpg\nBar.jpg"}'              # resolve + metadata, no scoring
POST /api/eval   '{"files": ["File:A.jpg", "File:B.jpg"]}'   # blocked; final ranked results (≤ EVAL_MAX)
POST /api/run    '{"text": …}'                               # async; poll GET /api/job/<id>
                 # add "no_cache": true to re-score every photo instead of reusing saved answers
                 # add "cached_only": true to replay from saved answers and never call the model
                 # add "local": ["<upload id>", …] to score uploaded images alongside the list
POST /api/upload?name=Foo.jpg                                 # the request BODY is the image → {id, w, h, …}
                 # JPEG/PNG/GIF/WebP, held in memory only. The cap is published as
                 # `local.max_upload_bytes` in /api/config — it is the smaller of MAX_UPLOAD_BYTES and
                 # the MAX_BODY_BYTES request ceiling, and the page stays under it by resizing first
GET  /api/upload/<id>                                         # the image back out (private, no-store)
GET  /api/default-list                                        # the sample list (default_list.txt)
GET  /api/config                                              # model, pacing, caps, schema hash, cache stats
                 # the run cap (`max_input_items`) and the upload limits (`local`) are published here
GET  /api/job/<id>/report.{md,json,csv,pdf}                   # reports for a finished job
                 # report.pdf?view=pose exports the by-pose chart rather than the combined one
```

`/api/eval` returns `results[]` (composite, P(publish), per-question probabilities, pose, quality,
licence, Commons link), the run's `spread` and `stats`, and links to the four reports.

## What the numbers mean

Seven questions are asked in one pass; the model generates no text, it returns probabilities. Three
headline numbers come out of them, and they are not the same kind of thing:

- **composite** — *our* arithmetic, not the model's: `min(face_visible, eyes_to_camera) × pose
  weight × unobstructed` (head-and-shoulders 1.0, three-quarter 0.9, full body 0.6, candid 0.5,
  group 0.25; **unobstructed** scales by 0.5–1.0). **This
  is the ranking key**, and every ingredient is shown on the card so you can disagree with the
  weighting. It exists because questions about something *visible in the frame* separate photos well
  while editorial ones collapse toward the middle (measured on 57 photos: face_visible spread 0.372,
  eyes_to_camera 0.350, infobox_ready 0.229, quality 0.145).
- **P(publish)** — the model's own two-option answer to *"an editor needs one photograph of this
  person"*: it chooses **publish** ("this photograph is the one to use") or **pass**. Chosen because
  it spreads without piling up at the ceiling.
- **P(infobox)** — the model's own yes/no on the original wording. Kept for continuity, shown, but no
  longer what the list is ranked by.

Also per photo: **face visible**, **eyes → camera**, **pose**, and **quality** (0–4: 0 unusable,
1 poor, 2 acceptable, 3 good, 4 excellent — that wording is the *entire* definition, and the model
sees a 640 px-wide thumbnail, so treat quality as a comparison between photos, not a technical grade).

The run finishes with **candidate spread**: how many photos clear the candidate floor (0.25), the gap
between the best and worst candidate, the median gap between neighbours, and how many answers sit in
the uninformative 0.35–0.65 band — reported for all three headline numbers. It replaces standard
deviation, which rises whenever answers pile up at either end, including at the ceiling.

A caution worth repeating: **"≥ 0.5" is a counting convenience, not a validated cut-off.** In our
samples nothing scored above ~0.71, so trust the ranking (what is best among these?) more than any
absolute threshold. Calibrating a real threshold needs human-labelled photos — it is on the roadmap.

**On the clustering question (2026-10-13):** we tested five rewrites of the infobox question on the
same photos. Every rewrite emptied the middle band but did it by pushing all the real portraits up to
0.81–0.96, which makes it *harder* to choose between good photos — the spread among candidates fell
from 0.486 to as little as 0.021. So the current wording stays, and the finding is recorded rather
than the wording changed. Practical takeaway for now: read the order, not the decimal — and if the
numbers all look similar, that is a presentation problem we will fix with a rank and percentile rather
than a new prompt. Full write-up and raw answers: `research/wording-experiment-2026-10-13.md`.

## When the model is slow

The app measures every call and labels the run against a baseline measured on the machine it runs
on:

- **normal** — calls match the warm baseline (~0.5 s when the model is healthy)
- **elevated** — 1.5–4× (usually a cold start or a queued request)
- **service-side** — over 4× the baseline with no errors: the endpoint itself is slow. Each row
  shows a live `waiting for the model — 18.4s` counter so a slow run looks slow for the right
  reason.

On 2026-10-13 the endpoint ran at ~28.6 s per call — 53× the baseline — for both text-only and
image requests, with no rate-limit errors. The tool reports that as `service-side` rather than
hiding it. The platform is officially experimental and has no availability SLA.

The model itself is new and still being adjusted: `llm-clef-flash` is Cloudflare's Clef, deployed on
LiftWing under [Phabricator **T440223**](https://phabricator.wikimedia.org/T440223) — still
`Open, Needs Triage`, with a stated target of **under one second per image**. That is why the same
tool measured 28.6 s/call on 2026-10-13 and 0.42 s/call on 2026-10-14: the slow runs are the service
missing its own target, not this app misbehaving. The ticket is also the place to look for the
endpoint's known failure modes, including the `EngineCore` outage the tool reports as a failed
pre-flight check.

## Privacy and data flow

- The browser only talks to this app. Commons lookups, thumbnail downloads and the model call are
  made **by the server**, so the IP the endpoint sees is the host running the tool.
- The one exception: the thumbnails shown in the results list are loaded by your browser from
  `thumb.wikimedia.org`.
- Sent to the model: the image bytes and a fixed, published context sentence. **Not sent**: file
  names, page text, user names, or anything about who is in the photo.
- Results are cached locally; job state lives in memory. No accounts, no analytics, no third parties.
- **Images you upload are the exception, deliberately.** An image added from your computer is held in
  the server's **memory only** — never written under `cache/`, never on disk, never on the NFS mount
  the cache may later move to, and gone when the service restarts (every deploy restarts it). No
  answer for it is cached either, so it cannot be re-scored by anyone later. It is served back to your
  browser with `Cache-Control: private, no-store`, there is no endpoint that lists what has been
  uploaded, and nothing about it travels in a share link. Its EXIF block — GPS, timestamps, camera
  serial — is dropped by the browser's re-encode **before** the upload, so it never arrives here at
  all. Uploads are evicted past ≈64 MB or after a few idle hours; the caps are published in
  `/api/config` under `local`.
- **What is logged:** the app writes one line per request — method, path, status — with **no query
  string, no IP address and no User-Agent**, and a per-run log (in memory, shown in *Run log*) with
  resolution counts, per-photo scores and any error body. Toolforge's own platform log does record
  IP and User-Agent; that is the platform's log, and this app neither reads nor publishes it. If
  usage is ever measured, it is as **counters** (photos scored, cache hits, failures) rather than
  richer logs.

## Running it yourself

Nothing to install — Python 3.9+ standard library only (the PDF writer included).

```bash
python3 app.py                 # http://127.0.0.1:8765
PORT=8080 python3 app.py       # honour a supplied port (Toolforge does this)
```

Optional settings: `CLEF_MODEL` (`llm-clef-flash` — the default decision model; `llm-clef-omni` is the
second one, served on its own structured-decisions endpoint, so switching is this variable alone.
`llm-clef-omni` is a 65,536-token model whose answers are **not bit-stable** — identical requests
returned P(publish) 0.7341 / 0.6775 / 0.6697 on 2026-12-20 — so it is for comparison, not a drop-in
replacement; `docs/HANDOFF.md` §4 has the numbers), `THUMB_WIDTH` (960 — must be a step of Commons' `$wgThumbnailSteps` ladder, since
Commons quantises the request upward; 640 is not a step, so a 640 request downloads the 960 asset and
reports 960 as its width), `SPACING` (0.9 s between call *starts*, global across
`INFLIGHT` streams), `INFLIGHT` (**2** — at most two concurrent model calls within a run; call *starts* stay `SPACING` apart globally, so the second worker only overlaps a call that outlasts `SPACING`. It is therefore inert at healthy speeds and worth ~1.8× once the endpoint degrades. `INFLIGHT=1` restores strict serial; 4 streams is measurably worse — `docs/HANDOFF.md` §7.1), `HOURLY_BUDGET` (100 — the app's *own* courtesy cap, not the platform's: see **Be a good citizen**),
`MAX_PARALLEL_JOBS` (2), `MAX_INPUT_ITEMS` (200 images per run — *Validate files* states it from
`/api/config`, so a longer list is refused at Validate rather than at the first click of *Score them*),
`PARSE_MAX` (1000 per parse), `MAX_BODY_BYTES` (1048576 — the request-body ceiling both backends
check *before* reading a byte, and publish in `/api/config`; 1 MiB is ~10× the largest body this app
legitimately receives, and without it a 32 MiB POST is simply buffered — `docs/HANDOFF.md` §4),
`BODY_READ_TIMEOUT` (30 s — how long a request body may take to arrive; a client that declares
10 MiB and sends 1 KiB gets a 408 instead of holding a worker),
`MAX_UPLOAD_BYTES` (1048576 — the per-image cap for `POST /api/upload`; the *effective* limit is
`min` of this and `MAX_BODY_BYTES`, because the backends refuse an over-ceiling body before the route is
reached, and that effective number is what `/api/config` publishes as `local.max_upload_bytes`),
`MAX_LOCAL_BYTES` (67108864 — how much uploaded-image memory the in-memory store may use before it
evicts the least recently used; `MAX_LOCAL_ITEMS` 400 bounds the count and `LOCAL_TTL_S` 21600 drops
anything idle for six hours),
`EVAL_MAX` (25, the per-call cap for `POST /api/eval`), `MAX_THUMB_BYTES` (20 MB per fetched
thumbnail), `MAX_SEND_PIXELS` (40 MP per sent image), `MAX_JOBS_KEPT` (100 finished jobs kept),
`PROBE_TTL` (600 s, how long a pre-flight verdict is reused), `CACHE_DIR` (`./cache`),
`BASELINE_WARM_S` (0.54), `UPSTREAM_MAX_ATTEMPTS` (3 — attempts per photo before it is reported as
failed; only reached on a transient gateway 5xx), `UPSTREAM_RETRY_BACKOFF` (2 s, doubling) /
`UPSTREAM_RETRY_BACKOFF_MAX` (8 s), `UPSTREAM_ABORT_AFTER` (5 — consecutive photos failing on a
connection-level error stop the run, so an outage cannot be multiplied across the queue; `0` disables),
`WIKIMEDIA_USER_AGENT` (please set your own contact URL if you deploy
this).

### Deploying to Toolforge

Build Service (no pip install needed — `Procfile` is already `web: python3 app.py`):

```bash
ssh <user>@login.toolforge.org
become <tool>
toolforge build start https://github.com/Fuzheado/wikiportraits-eval
toolforge webservice buildservice start --mount=none -m 512Mi
curl https://wikiportraits-eval.toolforge.org/api/health
```

Traditional uWSGI backend: copy `core.py`, `wiclient.py`, `reports.py`, `pdfmin.py`, `static/` and
`wsgi.py` (as `app.py`) into `$HOME/www/python/src/` and start the webservice.

Running from Toolforge/Cloud VPS lifts the quota entirely: LiftWing classifies WMCS egress as a
**known network** (`x-trusted-request: A`), which is *effectively unlimited* rather than the shared
100 requests/hour anonymous budget. No API key or configuration is needed — it follows from where the
code runs, not from how it authenticates.

## Be a good citizen

Which limit applies depends entirely on **where the app runs**, and the two cases are not close
([Rate Limits & Access](https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing/Large_Language_Models#Rate_Limits_&_Access)):

| the app runs on… | tier | practical limit |
|---|---|---|
| **Toolforge / Cloud VPS** (the deployment) | known network, `x-trusted-request: A` | **effectively unlimited** |
| **a laptop**, or anywhere else (local dev) | public / anonymous | **100 requests/hour**, shared per client across *all* `llm-*` models |

So the 100 calls/hour cap in this app is **self-imposed**, not imposed: on the deployment no external
quota requires it. It stays because being a good neighbour to a brand-new service (§13 of
`docs/HANDOFF.md`) matters more than speed here, and because a public tool with no login should not be
usable as a load generator pointed at the endpoint. Either way the app keeps call *starts* a fixed gap
apart, stops when the server says 429, is bounded to `UPSTREAM_MAX_ATTEMPTS` attempts on a transient
gateway error and stops the run outright after `UPSTREAM_ABORT_AFTER` consecutive ones, and caches
every answer by `(wiki, pageid, sha1, schema, width)` — re-scoring a photo you have already scored
costs nothing, and re-uploading a file invalidates its cache entry automatically.

## Reports

Markdown, JSON, CSV and PDF — downloadable while a run is still going (they cover whatever has
finished so far), and every one of them **shows the photo next to its evaluations**:

- **Markdown** — the ranked table, then one section per photo with the thumbnail inline above its
  determinations.
- **PDF** — the same, with each photo embedded as a real image (JPEG passthrough, PNG decoded) in a
  card beside its numbers, **plus the composite-distribution chart**: every photo's thumbnail plotted
  on a 0 → best-score axis, stacked when they would overlap — the same picture the web UI shows,
  **and the same view you were looking at**: with the chart switched to *by pose*, the exported
  chart is the labelled pose strata instead. Self-contained: no external assets, so it looks the
  same wherever it is opened.
- **JSON** — everything, including the raw answers, the composite, the served thumbnail width
  (`served_w`) and the run's spread.
- **CSV** — one row per photo with `composite` and `P_publish` columns, for spreadsheets.

A photo that cannot be embedded is listed at the end of the PDF rather than silently dropped.

## Tests

```bash
python3 tests/suites.py      # THE inventory: runs everything runnable, and fails if a suite in
                             # tests/ is classified nowhere (so a new test cannot be forgotten)
python3 tests/suites.py --list    # what runs, what is skipped and why
bash tests/run_all_tests.sh  # that inventory + the one live test it cannot run (needs a server)

# what the inventory covers, for reference — no need to call these by hand:
python3 tests/test_forms.py        # input formats (offline)
python3 tests/test_commas.py       # file names containing commas (offline)
python3 tests/test_wsgi.py         # Toolforge uWSGI entry point + the run cap at its boundary (offline)
python3 tests/test_pipeline.py     # download/scoring overlap, state machine, the whole retry policy
                                   # (5xx backoff, 429, the breaker, the failing pre-flight) (offline)
python3 tests/test_reports.py      # composite, P(publish), spread, thumbnails in MD/PDF (offline)
python3 tests/test_thumb_width.py  # served width, ladder steps, cache keying (offline)
python3 tests/test_default_list.py # the starter list + the "run fresh" flag (offline)
python3 tests/test_default_list.py --live      # live: 1 batched Commons call, 0 model calls
python3 tests/test_privacy.py      # the request log: no query, no IP, no UA (offline)
python3 tests/test_local.py        # uploaded images: content identity, the caps, the per-run cap
                                   # counting them, and — by contrast with a Commons run — that a
                                   # person's own file never reaches the cache or cache/thumbs/ (offline)
python3 tests/check_js.py          # the inline script parses + cross-language constants agree (offline)
python3 tests/check_compat.py      # no syntax newer than the advertised Python 3.9 floor (offline)
python3 tests/check_docs.py tests/check_memo_refs.py  # docs exist and cite real files (offline)
python3 tools/probe_inflight_pacing.py         # offline, 0 API calls: proves when INFLIGHT>1 does anything
.venv-pdf/bin/python tests/check_pdf.py        # the PDF's TEXT matches the live schema (venv: pypdf+pillow)
.venv-pdf/bin/python tests/test_pdf_images.py  # renders the PDF back to PNG (venv: pypdfium2+pillow)
node tests/test_render_dom.js      # the results list, ranking and spread in a DOM (needs `cd tests && npm install`)
python3 tests/test_ui_contract.py [URL]        # live: UI wiring, payload fields, About content
WANT=4 python3 tools/live_pipeline_check.py [URL]   # live: pipeline, states, latency on fresh files
python3 tools/verify_reports_live.py [URL]     # live: 3 photos end to end, all four reports inspected
python3 tools/probe_concurrency.py --n 12 --streams 2              # live: the endpoint's capacity for 2
                                                             # streams (per-call latency, throughput)
./tools/run_in_pod.sh tools/probe_concurrency.py --n 12 --streams 2      # …the same, from the production origin
```

**Measure LiftWing from the right origin.** The endpoint classifies by **source network**: a home
connection is the shared 100 req/hour anonymous tier, while Toolforge/WMCS is the effectively
unlimited *known network* tier the deployment runs in — so a laptop measurement is a different
regime. `python3 tools/wmcs_tunnel.py --check` proves the change (the CDN's own `x-client-ip` response
header moves), and `tools/run_via_toolforge.py` routes any probe through the bastion; alternatively
`./tools/run_in_pod.sh <script> [args]` runs one **inside the deployed pod**, which is the true production
origin. Note what the tunnel does and does not buy you: it changes *which client class you are*
(that is the point), and its latency overhead measured **≤ ~0.1 s** — inside the direct path's own
run-to-run spread — so use it freely. For a latency-faithful number, run the script in the pod
instead (0.327 s there vs 0.47–0.61 s from home). Numbers and method:
`research/concurrency-2026-10-14.md`.

**Two checks run automatically.** What runs where is decided in one place, `tests/suites.py`, which
both call: it classifies every suite as offline / needs-a-test-dep / DOM / live, **refuses to let a
suite exist unclassified** (adding a test means choosing where it runs), and skips a suite that needs a
missing test-only dependency *loudly*, so a missing dependency cannot quietly un-cover something. With
`git config core.hooksPath .githooks` (once per clone), a pre-commit hook runs that inventory on every
commit — and verifies the starter list against Commons **only when `default_list.txt` is staged**,
because a network check should never block an unrelated commit on Wikimedia being up. `SKIP_LIVE=1` and
`SKIP_HOOKS=1` override it. CI (`.github/workflows/checks.yml`) runs four lanes over the same file: the
inventory on Python 3.9 **and** 3.12, the DOM test, a PDF lane with the test-only PDF dependencies (so
the PDF's own text is checked against the live schema on every push), and the Commons check on demand.
**No lane ever scores a photo** — that spends the hour's quota and calls a service that is still new
(see `docs/HANDOFF.md` §13). Running everything by hand: `python3 tests/suites.py`.

## Project documents

- **`default_list.txt`** — the example list behind the **Load sample list** button (12 real Commons
  portraits, one `File:` title per line). **Replace this file** to change the default for everyone: it
  is read at request time, so it needs no code change. It is never pre-loaded into the box — the page
  starts empty and the list arrives only when someone asks for it. No comment lines in it — a `#` is
  part of a Commons filename, and the parser would treat your comment as a photo name.
- **`docs/PRD.md`** — what this is for, requirements, architecture, decisions (including rejected
  alternatives and what would reopen them), risks, roadmap.
- **`docs/HANDOFF.md`** — for whoever maintains or extends this next: invariants, traps, measured
  numbers, and the queue of improvements.
- **`MEMO-*.md`** — a finished investigation with options and a recommendation, written for a
  specific reader: `docs/MEMO-url-parameters-2026-10-14.md` (the `?list=` design, including what was
  deliberately refused), `docs/MEMO-toolforge-skills-2026-10-14.md` (corrections for the Toolforge
  skill docs upstream) and `docs/MEMO-t440223-503-note-draft-2026-10-14.md` (a ready-to-paste comment for
  the ML team about the transient 503 rate — hand over, do not post). **Where an idea goes:** a
  feature belongs in `docs/PRD.md` (requirements §5,
  roadmap §13, decisions §9), the next thing to do in `docs/HANDOFF.md` §7.
- **`research/`** — the question-design pilot (2026-10-13): write-up, raw answers, chart, plus a dated
  copy of the Wikitech rate-limit and benchmark sections. Read this before changing any question
  wording. It also holds the concurrency study (`concurrency-2026-10-14.md` and its raw logs), which
  is what set `INFLIGHT`, and which records both the origin measurements and a harness bug that
  faked a tunnel latency penalty until it was caught.

Model: `clef-flash` 9.41 B (Apache-2.0, Cloudflare), served by the Wikimedia Foundation on
[LiftWing](https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing/Large_Language_Models) —
deployed under [Phabricator T440223](https://phabricator.wikimedia.org/T440223), a new service whose
stated target is under a second per image.
Photographs remain under their own Commons licences. App code MIT.
