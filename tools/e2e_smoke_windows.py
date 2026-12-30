#!/usr/bin/env python3
"""Real-binary Windows E2E smoke test and fresh screenshot capture for SlideStrike.

Launches the compiled `slidestrike.exe` with an isolated profile and authenticated
loopback control channel (`--control` / `--control-token`), drives real user workflows,
audits the live accessibility tree for brand hygiene and dead controls, verifies
save/export/reopen and slide-show flows, and captures fresh Dark + Light screenshots
into `docs/screenshots/` and `docs/assets/`.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXE = Path(r"C:\Dev\cargo-target\impeccable-SlideStrike\debug\slidestrike.exe")
DEFAULT_SCREENSHOTS_DIR = REPO_ROOT / "docs" / "screenshots"
DEFAULT_ASSETS_DIR = REPO_ROOT / "docs" / "assets"

FORBIDDEN_BRAND_SUBSTRINGS = (
    "DeckCraft",
    "ArtCraft",
    "EffectCraft",
    "PdfCraft",
    "OBS Studio",
)

FORBIDDEN_DEAD_CONTROLS = (
    "Ink to Text",
    "Ink to Math",
    "Screenshot",
    "Translate",
    "Cameo",
    "Check for Updates",
)

FORBIDDEN_UNICODE_LABELS = (
    "◀ Previous",
    "Next ▶",
    "■ Stop",
    "▶ Play",
    "★ ",
)


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class ControlClient:
    """Authenticated JSON-lines client for SlideStrike's loopback control server."""

    def __init__(self, port: int, token: str, timeout: float = 30.0) -> None:
        self.port = port
        self.token = token
        self.timeout = timeout
        self._next_id = 1
        self._sock: socket.socket | None = None
        self._reader: Any = None

    def connect(self, deadline_s: float = 25.0) -> None:
        end = time.monotonic() + deadline_s
        last_err: Exception | None = None
        while time.monotonic() < end:
            try:
                sock = socket.create_connection(("127.0.0.1", self.port), timeout=2.0)
                sock.settimeout(self.timeout)
                self._sock = sock
                self._reader = sock.makefile("rb")
                self.call("auth", {"token": self.token})
                return
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                self.close()
                time.sleep(0.25)
        raise RuntimeError(f"Could not connect/authenticate to SlideStrike on 127.0.0.1:{self.port}: {last_err}")

    def close(self) -> None:
        if self._reader is not None:
            try:
                self._reader.close()
            except Exception:  # noqa: BLE001
                pass
            self._reader = None
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:  # noqa: BLE001
                pass
            self._sock = None

    def call_raw(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self._sock is not None and self._reader is not None
        req_id = self._next_id
        self._next_id += 1
        payload = {"id": req_id, "method": method, "params": params or {}}
        raw = (json.dumps(payload) + "\n").encode("utf-8")
        self._sock.sendall(raw)
        while True:
            line = self._reader.readline()
            if not line:
                raise RuntimeError(f"Connection closed waiting for reply to {method} (id={req_id})")
            reply = json.loads(line.decode("utf-8"))
            if reply.get("id") == req_id:
                return reply

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        reply = self.call_raw(method, params)
        if not reply.get("ok"):
            raise RuntimeError(f"{method} failed: {reply.get('error')}")
        return reply.get("result")

    def execute(self, command: str, params: dict[str, Any] | None = None) -> Any:
        return self.call("engine.execute", {"command": command, "params": params or {}})


def iter_tree_strings(node: Any) -> list[str]:
    out: list[str] = []
    if isinstance(node, dict):
        for key in ("label", "name", "value", "description", "title"):
            val = node.get(key)
            if isinstance(val, str) and val:
                out.append(val)
        for val in node.values():
            if isinstance(val, (dict, list)):
                out.extend(iter_tree_strings(val))
    elif isinstance(node, list):
        for item in node:
            out.extend(iter_tree_strings(item))
    return out


def audit_access_tree(tree: Any, context: str, check_record_tab: bool = False) -> None:
    strings = iter_tree_strings(tree)
    for text in strings:
        for bad in FORBIDDEN_BRAND_SUBSTRINGS:
            if bad in text:
                raise AssertionError(f"[{context}] Brand leak {bad!r} found in UI string: {text!r}")
        for dead in FORBIDDEN_DEAD_CONTROLS:
            if text == dead or text.startswith(f"{dead} "):
                raise AssertionError(f"[{context}] Dead/stub control {dead!r} found in UI: {text!r}")
        if check_record_tab and text == "Record":
            raise AssertionError(f"[{context}] Placeholder 'Record' tab/button found in UI")
        for glyph in FORBIDDEN_UNICODE_LABELS:
            if glyph in text:
                raise AssertionError(f"[{context}] Raw Unicode UI glyph {glyph!r} found in: {text!r}")


def capture_windows_hwnd_png(title: str, dest: Path) -> tuple[int, int]:
    """Capture a live Windows secondary viewport (e.g. Presenter View) via DWM PrintWindow.

    Upstream eframe's wgpu `render_immediate_viewport` passes an empty screenshot callback vec,
    so secondary immediate viewports cannot complete `ViewportCommand::Screenshot`; Win32
    `PrintWindow(..., PW_CLIENTONLY | PW_RENDERFULLCONTENT)` captures the live GPU-rendered
    client area directly without third-party dependencies.
    """
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    hwnd = user32.FindWindowW(None, title)
    if not hwnd:
        raise AssertionError(f"Windows HWND not found for title {title!r}")
    rect = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise AssertionError(f"GetClientRect failed for {title!r}")
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w <= 0 or h <= 0:
        raise AssertionError(f"Window {title!r} has empty client rect: {w}x{h}")
    hdc_win = user32.GetDC(hwnd)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
    old = gdi32.SelectObject(hdc_mem, hbmp)
    try:
        # PW_CLIENTONLY (1) | PW_RENDERFULLCONTENT (2) = 3
        if not user32.PrintWindow(hwnd, hdc_mem, 3):
            raise AssertionError(f"PrintWindow failed for {title!r}")

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wt.DWORD),
                ("biWidth", wt.LONG),
                ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD),
            ]

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0
        buf = (ctypes.c_ubyte * (w * h * 4))()
        if not gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), 0):
            raise AssertionError(f"GetDIBits failed for {title!r}")
    finally:
        gdi32.SelectObject(hdc_mem, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(hwnd, hdc_win)

    raw = bytearray()
    mv = memoryview(buf)
    stride = w * 4
    sample_values: set[int] = set()
    for y in range(h):
        row = mv[y * stride : (y + 1) * stride]
        raw.append(0)
        rgb = bytearray(w * 3)
        rgb[0::3] = row[2::4]
        rgb[1::3] = row[1::4]
        rgb[2::3] = row[0::4]
        if y % 32 == 0:
            sample_values.update(rgb[::48])
        raw.extend(rgb)
    if len(sample_values) < 8:
        raise AssertionError(f"Captured window {title!r} appears blank/uniform (distinct samples={len(sample_values)})")

    def png_chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + png_chunk(b"IEND", b"")
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(png)
    return (w, h)


def settle(client: ControlClient, delay_s: float = 0.25) -> None:
    time.sleep(delay_s)
    client.call("ui.inspect")


def capture_png(client: ControlClient, dest: Path, extra_copy: Path | None = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    settle(client, 0.35)
    res = client.call("ui.screenshot", {"path": str(dest)})
    if not dest.exists() or dest.stat().st_size < 5_000:
        raise AssertionError(f"Screenshot {dest} missing or unexpectedly small: {res}")
    if extra_copy is not None:
        extra_copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest, extra_copy)
    print(f"  [CAPTURE] {dest.relative_to(REPO_ROOT)} ({res.get('width')}x{res.get('height')})")


def run_smoke(exe: Path, screenshots_dir: Path, assets_dir: Path, refresh_assets: bool) -> None:
    if not exe.exists():
        raise FileNotFoundError(f"SlideStrike binary not found: {exe}")

    port = pick_free_port()
    token = secrets.token_hex(32)
    env = os.environ.copy()
    env["DECKCRAFT_NO_PREFS"] = "1"
    env["DECKCRAFT_NO_RECOVERY"] = "1"
    env["DECKCRAFT_NO_AUDIO"] = "1"

    tmp_dir = Path(tempfile.mkdtemp(prefix="slidestrike-e2e-"))
    stderr_path = tmp_dir / "stderr.log"
    stderr_file = stderr_path.open("wb")
    proc = subprocess.Popen(
        [str(exe), "--sample", "--control", str(port), "--control-token", token],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=stderr_file,
    )
    client = ControlClient(port, token)
    try:
        print(f"1. Launching {exe.name} --sample on 127.0.0.1:{port} ...")
        client.connect(deadline_s=30.0)
        client.call("app.focusWindow")
        client.call("ui.resize", {"width": 1440, "height": 900})
        settle(client, 0.5)

        ui_state = client.call("ui.inspect")
        doc_state = client.call("document.inspect")
        slides = doc_state.get("slides", [])
        if len(slides) != 8:
            raise AssertionError(f"Expected 8-slide sample deck, got {len(slides)} slides")
        print(f"  [OK] Sample loaded cleanly: {len(slides)} slides, window={ui_state.get('window')}")

        # Pick a rich slide with a selectable shape for Format Shape / Shape Format captures.
        format_slide_idx = 0
        format_shape_id = None
        for idx in range(len(slides)):
            slide_info = client.execute("slide.inspect", {"index": idx})
            for sh in slide_info.get("shapes", []):
                if sh.get("kind") == "shape" and sh.get("id") is not None:
                    format_slide_idx = idx
                    format_shape_id = sh["id"]
                    break
            if format_shape_id is not None:
                break

        print("2. Capturing fresh Dark + Light screenshots (1440x900 and narrow 960x633) ...")
        # 2a. Dark workspace (Slide 1, Home tab)
        client.execute("slide.go", {"index": 0})
        client.execute("edit.deselect", {})
        client.call("ui.set", {"dark": True, "view": "normal", "tab": "Home", "pane": None, "notes": True})
        capture_png(
            client,
            screenshots_dir / "slidestrike-dark-workspace.png",
            assets_dir / "slidestrike-dark-mode.png" if refresh_assets else None,
        )

        # 2b. Dark Format Shape pane (gradient fill on a shape so swatches + 4x2 directions show!)
        client.execute("slide.go", {"index": format_slide_idx})
        if format_shape_id is not None:
            client.execute("edit.select", {"ids": [format_shape_id]})
        client.call("ui.set", {"dark": True, "view": "normal", "tab": "Home", "pane": "format", "formatTab": "fill", "notes": False})
        capture_png(client, screenshots_dir / "slidestrike-dark-format-pane.png")

        # 2c. Dark Slide Sorter (shows all 8 slides + clean standard Home tab)
        client.execute("edit.deselect", {})
        client.call("ui.set", {"dark": True, "view": "sorter", "tab": "Home", "pane": None})
        capture_png(client, screenshots_dir / "slidestrike-dark-slide-sorter.png")

        # 2d. Dark Backstage File > About
        client.execute("app.backstage", {"page": "about", "on": True})
        capture_png(client, screenshots_dir / "slidestrike-dark-backstage.png")
        client.execute("app.backstage", {"on": False})
        settle(client, 0.2)

        # 2e. Light workspace (Slide 1, Home tab)
        client.execute("slide.go", {"index": 0})
        client.execute("edit.deselect", {})
        client.call("ui.set", {"dark": False, "view": "normal", "tab": "Home", "pane": None, "notes": True})
        capture_png(
            client,
            screenshots_dir / "slidestrike-light-workspace.png",
            assets_dir / "slidestrike-workspace.png" if refresh_assets else None,
        )

        # 2f. Light Format Shape pane (show Solid fill swatch + Line swatch + Transparency slider)
        client.execute("slide.go", {"index": format_slide_idx})
        if format_shape_id is not None:
            client.execute("edit.select", {"ids": [format_shape_id]})
        client.call("ui.set", {"dark": False, "view": "normal", "tab": "Home", "pane": "format", "formatTab": "fill", "notes": False})
        capture_png(
            client,
            screenshots_dir / "slidestrike-light-format-pane.png",
            assets_dir / "slidestrike-format-pane.png" if refresh_assets else None,
        )

        # 2g. Shape Format contextual tab (Dark so it highlights Spotify dark + Strike Orange too, or Light for docs/assets)
        client.call("ui.set", {"dark": True, "view": "normal", "tab": "Shape Format", "pane": None, "notes": True})
        capture_png(
            client,
            screenshots_dir / "slidestrike-dark-shape-format.png",
            assets_dir / "slidestrike-shape-format.png" if refresh_assets else None,
        )

        # 2h. Light Slide Sorter (refreshes docs/assets/slidestrike-slide-sorter.png with clean Home tab)
        client.execute("edit.deselect", {})
        client.call("ui.set", {"dark": False, "view": "sorter", "tab": "Home", "pane": None})
        capture_png(
            client,
            screenshots_dir / "slidestrike-light-slide-sorter.png",
            assets_dir / "slidestrike-slide-sorter.png" if refresh_assets else None,
        )

        # 2i. Narrow desktop 960x633 (Dark mode, Home tab — verifies ribbon overflow chevron & scroll)
        client.execute("slide.go", {"index": 0})
        client.execute("edit.deselect", {})
        client.call("ui.set", {"dark": True, "view": "normal", "tab": "Home", "pane": None, "notes": True})
        client.call("ui.resize", {"width": 960, "height": 633})
        settle(client, 0.45)
        capture_png(
            client,
            screenshots_dir / "slidestrike-narrow-960x633.png",
            assets_dir / "slidestrike-native-windows.png" if refresh_assets else None,
        )

        # Restore full desktop size
        client.call("ui.resize", {"width": 1440, "height": 900})
        settle(client, 0.35)

        print("3. Sweeping all ribbon tabs, side panes, Backstage pages, dialogs & Command Palette ...")
        tabs = ["Home", "Insert", "Draw", "Design", "Transitions", "Animations", "Slide Show", "Review", "View"]
        for tab in tabs:
            client.call("ui.set", {"tab": tab, "pane": None})
            settle(client, 0.1)
            tree = client.call("ui.accessTree")
            audit_access_tree(tree, f"tab:{tab}", check_record_tab=True)

        if format_shape_id is not None:
            client.execute("slide.go", {"index": format_slide_idx})
            client.execute("edit.select", {"ids": [format_shape_id]})
            client.call("ui.set", {"tab": "Shape Format"})
            settle(client, 0.1)
            audit_access_tree(client.call("ui.accessTree"), "tab:Shape Format")

        for pane in ("format", "animation", "selection", "comments", "designer", "background"):
            client.call("ui.set", {"pane": pane})
            settle(client, 0.1)
            audit_access_tree(client.call("ui.accessTree"), f"pane:{pane}")
        client.call("ui.set", {"pane": None})

        for page in ("home", "info", "saveAs", "print", "export", "about"):
            client.execute("app.backstage", {"page": page, "on": True})
            settle(client, 0.12)
            audit_access_tree(client.call("ui.accessTree"), f"backstage:{page}")
        client.execute("app.backstage", {"on": False})

        # Preferences dialog (verify System/Light/Dark appearance picker & live rollback)
        client.execute("app.preferences", {})
        settle(client, 0.25)
        capture_png(client, screenshots_dir / "slidestrike-dark-preferences.png")
        prefs_tree = client.call("ui.accessTree")
        audit_access_tree(prefs_tree, "dialog:preferences")
        prefs_strings = set(iter_tree_strings(prefs_tree))
        for opt in ("Appearance", "System", "Light", "Dark"):
            if opt not in prefs_strings:
                raise AssertionError(f"Preferences missing appearance choice '{opt}': {sorted(prefs_strings)}")
        client.call("ui.dialog.set", {"dialog": "top", "field": "appearance", "value": "system"})
        settle(client, 0.1)
        assert client.call("ui.inspect")["ui"].get("brightness") == "system", "Preferences failed to preview System appearance"
        client.call("ui.dialog.cancel", {"dialog": "top"})
        settle(client, 0.1)
        assert client.call("ui.inspect")["ui"].get("brightness") == "dark", "Cancelling Preferences did not restore Dark appearance"

        # About dialog
        client.execute("app.about", {})
        settle(client, 0.15)
        audit_access_tree(client.call("ui.accessTree"), "dialog:about")
        client.call("ui.dialog.close", {"dialog": "top"})
        settle(client, 0.1)

        # Command Palette check (must not contain Check for Updates or DeckCraft)
        client.call("ui.set", {"palette": {"query": "Updates"}})
        settle(client, 0.15)
        audit_access_tree(client.call("ui.accessTree"), "palette:Updates")
        client.call("ui.set", {"palette": {"query": "About"}})
        settle(client, 0.15)
        palette_tree = client.call("ui.accessTree")
        audit_access_tree(palette_tree, "palette:About")
        if "About SlideStrike" not in iter_tree_strings(palette_tree):
            raise AssertionError("Expected 'About SlideStrike' in Command Palette")
        # First Escape clears the search query; second Escape closes the palette.
        for _ in range(3):
            if not client.call("ui.inspect").get("palette"):
                break
            client.call("ui.key", {"key": "Escape"})
            settle(client, 0.1)
        assert not client.call("ui.inspect").get("palette"), "Command Palette did not close"
        print("  [OK] Zero brand leaks, zero dead stubs, zero raw Unicode glyphs across all UI surfaces")

        print("4. Running full authoring round-trip (new deck, shapes, text, equation, table, chart, undo/redo) ...")
        client.execute("file.new", {})
        settle(client, 0.15)
        doc_new = client.call("document.inspect")
        assert len(doc_new.get("slides", [])) == 1, "Expected 1 slide in new presentation"

        rect_res = client.execute("shape.insert", {"preset": "roundRect", "rect": [80, 120, 260, 110], "text": "SlideStrike Ready"})
        rect_id = rect_res["id"]
        client.execute("edit.select", {"ids": [rect_id]})
        client.execute("shape.fill", {"color": "#F97316"})
        client.execute("insert.textBox", {"rect": [80, 260, 320, 60], "text": "Spotify Dark + Strike Orange"})
        client.execute("text.exit", {})
        client.execute("insert.table", {"rows": 3, "cols": 3})
        client.execute("insert.chart", {"type": "column"})

        # Exercise Equation dialog live
        client.call("ui.dialog.open", {"id": "equation", "fields": {"eq": "a^2 + b^2 = c^2"}})
        settle(client, 0.1)
        client.call("ui.dialog.confirm", {"dialog": "top"})
        settle(client, 0.15)

        after_author = client.execute("slide.inspect", {"index": 0})
        shapes_before_undo = len(after_author["shapes"])
        all_texts = json.dumps(after_author, ensure_ascii=False)
        assert "a² + b² = c²" in all_texts, "Formatted equation text missing from slide"

        ui_dirty = client.call("ui.inspect")
        active_doc = ui_dirty["documents"][-1]
        assert active_doc.get("dirty") is True, f"Expected active doc to be dirty, got {active_doc}"

        # Undo & redo exactness
        client.execute("edit.undo", {})
        client.execute("edit.undo", {})
        client.execute("edit.undo", {})
        client.execute("edit.undo", {})
        after_undo = client.execute("slide.inspect", {"index": 0})
        assert len(after_undo["shapes"]) < shapes_before_undo, "edit.undo did not reduce shapes"
        for _ in range(4):
            client.execute("edit.redo", {})
        after_redo = client.execute("slide.inspect", {"index": 0})
        assert len(after_redo["shapes"]) == shapes_before_undo, "edit.redo did not restore exact shape count"

        # Capture a Dark Mode Gradient Fill Format Shape screenshot on our authored orange shape so we can visually inspect 4x2 directions too!
        client.execute("edit.select", {"ids": [rect_id]})
        client.execute(
            "shape.fill",
            {"gradient": {"stops": [[0, "#F97316"], [1, "#EA580C"]], "kind": "linear", "angle": 45}},
        )
        client.call("ui.set", {"dark": True, "tab": "Home", "pane": "format", "formatTab": "fill", "notes": False})
        capture_png(client, screenshots_dir / "slidestrike-dark-gradient-format.png")
        client.call("ui.set", {"pane": None})
        print(f"  [OK] Authoring + Equation + Undo/Redo exact ({shapes_before_undo} shapes)")

        print("5. Running persistence & export round-trip (.deckcraft, .pptx, .pdf, .png, .sstrike guard) ...")
        deck_path = tmp_dir / "roundtrip.deckcraft"
        pptx_path = tmp_dir / "roundtrip.pptx"
        pdf_path = tmp_dir / "roundtrip.pdf"
        png_path = tmp_dir / "roundtrip.png"
        sstrike_path = tmp_dir / "refused.sstrike"

        client.execute("file.save", {"path": str(deck_path)})
        client.execute("file.save", {"path": str(pptx_path)})
        client.execute("file.export", {"path": str(pdf_path)})
        client.execute("file.export", {"path": str(png_path)})

        assert deck_path.exists() and deck_path.stat().st_size > 200, "Saved .deckcraft missing/empty"
        assert pptx_path.exists() and pptx_path.stat().st_size > 500, "Saved .pptx missing/empty"
        pdf_bytes = pdf_path.read_bytes()
        assert pdf_bytes.startswith(b"%PDF-"), "Exported .pdf lacks %PDF- header"
        assert b"SlideStrike" in pdf_bytes and b"DeckCraft" not in pdf_bytes, "Exported .pdf metadata brand mismatch"
        assert png_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Exported .png lacks PNG signature"

        with zipfile.ZipFile(deck_path) as zf:
            manifest = json.loads(zf.read("presentation.json").decode("utf-8"))
            gen = manifest.get("generator", "")
            assert gen.startswith("SlideStrike ") and "DeckCraft" not in gen, f"Unexpected .deckcraft generator: {gen!r}"
        with zipfile.ZipFile(pptx_path) as zf:
            app_xml = zf.read("docProps/app.xml").decode("utf-8", errors="replace")
            assert "<Application>SlideStrike</Application>" in app_xml and "DeckCraft" not in app_xml, (
                f"Unexpected .pptx app.xml metadata: {app_xml!r}"
            )

        # Legacy .sstrike save refusal guard
        refused = client.call_raw("engine.execute", {"command": "file.save", "params": {"path": str(sstrike_path)}})
        if refused.get("ok"):
            raise AssertionError("Expected .sstrike save to be refused!")
        assert not sstrike_path.exists(), ".sstrike file must not be created"

        # Reopen saved .deckcraft and .pptx and confirm content integrity
        for saved_path in (deck_path, pptx_path):
            client.execute("file.open", {"path": str(saved_path)})
            settle(client, 0.2)
            reopened_doc = client.call("document.inspect")
            reopened_slide = client.execute("slide.inspect", {"index": 0})
            reopened_dump = json.dumps(reopened_slide, ensure_ascii=False)
            assert len(reopened_doc.get("slides", [])) == 1, f"{saved_path.name} slide count mismatch"
            assert "SlideStrike Ready" in reopened_dump, f"{saved_path.name} lost shape text"
            assert "a² + b² = c²" in reopened_dump, f"{saved_path.name} lost equation text"
        print("  [OK] .deckcraft/.pptx save+reopen, .pdf/.png export, and .sstrike refusal verified")

        print("6. Running Slide Show & Presenter View smoke flow + clean exit ...")
        client.execute("file.open", {"path": str(deck_path)})
        client.execute("slide.new", {})
        # 6a. Audience Slide Show (reading=True keeps focus in the audience window even on multi-monitor setups)
        client.call("ui.set", {"presenterView": False})
        client.call("show.start", {"from": 0, "reading": True})
        settle(client, 0.25)
        showing = client.call("ui.inspect").get("showing")
        assert showing is not None, "Slide show did not start"
        client.call("engine.key", {"key": "ArrowRight"})
        settle(client, 0.15)
        assert client.call("ui.inspect")["showing"].get("slide") == 1, "Slide show ArrowRight did not advance"
        client.call("engine.key", {"key": "b"})
        settle(client, 0.15)
        assert client.call("ui.inspect")["showing"].get("blank") == "black", "Black blank screen toggle failed"
        client.call("engine.key", {"key": "b"})
        settle(client, 0.1)
        assert client.call("ui.inspect")["showing"].get("blank") is None, "Blank screen un-toggle failed"
        client.call("engine.key", {"key": "G"})
        settle(client, 0.25)
        after_g = client.call("ui.inspect")["showing"]
        assert after_g.get("grid") is True, f"See All Slides grid toggle failed: showing={after_g}"
        client.call("engine.key", {"key": "Escape"})
        settle(client, 0.15)
        assert client.call("ui.inspect")["showing"].get("grid") is False, "Escape did not close See All Slides grid"
        client.call("engine.key", {"key": "Z"})
        settle(client, 0.2)
        after_z = client.call("ui.inspect")["showing"]
        assert after_z.get("zoomArm") is True, f"Zoom arm shortcut failed: showing={after_z}"
        client.call("engine.key", {"key": "Escape"})
        settle(client, 0.15)
        client.call("show.end")
        settle(client, 0.15)
        assert client.call("ui.inspect").get("showing") is None, "Slide show did not end"

        # 6b. Presenter View launch (use browsed/windowed show type so Windows DWM presents both
        #     the audience window and the Presenter View viewport cleanly even on single-monitor hosts).
        # Use the rich 8-slide sample deck (index 0) so Presenter View renders real current/next slide previews & speaker notes.
        client.execute("window.next", {"index": 0})
        client.execute("slide.go", {"index": 0})
        client.execute("show.setup", {"type": "browsed"})
        client.call("ui.set", {"dark": True, "presenterView": True})
        client.call("show.start", {"from": 0, "presenter": True})
        settle(client, 0.9)
        assert client.call("ui.inspect").get("showing") is not None, "Presenter show did not start"
        # Confirm reworked vector Previous/Next buttons are exposed cleanly with accessible names and zero raw Unicode glyphs
        prev_find = client.call_raw("ui.find", {"window": "presenter", "name": "Previous Slide"})
        next_find = client.call_raw("ui.find", {"window": "presenter", "name": "Next Slide"})
        assert prev_find.get("ok") and prev_find.get("result"), f"Presenter Previous Slide button missing: {prev_find}"
        assert next_find.get("ok") and next_find.get("result"), f"Presenter Next Slide button missing: {next_find}"
        for bad_label in ("◀ Previous", "Next ▶", "DeckCraft"):
            bad_find = client.call_raw("ui.find", {"window": "presenter", "name": bad_label})
            assert not bad_find.get("ok"), f"Unexpected forbidden label {bad_label!r} in Presenter View: {bad_find}"
        # Wake presenter frame and capture live DWM-rendered Presenter View window
        client.call("ui.move", {"window": "presenter", "x": 100, "y": 100})
        settle(client, 0.4)
        presenter_png = screenshots_dir / "slidestrike-presenter-view.png"
        pw, ph = capture_windows_hwnd_png("Presenter View \u2014 SlideStrike", presenter_png)
        assert pw >= 800 and ph >= 500 and presenter_png.exists(), f"Unexpected presenter screenshot size: {pw}x{ph}"
        print(f"  [CAPTURE] {presenter_png.relative_to(REPO_ROOT)} ({pw}x{ph})")
        client.execute("show.end", {})
        settle(client, 0.4)
        assert client.call("ui.inspect").get("showing") is None, "Presenter show did not end"
        # Restore sample deck show type so sample deck stays clean
        client.execute("edit.undo", {})

        # Return to dirty authored presentation for Flow 6c close-guard test
        client.execute("file.open", {"path": str(deck_path)})
        client.execute("slide.new", {})
        settle(client, 0.15)

        # 6c. Unsaved-changes Close guard verification: closing a dirty presentation must open the guard dialog
        dirty_doc_count_before = len(client.call("ui.inspect").get("documents", []))
        client.execute("app.closePresentation", {})
        settle(client, 0.2)
        dialogs_after_close = client.call("ui.inspect").get("dialogs", [])
        assert len(dialogs_after_close) >= 1, f"Expected unsaved-changes guard dialog, got {dialogs_after_close}"
        # Cancel keeps the presentation open
        client.call("ui.dialog.cancel", {"dialog": "top"})
        settle(client, 0.15)
        assert len(client.call("ui.inspect").get("documents", [])) == dirty_doc_count_before, "Cancelling close guard must keep doc open"
        # Save/close remaining dirty docs cleanly via file.close before app.quit
        for _ in range(dirty_doc_count_before + 2):
            docs = client.call("ui.inspect").get("documents", [])
            if not docs:
                break
            client.execute("file.close", {"force": True})
            settle(client, 0.08)

        # Clean quit (focus main window, trigger app.quit, close socket so server exits promptly)
        client.call("app.focusWindow")
        settle(client, 0.15)
        client.call("app.quit", {"save": False})
        client.close()
        exit_code = proc.wait(timeout=15.0)
        if exit_code != 0:
            raise AssertionError(f"SlideStrike exited with non-zero code {exit_code}")
        print("  [OK] Slide Show flow and clean app.quit (exit code 0) verified")
        print("\nALL E2E SMOKE FLOWS PASSED 100%!")
    finally:
        client.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
        stderr_file.close()
        if stderr_path.exists():
            err_text = stderr_path.read_text(encoding="utf-8", errors="replace").strip()
            if "panicked at" in err_text:
                print("\n--- STDERR PANIC DETECTED ---\n" + err_text, file=sys.stderr)
                raise AssertionError("Panic detected in SlideStrike stderr!")
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="SlideStrike real-binary Windows E2E smoke test")
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--screenshots-dir", type=Path, default=DEFAULT_SCREENSHOTS_DIR)
    parser.add_argument("--assets-dir", type=Path, default=DEFAULT_ASSETS_DIR)
    parser.add_argument("--refresh-assets", action="store_true", help="Also refresh docs/assets/*.png")
    args = parser.parse_args()
    run_smoke(args.exe, args.screenshots_dir, args.assets_dir, args.refresh_assets)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
