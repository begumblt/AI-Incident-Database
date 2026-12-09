#!/usr/bin/env python3
"""Shared machinery for the local previews: safe builds, serving, watching, live reload.

Entry points (use these, not this module):
    python3 scripts/preview.py         # reviewed records -> preview/published/, serve, watch
    python3 scripts/draft_preview.py   # reviewed + drafts -> preview/drafts/, serve, watch
    python3 scripts/draft_build.py     # reviewed + drafts -> preview/drafts/, build and check once

Everything lands in the git-ignored preview/; docs/ (the release, scripts/build.py) is
never touched. A build goes to a scratch folder inside preview/ and replaces the
served folder only if it builds and passes check_site, so a failed build never
leaves a broken preview behind.

Watching rebuilds on every change in content/, scripts/ or assets/. Each rebuild
runs in a fresh process, so changes to the build scripts apply too. Open pages
reload by themselves; when a rebuild fails they show the errors in a banner.
"""
from __future__ import annotations

import argparse
import fcntl
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
import check_site  # noqa: E402
import serve  # noqa: E402

PREVIEW_ROOT = build.ROOT / "preview"  # git-ignored
MODES = {
    # mode: (output folder, include drafts, what it holds)
    "drafts": (PREVIEW_ROOT / "drafts", True, "reviewed records and drafts"),
    "published": (PREVIEW_ROOT / "published", False, "reviewed records only, as released"),
}
WATCHED = ("content", "scripts", "assets")
IGNORED_PARTS = {"__pycache__"}
POLL_SECONDS = 0.5
SETTLE_SECONDS = 0.3   # wait for a burst of saves to finish before rebuilding
DEFAULT_PORT = 8000    # without --port, the first free port from here is used
PORT_TRIES = 20
RELOAD_PATH = serve.PREFIX + "/__reload"


def rel(path: Path) -> str:
    return str(path.relative_to(build.ROOT))


# --------------------------------------------------------------------------
# Building
# --------------------------------------------------------------------------

@contextmanager
def build_lock(mode: str):
    """Both sessions may build the same preview; the lock stops builds overlapping."""
    PREVIEW_ROOT.mkdir(exist_ok=True)
    with open(PREVIEW_ROOT / f".{mode}.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def build_and_check(mode: str) -> int:
    """Build `mode` into a scratch folder; swap it in only if the build and check pass."""
    out_dir, include_drafts, _ = MODES[mode]
    with build_lock(mode):
        staging = Path(tempfile.mkdtemp(prefix=f".build-{mode}-", dir=PREVIEW_ROOT))
        old = PREVIEW_ROOT / f".old-{mode}"
        try:
            build.build(staging, include_drafts=include_drafts)
            status = check_site.check(staging)
            if status:
                print(f"{rel(out_dir)}/ left unchanged (check failed)", file=sys.stderr)
                return status
            shutil.rmtree(old, ignore_errors=True)
            if out_dir.exists():
                out_dir.rename(old)
            staging.rename(out_dir)
            print(f"Updated {rel(out_dir)}/")
            return 0
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(old, ignore_errors=True)


# --------------------------------------------------------------------------
# Serving with live reload
# --------------------------------------------------------------------------

class State:
    """What open pages poll: a build counter and the last failure, if any."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.version = 0
        self.error = ""

    def set(self, ok: bool, output: str) -> None:
        with self.lock:
            if ok:
                self.version += 1
                self.error = ""
            else:
                self.error = output

    def json(self) -> bytes:
        with self.lock:
            return json.dumps({"version": self.version, "error": self.error}).encode()


RELOAD_SCRIPT = """<script>
(() => {
  let seen = null, banner = null;
  async function poll() {
    try {
      const r = await fetch(%(url)s, {cache: "no-store"});
      const s = await r.json();
      if (seen !== null && s.version !== seen) { location.reload(); return; }
      seen = s.version;
      if (s.error && !banner) {
        banner = document.createElement("pre");
        banner.style.cssText = "position:fixed;inset:auto 0 0 0;max-height:40vh;overflow:auto;" +
          "margin:0;padding:12px 16px;background:#7a1020;color:#fff;font:13px/1.4 monospace;" +
          "white-space:pre-wrap;z-index:99999";
        document.body.append(banner);
      }
      if (banner) {
        if (s.error) banner.textContent = "Preview build failed; showing the last good build.\\n\\n" + s.error;
        else { banner.remove(); banner = null; }
      }
    } catch (e) { /* server restarting */ }
    setTimeout(poll, 700);
  }
  poll();
})();
</script>"""


class PreviewHandler(serve.Handler):
    """serve.Handler plus: no caching and, when watching, a reload endpoint and script."""

    def __init__(self, *args, state: State | None, **kwargs):
        self.state = state
        super().__init__(*args, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send(self, body: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if self.state is not None:
            if path == RELOAD_PATH:
                self._send(self.state.json(), "application/json")
                return
            if path.startswith(serve.PREFIX + "/") and path.endswith(("/", ".html")):
                file = Path(self.directory) / path[len(serve.PREFIX) + 1:]
                if file.is_dir():
                    file = file / "index.html"
                if file.is_file():
                    html = file.read_text(encoding="utf-8")
                    script = RELOAD_SCRIPT % {"url": json.dumps(RELOAD_PATH)}
                    html = (html.replace("</body>", script + "</body>", 1)
                            if "</body>" in html else html + script)
                    self._send(html.encode("utf-8"), "text/html; charset=utf-8")
                    return
        super().do_GET()

    def log_message(self, fmt, *args):  # keep the terminal for build output
        pass


def open_server(out_dir: Path, port: int | None, state: State | None):
    handler = functools.partial(PreviewHandler, directory=str(out_dir), state=state)
    ports = [port] if port else range(DEFAULT_PORT, DEFAULT_PORT + PORT_TRIES)
    for p in ports:
        try:
            return http.server.ThreadingHTTPServer(("127.0.0.1", p), handler)
        except OSError as exc:
            last = exc
    if port:
        sys.exit(f"Port {port} is not free ({last.strerror}). Stop the other server or "
                 "leave out --port to pick a free one.")
    sys.exit(f"No free port in {DEFAULT_PORT}-{DEFAULT_PORT + PORT_TRIES - 1}.")


# --------------------------------------------------------------------------
# Watching
# --------------------------------------------------------------------------

def snapshot() -> dict[str, tuple[int, int]]:
    files = {}
    for top in WATCHED:
        for p in (build.ROOT / top).rglob("*"):
            if p.is_file() and not IGNORED_PARTS & set(p.parts):
                try:
                    st = p.stat()
                except FileNotFoundError:
                    continue
                files[rel(p)] = (st.st_mtime_ns, st.st_size)
    return files


def rebuild(mode: str, state: State, reason: str) -> None:
    """Build in a fresh process, so edits to the build scripts take effect."""
    print(f"\n[{time.strftime('%H:%M:%S')}] {reason}: rebuilding…", flush=True)
    proc = subprocess.run([sys.executable, __file__, "--build-only", mode], cwd=build.ROOT,
                          capture_output=True, text=True)
    output = (proc.stdout + proc.stderr).strip()
    if output:
        print(output, flush=True)
    if proc.returncode == 0:
        print("  ok, open pages reload", flush=True)
        state.set(True, "")
    else:
        problems = [l for l in output.splitlines()
                    if l.startswith(("ERROR", "Build failed", "Traceback")) or "Error" in l]
        state.set(False, "\n".join(problems) or output)
        print("  FAILED, still serving the last good build", flush=True)


def watch_loop(mode: str, state: State) -> None:
    last = snapshot()
    while True:
        time.sleep(POLL_SECONDS)
        now = snapshot()
        if now == last:
            continue
        while True:  # let a burst of saves settle
            time.sleep(SETTLE_SECONDS)
            settled = snapshot()
            if settled == now:
                break
            now = settled
        diff = sorted(k for k in last.keys() | now.keys() if last.get(k) != now.get(k))
        last = now
        rebuild(mode, state, ", ".join(diff[:3]) + (f" and {len(diff) - 3} more" if len(diff) > 3 else ""))


# --------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------

def run_preview(mode: str, doc: str) -> None:
    """Build, serve and (by default) watch. Used by preview.py and draft_preview.py."""
    out_dir, _, holds = MODES[mode]
    ap = argparse.ArgumentParser(description=doc.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=doc)
    ap.add_argument("--port", type=int,
                    help=f"port to serve on (default: first free from {DEFAULT_PORT})")
    ap.add_argument("--no-watch", action="store_true", help="serve without rebuilding on changes")
    ap.add_argument("--no-serve", action="store_true", help="build and check once, then exit")
    args = ap.parse_args()

    if args.no_serve:
        sys.exit(build_and_check(mode))

    state = None if args.no_watch else State()
    server = open_server(out_dir, args.port, state)
    if state:
        rebuild(mode, state, "start")
    elif build_and_check(mode):
        print("Build failed; serving the last good build, if any.", file=sys.stderr)
    host, port = server.server_address[:2]
    print(f"\nServing {rel(out_dir)}/ ({holds}) at http://{host}:{port}{serve.PREFIX}/"
          + (f"\nWatching {', '.join(WATCHED)}/ — pages reload on change." if state else "")
          + "  (Ctrl+C to stop)", flush=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        if state:
            watch_loop(mode, state)
        else:
            threading.Event().wait()
    except KeyboardInterrupt:
        print()
    finally:
        server.shutdown()


def main() -> None:
    """Internal: `preview_server.py --build-only MODE`, used for rebuilds in a fresh process."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-only", choices=sorted(MODES), required=True)
    sys.exit(build_and_check(ap.parse_args().build_only))


if __name__ == "__main__":
    main()
