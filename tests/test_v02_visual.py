"""v0.2 Logic Pro-style visual regression (static grep on web/src + web/dist + icons + screenshots).

User requirement: appearance switched to Apple Logic Pro style — no gradients / glassmorphism (backdrop-filter),
crisp text (no `text-rendering: optimizeLegibility`, no `-webkit-font-smoothing: antialiased`, no root scale),
single accent `#4DA3FF`, no old purple/cyan palette, old v0.1 gradient screenshots replaced.

Functional exceptions (documented, verified below):
  - 2 CSS `linear-gradient()` are the mixer slider / vertical fader solid-fill tracks (accent -> track color), not decorative;
  - 2 `transform: scaleY()` are the fader/level 0.45->1 micro-transition inside MixWorkbench (no uniform scale, not on root).
The computed-style side (actual rendered DOM, min font-size >= 11px, no gradients/backdrop/blur on visible elements,
root transform/zoom, zoomFactor==1, sharp native-resolution screenshots) is asserted by the Electron runner
(`tests/ui_electron.py` probe/display/flow + screenshot Laplacian-variance checks).
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
SRC = REPO / "web" / "src"
DIST = REPO / "web" / "dist"
SHOTS = REPO / "docs" / "screenshots"

OLD_PALETTE = ["#7c5cff", "#8b7dff", "#b07cff", "#22d3ee", "#6366f1", "#a78bfa", "#c084fc", "#38bdf8", "#8b5cf6", "#06b6d4"]
ACCENT = "#4da3ff"


def _text_files(root: Path, exts=(".css", ".vue", ".ts", ".js", ".html", ".svg")) -> list[Path]:
    if not root.is_dir():
        return []
    out = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts and "node_modules" not in p.parts:
            out.append(p)
    return sorted(out)


def _scan(root: Path, pattern: str, flags=re.I) -> list[tuple[str, int, str]]:
    rx = re.compile(pattern, flags)
    hits = []
    for p in _text_files(root):
        try:
            txt = p.read_text("utf-8", errors="replace")
        except Exception:
            continue
        for i, ln in enumerate(txt.splitlines(), 1):
            if rx.search(ln):
                hits.append((str(p.relative_to(root)), i, ln.strip()[:180]))
    return hits


class VisualStaticTest(unittest.TestCase):
    maxDiff = None

    def test_01_no_glassmorphism_or_text_rendering_hacks(self):
        for label, root in (("web/src", SRC), ("web/dist", DIST)):
            self.assertFalse(_scan(root, r"backdrop-filter"), f"{label}: backdrop-filter must be removed (Logic style / no glassmorphism)")
            self.assertFalse(_scan(root, r"text-rendering\s*:\s*optimizeLegibility"), f"{label}: text-rendering: optimizeLegibility must be removed")
            self.assertFalse(_scan(root, r"font-smoothing\s*:\s*antialiased"), f"{label}: -webkit-font-smoothing: antialiased must be removed")
            self.assertFalse(_scan(root, r"will-change\s*:"), f"{label}: will-change should not be used on visible elements")
            self.assertFalse(_scan(root, r"filter\s*:\s*[^;]*blur\("), f"{label}: CSS blur() filter must be removed")

    def test_02_gradients_only_for_functional_fills(self):
        # baseline before Logic re-skin: 70 linear + 8 radial gradients in web/src; target: functional fills only.
        # CSS gradient functions only (function names like projectGradient() are not gradients)
        lin = _scan(SRC, r"(linear|radial|conic)-gradient\(")
        radial = _scan(SRC, r"radial-gradient|conic-gradient")
        self.assertFalse(radial, f"radial/conic gradients must be removed: {radial[:4]}")
        self.assertLessEqual(len(lin), 5, f"too many CSS gradients left in web/src (functional fills only): {lin}")
        blocks: dict[str, list[str]] = {}
        for rel, ln, text in lin:
            if rel not in blocks:
                blocks[rel] = (SRC / rel).read_text("utf-8", errors="replace").splitlines()
            block = " ".join(blocks[rel][max(0, ln - 1):ln + 10])
            # functional fills: (a) accent bar; (b) v0.2.5 bipolar fader fill (grey base + accent segment controlled by --fill-lo/--fill-hi)
            ok = bool(re.search(r"linear-gradient\(\s*to (right|top|bottom|left)\s*,\s*var\(--accent\)", block)) or (
                bool(re.search(r"linear-gradient\(\s*to right\s*,", block)) and "var(--accent)" in block and ("--fill-lo" in block or "--fill-hi" in block)
            )
            self.assertTrue(ok, f"gradient is not a functional accent fill: {rel}:{ln}: {text}")
        # dist must be the Logic build, not the old gradient build (pre-rebuild dist had 44 gradient/17 backdrop hits)
        if (DIST / "index.html").is_file():
            dlin = _scan(DIST, r"(linear|radial|conic)-gradient\(")
            self.assertLessEqual(len(dlin), 8, f"web/dist still contains many gradients ({len(dlin)}) — stale pre-Logic build? rebuild with npm run build:web")
            self.assertFalse(_scan(DIST, r"radial-gradient|conic-gradient"), "web/dist still has radial/conic gradients (stale build?)")

    def test_03_transform_scale_only_functional(self):
        hits = _scan(SRC, r"transform\s*:\s*[^;]*scale")
        self.assertLessEqual(len(hits), 4, f"too many transform: scale in web/src: {hits}")
        for rel, ln, text in hits:
            self.assertIn("MixWorkbench.vue", rel, f"transform: scale outside functional mixer fader/level transition: {rel}:{ln}: {text}")
            self.assertRegex(text, r"scaleY\(", f"uniform scale (blurry) is not allowed: {rel}:{ln}: {text}")
        # root/body must not be scaled
        for rel, ln, text in hits:
            self.assertNotIn("App.vue", rel)
            self.assertNotIn("main.css", rel)

    def test_04_logic_palette_single_accent_no_old_colors(self):
        acc = _scan(SRC, re.escape(ACCENT))
        self.assertGreaterEqual(len(acc), 5, f"Logic accent {ACCENT} not used across web/src")
        for label, root in (("web/src", SRC), ("web/dist", DIST)):
            for hexv in OLD_PALETTE:
                hits = _scan(root, re.escape(hexv))
                self.assertFalse(hits, f"{label}: old gradient palette color {hexv} still present: {hits[:3]}")
            kw = _scan(root, r":\s*[^;{}]*\b(purple|violet|cyan)\b")
            self.assertFalse(kw, f"{label}: old purple/violet/cyan color keywords still present: {kw[:3]}")
        if (DIST / "index.html").is_file():
            js = "\n".join(p.read_text("utf-8", errors="replace") for p in (DIST / "assets").glob("*.js"))
            css = "\n".join(p.read_text("utf-8", errors="replace") for p in (DIST / "assets").glob("*.css"))
            self.assertIn(ACCENT, (js + css).lower(), "web/dist does not contain Logic accent #4DA3FF (stale build?)")
            for hexv in OLD_PALETTE:
                self.assertNotIn(hexv, (js + css).lower(), f"web/dist still contains old palette {hexv} (stale build?)")

    def test_05_base_font_tokens_are_crisp(self):
        css = (SRC / "styles" / "main.css").read_text("utf-8")
        self.assertIn("--accent: #4da3ff", css.replace(" ", " ").replace("--accent:#4da3ff", "--accent: #4da3ff"))
        self.assertIn("--bg: #1c1c1e", css)
        self.assertNotIn("optimizeLegibility", css)
        self.assertNotIn("antialiased", css)
        # base body font size should be >= 12px (contract: body 12.5-13.5px, labels >= 11px)
        m = re.search(r"body\s*\{([^}]*)\}", css, re.S)
        self.assertIsNotNone(m, "body rule not found in main.css")
        fs = re.search(r"font-size\s*:\s*([\d.]+)px", m.group(1))
        if fs:
            self.assertGreaterEqual(float(fs.group(1)), 12.0, f"body font-size too small: {fs.group(1)}px")
        self.assertRegex(css, r"--font\s*:[^;]*(PingFang|SF Pro|SF Pro Text|system-ui|-apple-system)", "system font stack expected for crisp macOS text")
        self.assertRegex(css, r"font-family\s*:\s*var\(--font\)", "body should use the --font system stack")

    def test_06_icons_logic_style(self):
        for name in ("icon.svg", "icon.png", "icon.icns", "icon.ico"):
            self.assertTrue((REPO / "build" / name).is_file(), f"missing build/{name}")
        svg = (REPO / "build" / "icon.svg").read_text("utf-8")
        self.assertIn("#4DA3FF", svg.replace("#4da3ff", "#4DA3FF"), "icon.svg should contain Logic blue #4DA3FF")
        # App icon artwork may use subtle graphite/silver shading gradients (macOS icon style);
        # the *UI* has no decorative gradients (test_02). Old gradient-era palette must be absent.
        self.assertNotRegex(svg.lower(), r"#(7c5cff|8b7dff|b07cff|22d3ee|6366f1|a78bfa|c084fc|38bdf8|8b5cf6|06b6d4)", "icon.svg contains old palette")
        brand = (REPO / "web" / "public" / "brand-icon.svg").read_text("utf-8")
        self.assertIn("#4DA3FF", brand.replace("#4da3ff", "#4DA3FF"), "brand-icon.svg should contain Logic blue #4DA3FF")
        self.assertNotRegex(brand.lower(), r"#(7c5cff|8b7dff|b07cff|22d3ee|6366f1|a78bfa|c084fc|38bdf8|8b5cf6|06b6d4)", "brand-icon.svg contains old palette")
        # png is 1024x1024
        import subprocess
        sips = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(REPO / "build" / "icon.png")], capture_output=True, text=True, timeout=30)
        self.assertIn("pixelWidth: 1024", sips.stdout, sips.stdout + sips.stderr)
        self.assertIn("pixelHeight: 1024", sips.stdout)
        # icon must contain graphite/near-black AND Logic blue pixels (flat squircle + silver waveform + blue arc)
        try:
            from PIL import Image

            im = Image.open(REPO / "build" / "icon.png").convert("RGB").resize((256, 256))
            px = list(im.getdata())
            blueish = sum(1 for r, g, b in px if b > 180 and b - r > 60 and g > 100)
            dark = sum(1 for r, g, b in px if r < 80 and g < 80 and b < 90)
            light = sum(1 for r, g, b in px if r > 170 and g > 170 and b > 170)
            self.assertGreater(blueish, 50, f"icon.png lacks Logic-blue pixels ({blueish})")
            self.assertGreater(dark, 500, f"icon.png lacks graphite background pixels ({dark})")
            self.assertGreater(light, 100, f"icon.png lacks silver/light waveform pixels ({light})")
        except ImportError:
            pass

    def test_07_old_v01_gradient_screenshots_removed_and_logic_set_present(self):
        if not SHOTS.is_dir():
            self.skipTest("docs/screenshots missing")
        names = {p.name for p in SHOTS.iterdir() if p.is_file()}
        old = {"00-app-window-desktop.png", "01-library.png", "02-separate.png", "03-rvc.png", "04-train.png", "05-mixer.png",
               "06-settings.png", "07-flow-separated.png", "08-flow-converted.png", "09-flow-exported.png",
               "10-flow-mixer-1280x800.png", "11-settings-1280x800.png", "ui_smoke_report.json"}
        leftover = sorted(old & names)
        self.assertFalse(leftover, f"old v0.1 screenshots/report still in docs/screenshots: {leftover}")
        # all old screenshots must be replaced by the Logic Pro set (produced by ui_electron.py)
        required = ["01-home.png", "02-projects.png", "03-new-project.png", "04-project-separate.png", "05-project-voice.png",
                    "06-project-mixer.png", "07-tool-separate.png", "08-tool-voice.png", "09-tool-train.png", "10-tool-mixer.png",
                    "11-settings.png", "12-setup-firstrun.png", "13-window-desktop.png", "14-1280x800.png", "15-task-center.png",
                    "16-tool-voice-result.png", "17-import-model-dialog.png", "18-import-model-result.png", "ui_electron_report.json"]
        missing = [n for n in required if n not in names]
        self.assertFalse(missing, f"missing v0.2 Logic screenshots/report: {missing}")
        # old gradient-era PNG mtime should be before the Logic re-skin; new set should be freshly generated (mtime after 2026-12-27 21:00)
        import time
        cutoff = time.mktime(time.strptime("2026-12-27 21:00:00", "%Y-%m-%d %H:%M:%S"))
        stale = [p.name for p in SHOTS.glob("*.png") if p.stat().st_mtime < cutoff]
        self.assertFalse(stale, f"screenshots older than the Logic re-skin (must be re-shot): {stale}")
        # report must record the Logic checks & screenshot quality data
        import json
        rep = json.loads((SHOTS / "ui_electron_report.json").read_text("utf-8"))
        chk = [c["name"] for c in rep.get("checks", [])]
        self.assertTrue(any("no CSS gradients" in c or "no gradients" in c for c in chk), "ui_electron_report missing Logic gradient checks")
        self.assertTrue(any("min visible text font-size" in c or "min text font-size" in c for c in chk), "ui_electron_report missing min font-size checks")
        self.assertTrue(any("zoomFactor" in c for c in chk), "ui_electron_report missing zoomFactor checks")
        self.assertTrue(any("Laplacian" in c for c in chk), "ui_electron_report missing screenshot sharpness checks")
        self.assertTrue(rep.get("shot_quality"), "ui_electron_report missing shot_quality metrics")


if __name__ == "__main__":
    unittest.main(verbosity=2)
