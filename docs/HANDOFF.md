# HANDOFF — WikiPortraits Eval

For the next developer or agent working on this. Everything here is either measured in this repo or
attributable to the sources named at the end. Read **docs/PRD.md** for *why* the product is shaped this
way; this file is *what will bite you* and *what to do next*.

App version 0.22.0 · stdlib Python only · last full test pass 2026-12-20 (3.13 locally, 15 suites,
0 failed; CI re-runs 3.9 and 3.12 on the PR)

---

## 1. Where things are

| Path | What it is |
|---|---|
| `core.py` | routing (shared by both backends), job store, worker + prefetch thread, latency verdict, About payload |
| `wiclient.py` | input parsing → `File:` titles, per-wiki Commons API resolution, thumbnail fetch, model call, budget/pacing |
| `localstore.py` | **uploaded images, held in memory and nowhere else.** Content-addressed by sha256 (never by filename), bounded by `MAX_UPLOAD_BYTES` / `MAX_LOCAL_BYTES` / `MAX_LOCAL_ITEMS` with LRU eviction and an idle TTL, and pinned for the duration of a run so eviction cannot take an image out from under a job. It does not import `os.path`-style filesystem writes at all: the whole point is that a person's own file has no life beyond the process that received it. Used by `core.py` (routes, the run) and `reports.py` (embedding). See the *Local images* note at the end of this table. |
| `reports.py`, `pdfmin.py` | Markdown/JSON/CSV/PDF output; `pdfmin.py` is a dependency-free PDF writer |
| `static/index.html` | the whole UI: incremental list rendering (invariant 3), the composite chart with its view / axis / scale controls, the detail popup (rank, prev/next, arrow keys), the prune controls for an over-cap list, the upload tray (drag-and-drop, file picker and clipboard, with the browser doing the resize), per-row clock, latency panel, About modal |
| | *Deep links:* `?list=` (newline-separated paste text, `%0A`) prefills; `&check=1` also presses Validate files, capped at 50 entries; `&run=1` starts a **cache-only replay** (never spends); `&view=pose\|combined` reproduces the chart view. The read-only API twin is `GET /api/eval?list=…`, which returns the same ranked JSON with **no model calls at all** (unscored photos come back as `uncached`); `POST /api/eval` is the one that scores. A GET that scores is refused on purpose — it would fire from link previews, crawlers and refreshes. The UI's **Copy share link** builds exactly this URL from a finished run. Over ~4,000 chars is refused. Never starts a run; params are stripped via `replaceState` so a reload cannot replay them. Caps are client-side only because the server caps independently (`PARSE_MAX`, `MAX_INPUT_ITEMS`) and never sees the query string. |
| | *Section 2 is deliberately compact* (a 2026-10-14 report: "section 2 reads very busy and is overwhelming"). The run stats are **two one-line strips** — `Scores` (with `mean quality` folded in) and `Time & tokens` — not a grid of big boxes; **candidate spread is a collapsed `<details>`** whose one-liner still carries the candidate counts. Do not reintroduce the box grid or a 22px heading here; `test_render_dom.js` asserts two strips, no `statgroup`, and a closed `<details>`. |
| | *Chart views:* `chartMode` is `combined` (default) or `pose`; `setChartMode()` persists it in localStorage and re-renders. By-pose gives every pose its own labelled band on a shared x axis with vertical gridlines, so photos can be compared *within* a pose; rank badges stay global so a photo keeps its number in both views. Tests assert 5 strata (empty ones included, as thin labelled lines), that gridlines appear only in pose mode, and that the default has neither. **The PDF export follows the same setting:** the UI appends `?view=pose` to the report URL, `route()` takes a `query` argument (both backends pass it; `path` stays query-free so deep links still route), `_report()` reads it into `meta[chart_view]`, and `reports.build_pdf(..., chart_view=)` draws the strata. Only the PDF takes the parameter; the other three formats ignore it. **The chart is drawn LIVE** (added 2026-10-14): `renderChart` used to `return` early unless `job.status` was `done` or `error`, so the chart area stayed empty until the run finished. It now plots whatever has landed and puts the running count in its caption (`axis 0 → 0.9 (best photo 0.75) · 9 of 12 scored so far`), which is what makes it double as the progress display — the rest of the page (stats strips, ranked cards, candidate spread) was already incremental, so the chart was the last thing that waited. **Because it now redraws on every poll, its thumbnails are created once into a keyed `Map` and patched in place** — the same rule as invariant 3, and the reason it is a slide rather than a flash. The axis is monotonic by construction (its input is the best composite *so far*, which results can only increase), so no thumbnail ever moves backwards; what it does is step in 0.1 jumps, which the CSS `transition` on `.cthumb` smooths. `test_render_dom.js` asserts: a running job plots, the node and its `<img>` are the same elements after later polls, `src` is assigned exactly once across three renders, the axis never shrinks, and a new run starts with an empty chart. **The axis has two modes** (`axisMode`, persisted): *whole field* is 0 → best+headroom, and **candidates** fits the axis to the top `CANDIDATE_WINDOW` (12) photos, which is the only thing that gives the usable ones room — measured on 100 real photos (2026-10-14) the top 9 spanned **0.052 of composite** and needed **9 lanes (834px)** of stacking on the full axis and **2 lanes (204px)** when fitted; in `test_render_dom.js` a 12-photo top band goes from 22px of spread to 754px and from 5 lanes to 1. **`CANDIDATE_WINDOW` is duplicated** in `reports.py` and `static/index.html` and nothing enforces that they match — the PDF must draw the same window the page showed, so change both. **The scale has two modes too** (`scaleMode`, persisted): *linear* (even spacing), and **top-weighted**, which bends the placement to `x = t^SCALE_EXPONENT` (2) so the upper range gets most of the width. The caption states the bend — `bent axis: x = t^2` — because an unlabelled nonlinear axis misreads the spacing, and tick labels are thinned by measured pixel width, since a bent axis crowds the low end by construction (0.1 lands at 1% of the width). `SCALE_EXPONENT` is a **third** constant duplicated with `reports.py` and checked by `check_js.py`. **A logarithmic axis is deliberately NOT offered, because it is the opposite direction:** on 0→1, `log10(1+9v)` hands the *lower* half **74 %** of the width and the upper half 26 %, so it would worsen exactly the crowding it sounds like it cures; `t^2` gives the upper half 75 %. Measured on the top 9 of 100 real photos (0.052 of composite): 9 lanes deep linear, 5 top-weighted, 2 in the candidates window. **Past `DRAWN_LANES` (8) the rest of a stack is summarised in a `+N` chip** rather than growing the band to thousands of pixels; the chip carries the count and names the best of the ones it stands for. Placement runs **best-first** (`[...items].reverse()`), which is what makes that cap safe: lanes fill in arrival order, so filling worst-first would have dropped exactly the top of each clump. |
| | *Four interactions added 2026-10-14*, each additive and none touching scoring or the cache key: **detail popup** (`openDetail`/`detailHtml`, fed by `renderBody` so a popup and a card can never disagree — opened by *delegation* on `#chart` and `#items`, because both are rebuilt every poll; the anchors carry `data-title` so a click maps back to `lastJob`); **row order** (`rowOrder` = `ranked` \| `input`, persisted in localStorage — in list mode the badge shows the list position and the meta line names the composite rank, so the two numbers stay distinct); **Copy API link** (a chunked `curl` for `POST /api/eval`, split by `configCache.eval_max`, deliberately a command to run rather than a URL); **title → new session** (`resetSession` asks first, then `clearAll()` + empties the box; display preferences are deliberately kept). |
| | *The detail popup shows the rank and walks the ranking* (0.20.6, asked for 2026-10-16: “it does not have the ranking in the display … since you know the ranking, you should be able to step forward or backwards”). It carries a `rank N of M` pill beside the title, `◀ prev` / `next ▶` buttons, and the **arrow keys**. Three deliberate choices: **(a)** the sequence is the *ranked* order wherever you opened from, not the row order on screen — triage wants best-next and the pill makes it unambiguous, and `rowOrder` is a display preference; **(b)** the ends **disable** rather than wrap, because wrapping jumps from the best photo to the worst and reads as a glitch; **(c)** lookup is by **title, never object identity** — a poll replaces every item object once a second (`lastJob = job`), so an identity-based lookup would drop the rank mid-run and the pill would flicker to “no rank”. `byRank()` is now the one comparator shared by the ranked list and the popup, so the pill cannot disagree with the badge you clicked to open it; `rankedDone()` is the sequence. An unscored photo shows its status instead of a rank and disables both arrows. `renderChart` keeps its own ordering on purpose: it drops photos with no composite because it cannot place them on the axis at all. |
| | *Images from your own computer* (0.21.0, 2026-10-16, from [issue #2](https://github.com/fuzheado/wikiportraits-eval/issues/2)): an upload tray — drag files in, pick them, or paste a screenshot — scores local files in the same run, chart, cards and reports as Commons titles. `localstore.py` keeps them **in memory only**; the **browser** does the resize (a stdlib-only server has no decoder, and the encoder normalises to 640 px anyway), at a width read from `/api/config` so it cannot drift from the Commons thumbnail width; identity is the sha256 of the bytes, never the filename; and `shareableTitles()` keeps uploads out of share links and curl commands, because a link carrying a local filename would silently show the recipient fewer photos. Full reasoning, the EXIF-rotation verification and the two defects the tests found are in the *Local images* row at the end of this table. |
| | *UI state to keep:* `setStage(idle\|checked\|running\|done)` owns which button is blue and whether **Score them** is enabled — the blue highlight is the only thing telling a first-time user which step is next, and editing the list must send the flow back to `idle`. `test_render_dom.js` asserts the whole cycle. The input box must start empty (invariant 12). |
| `default_list.txt` | the example list behind the UI's **Load sample list** button — 12 real Commons photos, one `File:` title per line. Served by `/api/default-list`, read at request time, so **replacing the file changes the default for everyone** with no code change. Never pre-loaded into the box (invariant 12). No comment lines: `#` is part of a Commons filename and the parser would treat a comment as a photo name (`test_default_list.py` enforces this). |
| `docs/screenshot.png` | the README's lead image: a real 12-photo run (the composite-by-photo chart over the ranked cards). Generated by hand from the running app; refresh it when the UI changes shape, since a stale screenshot is worse than none — **refreshed 2026-10-16** from a cache-only replay of the starter list (`?list=…&run=1`, so 12 photos and **zero model calls**), because the previous one predated the obstruction factor and showed cards saying `min(face, eyes) × pose weight` with no `face unobstructed` bar — i.e. it advertised a formula the app no longer computes. It carries the `view:`, `axis:` and `scale:` controls, and it doubles as the only visual record that the chart's axis actually renders (see §4; no automated check can see that). **Wait for the chart thumbnails to decode before capturing** (the images are `loading="lazy"`, so scroll the chart into view first): a capture taken as soon as the run finishes shows empty boxes where the photos should be. |
| `.githooks/pre-commit` | delegates to `tests/suites.py` (the single inventory) on every commit, plus `tests/test_default_list.py --live` **only when `default_list.txt` is staged**. Enable per clone: `git config core.hooksPath .githooks`. Escape hatches: `SKIP_LIVE=1`, `SKIP_HOOKS=1`. |
| `tests/suites.py` | **the inventory**: classifies every suite as RUN / NEEDS / JS / LIVE and refuses to let one exist unclassified. CI, the pre-commit hook and `run_all_tests.sh` all call it, so there is one list to keep, not three (they had drifted — see §2). |
| `.github/workflows/checks.yml` | CI lanes over that inventory: the offline suites on Python 3.9 **and** 3.12, the jsdom DOM test, a PDF lane with the test-only deps, and a **manual-only** job that verifies the starter list on Commons (1 API call, 0 model calls). |
| `app.py` / `wsgi.py` | `http.server` backend / WSGI entry point for Toolforge's traditional backend |
| `cache/` | scored results, keyed `wiki-pageid-sha1-schemahash-width.json`. Safe to delete. |
| `cache/thumbs/` | the exact thumbnail bytes sent to the model, keyed `wiki-pageid-sha1.img` — what the reports embed. Safe to delete (reports then re-fetch from Commons). **Nothing about an uploaded image is ever written here**, or anywhere else on disk: see `localstore.py`. The guard is a single line in `_save_thumb()`, and `tests/test_local.py` proves it can fail by running the same pipeline twice — once with a Commons photo (files must appear) and once with an upload (no new file anywhere). |
| `research/` | the question-design experiment: `wording-experiment-2026-10-13.md` (write-up), `wording_experiment.jsonl` (every raw answer), `wording_comparison.png` (chart), `wording_experiment_output.txt` (console log) — plus `sample-report.pdf` / `sample-report.md` / `sample-report-page1.png`, a real report served by the running app over HTTP (one photo, so it can be inspected without running anything) |
| `docs/` | the long-form docs: `HANDOFF.md` (this file — invariants, traps, measured numbers, next steps), `PRD.md` (why the product is shaped this way, and what would reopen each decision), `DEVELOPER-NOTE-v0.4.1.md`, and the `MEMO-*.md` investigations. `README.md` deliberately stays at the repo root, because GitHub renders the root one as the project page. |
| `.python-version`, `requirements.txt` | what the Build Service installs. **`.python-version` (3.12) is not the compatibility floor** — `README.md` advertises 3.9+, and CI runs the whole offline suite on 3.9 to prove it. The two answer different questions (what deploys vs what must keep working), so do not "fix" one to match the other. `requirements.txt` is deliberately empty of runtime deps: the app is stdlib-only. |
| `tests/` | the suites and lints CI and the pre-commit hook run, **all classified in `tests/suites.py`** (the one inventory — see §2). `test_*.py` (parsing, commas, pipeline, reports, served width, starter list, privacy, uploads, WSGI + the run cap), `check_*.py` (inline JS parses, the advertised 3.9 floor, docs exist, memo refs resolve, the PDF's text matches the live schema), plus `run_all_tests.sh` and `test_render_dom.js`. Invoked from the repo root (`python3 tests/test_x.py`); each also anchors its own `sys.path` at the root, so a single suite runs from any directory. Which ones cost API calls: §2. |
| `tools/` | everything you run **by hand**, and nothing CI runs: live probes (`probe_*.py`), end-to-end verifications (`verify_*.py`), offline analyses (`analyze_*.py`), the wording experiment (`tune_infobox_question.py`, `summarize_wording_experiment.py`, `make_wording_chart.py`), the ops helpers (`restart_app.py`, `start_tunnel.py`, `package.sh`), and the origin instruments (`wmcs_tunnel.py`, `run_via_toolforge.py`, `run_in_pod.sh`). None of it is needed to run or deploy the app — the deploy tarball contains it only because the whole repo is copied. |
| | *Local images — images from the operator's own computer* (0.21.0, from [issue #2](https://github.com/fuzheado/wikiportraits-eval/issues/2), 2026-10-16). Drag files onto the input box, pick them, or paste a screenshot; they are scored in the same run, in the same chart, cards, popup and reports as Commons photos. Four decisions worth keeping: **(a) the browser is the only downscaler.** The server is stdlib-only, so there is no Pillow to resize with — and there does not need to be, because the vision encoder normalises every input to `MODEL_MAX_WIDTH` (640) whatever it is sent. The page scales each file to 960 px wide (`configCache.thumb_width_requested`, read from `/api/config` so it cannot drift from `THUMB_WIDTH`), which is exactly what the Commons path sends, so an uploaded photo and a Commons photo stay comparable in one chart. **(b) Memory only.** An upload is somebody's file — quite possibly a photograph of a person who never agreed to Wikimedia storing it — so it lives in the process and nowhere else: not in `cache/`, not in `cache/thumbs/`, not on NFS, not in a backup, and gone at the next restart. That is also why no *answer* for an upload is cached: the answer cache is keyed `(pageid, sha1, served_w)`, which an upload does not have, so all uploads would share the key `(None, None, None)` and **two different photographs would hand each other's answers back** — a wrong answer presented with full confidence. `_local_ids()` de-duplicates by content, so the same file added twice is one image. **(c) The browser resize is also a privacy step.** Canvas re-encoding drops the file's EXIF block, so GPS coordinates, timestamps and camera serials never leave the machine. Verified 2026-10-16 with a fixture that is *stored* 4000×3000 landscape with `orientation=6` (i.e. it displays as a 3000×4000 portrait) and carries a GPS IFD for 51°30′N 0°7′W: the page read it as **3000×4000 portrait** (so the rotation flag was honoured — ignoring it would send a sideways face, and every answer about it would be quietly wrong), uploaded **960×1280 / 25 KB**, and the stored bytes contain **no Exif block, no orientation tag and no GPS IFD**, while the original demonstrably does. **Re-test exactly this if the resize code is ever touched** — `tools/make_exif_fixture.py` builds the image (it needs the test-only venv's pillow), and it prints what to expect. Read the stored bytes back with a real EXIF reader, **not** a byte search: the GPS pointer is the numeric tag `0x8825`, so `b"GPS" in bytes` is false even when GPS is present — a mistake made once while building the fixture. **(d) An upload cannot travel in a link.** `shareableTitles()` excludes local items from both *Copy share link* and the curl command, and the box says how many were left out: an upload exists only in the session that uploaded it, so a link containing its filename would silently show the recipient fewer photos — and if that filename happens to exist on Commons it resolves to a **different photograph** while looking entirely plausible. Two defects were found by writing the tests, and they are worth keeping as a pair: a 12-byte file beginning with the PNG magic read as `0×0`, which sails through the `w*h > MAX_SEND_PIXELS` check, so a corrupt file was stored and scored (fixed by `wiclient._size_ok`); and the first version of `_local_ids()` sliced the id list with `[:MAX_INPUT_ITEMS]`, silently scoring the first 200 uploads instead of refusing an over-cap request. *Reconciled on rebase, 2026-10-16:* `MAX_BODY_BYTES` (1 MiB, the request ceiling, PR #4) landed in parallel and is enforced by both backends **before** routing — so a per-image cap above it could never be reached. `core.MAX_UPLOAD_BYTES` is now `min(localstore's cap, MAX_BODY_BYTES)`, that effective number is what `/api/config` publishes, the page checks its resized size against it before uploading, the ceiling's own message names the image case as well as the long-list case, and `tests/test_local.py` §9 asserts the relationship at the boundary (a body exactly at the ceiling passes, one byte more is a 413 from the backend) — with a positive control, because a 413 from anywhere would otherwise satisfy it. |
| | *Asking Wikimedia from the right origin* (2026-10-14): `tools/wmcs_tunnel.py` forwards only `api.wikimedia.org` through the Toolforge bastion so a **local** probe egresses from WMCS (`tools/run_via_toolforge.py` runs any probe through it; `python3 tools/wmcs_tunnel.py --check` proves the egress moved, using the CDN's own `x-client-ip` response header). `tools/run_in_pod.sh` runs a repo script **inside the deployed pod**, which is the true production origin. Measured, same images, same hour: home `173.79.30.139` → 0.467–0.610 s/call, via bastion `2a02:ec80:a000:1::1c5` → 0.537–0.599 s, **in the pod `172.16.21.201` → 0.327 s**. So the tunnel is a good way to change the client class — its latency overhead is **≤ ~0.1 s and inside the direct path's own run-to-run spread**, so use it freely — but for a *latency-faithful* number run the script in the pod. (An early run showed a ~0.3 s/call tunnel penalty; that was **our own harness bug**, not the network: `ControlMaster` makes the client `ssh -N` exit immediately, so every call re-spawned ssh inside the timed region. Keep that in mind before trusting an unexplained transport cost.) Write-up: `research/concurrency-2026-10-14.md`; the methods are packaged for other projects as the local skill `toolforge-remote-origins`. |

Run: `python3 app.py` (port 8765, or `PORT=…`). Restart helper: `python3 tools/restart_app.py`
(kills by scanning `/proc` — this host has no `lsof`).

## 2. Tests, and which ones cost API calls

```bash
python3 tests/suites.py                  # THE inventory: runs every offline suite and fails if one is
                                         # unclassified. This is what CI, the hook and run_all_tests.sh run.
python3 tests/suites.py --list           # what runs, what is skipped, and why
bash tests/run_all_tests.sh [URL]        # the inventory + the live contract test (needs a server)

# the individual suites, for when you are iterating on one — all offline, all reached by suites.py:
python3 tests/test_forms.py              # input formats
python3 tests/test_commas.py             # file names containing commas
python3 tests/test_wsgi.py               # WSGI entry point + the run cap at its boundary. The resolver
                                         # is STUBBED here, so it makes no Commons call — it did until
                                         # 2026-10-16, which made CI's "offline" job network-dependent
python3 tests/test_body_limits.py        # the http.server layer: the version it advertises, the body
                                         # ceiling (refused before a byte is read), the read timeout,
                                         # and malformed input answering 400 rather than 500
python3 tests/test_pipeline.py           # download/scoring overlap, state machine, and the whole retry
                                         # policy: 5xx backoff, 429, the breaker, the failing pre-flight
python3 tests/test_reports.py            # composite, P(publish), spread, thumbnails in MD/PDF
python3 tests/test_thumb_width.py        # served width, ladder steps, cache keying
python3 tests/test_default_list.py       # the starter list + the "run fresh" flag
python3 tests/test_privacy.py            # the request log: no query, no IP, no UA
python3 tests/test_local.py              # uploaded images: content identity, the caps, the per-run cap
                                         # counting them, and — by contrast with a Commons run — that a
                                         # person's own file never reaches the disk cache or cache/thumbs/
python3 tests/check_js.py                # the page script parses (node --check) + the constants shared
                                         # with reports.py agree, incl. the published run cap, the upload
                                         # width the page reads, and that every id it looks up exists
python3 tests/check_compat.py            # nothing newer than the advertised 3.9 floor
python3 tests/check_docs.py tests/check_memo_refs.py  # docs exist & cite real files (free)
node tests/test_render_dom.js            # the DOM (needs `cd tests && npm install` once — jsdom)

# needs test-only deps — the app itself stays stdlib-only. suites.py skips these loudly when absent, and
# CI's `pdf` lane installs the three so they run on every PR (before it existed, check_pdf.py ran in one
# runner with no assertions and test_pdf_images.py ran nowhere at all: see the header of tests/suites.py).
.venv-pdf/bin/python tests/check_pdf.py          # the PDF's TEXT matches the live schema — it ASSERTS
.venv-pdf/bin/python tests/test_pdf_images.py    # renders the PDF back to PNG and classifies the images
#   python3 -m venv .venv-pdf && .venv-pdf/bin/pip install pypdf pypdfium2 pillow
python3 tools/verify_reports_live.py [URL]     # live: 3 photos end to end, all four reports, PDF rendered
python3 tests/test_ui_contract.py [URL]  # live, but free when the files are already cached
WANT=4 python3 tools/live_pipeline_check.py [URL]   # live and costs 1 call per fresh file (+1 pre-flight probe, cached 10 min)
python3 tools/verify_live_two.py [URL]         # live: 1 cached + 1 fresh photo end to end, all four reports (+1 probe)
python3 tools/probe_latency_now.py             # live and costs 4 calls (2 text-only, 2 image)
python3 tools/probe_obstruction.py            # live: 1 call per photo — does the model actually SEE
                                             # a microphone? prints P(face unobstructed) next to the
                                             # pictures, which it also writes to /tmp/obstruction/
python3 tools/probe_concurrency.py             # live: serial vs N streams — per-call latency, throughput,
                                         # drift check; run it IN THE POD (see §7.1) or via the tunnel
python3 tools/probe_inflight_pacing.py         # offline, zero API calls: proves when INFLIGHT>1 does anything
python3 tools/probe_thumb_ladder.py            # live once (~10 calls), free thereafter — raw responses
                                         # cached in cache/ladder/; the ladder canary (see §12)
python3 tools/analyze_question_spread.py       # offline: spread of every question in the cache (free)
python3 tools/summarize_wording_experiment.py  # offline: table from research/wording_experiment.jsonl
python3 tools/tune_infobox_question.py         # live and costs 20 calls (~19 min at 57 s/call, ~1 min warm)
python3 tests/test_default_list.py --live      # live: 1 batched Commons call, 0 model calls, no scoring
```

**Checks on commit and in CI.** What runs where is decided in **one** place: `tests/suites.py`, which
CI (`.github/workflows/checks.yml`), `.githooks/pre-commit` and `tests/run_all_tests.sh` all call. It
classifies every `tests/{check,test}_*.py|js` into exactly one of four classes — `RUN` (offline,
always), `NEEDS` (offline but needs a test-only dep; skipped *loudly* when absent), `JS` (node+jsdom),
`LIVE` (needs a server or the network; never in CI) — and **exits non-zero if a suite on disk is in
none of them**. Adding a test therefore means *choosing* where it runs, not remembering.

That guard is not hypothetical. Until 2026-10-16 there were three lists (CI, hook, run_all_tests.sh)
and they had drifted: `test_pdf_images.py` ran nowhere at all; `check_pdf.py` ran in one runner only
and had **no assertions**, so it printed `present=True/False` and exited 0 whatever it found — which
is how `reports.py` came to say *"one state + six typed questions"* and *"our arithmetic on three
model answers"* in every downloaded PDF with nothing objecting. It also turned out CI's job called
"offline suites" made a real Commons call (`test_wsgi.py` → `/api/parse` → `wiclient.resolve`), so a
Wikimedia outage or 429 could redden an unrelated commit — the thing the workflow's own comment says
must never happen. Both suites now assert, both run in CI (the `pdf` lane installs `pypdf` +
`pypdfium2`, which stay test-only: the app is stdlib-only), and `test_wsgi.py` stubs the resolver so
the lane is honestly offline.

CI lanes over that single inventory: `offline` (everything but the DOM test, on Python 3.9 **and**
3.12), `dom` (the jsdom test alone), `pdf` (the whole inventory with the test-only PDF deps), and
`starter-list-live` (**manual only** — one Commons call, zero model calls). No lane ever runs a scoring
job, because that spends real quota on a service that is still new (§13), and none runs
`test_ui_contract.py` — a Wikimedia outage must never gate an unrelated commit.

**Deliberately still manual:** the live checks (`test_ui_contract.py`, `tools/live_pipeline_check.py`,
`tools/verify_reports_live.py`). A nightly `schedule:` job is the obvious next step so live drift is
caught within a day rather than when someone remembers; it is not wired up.

**The suites live in `tests/` and are invoked from the repo root** (`python3 tests/test_x.py`), the
same way CI and the hook run them. Each one also anchors its own `sys.path` at the repo root, so
running a single suite from anywhere (`python3 /path/to/repo/tests/test_x.py`) works too — that is
what makes a one-off run from another directory safe.

`test_render_dom.js` is the only real UI test: it runs the page script in jsdom and asserts the
things that regressed before — row/`<img>` **element identity** across renders, `src` assigned
exactly once, one label per state, the clock, add/remove, and the About panel. It is a DOM, not a
paint engine: it proves the mechanism, not the pixels. **Ask a human to look at it before shipping
UI changes.**

## 3. Invariants (each one is an incident that already happened)

1. **Never split pasted input on commas or semicolons unless what follows is clearly a new entry.**
   Commons file names contain commas: `File:MKr377445 Susanne Wuest (In die Sonne schauen, Cannes
   2025).jpg` is a real file (pageid 165943740). The Action API does *not* treat a comma as a title
   separator — `titles=File:A.jpg,File:B.jpg` returns one bogus page with HTTP 200 and no warning —
   so both the parser and any batch query must use newlines / `|`. Rules and the reusable
   `to_title()` are upstreamed: Wikipedia-AI-Skills `commons-file-resolution` SOP 6 (PR #93).
2. **A row must never claim to be downloading bytes it already holds.** The prefetch thread once set
   `status="downloading"` before the fetch and left it there while blocked on a full queue, so rows
   read "fetching thumbnail…" for a minute *while displaying the thumbnail*. States are now
   `queued → downloading → ready → scoring → done`, and `downloading` lasts only as long as the
   request. `test_pipeline.py` fails if an item ends in `downloading`/`ready`.
3. **Never rebuild the results list with `innerHTML` on a poll.** It destroyed and re-created every
   row, so every `<img>` was re-fetched — the whole list flashed once a second. Rows are created once
   into a keyed `Map` (see `static/index.html`) and patched in place. `test_ui_contract.py` asserts
   `$("items").innerHTML` does not appear in the JS. **That includes the new-run reset:**
   `clearResults()` removes rows with `removeChild`, never by `innerHTML`, so clearing the list cannot
   re-introduce the reload. **And the row key is identity (`pageid`, else title/raw), never the display
   index** — the list is re-sorted on every poll as ranks move, so an index in the key made every
   re-rank recreate rows and re-assign `<img src>` (found 2026-10-14 while adding the row-order toggle;
   `test_render_dom.js` now proves one `src` assignment survives an order switch).
   **The chart is the second place this bit, and it is now drawn live** — see §1. Its thumbnails live
   in a keyed `Map` for exactly the reason above: the chart redraws on every 1 s poll, so building it
   with `innerHTML` would have flashed every thumbnail the moment it started plotting mid-run. The one
   thing still rebuilt per render is the axis chrome (`.ctick`/`.cgrid`) — cheap spans with no images —
   and even that is removed and re-added *beside* the thumbnails, never by wiping the box.
4. **Cache keys are `(wiki, pageid, sha1, schema_hash, served_width)`.** Pageids collide across
   wikis; titles are renamed; SHA-1 catches file overwrites; the schema hash invalidates answers when
   the questions change. The width is the **served** one (read from the thumburl), not the requested
   one: Commons quantises `iiurlwidth` upward to a ladder step, so a 640 request and a 960 request
   fetch the *same bytes* and must share one entry (§12). `served_w` is `None` for an original
   smaller than the request, in which case the key falls back to `THUMB_WIDTH`. Do not "simplify"
   this.
5. **The About panel and the prompt are built from the same constants.** `about_payload()` in
   `core.py` interpolates `wiclient.STATE` / `wiclient.QUESTIONS`; `test_ui_contract.py` diffs the
   served payload against them field by field. If you edit the schema, the panel follows
   automatically — do not hand-write prompt text anywhere.
6. **All Wikimedia calls stay server-side.** The browser only calls this app. The one exception is
   the browser hotlinking result thumbnails (a deliberate bandwidth choice). If you add a proxy, mind
   the traffic.
7. **A 429 means stop, not retry harder.** One retry after the server's own `retry-after`, then
   report. No retry loops. **A transient gateway 5xx is a different thing and IS retried more than
   once** (up to `UPSTREAM_MAX_ATTEMPTS`, exponential backoff) — but only because two guards make it
   safe: every attempt is reserved through `_next_slot()` so a retry is paced like any other call
   start, and `UPSTREAM_ABORT_AFTER` stops the whole run once photos fail consecutively, so an outage
   cannot be multiplied across the queue. `INFLIGHT` workers are allowed within a run (default **2**;
   v0.5.0 shipped 2, v0.5.1 reverted it pending measurement, v0.16.0 re-enabled it on the evidence in
   §7.1) — but every call start is reserved through `_next_slot()`, so starts stay SPACING apart
   *globally*: from the endpoint's point of view the app still looks like one well-paced client, and
   the budget caps the hour.
8. **Input is hostile until proven Wikimedia.** Every URL goes through `wiclient._clean_host()`
   (strict fullmatch on a Wikimedia project domain; userinfo/ports/IP literals rejected) and any
   explicit non-http(s) scheme is refused. Fetches only ever target thumbnail URLs returned by a
   Wikimedia Action API — never a URL parsed out of user input — and are byte-capped
   (`MAX_THUMB_BYTES`, streamed) and pixel-capped (`MAX_SEND_PIXELS`). Runs are item-capped
   (`MAX_INPUT_ITEMS`), the job store is bounded (`MAX_JOBS_KEPT`), and /api/parse is capped
   (`PARSE_MAX`). **The run cap is *published*, never duplicated:** `/api/config` carries
   `max_input_items` and the page reads it, so *Validate files* can report *over the 200-per-run limit*
   instead of showing a green “1000 of 1000 resolved” and then letting *Score them* fail with a 413.
   Wrong until 0.20.3: `PARSE_MAX` (1000) was five times what a run accepts (200), so the green light
   was literally a lie and the limit cost a round trip *and* the previous run’s cards. `check_js.py`
   asserts the page **assigns** it from the config (an *assignment*, not a mention — the guard’s own
   comment contains the string), so it cannot quietly become a hardcoded 200. The client-side check is
   a courtesy; the server’s 413 is still the boundary. **And the remedy sits next to the limit:** when a
   validated list is over the cap, two buttons appear beside the pill — *keep the first 200* and *keep
   200 at random* — which rewrite the box from the parse result’s `raw` lines, so the box holds exactly
   what will be scored. Lines that failed to resolve are appended rather than dropped: they were never
   scored, do not count toward the cap, and pruning must not delete input that is still fixable. The
   sample is Fisher-Yates-then-*re-sorted*, so the pasted order survives (the box is the run’s input
   order); its tooltip states outright that a sample is **not the best 200**, which is the only way
   that button could mislead. Pruning is pure text editing in the page, so like `?check=1` it adds no
   capability the server did not already expose. `check_js.py` also asserts the two buttons are
   *empty* in the HTML, since their labels are built from the cap at runtime. Do not "simplify" any of these: each one closes a named hole
   (SSRF-via-userinfo, oversized media, unbounded memory/queue).
9. **The composite is our arithmetic, not the model's.** `min(face_visible, eyes_to_camera) × pose
   weight × unobstructed` is computed in `wiclient.composite()` and must be labelled as ours
   everywhere it appears —
   the UI row, the About panel, the report method block, the README. Never present it as a model
   probability: that would make the number unattributable, which is the one thing this app is built
   not to do. `P(publish)` and `P(infobox)` are the model's own and are always shown beside it.
   **The unobstructed factor is its own question, not a rewording of `face_visible`, and that is why
   it works:** the model reads "is the face clearly visible and unobstructed" as *can I see the face*,
   which a microphone over the mouth does not prevent — the eyes stay perfectly visible, so a
   mic-holding performer scored 0.83. Asked directly, the same photo answers 0.14. Measured
   2026-10-14 on the disagreements: a podcast boom mic at the mouth → 0.39 (correct), a speaker with
   the mic bank down at desk level → 0.97 (correct). `obstruction_factor()` returns **1.0 when the
   answer is absent**, so an older answer set or a test fixture means "not known" rather than being
   silently demoted; at worst it scales by `OBSTRUCTION_FLOOR` (0.5), so the effect is bounded,
   attributable, and never disqualifying. Adding the question changed the schema hash and therefore
   invalidated every cached answer — by design, as with `publish_ready` in October 2026.
10. **Report candidate spread, never standard deviation.** sd rises whenever answers pile up at either
   end, *including at the ceiling*, so it rewards exactly the failure we already measured (rewrites
   that pushed every portrait to 0.81-0.96 and shrank the range between them from 0.486 to 0.021).
   `candidate_spread()` reports candidates above a floor, their range, the median gap between
   neighbours, and the dead-zone share — see §11 and `research/wording-experiment-2026-10-13.md`.
11. **Reports must not depend on the network.** Thumbnails are saved to `cache/thumbs/` at fetch time
    and the PDF embeds those bytes, so a report reads the same offline. If you add a new report
    format, embed from `thumb_bytes(item)` (saved copy first, Commons as fallback) rather than
    hotlinking. Also: draw the hairline frame around every embedded image — a white-on-transparent
    logo is otherwise invisible on white paper and the reader cannot tell an image was embedded.
12. **The image box must never arrive pre-filled.** It starts empty, with the accepted formats shown
    only as a grey `placeholder`, and the real starter list arrives on demand from the **Load test
    data** button. A placeholder is not a value: that is what stops anyone pressing *Score them* on
    example text and spending real calls on `Foo.jpg`. Clicking into the box blanks the hint
    (`#input.hint-off::placeholder`), so the user always faces an empty box. `test_render_dom.js`
    asserts the box is empty at load and that the button fills it — this one is a requirement rather
    than a past incident, and it lives here because a pre-filled box is exactly how it would bite us
    next time.
    **One explicit exception:** a URL carrying `?list=` may prefill (see §1 and the memo below). That
    does not violate the purpose — nothing appears unbidden, and a link may press *Validate files* but
    **must never start a *spending* run**. `&run=1` is allowed only as a **cache-only replay**
    (`cached_only`), which resolves the list and serves saved answers while making zero model calls —
    that is what makes a shareable link safe to open, and `test_pipeline.py` asserts the zero both warm
    and cold. Scoring, one call per photo, still takes a click. The URL
    layer must also not grow a second splitter: `?list=` is newline-separated only, because a comma
    occurs in real file names and `|` occurs in the wikitext form the app advertises.
    `test_ui_contract.py` asserts `split(",")` appears nowhere in the page script and that the
    deep-link code calls `$("check").click()` and never `$("run").click()`.

## 4. Traps, measured

**A run that hangs at "n-1 of n" is usually a dead worker thread, not a slow endpoint.** The
pipeline consumer blocks on `q.get()` if the download producer thread dies, so a single traceback in
`_download` looks exactly like the model service stalling forever. Check the server log for
`Exception in thread` before blaming latency. (Real case, 2026-10-13: a `NameError` for a missing
`import re` killed the producer; the run sat at 1/3 for 25 minutes and was misread as the endpoint
degrading to >25 min/call.)

**Never wrap worker code in a bare `except Exception`.** The same NameError was swallowed by the
thumbnail-saving helper, which degraded silently to "no thumbnail in the report" and let the offline
test suite pass. Worker-level handlers catch `OSError` and let coding errors raise — and
`test_pipeline.py` now asserts that every scored photo has a saved thumbnail, so a silent regression
fails the suite instead of shipping.

**Nothing capped the request body, and Toolforge did not cap it either (measured 2026-10-16).** A
sweep against the *live deployment* — malformed bodies so the app answered immediately, no Commons or
model call made — found the ingress accepting **1 KiB to 32 MiB** without a single 413, and the app
buffering whatever it was given: `app.py` read `int(Content-Length)` bytes into memory, in a 512 MiB
container, with no ceiling anywhere. Measured cost of that buffering, on a local instance: base RSS
24.7 MiB → **+11.8 MiB for a 16 MiB body, +27.8 MiB for 32 MiB**, retained after the request (the
allocator does not hand it back), and `ThreadingHTTPServer` spawns a thread per connection, so
concurrent large bodies multiply it. Three consequences worth keeping:

- **The size a real batch wants is near the edge.** Our genuine per-image cost is a **165 KB median**
  thumbnail (960 px ladder step — the exact bytes the model receives), ~220 KB once base64'd, so
  **200 photos ≈ 32 MiB raw / ~43 MiB base64 as one body**, and 1000 ≈ 161 / 215 MiB. One body per
  batch is therefore the worst shape available; per-image requests stay ~100-200 KB and cost no
  measurable RSS.
- **`Content-Length` is a claim, not a fact.** `rfile.read(n)` waits for exactly n bytes, so a client
  that declares 10 MiB and sends 1 KiB held the worker — locally *and* on Toolforge, neither of which
  cut it off within 8–12 s (untested beyond that; a platform timeout may exist at ~60 s). The fix is
  `MAX_BODY_BYTES` (checked before the read, so an over-cap body is refused unread) plus
  `BODY_READ_TIMEOUT` (30 s) answering **408**. Both are in `app.py` *and* `wsgi.py` through
  `core.body_too_large()`, because a limit in only one backend is not a limit.
- **A malformed body was a 500.** `json.loads` raised inside `route()` and the blanket handler at the
  bottom turned it into `{"error": "server error"}` — a client fault reported as a server fault, on
  the one route an integrator is most likely to hit first. Now 400, naming what was wrong. The same
  sweep found two siblings with the identical shape: a JSON **array** body (`["File:A.jpg"]`) and a
  **non-string `text`** (`{"text": 12345}` or a list) both died inside `re.split` and returned 500;
  both are 400 now, and the message points a caller with an array at `/api/eval`, which does take one.
  A `null` text is deliberately left alone — an empty box is a fair thing to send.
- **`Server:` advertised a hardcoded version.** `app.py` said `WikiPortraitsEval/0.4` while
  `/api/about` reported 0.20.1 — the same drift the User-Agent had before commit 0.20.3 pointed it at
  `APP_VERSION`. Now built from `core.APP_VERSION`, and asserted by `test_body_limits.py`, so the
  header cannot drift again silently.

- **Do not judge a question by its overall spread.** sd rises whenever answers move toward 0 or 1,
  including when they all pile up at the *ceiling*. On the same four photos, a reworded question took
  sd from 0.24 to 0.34 while collapsing the three real portraits into a 0.021 range. Track the range
  and order **among plausible candidates** instead — see §11.
- **The `score` type is not a fix for clustering.** Across 57 cached photos the 0–4 `quality` score is
  the *most* compressed thing we ask (sd 0.145, 60% of photos in 0.35–0.65); a 0–4 variant of the
  infobox question behaved the same way. What spreads is whether the criterion is *visible in the
  frame*, not whether the answer is ordered.
- **A "better-looking" question can rank worse.** Every reworded variant emptied the 0.35–0.65 band
  and every one of them separated the real portraits *worse* than the wording users complained about.
  Always check the candidate range before proposing a wording change.
- **The served thumbnail width is not the requested one — and `imageinfo.thumbwidth` lies too.**
  Commons enforces `$wgThumbnailSteps = [20, 40, 60, 120, 250, 330, 500, 960, 1280, 1920, 3840]` and
  **quantises the request upward** to the next step. Measured on a 4024×6048 original
  (`tools/probe_thumb_ladder.py`): 120→120, 250→250, 320→330, 500→500, **600 / 640 / 800 / 960 → all the
  same `960px-` asset**, 1024→1280. Two consequences. (a) `thumbwidth` **echoes the request**: a 640
  request reports `thumbwidth: 640` while the bytes are 960×1443 (T388792). The only trustworthy
  signals are the `/Npx-` segment of `thumburl` and the decoded bytes — never label from the request
  *or* from `thumbwidth`. (b) Requests inside one bucket return the **same URL**, so
  `THUMB_WIDTH=640` pays the 960 price: 510,421 B for the sample file vs 142,727 B for the 500 bucket
  — **72 % fewer bytes for 27 % of the pixels**. The app already decodes the truth into `sent_px`;
  `about_payload()["request"]["thumb_width"]` and `/api/config`'s `thumb_width_requested` are
  request-side by design. Fix options: §12.
- **The model server normalises width to 640 px**, whatever you send — and never upscales (a 300×197
  original is sent as-is: 793 tokens). Evidence, free from the cache: `960×640 → 983`
  `input_tokens` while `960×1440 → 1,323`, i.e. **2.25× the sent pixels for 1.35× the tokens** — the
  count tracks the 640-wide geometry, not the bytes on the wire. So the requested width buys *no*
  tokens: the 960 rendition we download is discarded by the encoder, and requesting 1280 costs 80 %
  more bytes (916,726 vs 510,421) for an identical call. Token counts are deterministic per aspect
  ratio — exact, read off the cache — and the table below is the current **seven-question** schema
  (`face_unobstructed` added 2026-10-14), with the six- and five-question counts beside it so a diff
  against an old run can be read rather than mistaken for drift:

  | aspect | 7 questions (live) | 6 questions | 5 questions |
  |---|---|---|---|
  | 3:2 | **1,084** | 983 | 905 |
  | 4:3 | **1,124** | 1,023 | 945 |
  | 1:1 | **1,224** | 1,123 | 1,045 |
  | 2:3 | **1,424** | 1,323 | 1,245 |
  | 16:9 | *1,044 inferred* | *943 inferred* | *865 inferred* |

  Each added question costs **+101 tokens** of instructions (measured: 1,323→1,424, 983→1,084,
  1,123→1,224 — the same delta on all three ratios the cache can check). The five-question column is
  DEVELOPER-NOTE-v0.4.1 §2's `+78` for `publish_ready`; the six-question column is the old count for
  the same five plus `publish_ready`. **A token-count diff against an older run is therefore a schema
  change, not a model regression** — check which question set produced each number before drawing any
  conclusion. The 16:9 row is inferred by the same arithmetic; no 16:9 photo is cached.
  `usage.output_tokens` is always 0; this model writes no text.
- **`#` in a title silently truncates** (`File:X#1.jpg` → `File:X`). The parser truncates and warns.
- **`Datei:`/`Fichier:`/`Archivo:` are not Commons aliases**; they belong to de/fr/es wikis.
  `upload.wikimedia.org/wikipedia/<project>/…` names the wiki in the path — resolve on that wiki.
- **`Special:FilePath` answers 301 *or* 302** (301 when the name needs normalising).
- **Timing fields are not retroactive.** `ttfb_s` exists only for calls made after 0.2.0; cached
  answers from before that legitimately lack it, and the contract test treats a fully cached run as
  "not applicable" rather than failing. **Never fabricate timings for old cache entries.**
- **The 0.5 threshold is arbitrary.** Nothing scored above ~0.71 in any sample (24-photo batch:
  mean 0.361, max 0.707, 5 ≥ 0.5). Rank, don't threshold.
- **`used_last_hour` is in-memory, and it is the whole deployment's number.** `Budget` and every job
  live in the process, so a restart reports `0/100` while the endpoint's own quota for this client is
  untouched — and on Toolforge the pod restarts for reasons you do not control (rollout, eviction,
  node maintenance), not just `tools/restart_app.py`. Because **every** model call is made by this server
  (§6), the endpoint sees one client for all users, so this counter is the entire tool's usage rather
  than one visitor's — which makes the reset more consequential, not less. Two things follow: (a) never
  read the budget line as "the hour is unspent" after a deploy, and never fire a 200-photo batch on
  that assumption; (b) the `100` is a **self-imposed** guard, not the endpoint's limit — WMCS traffic
  is in LiftWing's *known network* tier — effectively unlimited (§13) — so the
  real ceiling is not 100 and the binding protection is the 429 → stop path (§3.7), which
  does not depend on this counter being right. The UI labels it "… since HH:MM" for exactly this
  reason (`Budget.started`, surfaced as `counting_since`).
  **`HOURLY_BUDGET` is not enforced** (verified 2026-10-14 by reading `wiclient.score_image()` and
  `Budget` end to end): the only gate before a call is `budget.wait_seconds()`, the 429 cooldown —
  nothing compares `used()` with `limit`, and `used()` is read only by `status()` for display. The
  counter can therefore sail past its own ceiling and the UI will read `budget: 137/100`. Either
  enforce it or stop calling it a limit; until then the honest description is "counted and
  displayed", and the real brake on overuse is the 429 stop plus a human clicking the button. That
  distinction is why a URL that starts a run by itself is a bad idea —
  `docs/MEMO-url-parameters-2026-10-14.md`.
- **A concurrency setting can be inert, and this one was.** `_next_slot()` paces model-call
  *starts* `SPACING` apart **globally — across workers and across jobs** — so `INFLIGHT>1` can only
  ever overlap a call that *outlasts* `SPACING`. At production speed (0.33 s/call vs `SPACING` 0.9 s)
  `INFLIGHT=2` is provably identical to serial: measured on the real `core.run_job`, the wall time
  matches to the second and the maximum number of calls ever in flight is 1 (`tools/probe_inflight_pacing.py`,
  the offline canary for this). **Do not measure concurrency with a standalone probe and conclude the
  app behaves that way** — `tools/probe_concurrency.py` measures the *endpoint's* capacity for overlapping
  calls, `tools/probe_inflight_pacing.py` measures *this pipeline's* scheduling, and they answer different
  questions. Method and numbers: `research/concurrency-2026-10-14.md`. A related trap in the same
  place: production measured **0.327 s**/call while `BASELINE_WARM_S` is **0.54 s**, so a perfectly
  healthy production run is labelled against a value ~1.6× too pessimistic.
- **A cached run measures nothing.** If every row says `from cache`, the elapsed time is the disk's,
  not the model's. Tick **run fresh** (`no_cache: true` on `/api/run` and `/api/eval`) — it bypasses the
  read side of the cache and re-scores every photo at one call each, with the hourly budget and
  `SPACING` still enforced. Bypassed answers are written back, so the calls are not wasted.
- **Positioning a thumbnail mixes two coordinate systems, and the charts got it wrong for a day.**
  A band's position is naturally measured *down* from the top (that is how the pose labels are
  placed with CSS `top`), while CSS positions a thumbnail *up* from the bottom (`bottom`). Using the
  same number for both flips the whole axis: every head-and-shoulders photo was drawn inside the
  **candid** band (`bottom: g.top + …` instead of `bottom: H - (g.top + g.height) + …`). The counts
  and the labels were right, so the earlier assertions — `5 strata`, `gridlines only in pose mode`,
  `thumbs present` — all passed. **Assert containment, not counts:** `test_render_dom.js` now
  derives each band from its label offsets and checks that every thumb's bottom edge falls inside
  its own pose's band (verified against a positive control: restoring the bug makes it name the
  mirrored bands). Anything that maps a data category onto a screen position needs that check.
- **A slow call is not a new image dimension, and cropping to a "known" one buys nothing.**
  Measured 2026-10-14 on a real 50-file AAAS set (34 distinct shapes — 26 of them appearing once):
  **33 of the 34 first sightings of a shape took 0.26–0.35 s**, and the shape-repeated group and the
  first-sighting group had the *same* median (0.31 s). The earlier "~6 s cold-start dimension load"
  in the `INFLIGHT` comment was an unmeasured guess from the v0.5.0 concurrency work — it had no
  support, and it is now removed rather than left to mislead.
  What the spikes actually are: **rare, isolated, ~4.6–6.8 s, ~1–2 % of calls.** Across ~166 calls
  the same file gave 6.757 s once and 0.53–0.74 s on ten other calls; another gave 4.60 s on an
  *identical repeat* of a call that had just taken 0.52 s, followed by twelve calls at ~0.45 s;
  a second 50-file run had **no** call above 0.75 s. So it is not the shape, not reproducible per
  image, and not a multi-call state (in the run that had one, its neighbours were 0.327 s and
  0.317 s). Mechanism **not established** — a second/cold backend replica or a gateway-side stall
  are the obvious candidates, and neither is observable from here.
  The only *measurable* cost driver is payload size: a 320 KB thumbnail averaged ~0.65 s against
  ~0.45 s for 145–183 KB ones (same shapes, ten calls each). Note what this rules out: cropping a
  photo to a familiar dimension does not make the service faster — and it would make the cache
  **wrong**, because the key is `(wiki, pageid, sha1, schema, served_width)` with no crop field, so
  a cropped and an uncropped run of one file would share a key while holding different inputs.
- **`quality` is defined only by its five legend labels** (0 unusable … 4 excellent) and by the
  640 px image the model actually sees. Do not describe it as a sharpness or lighting measurement.
- **A disabled button fires no click event, so a deep link must call the function, not the control.**
  `?run=1` did nothing at all until this was fixed (2026-10-14): the URL handler called
  `$("run").click()` while `setStage("idle")` had the button disabled, and the click was swallowed.
  The handler body is now `startRun()`, which both the button and the deep link call — and any future
  "programmatically press this control" shortcut has to check the control's state first.
- **The advertised Python floor was a lie until 2026-10-14.** README said "Python 3.9+" while
  `pdfmin.py` used `-> str | None` (PEP 604). That is evaluated when the *class is defined*, so on 3.9
  importing `pdfmin` raised `TypeError: unsupported operand type(s) for |` and took out every test
  that touched it. CI on 3.9 caught it the first time it ran; `check_compat.py` is the local lint that
  now catches it in milliseconds (annotation unions, `match`, `except*`). **Note what the lint does
  not flag**: `a | b` as an expression, because dict/set union is 3.9-safe — an earlier hand-rolled
  grep for PEP 604 found *none* of the three real sites while a naive AST scan over-reported six
  false positives, so trust `check_compat.py`, which discriminates on annotation context.
- **…and then it still shipped two red CI runs, because it could not see f-strings at all.**
  `check_compat.py` parsed each file with the *running* interpreter, and `ast.parse(...,
  feature_version=(3, 9))` does **not** enforce pre-3.12 f-string rules — the 3.12+ tokenizer accepts
  PEP 701 unconditionally (verified: nested same-delimiter quotes, a backslash, a `#` comment and a
  newline inside a replacement field all parse even with `feature_version=(3, 9)`). So `f"...{(
  'a' if c else 'b'
  'c')}"` — a ternary spanning two source lines inside a double-quoted f-string — passed every
  local check and died on CI with `SyntaxError: EOL while scanning string literal`
  (`tools/probe_concurrency.py`, v0.16.0 and v0.17.0). **The fix is not a better heuristic but the real
  thing**: `check_compat.py` now runs a batch parse under `python3.9` when one is on PATH
  (`shutil.which`), and prints a NOTE when it is absent instead of implying the file is clean. `python3.9`
  is installed on the owner's Mac; `python3.9 <test>.py` for the whole offline suite is the fastest
  local replica of the CI gate and takes about a second. **The general lesson holds:** a check that
  passes because it cannot see the thing it is meant to catch is worse than no check, so state the
  blind spot in the output rather than only in a comment.
- **The chart's axis was invisible for a day, because a flex item with all-absolute children has zero width.** `.chartbox` holds nothing but absolutely positioned children (thumbs, ticks, gridlines, the axis line), so as a flex item its automatic width was its content width — **0**. Three symptoms, one cause: every `left: N%` tick resolved to the same pixel (all eleven labels piled at the left edge — reported as "the x axis seems squashed"), the `border-bottom` axis line was 0 px wide, and `clientWidth` was 0 so the chart fell back to its hardcoded 800 px and stopped filling a 1014 px card. Introduced by `.cchart{display:flex}` in v0.10.0 (`ac4b516`, the by-pose view) — `.cposes` got `flex:0 0 106px` and `.chartbox` got nothing. **No test could catch it**: jsdom has no layout, so `offsetWidth` is 0 for everything and the DOM suite is blind to the whole class. `check_js.py` now asserts the CSS rule keeps a `flex`/`width`, which is the cheapest available guard; anything else in this layout that depends on a real box needs a look in a browser, not a green suite.
- **A bounded lane search silently hid photos, and the numbers were ugly.** The chart's lane search
  used to read `while (lane < LANES_MAX && …)` with `LANES_MAX = 5`, and then wrote the result into
  `lanes[LANES_MAX]` — so the bound was not a cap on *height*, it was an **overflow bucket**: the 7th
  photo in any 56 px column was drawn at exactly the same `left`/`bottom` as the 6th, and every later
  one overwrote it. Measured 2026-10-14 by simulating the placement: 6 photos in a clump → 6 distinct
  positions; **7 → 1 hidden; 12 → 6 hidden; 20 → 14 hidden; 40 → 34 hidden**. The visible symptom is a
  clump that looks like two or three thumbnails with their score labels printed on top of each other
  (`0.0932` / `0.0902` overlapping). The fix is to compare against `lanes.length` instead, so a new
  lane is appended rather than reused — a tall band is better than an invisible photo, and the page
  scrolls. `test_render_dom.js` renders a deliberate 20-photo clump and asserts 8 distinct
  positions plus one `+12` chip, with a positive control: restoring `lane < 5` makes it report 6 lanes
  with several photos sharing a spot. (The full-field view still caps what it *draws* at 8 lanes and
  summarises the rest — but deliberately, best-first, with the count named, which is a different thing
  from the silent overlap above.) **The exported PDF had the same defect with an even lower cap (4)**, in
  `reports._pdf_chart` — which matters more, because the PDF is the artefact people pass around.
  `test_reports.py` extracts the drawn `#rank` labels *with their coordinates* and asserts 20 photos in
  one column give 20 distinct positions; restoring the cap makes it report "13 sharing". **Note the
  extractor's own trap**: its first version matched coordinates as `\d+\.\d+`, which silently dropped
  every label with a negative `y` — 11 of 20 — so it "verified" spacing on a subset. Allow the minus
  sign.
- **The lane pitch has to clear the whole thumbnail, not just its image.** A `.cthumb` is
  `[rank badge, image, score]` with the badge absolutely positioned 9 px *above* the top, so the pitch
  must cover `IMH` + the label + that overhang. `s` and `m` were 4–14 px short of their own thumb
  height, which is why a correctly-laned clump still read as one mashed pile. `CHART_SIZES[].ROW` is
  now `IMH + 28` (s 72, m 90, l 124). **If you change `IMH` or the badge offset, change `ROW` with
  it** — the two are only related by that arithmetic and nothing enforces it.
- **`check_docs.py` used to hardcode the owner's home directory** for the one upstream path it
  verifies (`scripts/parse-file-refs.py`, which lives in the Wikipedia-AI-Skills repo). It therefore
  passed on this machine and failed in CI — a repo check must not depend on whose laptop it runs on.
  It now takes `SKILLS_DIR` and reports that reference as *not verified here* when the clone is
  absent, instead of failing.

**Enumerating a source is where a wrong title enters the run (measured 2026-10-16).** Five traps, all
of them reproducible, all of them the kind that produce a plausible-looking run with junk in it:

- **A category name does not say how big it is.** `Category:WikiPortraits` holds **221** files directly
  and 18 subcategories; `deepcategory:WikiPortraits` returns **137,817**. So "ingest this category" is
  221 or 138k depending on a decision nobody made out loud. Show the count first
  (`prop=categoryinfo` is one cheap call) and treat depth as an explicit choice.
- **`cmtype=file` combined with `cmsort=timestamp` leaks non-files.** It returned 8 files **plus two
  `Category:` members** out of 10 members — reproduced twice — while the default sortkey behaved. Use
  `cmnamespace=6` and assert `ns == 6` per row, or a `Category:` title goes into the resolver as if it
  were a photo. (`cmsort=timestamp&cmdir=desc` itself is sound: members' timestamps match `imageinfo`'s
  upload times to the second, spot-checked.)
- **PagePile answers `500` for an id that does not exist** (ids 1, 2, 100, 1000, 99999999 all did), so a
  bad id and a broken tool are indistinguishable from the status line. Never report that as "PagePile is
  down" — name the id and say to check it. It also mixes namespaces in one pile: public piles carried
  `Kategorie:`, `Diskussion:` and bare `Q…` entries, so filter to `File:`/ns 6 and state how many were
  dropped. The useful half is `pages_total`: the size arrives **before** anything is spent.
- **`prop=images` includes images pulled in by transcluded templates**, and `action=parse&section=N`
  can return an empty image list for a section that only transcludes a gallery. If a page has no
  `<gallery>` blocks of its own but `prop=images` is non-empty, say so rather than returning nothing —
  and read the wikitext for the galleries, because they are the page author's *ordering*, not just a set
  (PRD §9). Measured on `Commons:WikiPortraits`: 215 images via `prop=images`, 12 `<gallery>` blocks in
  the wikitext, largest 29 entries.
- **Which 200 of 1,240 is a product decision, and no cap makes it.** Newest-N is one call and matches
  what event work wants; a uniform random sample is *not* "the best 200" (the UI already says so) and a
  stratified sample spreads coverage but still understates the best of the population. Whichever rule
  ships, it has to be named in the run log and the reports — see PRD §12.8 and issue #1.

**A second decision model — `llm-clef-omni` — is on the platform, and it is a different interface
(measured 2026-12-20).** Wikitech rev 2494331 (2026-12-16) adds it as a public task-specific model:
Cloudflare clef-omni on a Qwen3-Omni-30B-A3B backbone (MoE, ~35B total / ~3B active), BF16, 65,536-token
context, 1 replica. `CLEF_MODEL=llm-clef-omni` selects it (0.22.0); the default stays llm-clef-flash.
What had to change, and why each is not a preference:

- **It is a different endpoint, not a different name.** There is no chat route and no `:predict`:
  it is served on the structured-decisions endpoint
  (`…/models/llm-clef-omni/openai/v1/systemone`). The app's seven questions work unchanged and the
  response carries the same `answers` keys (plus `probabilities`, `confidence`, `legend`,
  `diagnostics`). Endpoint, image encoding and cost are all in `wiclient.MODELS`.
- **Images must be `data:` URLs.** Bare base64 answers **400** `media: The URL must be either a HTTP,
  data or file URL`; the app wraps each image with the MIME sniffed from its bytes
  (`wiclient.encode_image`). clef-flash takes raw base64 and still gets it.
- **Unknown question fields are rejected.** `text` → 400 `question 'q': unknown field(s) ['text']`.
  The pre-flight probe sent `text` instead of `instructions` until this was found — clef-flash had
  silently ignored the unknown key, so the probe only worked on the model that did not need it.
- **Its answers are not bit-stable.** Three identical calls returned P(publish) **0.7341 / 0.6775 /
  0.6697** (spread 0.064); the clef-flash control returned **0.7202 three times**. So the "32/32
  identical rescores" stability result is clef-flash's — for omni, read small differences between runs
  as noise and do not use it to break near-ties.
- **Its token cost follows the input's size.** 1,415 input tokens at 960 px vs clef-flash's 1,084
  (same seven questions) — +31 % — and 1,075 at 640 px, because omni tokenises at the image's own
  size rather than normalising to 640. `THUMB_WIDTH` is therefore a cost knob for omni only, and About
  says so instead of claiming a 640 normalisation that does not happen.
- **The model is part of the cache key.** `SCHEMA_HASH` is identical for both models (same STATE and
  QUESTIONS), so without a `-<model>` suffix on non-default models the cache would serve flash's
  answers as omni's. The default keeps the old filename, so caches written before a second model
  existed stay valid.
- **The numbers are a different model's.** On 6 random WikiPortraits files: mean P(publish) 0.500
  (flash) vs 0.637 (omni), mean composite 0.169 vs 0.277; rank agreement Spearman 0.43 on P(publish),
  0.89 on composite — n=6 and a weak sample (it drew a QR-code image and event shots), so indicative
  only. Not a drop-in replacement: an agreement study on the 24-photo sample is the open question.
- **Load the platform measured** (Wikitech): one replica saturates at ~5 users (~3.7 req/s,
  ~20k input tok/s); a 176-token request is 68 ms, 20k tokens is 1.24 s. The app's pacing
  (`SPACING` 0.9 s, `INFLIGHT` 2) stays well below that.

## 5. The endpoint can be ~50× slower than its baseline — and that is not your bug

Measured: warm calls (62 recorded, 2026-10-02 and 2026-10-12) had a **median of 0.54 s** and a worst
case of 6.95 s. On **2026-10-13, 12:16–12:45 UTC**, 20 calls had a **median of 28.63 s** (range
27.43–29.40), with no 429s; a text-only call took 27.8/29.0 s and the same question with an image
28.7/28.6 s — so it is not the image, the download, the aspect ratio or this app. For context, the
Wikitech page's only published benchmark is for a **different, larger model on a different endpoint**
— `llm-qwen36-27b` (FP8), *internal* endpoint, single replica, 2026-07-17 — and reports 197 ms to first
token, 3.6 s end-to-end p50 at concurrency 1, and 18 s end-to-end p50 at concurrency 64. The page
states the platform is experimental with **no availability SLA**, and that public-endpoint and
per-model baselines "will follow". So there is no published baseline for `llm-clef-flash` itself: the
0.54 s `BASELINE_WARM_S` in this repo is our own measurement, not a vendor figure.

**This is not settled infrastructure — it is a brand-new service with its own ticket.**
`llm-clef-flash` was deployed under Phabricator **T440223** (`Open, Needs Triage`, §13), where the
stated target is **under 1 second per image**. On **2026-10-14 12:39 UTC** it met that: 0.36/0.22 s
text-only, 0.45/0.42 s with an image, all HTTP 200 (`tools/probe_latency_now.py`). So the 28-57 s episodes
recorded here are the *service* missing its own target, not this app misbehaving — and equally, a run
that is fast today is not evidence that this app got faster. **Read §13 before treating any latency
number in this file as a property of the tool.**

How the app handles it: every call records `wall_s` (total) and `ttfb_s` (time to first byte — the
gateway holding the request), and `latency_summary()` labels the
run `normal` / `elevated` / `service-side` against `BASELINE_WARM_S` (0.54 s, env-overridable). It
also *tries* to record `x-envoy-upstream-service-time` as `upstream_ms` — **but that header is not
sent on this path**: 0/24 in the app's own cache and 0/~140 in the concurrency probes (2026-10-14),
so the field is always `None`. Treat `wall_s`/`ttfb_s` as the only timing signals; do not build
anything on `upstream_ms` until a call is seen to populate it. The
verdict shows in the UI, the run log and the reports.

**A transient gateway 5xx is retried; a 4xx never.** The gateway's `503 upstream connect error or
disconnect/reset before headers … connection timeout` means the model was *never reached*, so the
photo was not processed and **nothing was billed** — a failed attempt costs no tokens. **Measured
2026-10-14: ~3.5 % of first attempts (4 of ~116) came back 503**, every one of them in a serial phase,
which is why the retry is load-bearing rather than a rare edge, and worth handing to T440223.

Policy (v0.17.0): up to `UPSTREAM_MAX_ATTEMPTS` (default **3**, i.e. two retries) with exponential
backoff `UPSTREAM_RETRY_BACKOFF` → `UPSTREAM_RETRY_BACKOFF_MAX` (2 s → 4 s, capped at 8 s). Three
properties matter more than the count:

- **Every attempt is paced.** `_score_item()` reserves each attempt through `_next_slot()`, so a
  retry cannot arrive as a burst. (Before v0.17.0 the retry path *bypassed* `_next_slot()` — it was
  the one place a request was issued outside the global gate.)
- **The marginal load is bounded by the failure rate, not the queue.** Extra requests ≈
  (failure rate × extra attempts) ≈ +7 % in the worst case, not +200 %.
- **`UPSTREAM_ABORT_AFTER` (default 5) stops the run** once that many *consecutive* photos fail on a
  connection-level error. This is what makes more than one retry defensible at all: without it a
  mid-run outage would cost 3 requests for *every* remaining photo. Measured in `test_pipeline.py`:
  an outage across 12 photos stops after **15 calls** instead of 36. `0` disables the breaker.

`429` keeps its own single retry driven by the server's `Retry-After` (never more), and a `4xx`
(malformed body, bad User-Agent) is a client-side fault that retrying cannot fix.

**The recovery rate is NOT measured, and that is deliberate.** No probe has ever exercised the retry
path, and buying a real estimate would mean thousands of calls at a service §13 says not to
load-test. So instead every run now reports `job["retries"]` — `photos_retried`, `extra_requests`,
`recovered`, `still_failed` (`core.retry_summary()`) — and logs a `retries:` line. Ordinary use
answers "was the second attempt worth it?" within a few runs; **if `recovered` stays at 0, put
`UPSTREAM_MAX_ATTEMPTS` back to 2.** `UPSTREAM_RETRY_CODES` / `UPSTREAM_RETRY_BACKOFF` /
`UPSTREAM_MAX_ATTEMPTS` / `UPSTREAM_RETRY_BACKOFF_MAX` in `wiclient.py`; `UPSTREAM_ABORT_AFTER` in
`core.py`. `test_pipeline.py` asserts the bounded retry, the exponential backoff, no retry on a 400,
no loop, and that the breaker bounds an outage.

**Before "fixing" a slow run: run `tools/probe_latency_now.py` (4 calls) and check whether text-only is
also slow.** If it is, the app is innocent — record the number and move on. Do not add retries or
concurrency. On the **dev host** that would burn a shared 100 req/h anonymous budget; on **Toolforge**
the quota is lifted (§13), so the reason changes rather than disappears — the service is new (T440223)
and a public tool should not be the thing that load-tests it.

## 6. Deployment state

- **Canonical home: this repository** (`/Users/alih/Documents/ai/wikiportraits-eval` on the
  owner's Mac). The earlier dev host with `/opt/data/wikiportraits-app`, `/opt/data/serve/` and
  `/opt/data/pdfvenv` is **stale** — every script now resolves paths relative to the repo
  (`serve/` for tunnel logs, `.venv-pdf` for the pypdfium2/pypdf dev venv).
- Preview deployment: a quick Cloudflare tunnel (`tools/start_tunnel.py`, URL and log in `serve/`).
  A quick tunnel dies with the process — it is a preview, not a deployment.
- **Deployed to Toolforge 2026-10-13** as the tool **`wikiportraits-eval`**
  (`https://wikiportraits-eval.toolforge.org`), Build Service backend, source
  `https://github.com/Fuzheado/wikiportraits-eval` (public, MIT). Logs via
  `kubectl logs deployment/wikiportraits-eval` from the tool account.
- **Deployed again 2026-10-14**, twice for real code (v0.16.0 `INFLIGHT=2`, v0.17.0 the retry policy)
  and once for the *image*: `sha256:85da591f0414…`, the node-free build from moving `package.json`
  into `tests/`. That last one is worth noting for a versioning reason — **`APP_VERSION` stayed
  0.17.0, deliberately**, because the code is byte-identical and the version describes the code. The
  rule above ("bump it for every deploy") is really *bump it whenever the code changes*; if you
  deploy a new **image** from the same code, record the **digest** instead, and prove it with the
  layer stack rather than `/api/about`:

  ```bash
  kubectl exec deployment/wikiportraits-eval -- sh -c 'ls /layers; du -sh /layers'
  # 42M total, and NO heroku_nodejs — that is the node-free image answering
  ```

  Registry quota went **253.90 MiB → 181.01 MiB** (25 % → 18 % of the 1 GiB limit) on that deploy.
  End-to-end verified afterwards: `tools/live_pipeline_check.py` PASS (4 fresh photos, cache wiped
  by the `--mount=none` restart as always).
- **Current state, 2026-10-16: production runs 0.21.0**, image
  `sha256:cbc3d08ec29356e53e7e51992878e5f1806110a9fda67f2a9fc901e3609bae39`, started with
  `--mount=none -m 512Mi` (so the upload store and the answer cache begin **empty**, by design). It shipped
  two bodies of work at once: **0.21.0 local images** (§1, issue #2) plus the parallel `MAX_BODY_BYTES` /
  JSON-validation / version-header work from PRs #4 and #6. Verified live rather than from the log: an upload
  of the 2.2 MB original → **413** naming both caps, a 255 KB upload → **200** returning byte-identical
  content with `Cache-Control: private, no-store`, `POST /api/eval {"local":[id]}` → scored **0.938** with
  `commons_url: null`, `tools/live_pipeline_check.py` PASS, `tests/test_ui_contract.py` PASS. The feature was
  reviewed **before** the switch as a narrated 2-minute take plus a 30-second showcase (both outside this
  repo: `~/Movies/wikiportraits-local-images-v2.mp4`, `…-showcase-30s.mp4`) — that review is what caught the
  three assembly defects later fixed upstream as WikiBento PR #117.
- **main is at 0.22.0 (2026-12-20), not deployed yet**: `CLEF_MODEL` selects a second decision model
  (`llm-clef-omni`, §4). The default model's behaviour is unchanged — the one difference on flash is
  that the pre-flight probe now sends `instructions` instead of the unknown `text` key (which flash
  had been ignoring). Deploy is the usual cycle; expect a fresh cache either way under `--mount=none`.
- Deploys in between, for the record: **0.20.1** (2026-10-15, chart/gridline/obstruction work), **0.20.4**
  (2026-10-16, the prune remedy for an over-cap list), **0.20.6** (2026-10-16, the detail popup's rank and
  stepping). Same cycle every time: build → verify from **inside** a throwaway pod → `stop` →
  `start --buildservice-image …@<digest> --mount=none -m 512Mi`.
- **Verified deploy procedure (2026-10-14, v0.6.1 — this exact sequence works):**

  ```bash
  ssh alih@dev.toolforge.org          # then, at each step, `sudo -niu tools.wikiportraits-eval …`
  toolforge build start https://github.com/fuzheado/wikiportraits-eval   # prints the new digest
  toolforge webservice buildservice stop                                 # REQUIRED, see below
  toolforge webservice buildservice start \
    --buildservice-image tool-wikiportraits-eval/tool-wikiportraits-eval@sha256:<digest> \
    --mount=none -m 512Mi
  curl -s https://wikiportraits-eval.toolforge.org/api/about | … app_version
  ```

  Two gotchas, both hit for real:
  1. **`--buildservice-image` wants `namespace/name`, not the full registry path.** The build output
     prints `tools-harbor.wmcloud.org/tool-wikiportraits-eval/tool-wikiportraits-eval@sha256:…`, and
     pasting that gives `error: Expected build service image in 'namespace/name' format`. Use
     `tool-wikiportraits-eval/tool-wikiportraits-eval@sha256:…`.
  2. **`start` is a no-op while a webservice is already running** — it answers "Your job is already
     running" and keeps serving the *old* image. Hence `stop` first: a `start` without a preceding
     `stop` silently deploys nothing.
  3. Use `sudo -niu tools.wikiportraits-eval <cmd>` over SSH, never `become …; <cmd>`. This is
     *already* the upstream advice (`wikimedia-toolforge` §Guardrails & Common Pitfalls) and it is
     **verified here on 2026-10-14**: `become wikiportraits-eval; id` prints `uid=3522(alih)` — the
     chained command never becomes the tool user — while `become wikiportraits-eval id` (command as an
     argument, no semicolon) prints `uid=58240(tools.wikiportraits-eval)`, and so does `sudo -niu`.
     **Beware:** `wikimedia-toolforge`'s own Build Service recipe uses the broken `…; <cmd>` shape, so
     following it literally builds as the wrong account. Full audit with proposed upstream edits:
     `docs/MEMO-toolforge-skills-2026-10-14.md`.

  **Proof that the new image is serving:** `APP_VERSION` in `/api/about` (bump it for every deploy —
  `uptime_s` alone cannot distinguish a fresh pod from a fresh image). The `--mount=none` deploy also
  starts with `cache_entries: 0`: the in-pod cache is wiped on every restart by design (§7.4).
  - **Verifying a built image WITHOUT deploying it** — worth doing before any risky deploy.
    `toolforge jobs run --image` accepts only *base* images (`python3.11`, `node20`), **not** your
    build-service image, and there is no `toolforge images` command despite the jobs help naming one.
    What works is a throwaway pod in the tool's own namespace, which can pull the fresh digest:

    ```bash
    kubectl run imgcheck --image=<registry>/<ns>/<img>@sha256:<digest> --restart=Never --command -- sleep 600
    kubectl exec imgcheck -- sh -c 'ls /layers; du -sh /layers/*'
    kubectl delete pod imgcheck
    ```

    **Two traps, both hit.** (1) A pod started with `--command` bypasses the CNB launcher, so the env
    is bare and `python3` is "not found" while the image is perfectly fine — a confusing detour. To
    test the *app*, start the pod with **no** `--command`: the launcher then runs the Procfile `web`
    process and its log prints the app's own startup banner. (2) `kubectl exec` gets the bare env too,
    so to reach the interpreter from a second exec do what `tools/run_in_pod.sh` does —
    `P=$(readlink -f /proc/1/exe); LD_LIBRARY_PATH=$(dirname $(dirname $P))/lib $P -c …`. With that,
    the check is end-to-end with production untouched: `/api/health`, `/api/config`, `/api/about` and
    `/` all answered from the candidate image (2026-10-14).
  - **Image size is a hard constraint here, and it was 6× larger than it needed to be.**
    `toolforge build quota` reports a **1.00 GiB registry limit** per tool (253.90 MiB used on
    2026-10-14), so every MB is quota. Measured inside the pod:

    | layer | before | after |
    |---|---|---|
    | `heroku_nodejs` (a 122 MB `node` binary + npm) | **203 MB** | — |
    | `heroku_python` | 42 MB | 42 MB |
    | **total `/layers`** | **~245 MB** | **42 MB** |

    The Node runtime was there for one reason: **the heroku nodejs buildpack fires whenever
    `package.json` sits at the app root**, and this is a stdlib-Python app. **`jsdom` — the dependency
    that package.json existed for — was never in the image at all**; there is no `node_modules`
    anywhere in it. So this was ~200 MB of runtime for a dev-only test dependency, and the fix was to
    move `package.json` into `tests/` beside the test that uses it (§8). Note there is **no supported
    way to exclude a buildpack**: `toolforge build start` has no buildpack flag (only `--envvar`), and
    `NODE_ENV=production` changes nothing when there is nothing to install.
- **Endpoint state, 2026-10-13:** the `EngineCore` outage from deploy time resolved the same day;
  since then the endpoint has oscillated between ~0.3-0.5 s warm, ~5 s, and ~29-31 s per call
  (`service-side` verdict) — sometimes within the same hour, with text-only calls equally slow,
  so the app's pre-flight and verdict machinery are what make the run readable. The 5-photo live
  runs, `/api/eval` and all four reports verified working on production. **2026-10-14 12:39 UTC:
  healthy again — median 0.42 s, 4 calls, all HTTP 200** (`tools/probe_latency_now.py`). The service is new
  and still moving underneath us: **T440223**, `Open, Needs Triage`, target < 1 s per image (§13).
- **Confirmed 2026-10-13: all model calls are server-side.** The LiftWing endpoint is referenced
  only in `wiclient.score_image()`/`probe_endpoint()`; a browser instrumented during a scored run
  contacted exactly two hosts (this app and `thumb.wikimedia.org` — the documented thumbnail
  exception), and a fresh score completes fine with no browser open at all. Origin is the
  Toolforge pod (WMCS network).
- **Deploy gotcha (hit 2026-10-13): after a build, a plain `webservice buildservice restart`
  can serve the node's cached `:latest` — the app version does not change.** Fix: stop, then
  start with the digest pinned:
  `toolforge webservice buildservice start --buildservice-image tool-wikiportraits-eval/tool-wikiportraits-eval@sha256:<digest> --mount=none -m 512Mi`
  (copy the digest from `toolforge build list`). Note a restart kills in-memory jobs — never
  mid-run (see §10).
- Preview alternative: a quick Cloudflare tunnel (`tools/start_tunnel.py`, URL and log in `serve/`).
  A quick tunnel dies with the process — it is a preview, not a deployment.
- **The first thing to do on Toolforge (planned experiment):** run `tools/probe_latency_now.py` from a
  Toolforge shell and compare with the same script from the development host — same client, same
  files, same minute, only the origin IP differs. This separates "inside the Wikimedia network is
  faster" from "the endpoint is having a bad week". **The quota is not a concern there:** LiftWing's
  `LiftWingLLM` policy rates the anonymous tier at a shared 100 req/h but classifies WMCS as a
  *known network* — effectively unlimited (§13) — so the benefit should show up as no more pacing at
  all. Do not read a fast Toolforge run as evidence that the endpoint got faster for everyone.
- While testing, **do not restart the server** (`tools/restart_app.py`) — someone may be mid-run; jobs are
  in-memory and a restart discards them.

## 7. Next steps, ranked (with the trap that makes each worth doing)

**Small, high value**
1. **Settled 2026-10-14 — and it is now a decision, not a measurement.** The question was whether the
   endpoint punishes two same-origin calls. It does not: in the pod at n=12, per-call median was
   **0.332 s concurrent vs 0.337 s serial** (ratio 0.985) while the phase ran **1.6× faster**; four
   streams cost **+61 %** per call for only 2.24×, so two is the cap. But the finding that matters is
   *why the old default was inert*: `_next_slot()` paces call starts `SPACING` apart globally, so a
   second worker can only overlap a call that outlasts `SPACING` (0.9 s). At 0.33 s/call `INFLIGHT=2`
   provably changes nothing; at 3 s/call the same setting is worth 1.82×. **`INFLIGHT` therefore now
   defaults to 2** — it is self-gating, and it *is* the adaptive behaviour anyone would otherwise
   write a monitor thread for (the trigger is `SPACING`, not an arbitrary 2 s). What remains is not
   technical: §13's courtesy rule still argues against doubling *draw* during an incident, since at
   28 s/call two streams is ~257 calls/h. `INFLIGHT=1` reverts it; hand the numbers to T440223 either
   way. Write-up: `research/concurrency-2026-10-14.md`.
2. **Periodic latency probe + trend** — the endpoint moved 50× in a day with no announcement; a cron
   that runs `tools/probe_latency_now.py` hourly and records the median makes the app's verdict meaningful
   and gives a real regression record (see the observability reference in §9). Keep the **date** on
   every number, and read §13 first: this app is probably the heaviest consumer of a brand-new
   service (**T440223**), so a slow hour is evidence about the *service* — worth handing to the ML
   team on that ticket — rather than something to fix here.
2b. **Identify the ~1–2 % slow calls.** §4 measured them (4.6–6.8 s, isolated, not shape- or
   image-keyed, ~166 calls observed) and refuted the "new dimension" explanation, but the mechanism is
   still unknown — a second/cold backend replica and a gateway stall are the candidates and neither is
   observable from here. Worth one measurement before anyone optimises the image size again.
3. **Show the full distribution per photo on demand** — the API already returns the whole probability
   vector; exposing it costs nothing and helps users trust (or distrust) a score.
4. **Cache persistence on Toolforge** — the deployment runs `--mount=none`, so `cache/` is wiped on
   every webservice restart (re-scoring then costs one call per photo again). Options: deploy with
   the NFS mount and point `CACHE_DIR` at the tool home, or accept the wipe (WMCS origin is fast
   when the endpoint is warm). Decide before the photo count grows. **This is now a prerequisite
   rather than a nicety**: the plan for a big category (item 6) is to score it in parts, and every
   restart in between makes the user pay for the same photos twice (PRD §13, issue #1).
5. **Decide how the headline is presented** — research is done and the decision is pending (see §11).
   The evidence does *not* support swapping the question: today's `infobox_ready` separates candidates
   better than any rewrite tested. The cheap fix is presentational (rank + percentile within the run);
   any question change needs a 12+ portrait run and hand labels first.

**Medium**
6. **Input sources: PagePile (F17), page/section/gallery (F29), category with depth (F12/F18)** — all
   with an explicit member cap and a confirmation step ("this pile has 1,240 files; score the first
   200?"). The parser already warns instead of guessing; this needs the UX, not the API work. Traps that
   bite during enumeration are in §4; the ordering rationale is in PRD §13; the live discussion is in
   issues #1 and #5. **PagePile first**: one fixed-host call with a numeric id
   (`pagepile.toolforge.org/api.php?action=get_data&id=<id>`, re-verified 2026-10-16, 0.16–0.19 s), and
   `pages_total` hands you the count *before* anything is spent — which is the confirmation step, for
   free. Reuse the `?list=` pattern: prefill the box and let a human press *Validate files*, so an id
   can never spend on its own. **Category input is the one that needs something first** — "score it in
   parts" is only honest while the cache survives a restart, so settle item 4 before promising a
   1,240-member category in batches.
6b. **Local image files (F28, issue #2)** — the highest-value input mode, and independent of everything
   above: triage *before* upload is where the work actually happens, and it drops the pageid
   requirement entirely. The shape is fixed by measurement and by policy: resize in the browser to
   **640 px** (never upscale — the encoder's target, so tokens are identical and the bytes are ~40–140×
   smaller), send **one image per request**, key the cached answer by **content hash**, and never write
   image bytes to disk (ToU §4.4/§7.2; PRD §9). Sharing that hash with Commons mode makes a file scored
   locally free again once it is uploaded.
7. **Run history + run-to-run diff** (small SQLite or JSON store): "these 12 photos got worse after
   the file was overwritten / after I changed the schema".
8. **Server-sent events instead of 1 s polling** — nicer clocks, less chatter; the incremental
   renderer is already the right shape for it.
9. **Thumbnail proxy + local cache** — makes the deployment fully server-origin (and offline-capable),
   at the cost of the app's bandwidth.

**Larger / research**
10. **Calibration study** — label ~100–200 photos by hand, produce a precision/recall curve, then
   replace the arbitrary 0.5 with something defensible. This is the single biggest credibility win,
   and it is the only thing that can adjudicate §11's ordering disagreement.
11. **Model-agreement study** — score the same set with `clef` (27 B sibling) and a Qwen LLM on the
   same platform; if the rankings disagree, the "which photo is best" question is model-specific and
   must be said out loud.
12. **Portfolio-style questions** — "is this the best available shot of this person?" is a ranking
    question, not five independent binaries; the schema (and possibly the cache key) would change.
13. **i18n** — message files for the UI and (carefully) for the schema wording, which is English-only
    today; changing the wording changes the numbers, so it belongs behind the schema hash.

## 8. Loose ends

- Input sources are unimplemented: a Commons category (F12/F18, issue #1), local image files (F28,
  issue #2), and PagePile + wiki page/section/gallery (F17/F29, issue #5). All of them are warned about
  in the UI rather than silently ignored. Their designs, the counts they turn on and what is still
  unverified are in PRD §9/§12/§13 and in §4 of this file.
- `tests/package.json` and its `node_modules` exist only for the DOM test (jsdom), and
  `tools/package.sh` excludes the `node_modules`. Run **`cd tests && npm install`** if you need the
  test. The package.json is in `tests/` **deliberately**: the Toolforge Build Service engages the
  Node buildpack whenever one sits at the app root, which was adding a **200 MB Node runtime layer**
  to a stdlib-Python image for a dependency the running app never uses (§6, measured 2026-10-14).
- `tools/probe_thumb_ladder.py` is the thumbnail-ladder canary (§12): it shows what `iiurlwidth=N`
actually serves, for any file, from cache on re-runs. Run it when a width-related number looks wrong.

`tools/analyze_latency_timeline.py` / `tools/analyze_earlier_runs.py` are read-only forensic scripts that
  summarise `cache/*.json` and the earlier research logs; keep them, they are how the 0.54 s baseline
  was established.
- Multiple overlapping job runs are allowed (`MAX_PARALLEL_JOBS=2`) but the anonymous budget is
  shared per *client* (across all `llm-*` models, §13), not per job — so two concurrent runs exhaust
  the hour twice as fast. On Toolforge there is no quota to exhaust, but §13's courtesy argument
  still applies.
- The `tools/verify_parse2.py` / `tools/verify_comma_case.py` scripts are one-off verifications kept for the
  record; they are not part of the suite.

## 9. Where the knowledge lives

- **Wikipedia-AI-Skills** (upstream, merged): `commons-file-resolution` SOP 6 — pasted references →
  `File:` titles, the comma rule, the per-wiki batch query — plus that repo's
  `tests/test_commons_file_resolution.py` suite and `scripts/parse-file-refs.py`. PR #93, merge commit
  `b5c5b863`. (Paths on this line are in the *skills* repo, not this one — say so, because a bare
  `tests/…` reads as local. An automated sweep for missing paths flagged exactly this.)
- **The video pipeline** that reviewed this release is the `narrated-tutorial-video` skill (v1.1). Two things
  in it came out of this feature and are worth knowing before making another: `scripts/beat-drift.mjs` (after
  re-narrating, which scenes must be re-recorded — actions are baked into the footage at the *old* offsets;
  switching the voice from macOS `say` to `edge-tts` Ava made the read 13 s longer and moved one click 1.6 s)
  and `scripts/frame-probe.py` (blank frames and missing captions — the caption overlays rendered 0 opaque
  pixels until the geometry stopped assuming 1080). The 30-second showcase was a different genre and tool
  (hyperframes, HTML+GSAP → MP4); its contract and traps are in the same skill.
- **Hermes skills:** `llm-endpoint-capability-audit` carries the session's research references —
  `references/clef-flash-2026-10.md` (model shape, caps, semantics), `references/liftwing-budget-and-image-prep-2026-10.md`
  (quota, thumbnail ladder, pacing), `references/liftwing-wikiportraits-suite-2026-10.md` (the schema
  and its first results) and `references/endpoint-latency-regression-2026-10.md` (the 28 s episode and
  how it was isolated). `wikimedia-ml-services` covers LiftWing generally.
- **Phabricator `T440223`** — "Deploy an open-weight decision model for classification use cases"
  (<https://phabricator.wikimedia.org/T440223>), `Open, Needs Triage`, Public. **This is the
  deployment ticket for the very service this app calls**, so it is the primary source for the
  endpoint's status, failure modes and target behaviour — and it is where the WikiPortraits
  evaluation was first reported (comment 2026-10-05 attaching
  `clef-flash-wikiportraits-live-run-cloudflare-small.pdf`, noting that pose, quality, eyes and face
  visibility worked and that "fitness for infobox needs some tweaking"). Its description is also the
  authoritative statement of the *decision-model* shape — an input plus typed questions returning a
  probability per option in one forward pass, with no generated text — which is what §4 and the
  About panel quote. See §13. **Read-only:** do not comment, file, assign or re-prioritise on the
  owner's behalf (that is this agent's default for Phabricator generally).
- **Toolforge deploy knowledge — what is upstream and what is only here** (checked 2026-10-14 by
  reading the Wikipedia-AI-Skills repo *and* testing on the bastion; full write-up with exact
  file:line sites and proposed edits: `docs/MEMO-toolforge-skills-2026-10-14.md`):
  - **Upstream and correct:** the `become` vs `sudo -niu` rule (`wikimedia-toolforge` §Guardrails &
    Common Pitfalls). **It is the `;` that matters:** `become <tool> <cmd>` passes the command to
    `become` and **works** (measured `uid=58240(tools.wikiportraits-eval)`), while
    `become <tool>; <cmd>` runs `<cmd>` in the *parent* shell (measured `uid=3522(alih)`). A grep
    cannot tell the two apart, so **test before "fixing" a site** — the six `become <tool> <cmd>`
    sites in `toolforge-python` / `toolforge-nodejs` are fine and an earlier version of this bullet
    wrongly called them out.
  - **Upstream but self-contradicting:** `wikimedia-toolforge`'s own web-app, cron and Build Service
    recipes use the broken `become <tool>; <cmd>` shape in nine places (627, 630, 633, 643, 657, 660,
    663, 666, 667 as of `ad48944`) — about sixty lines below the warning that forbids it.
  - **Not upstream at all** (absent on 2026-10-14): `--buildservice-image` wanting `namespace/name`,
    and `start` being a no-op while a webservice already runs. Both are only in §6 here.
- **Measuring from the right origin — now a shareable skill.** The bastion-tunnel and in-pod methods
  (`tools/wmcs_tunnel.py`, `tools/run_via_toolforge.py`, `tools/run_in_pod.sh`), the `x-client-ip` verification trick,
  the buildpack-Python discovery inside the pod, and the lesson that *the tunnel fixes the client
  class but not the latency* are packaged for other projects as the local skill
  **`toolforge-remote-origins`** (`~/.pi/agent/skills/toolforge-remote-origins/`, with working copies
  under `scripts/`). The files in this repo are the originals — if you change one here, port it there.
- **Wikitech:** `Machine_Learning/LiftWing/Large_Language_Models` — the model list (clef-flash is
  under "Task Specific models"), caps, the rate-limit tiers, the one published benchmark, and the
  "experimental, no SLA" caveat. **It changed on 2026-10-13 05:12 UTC**, hours before the slowdown
  began; that is a coincidence worth checking, not evidence.
- **Where future ideas live** (asked 2026-10-14). A **feature or idea** belongs in `docs/PRD.md`: §5 is the
  numbered requirement list with a status column, §13 the roadmap (Now / Next / Later), §9 the decision
  plus *what would reopen it*, §12 unresolved questions. The **next thing to do** belongs in §7 of this
  file, ranked, with the trap that makes it worth doing; §8 is known gaps with no plan. A **research
  question** with measurements belongs in `research/` (dated), and a finished investigation with options
  belongs in a `MEMO-*.md`. In one line: PRD is *what and why*, this file is *what will bite you and
  what next*. Cross-link them — a roadmap item here should name its requirement there (e.g. PagePile =
  F17 = §7.6).
- **Model card:** `huggingface.co/Cloudflare/clef-flash` — the authoritative wording for `noul`
  ("the probability of true"), `choice`, `score`, `criteria` and `legend`. Quote it rather than
  paraphrasing.

## 10. Troubleshooting

| Symptom | Look at |
|---|---|
| A pasted file is "not found" but exists | `python3 -c "import wiclient; print(wiclient.parse_entries('<line>'))"` — check the title and the wiki it picked |
| Everything takes ~30 s | `python3 tools/probe_latency_now.py` — text-only slow too ⇒ endpoint, not app; the service is new, its ticket is **T440223** (§13) |
| The list flickers / thumbnails reload | someone reintroduced `innerHTML` on `#items` (invariant 3) |
| A row says "downloading" forever | the prefetch thread's status handling (invariant 2) |
| 429s | budget: stop, wait for the top of the hour, or run from Toolforge; check the UI budget line |
| Run stops at once, rows say "endpoint pre-flight failed" | the text-only probe failed — the endpoint is down or erroring; run `tools/probe_latency_now.py` to confirm before touching the app. This is the `EngineCore` failure mode `T440223` documents (§13) |
| Scores look wrong after a schema edit | the schema hash forces fresh calls; old cached values belong to the old wording |
| A request is answered `413 … accepts at most N (MAX_BODY_BYTES)` | the body exceeded the ceiling; that is the app refusing it *before* reading, and the number in the message is the live limit (`/api/config` → `max_body_bytes`). Send a shorter list, or per image instead of one big body (§4) |
| A request is answered `408 timed out reading the request body` | the client declared a `Content-Length` larger than what it sent; the server waited `BODY_READ_TIMEOUT` (30 s) and gave up. Usually a client bug — a wrong length or a body built shorter than its header claims |
| A POST that is not valid JSON answers 400, not 500 | by design since 2026-10-16: a bad body is the caller's to fix (`test_body_limits.py` asserts it). A 500 here would be a regression to the blanket handler in `core.route()` |
| `Server:` header disagrees with `/api/about`'s `app_version` | it is built from `core.APP_VERSION` (since 2026-10-16) — a disagreement means a stale process, not a stale constant |
| A run never finishes, stuck at n-1 of n | look for `Exception in thread` in the server log — a dead producer thread blocks the pipeline; this is not necessarily endpoint latency (see §4) |
| Numbers present in the job object but missing on the wire | check the field is set *before* the payload is built; per-photo values are refreshed by `_refresh_derived()` on every settle |
| A question wording "looks better" but the tool ranks worse | candidate range, not sd — read §11 |
| No photos in the Markdown/PDF report | `cache/thumbs/` missing for those items (deleted?) — reports re-fetch from Commons; a photo that still cannot be embedded is listed under "Images that could not be embedded" in the PDF |
| The list ordering looks wrong | it is ranked by the composite by design; `rankOf()` in `static/index.html` is the key, `reports.ranked()` the server-side equivalent |
| "Score them" finishes instantly / every row says cached | working as designed — those answers are saved. Tick **run fresh** to actually call the model (one call per photo) |
| The page cleared your results without asking first | it should ask whenever there was something to lose (`askNewRun()` in `static/index.html`); a silent clear is a bug — check `hasResults()` |
| `jsdom is not installed` | `cd tests && npm install` (dev-only dependency) |

## 11. Question design: the "infobox ready" experiment (2026-10-13)

Full write-up, raw answers and chart: `research/wording-experiment-2026-10-13.md`,
`research/wording_experiment.jsonl`, `research/wording_comparison.png`.

**What was actually adopted (same day, after the pilot):**

1. **`publish_ready` added to the schema** — a two-option `choice` ("this photograph is the one to
   use" / "choose a different photograph instead"), i.e. variant V5 from the pilot. It is the model's
   own answer; the app shows P(publish). First live call after the change: **publish 0.937 / pass
   0.063** on a photo where the infobox wording gave 0.746 — the two-way question is decisive where
   the threshold question was not.
2. **A composite is now the ranking key**, defined in `wiclient.composite()`:
   `min(face_visible, eyes_to_camera) × pose weight` (head-and-shoulders 1.0, three-quarter 0.9, full
   body 0.6, candid 0.5, group 0.25). `infobox_ready` is still asked and still shown, but it no longer
   orders the list. The composite must always be labelled as our arithmetic (invariant 8).
   *As it stood on this date:* the obstruction factor joined the formula on 2026-10-14, so the current
   definition is `… × pose weight × obstruction_factor` — see §4 and `wiclient.COMPOSITE_INPUTS`.
3. **Candidate spread is reported per run** for all three headline numbers (composite, P(publish),
   P(infobox)) — candidates above the floor, range, median gap between neighbours, dead-zone share and
   the leading three titles. Never sd (invariant 9).
4. **Because adding a question changes the schema hash, every cached answer was invalidated** and each
   photo needs one fresh call. That is by design, not a bug: answers to one question are only
   comparable within an identical question set.

**Still open from the pilot:** the wider validation (12+ portraits, composite vs P(publish) vs
P(infobox), then hand labels). The pilot could not settle whether the composite ranks the *middle* pair
correctly — it and P(publish) both put Jenni above Irina while every other wording did the opposite.

The complaint that started it: `infobox_ready` sits in 0.5–0.6 for almost everything, and its wording
("lead image (infobox portrait) of a Wikipedia biography") needs a lot of unpacking.

**The free half of the answer** (`tools/analyze_question_spread.py`, 57 cached photos, no API calls): the
split is not by question *type* — the 0–4 `quality` score is the most compressed question we ask
(sd 0.145, 60% in 0.35–0.65) — it is by *criterion kind*. Questions about something **visible in the
frame** spread across nearly the full range (`face_visible` sd 0.372, `eyes_to_camera` sd 0.350,
2–7 of 57 in the band); questions that ask for an **editorial or aesthetic** judgement collapse
(`infobox_ready` sd 0.229 with 47% in the band; `quality` 60%).

**The live half** (`tools/tune_infobox_question.py`, 4 photos × 5 wordings, 20 calls, all HTTP 200,
median 57 s/call) tested the rewrites. P(publish-ready):

| photo (today's value) | today | plain+criteria | professional portrait | score 0–4 | choice publish/pass | composite |
|---|---|---|---|---|---|---|
| Andrey (0.740) | 0.676 | 0.920 | 0.960 | 0.676 | 0.877 | 0.763 |
| Irina (0.528) | 0.357 | 0.834 | 0.944 | 0.642 | 0.708 | 0.398 |
| Jenni (0.208) | 0.190 | 0.814 | 0.939 | 0.594 | 0.846 | 0.544 |
| logo (0.010, control) | 0.024 | 0.052 | 0.164 | 0.071 | 0.037 | 0.003 |
| sd | 0.241 | 0.350 | 0.339 | 0.247 | 0.341 | 0.277 |
| in 0.35–0.65 | 1/4 | 0/4 | 0/4 | 2/4 | 0/4 | 2/4 |
| **range among the 3 portraits** | **0.486** | 0.106 | **0.021** | 0.082 | 0.169 | **0.365** |

**The finding that matters:** every rewording emptied the dead zone and improved global sd — and every
one of them separated the three real portraits *worse* than the wording users complained about. The
"professional portrait" wording leaves them at 0.939 / 0.944 / 0.960: range 0.021, three photographs
effectively tied. Rewording moves the pile-up from the middle to the ceiling.

**Recommendation (awaiting the owner's decision):**
1. Don't adopt the "plain + criteria", "professional portrait" or 0–4 score variants. Each emptied the
   dead zone and each separated the real portraits *worse* than the wording users complained about.
2. **Don't change the headline question yet.** On this sample the current wording separates the three
   candidates best (range 0.486 vs 0.365 for the composite, 0.169 for the `choice` variant, 0.021 for
   the "professional portrait" wording). "The numbers all look like 0.5" is a resemblance complaint,
   not an ordering complaint — and ordering is what triage consumes.
3. **Fix the presentation instead** (no schema change, no calls): show a rank and percentile within
   the run next to the probability ("3rd of 24 · top 13%").
4. If a switch is still wanted, the candidates to validate are the composite
   `min(face_visible, eyes_to_camera) × pose weight` (head-and-shoulders 1.0, three-quarter 0.9,
   full body 0.6, candid 0.5, group 0.25; widest corpus-level spread, sd 0.352 vs 0.229) or the
   two-option `choice` — and the composite must be labelled as *our arithmetic on three model
   answers*, not a model probability. *(Both counts are as they stood on 2026-10-13: the schema has had
   seven questions and the composite four answers since 2026-10-14, and the PDF's prose is now derived
   from `len(QUESTIONS)` and `COMPOSITE_INPUTS` so it cannot go stale again.)*
5. Report **candidate spread** alongside the run and stop using sd as a proxy for question quality.
6. Validate before shipping: 12+ portraits (today's wording vs the `choice` variant; the composite is
   free), then hand labels, measuring **ordering agreement rather than range**. Spread is not
   accuracy.

**Reopen / redo if:** the wider run reverses the portrait order, hand labels show the composite ranks
worse than today's question, or the platform swaps the model.

**Caveats, stated in the write-up:** n=4 images (3 portraits, two from the same event), single-question
records rather than the app's joint schema (six questions as it stood on that date; seven since
2026-10-14), no human labels anywhere, and the whole run
happened while the endpoint was at ~57 s/call. The composite's pose weights are hand-chosen, not
fitted. One genuine open question fell out: the composite and the `choice` variant both rank Jenni
above Irina; every other wording does the opposite, and the difference is one dimension
(`eyes_to_camera`: 0.604 vs 0.398). Only human labels can settle it.

---

## 12. Thumbnail width: the 640 → 960 bucket (measured 2026-10-13)

Settled with `tools/probe_thumb_ladder.py` — 10 requests against one 4024×6048 original, all raw responses
cached in `cache/ladder/`, so every re-run is free:

| `iiurlwidth` asked | `imageinfo.thumbwidth` | `/Npx-` in `thumburl` | bytes downloaded |
|---|---|---|---|
| 120 | 120 | 120 | 10,377 |
| 250 | 250 | 250 | 36,673 |
| 320 | 320 | **330** | 62,804 |
| 500 | 500 | 500 | 142,727 |
| 600 | 600 | **960** | 510,421 |
| 640 | 640 | **960** | 510,421 *(same asset as 600)* |
| 800 | 800 | **960** | 510,421 *(same asset)* |
| 960 | 960 | 960 | 510,421 |
| 1024 | 1024 | **1280** | 916,726 |
| 1280 | 1280 | 1280 | 916,726 *(same asset as 1024)* |

**What this means.** The app asks for 640, which is one notch below the 960 step, so it downloads the
960 asset — and the model server then discards 73 % of those pixels, because it normalises width to
640 before its encoder (§4). Nothing is *wrong*: `sent_px` decodes the truth and the reports label
from it. But the request and `thumbwidth` both say 640 while the bytes are 960, and the app pays 3.6×
the bytes of the nearest bucket below (142,727).

### Options, cheapest first

**A. Make the request honest — `THUMB_WIDTH=960`.** Measured: 640, 800 and 960 return the
**identical `thumburl`**. So this changes nothing about the bytes, the tokens or the scores; the only
effect is that the cache key's last field moves `640 → 960`. Because the bytes are the *same file*,
existing entries can be **renamed rather than re-scored** — verify byte-identity first
(`sha1sum cache/thumbs/*`) instead of assuming it. Buys: the label matches the asset and §4's trap
stops being true. **Do this one first — it is free.**

**B. Stop trusting `thumbwidth`; record the served width.** Parse `/Npx-` out of `thumburl`,
cross-check it against `image_size()` of the downloaded bytes, keep `served_w` *beside* `requested_w`,
and expose `served_w` in `/api/config` and the About payload. A few lines. Buys: the mislabelling
class of bug cannot recur, and it generalises to SVG/PDF/video renders, where the served width has
nothing to do with the request. Note the cross-check is the point — `thumbwidth` echoing the request is
a documented Wikimedia behaviour (T388792), not a relay or proxy artefact.

**C. Halve the bytes — request the step at or below the target (500).** This is the sanctioned
upstream pattern. 142,727 B vs 510,421 B is **72 % less downlink for 27 % of the pixels**. **But it is
not free.** The model would normalise a 500-wide image, i.e. *upsample* it, so the pixels the encoder
sees are worse than today's 960→640 downscale, and the width in the cache key invalidates every stored
answer. This needs the treatment the wording experiment got (§11): score the same N photos both ways
and compare **ordering**, not values. Do not ship it on the byte saving alone.

**D. Cap the long edge instead of the width.** A 2:3 portrait at 960 downloads 1.5× the pixels of a
16:9 at the same width, so choosing the bucket per aspect ratio would even the bytes out — and it
would destroy the one thing §4 relies on, "token counts are deterministic per aspect ratio".
**Not recommended** unless bytes become a real constraint.

**E. Decouple the report image from the sent image.** `thumb_bytes()` embeds *exactly* the bytes that
were sent, so option C would also shrink the thumbnails inside the PDF and the Markdown report. If C is
ever taken, decide explicitly whether the report should re-fetch a larger rendition (one extra
download per photo) or accept the smaller image.

**Do now:** A + B. Leave C alone until someone actually needs the bandwidth — 100 photos/hour × 218 KB
is ~22 MB/h, and the endpoint charges in **tokens**, which the requested width does not change.

### Done 2026-10-14: A + B implemented

**A** — `wiclient.THUMB_WIDTH` defaults to **960**, a real `THUMB_LADDER` step, alongside the new
`THUMB_LADDER` and `MODEL_MAX_WIDTH` constants. `test_thumb_width.py` asserts that the configured
width *is* a ladder step and that 640 is not, so the 640-in-a-960-bucket mistake cannot come back
silently.

**B** — `wiclient.served_width_from_url()` reads the `/Npx-` segment (handles `/page1-960px-` and
video keyframes); `resolve()` puts `requested_w` and `served_w` on every item; `_download()`
cross-checks `served_w` against the decoded bytes and sets `width_mismatch` on the item (logged and
listed in the run log) if a CDN or proxy ever serves a rendition other than the one the URL
advertises. `served_w` and `sent_px` reach the UI, the JSON and the CSV; the About panel and
`/api/config` name the ladder and `MODEL_MAX_WIDTH` instead of implying the request was honoured.

The cache key now uses the **served** width (§3.4), which is what makes A free rather than merely
correct: because 640 and 960 alias to one asset, the existing `*-640.json` entries keep working
under the new key. Verified — all 11 local entries were renamed `*-640.json` → `*-960.json`, and a
live 2-photo run came back `from_cache: true` in **0.15 s with no model calls**, `served_w: 960`,
`sent_px: 960x720` / `960x1440`, `width_mismatch: null`. `test_ui_contract.py` passes on the new
build (app boots as `thumb 960px`); the full offline suite is green.

**Canary:** if a served width ever looks wrong, run `python3 tools/probe_thumb_ladder.py [File:Title]` before
touching the app. A Wikimedia-side ladder change is exactly the kind of event that would otherwise
silently alter the images the model sees — and with `thumbwidth` echoing the request, the app would
not notice.

---

## 13. Upstream service context — `T440223` (the endpoint is new, and it moves)

**The ticket:** **[T440223 — "Deploy an open-weight decision model for classification use cases"](https://phabricator.wikimedia.org/T440223)**
· status **`Open, Needs Triage`** · Public.

It is the deployment request to the ML team for *exactly* the service this app calls: a
**decision-model** (not a chat model) on LiftWing, choosing between Cloudflare's **Clef** and a
Cygnet-type setup. Its description is the authoritative statement of the semantics this app depends
on — an input plus typed questions (yes/no, choice from a list, score on a rubric) **returning a
probability per option in a single forward pass, generating no text**. That is precisely the
`noul` / `choice` / `score` vocabulary quoted from the model card in §4 and the About panel.

**Why it belongs in this file.** Three consequences follow, and every one of them has already been
misread at least once:

1. **The service is new and being actively adjusted.** A change on the serving side shows up here as a
   change in *this app's numbers* — latency first, but scores too if the model or its image handling
   is retuned. Any such change is upstream by construction.
2. **This app is probably the heaviest consumer of it.** A 200-photo WikiPortraits run is 200
   image-bearing calls through a service chosen for low-volume classification work. So this app is
   as much a load test of the endpoint as a client of it, and an unusual result here is at least as
   likely to be evidence *for* the ML team as a bug against this code.
3. **The ticket states the target: under 1 second per image.** That is the yardstick for judging a
   slow run — not our own variance, and not the published Wikitech benchmark, which is a different
   and larger model.

The WikiPortraits work and this ticket are the same thread: the evaluation was first reported *on*
the ticket (comment 2026-10-05, attaching `clef-flash-wikiportraits-live-run-cloudflare-small.pdf`),
noting that pose, quality, eyes and face visibility worked while "fitness for infobox needs some
tweaking" — which is why §11's composite exists and why the headline question is unchanged.

**The latency record is really a record of the endpoint, not of this app:**

| when (UTC) | per-call | context |
|---|---|---|
| 2026-10-02, 2026-10-12 | **0.54 s median** (worst 6.95 s) | 62 calls — the `BASELINE_WARM_S` value |
| 2026-10-13 12:16–12:45 | **28.63 s median** (27.43–29.40, n=20) | no 429s; text-only 27.8/29.0 s, image 28.7/28.6 s |
| 2026-10-13, later | **~57 s** | the wording experiment (§11) ran entirely at this speed |
| 2026-10-14 12:39 | **0.42 s median** | 4 calls, all HTTP 200 (text 0.36/0.22 s, image 0.45/0.42 s) |

Two orders of magnitude, twice, in 48 hours. **Always date a latency number** — an undated "the
endpoint is slow/fast" in this repo is unfalsifiable, and a stale one has already caused a wrong
conclusion (§4, the dead-thread `NameError` misreported as "the endpoint degraded to >25 min/call").

**The failure mode, for recognition:** the ticket carries the server-side trace — `EngineDeadError` →
`EngineCore encountered an issue` raised in the serving container's model module
(/srv/app/model.py — that path is inside the LiftWing container, not this repo) → `vllm.v1.engine` →
**HTTP 500** on `POST /v1/models/llm-clef-flash:predict`. That is the same `EngineCore` outage recorded
in §6 for 2026-10-13. So when a run dies at the pre-flight (§3.7), or 500s rather than 429s appear,
the app is correct to stop and say so — and the evidence belongs on this ticket.

**What limits us: the `LiftWingLLM` policy** ([T426749](https://phabricator.wikimedia.org/T426749)). Every public `llm-*` endpoint
is governed by it in the REST Gateway, described upstream as "a coarse, interim limit until
cost/token-based limiting lands". As of **2026-10-14** the table is — verbatim copy in
`research/wikitech-liftwing-limits-2026-10-14.txt`:

| client class | limit | who |
|---|---|---|
| public / anonymous | **100 / hour** | anonymous, user-agent-only **and authenticated** users — a shared *per-client* budget across **all** `llm-*` models |
| **known network** | **effectively unlimited** | **WMCS — Cloud VPS and Toolforge** (CDN `x-trusted-request: A`) |
| known client | effectively unlimited | networks associated with a known client (`x-trusted-request: B`) |
| approved bot | effectively unlimited | community-approved bots (JWT auth) |

The same code therefore runs in **two different regimes**, and nearly every number in this file was
measured in the second one:

- **Deployed on Toolforge** (production) → *known network*, effectively unlimited. No external quota
  enforces `HOURLY_BUDGET`, and neither `SPACING` nor `INFLIGHT=1` is required by one either. The page
  calls this the recommended way to get the higher limit: no API key, no configuration, it follows
  purely from where the code egresses.
- **On a laptop / the development host** → *public / anonymous* → **100 calls/hour**, shared per client
  across all `llm-*` models — not per model, not per user. That is why §5's experiments and the
  `BASELINE_WARM_S` figure are conservative.

Three consequences:

1. **The `200,000 req/h` figure this file used to quote was wrong** and is removed. The page says
   "effectively unlimited" and names no number: do not cite a figure the source does not state.
2. **Token-based limiting is announced as the successor** to this interim policy. This app sends
   ~1,000-1,300 input tokens per photo and generates none (`output_tokens` is always 0), so a token
   budget would constrain it differently from a call budget — re-read this section before assuming a
   200-photo run is cheap.
3. **The self-imposed cap stays anyway.** "Unlimited" is not a licence to hammer a service that is
   still new (T440223), and a public tool with no login must not become a load harness aimed at the
   endpoint. Same shape of answer as §5: measure first, and don't.

**Confirmation of the single-client model:** the page notes that LiftWing Studio "runs on Cloud VPS (a
known network)" and that "the gateway sees Studio as a single WMCS client rather than individual
users". That is precisely this app's situation — one server origin for every visitor. It is both why
Toolforge gets the unlimited tier and why the in-app counter (§4) is the only per-user pacing that
exists.

**What to do with this, in order:**

1. Re-measure before concluding: `python3 tools/probe_latency_now.py` (4 calls). **If text-only is also
   slow, the app is innocent** — record the dated number and move on.
2. Do **not** *react* by adding retries, raising `INFLIGHT` past its default, or shortening
   `SPACING`. On the dev host that burns a genuinely shared 100 req/h budget (§3.7); on Toolforge the
   quota is lifted (§13), so the reason is courtesy rather than a cap — and neither is a reason to push
   harder on a service that is already struggling. `INFLIGHT` itself now defaults to **2** on the
   evidence in §7.1, and that is deliberately *not* a reaction: the pacing gate makes it inert at
   healthy speeds and it only overlaps calls once the endpoint passes `SPACING`. Raising it *further*
   during a bad hour is still exactly what this rule forbids.
3. Hand the measurement to the ML team on **T440223** (dated, with text-only vs image split, and the
   HTTP status). **Hand it over, do not post it** — this agent's default for Phabricator is
   read-only, and a Wikimedia account holder should file or comment in their own name. A
   ready-to-paste comment carrying the transient-503 numbers, the small-sample interval and the
   questions they raise is **`docs/MEMO-t440223-503-note-draft-2026-10-14.md`**.
4. Only then consider whether §7's probe-and-trend cron is worth building, since that is what makes
   step 3 cheap and routine.

**What this app logs — audited 2026-10-14; keep it this way.** Two layers, and only one is ours:

| layer | contains | notes |
|---|---|---|
| **Toolforge's own request log** (`/data/project/<tool>/logs/`, plus the ingress) | client **IP** and **User-Agent** | not ours to change; per the `wikimedia-security-and-privacy` skill, do **not** publish it, copy it into the repo, or ship it to any third party (Sentry/Logstash/…) |
| **the app's stdout** (container log) | `[time] "METHOD path HTTP/1.1" status -` | no IP, no User-Agent by construction (`log_request` formats only the request line), and since 2026-10-14 **no query string** (`app.redact_query()`), because a `?list=` link carries up to 4 KB of user-supplied file names |
| **the per-run log** (in memory; the UI's *Run log*) | resolution counts, per-photo scores, cache hits, retries, and the **full** gateway error body on failure | dies with the pod, so it is not a durable record; the item *row* caps its message at 160 characters |
| **`cache/*.json`** | per photo: `title`, answers, `http`, `wall_s`, `ttfb_s`, token counts | a record of *which files were scored*, not of who scored them; wiped on restart (`--mount=none`) |

So the model and the pipeline are measurable; **visitors are not identified**. No IP, no User-Agent,
no cookie, no session, no third-party analytics, and nothing is derived about the people *in* the
photographs (§8).

**If usage measurement is wanted, add counters, not richer logs** — one structured line per
completed run: photos scored, cache hits, fresh calls, 429s, upstream retries, median call time, run
wall time, and the *item count*. Never the titles, never the query, never a client attribute; that
answers "is it used, is it fast, is it failing" with nothing personal in it. Retention is bounded
either way: the container log rotates on the platform, and a counters file inside the pod spans one
pod lifetime at most (`--mount=none`), so a real trend needs the NFS mount (§7.4) or the platform's
own log retention.

**One caution.** Because this app is a heavy consumer of a young service, "the app is fine" is not
the same as "the numbers are stable". Latency is the *visible* churn; if the serving stack's image
preprocessing or the model build changes, the probabilities can move without any error being
returned — which would invalidate comparisons against cached answers. §4's schema hash covers *our*
prompt changes, not *their* model changes. If a rerun of a cached photo ever disagrees with its
stored answer, suspect the service first and re-check this ticket.
