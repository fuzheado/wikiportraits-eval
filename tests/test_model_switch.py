#!/usr/bin/env python3
"""Offline tests for the model switch (`CLEF_MODEL`): llm-clef-flash vs llm-clef-omni.

Every assertion here encodes a difference measured on the live endpoints on 2026-12-20, not a
preference:

  * clef-omni has its own endpoint path — it is served on structured-decisions (systemone), and
    there is no `:predict` for it;
  * clef-omni answers bare base64 images with HTTP 400 ("The URL must be either a HTTP, data or
    file URL"), so `images[]` must carry a `data:` URL there — clef-flash takes raw base64;
  * clef-omni rejects an unknown question field (`text`) with 400, and the pre-flight probe used to
    send `text` instead of `instructions` — clef-flash silently ignored it;
  * the cache key must carry the model, because SCHEMA_HASH is identical for both models and a
    shared filename would serve one model's answers as the other's.

No network: urlopen is replaced and the model is switched by patching wiclient's module globals,
which is how the real app resolves the active model too.
"""
import base64
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # this file is in tests/
sys.path.insert(0, ROOT)

import core
import reports
import wiclient

FAIL = []


def check(name, got, want):
    ok = got == want
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got {got!r}" + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAIL.append(name)


def check_true(name, cond, detail=""):
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + ("" if cond else f"  {detail}"))
    if not cond:
        FAIL.append(name)


# A JPEG-shaped prefix, base64'd: /9j/ is the start of every JFIF file.
JPEG_B64 = base64.b64encode(b"\xff\xd8\xff\xe0" + b"\x00" * 40).decode()
PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 40).decode()

SAVED = (wiclient.MODEL, wiclient.LIFTWING, wiclient.MODEL_MAX_WIDTH)


def use(name):
    """Point the client at a model the way CLEF_MODEL does at import time."""
    wiclient.MODEL = name
    wiclient.LIFTWING = wiclient.MODELS[name]["endpoint"]
    wiclient.MODEL_MAX_WIDTH = wiclient.MODELS[name]["encoder_width"]


def restore():
    wiclient.MODEL, wiclient.LIFTWING, wiclient.MODEL_MAX_WIDTH = SAVED


# This file's own assertions must not depend on the CLEF_MODEL this shell happens to export — it
# switches models explicitly below, and restores SAVED at the end.
use(wiclient.DEFAULT_MODEL)

print("the registry")
check("default model is clef-flash", wiclient.DEFAULT_MODEL, "llm-clef-flash")
check("both models are described", sorted(wiclient.MODELS), ["llm-clef-flash", "llm-clef-omni"])

# CLEF_MODEL is read at import; the only honest way to test that is a fresh interpreter.
import subprocess  # noqa: E402

_omni_env = dict(os.environ, CLEF_MODEL="llm-clef-omni")
_p = subprocess.run([sys.executable, "-c",
                     "import wiclient; print(wiclient.MODEL); print(wiclient.LIFTWING)"],
                    cwd=ROOT, env=_omni_env, capture_output=True, text=True, timeout=60)
_lines = _p.stdout.strip().splitlines() or ["", ""]
check("CLEF_MODEL=llm-clef-omni at import selects omni", _lines[0], "llm-clef-omni")
check("… and switches the endpoint with it", _lines[1],
      "https://api.wikimedia.org/service/lw/inference/v1/models/llm-clef-omni/openai/v1/systemone")
_p2 = subprocess.run([sys.executable, "-c", "import wiclient"], cwd=ROOT, timeout=60,
                     env=dict(os.environ, CLEF_MODEL="nope"), capture_output=True, text=True)
check("an unknown CLEF_MODEL fails fast at import", bool(_p2.returncode and "nope" in _p2.stderr),
      True)
check("flash endpoint is the KServe :predict path",
      wiclient.MODELS["llm-clef-flash"]["endpoint"].endswith("/llm-clef-flash:predict"), True)
check("omni endpoint is the systemone path",
      wiclient.MODELS["llm-clef-omni"]["endpoint"].endswith(
          "/llm-clef-omni/openai/v1/systemone"), True)
check_true("no :predict for omni",
           ":predict" not in wiclient.MODELS["llm-clef-omni"]["endpoint"])

print("\nimage encoding — measured: omni rejects bare base64 with 400")
check("flash takes raw base64", wiclient.encode_image(JPEG_B64, "llm-clef-flash"), JPEG_B64)
check("omni gets a data: URL",
      wiclient.encode_image(JPEG_B64, "llm-clef-omni")[:23],
      "data:image/jpeg;base64,")
check_true("omni's data: URL carries the unchanged payload",
           wiclient.encode_image(JPEG_B64, "llm-clef-omni").endswith(JPEG_B64))
check("omni's MIME comes from the bytes (PNG)",
      wiclient.encode_image(PNG_B64, "llm-clef-omni")[:22], "data:image/png;base64,")
check("an unknown magic falls back to jpeg",
      wiclient.encode_image(base64.b64encode(b"\x00" * 44).decode(), "llm-clef-omni")[:23],
      "data:image/jpeg;base64,")


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload
        self.status = 200
        self.headers = {}

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


CAPTURED = {}
REAL_URLOPEN = wiclient.urllib.request.urlopen


def fake_urlopen(req, timeout=None):
    CAPTURED["url"] = req.full_url
    CAPTURED["body"] = json.loads(req.data.decode())
    return _FakeResponse(json.dumps({
        "answers": {}, "usage": {"input_tokens": 1, "output_tokens": 0},
        "model": CAPTURED["body"].get("model")}).encode())


wiclient.urllib.request.urlopen = fake_urlopen
try:
    budget = wiclient.Budget()

    print("\nthe scoring call the app actually sends")
    use("llm-clef-omni")
    wiclient.score_image(JPEG_B64, budget)
    check("omni posts to the systemone endpoint", CAPTURED["url"],
          wiclient.MODELS["llm-clef-omni"]["endpoint"])
    check("omni body names the model", CAPTURED["body"]["model"], "llm-clef-omni")
    check("omni body's image is a data: URL", CAPTURED["body"]["images"][0][:23],
          "data:image/jpeg;base64,")
    check("the question schema is unchanged", CAPTURED["body"]["questions"], wiclient.QUESTIONS)

    use("llm-clef-flash")
    wiclient.score_image(JPEG_B64, budget)
    check("flash posts to the :predict endpoint", CAPTURED["url"],
          wiclient.MODELS["llm-clef-flash"]["endpoint"])
    check("flash body names the model", CAPTURED["body"]["model"], "llm-clef-flash")
    check("flash body's image is still raw base64", CAPTURED["body"]["images"][0], JPEG_B64)

    print("\nthe pre-flight probe")
    use("llm-clef-omni")
    res = wiclient.probe_endpoint(timeout=5)
    check("probe hits omni's endpoint", CAPTURED["url"], wiclient.MODELS["llm-clef-omni"]["endpoint"])
    check("probe body names omni", CAPTURED["body"]["model"], "llm-clef-omni")
    q = CAPTURED["body"]["questions"]["q"]
    check("probe sends `instructions` (omni 400s on `text`)",
          ("instructions" in q, "text" in q), (True, False))
    check("a 200 probe reports ok", res.get("ok"), True)
finally:
    wiclient.urllib.request.urlopen = REAL_URLOPEN

print("\nthe cache key carries the model")
tmp = tempfile.mkdtemp(prefix="wpc_model_")
old_dir = core.CACHE_DIR
core.CACHE_DIR = tmp
try:
    use("llm-clef-flash")
    p_flash = core.cache_path(123, "abc")
    check("flash keeps the pre-existing filename (old caches stay valid)",
          os.path.basename(p_flash), f"commons.wikimedia.org-123-abc-{wiclient.SCHEMA_HASH}-"
          f"{wiclient.THUMB_WIDTH}.json")
    use("llm-clef-omni")
    p_omni = core.cache_path(123, "abc")
    check("omni gets its own file",
          os.path.basename(p_omni), f"commons.wikimedia.org-123-abc-{wiclient.SCHEMA_HASH}-"
          f"{wiclient.THUMB_WIDTH}-llm-clef-omni.json")
    check_true("the two models never share a cache file", p_flash != p_omni)
    check("cache_get under omni does not see a flash file", core.cache_get(123, "abc"), None)
finally:
    core.CACHE_DIR = old_dir

print("\nAbout, reports and /api/config say which model answered")
use("llm-clef-omni")
ab = core.about_payload()
req = ab.get("request") or {}
check("about.request.model", req.get("model"), "llm-clef-omni")
check("about.request.endpoint", req.get("endpoint"), wiclient.MODELS["llm-clef-omni"]["endpoint"])
check("about.request.model_max_width is None (no 640 normalisation)",
      req.get("model_max_width"), None)
check("about sources cite the omni card", ab.get("sources")[0],
      "https://huggingface.co/Cloudflare/clef-omni")
html = " ".join(f"{s.get('title') or ''} {s.get('html') or ''}" for s in ab.get("sections") or [])
check_true("about names omni", "llm-clef-omni" in html)
check_true("about no longer claims clef-flash", "clef-flash" not in html,
           "found clef-flash in the About sections")
check_true("about states the reproducibility caveat", "not</b> bit-stable" in html
           or "not bit-stable" in html)
check_true("about no longer claims 640 normalisation for omni",
           "normalises everything to" not in html)

md = reports.build_md([], {})
check_true("the method block names omni", "Model: llm-clef-omni" in md)
check_true("the method block no longer says clef-flash", "clef-flash" not in md)
js_doc = json.loads(reports.build_json([], {}))
check("JSON report model", js_doc.get("model"), "llm-clef-omni")
check("JSON report endpoint", js_doc.get("endpoint"),
      wiclient.MODELS["llm-clef-omni"]["endpoint"])

status, ctype, payload, _ = core.route("GET", "/api/config", b"", "")
cfg = json.loads(payload)
check("/api/config model", cfg.get("model"), "llm-clef-omni")
check("/api/config encoder width", (cfg.get("thumbnail") or {}).get("model_max_width"), None)

use("llm-clef-flash")
ab = core.about_payload()
html = " ".join(f"{s.get('title') or ''} {s.get('html') or ''}" for s in ab.get("sections") or [])
check("back on flash: about names flash", (
    (ab.get("request") or {}).get("model"), "clef-flash" in html), ("llm-clef-flash", True))
check("back on flash: encoder width 640 again",
      (ab.get("request") or {}).get("model_max_width"), 640)
restore()

print()
print(f"FAILURES: {len(FAIL)}")
if FAIL:
    print("  " + "\n  ".join(FAIL))
sys.exit(1 if FAIL else 0)
