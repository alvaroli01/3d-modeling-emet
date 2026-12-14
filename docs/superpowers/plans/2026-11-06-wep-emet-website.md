# WEP-EMET Website Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A free, bilingual (ES/EN) one-page site at `wep-emet.vercel.app` that shows WEP-EMET's photoreal renders and gets inmobiliarias to contact us.

**Architecture:** One HTML template (`src/index.html`) with `{{key}}` placeholders, filled by `build.py` from `src/strings.json` and `src/config.json`. It writes `dist/index.html` (ES) and `dist/en/index.html` (EN). `tools/optimize.py` turns the JPG renders into responsive WebP in `dist/img/`. Plain CSS + one small vanilla JS file (lightbox, before/after slider). Deployed as static files to Vercel.

**Tech Stack:** HTML/CSS/vanilla JS, Python 3 + Pillow (build/images), pytest + Playwright (tests), Vercel CLI via `npx vercel`.

**Spec:** `docs/superpowers/specs/2026-11-06-wep-emet-website-design.md` (in the render repo `~/Desktop/3d-modeling-emet`)

## Global Constraints

- Site repo: `~/Desktop/wep-emet-web`, **private** GitHub repo `alvaroli01/wep-emet-web`. Never put site photos in the public render repo.
- Free only. Fonts from Google Fonts. No paid APIs or keys.
- ES at `/`, EN at `/en/`. Every string key exists in both languages, and the build fails otherwise.
- Contact: WhatsApp `https://wa.me/<digits>?text=<urlencoded>`, `mailto:<email>`, booking `https://cal.com/<user>`, all from `src/config.json`.
- No prices, delivery days or client counts in the copy unless Alvaro supplies them.
- Images: WebP at widths 960/1600/2400 with `srcset` and `sizes`. Only the hero is eager; the rest use `loading="lazy"`.
- Accessibility: every `<img>` has a non-empty `alt`, the lightbox is a native `<dialog>` (Esc closes it), the slider is `<input type="range">`, and `prefers-reduced-motion` disables transitions.
- Nothing that looks cheap: no badges, own favicon (`favicon.svg`), `og:image`, custom `404.html`, and real `<title>`/`description` per language.
- Visual direction: load `emet-skills:design-taste-frontend` before Task 3. Photos are the hero, the UI stays quiet.

## Review Focus

1. **Placeholder contact values shipped:** with `config.json` still holding `TODO`, a visitor would hit a dead WhatsApp/email link → the `check_dist` test in Task 2 fails the build on any `TODO` in `dist/`.
2. **Phone at 375 px:** a gallery or slider wider than the screen gives sideways scroll → the e2e test in Task 4 asserts `scrollWidth <= innerWidth` at 375×812.
3. **Slow mobile load:** 26 full-size JPGs (several MB each) → Task 1 asserts that every 1600 px WebP is under 400 KB and Task 3 lazy-loads below the fold.
4. **Keyboard / screen reader user:** a lightbox they can't close, or images with no alt → the Task 4 e2e test opens the lightbox with Enter, closes it with Esc, and Task 2 asserts every `<img>` has an alt.
5. **English page missing text or wrong links:** a key missing in EN, or a toggle that points to itself → the Task 2 tests check key parity, hreflang alternates, and that the toggle points to the other language.

---

### Task 1: Repo + image pipeline

**Files:**
- Create: `~/Desktop/wep-emet-web/` (git init, `.gitignore` with `dist/`, `__pycache__/`, `.vercel/`)
- Create: `photos.json`, which lists the selection
- Create: `tools/optimize.py`
- Test: `tests/test_optimize.py`

**Interfaces:**
- Produces: `photos.json` = `{"hero": "<id>", "gallery": ["<id>", ...12], "pairs": [{"id": "<id>", "base": "<abs path to png>"}, ...3], "src_dir": "<abs path to Entrega completa>"}`, where `<id>` is the two-digit prefix of the file name ("03").
- Produces: `optimize(src: Path, out_dir: Path, slug: str) -> list[Path]`, which writes `out_dir/{slug}-{w}.webp` for w in (960, 1600, 2400), never upscales (it skips widths above the source width), uses quality 82, and returns the written paths.
- Produces: CLI `python3 tools/optimize.py` → fills `dist/img/` from `photos.json`. Slugs are `p{id}` for photos and `b{id}` for pair bases.

- [ ] **Step 1: Write `photos.json`.** Hero `03` (Salón hacia cocina). Gallery: `01 03 06 08 09 12 14 17 21 23 25 26`. Pairs: `{"id":"12","base":".../out/stills/20_dorm2_v1.png"}`, `{"id":"14","base":".../out/stills/22_bano2_v1.png"}`, `{"id":"26","base":".../out/stills/16c_estudio_pasillo.png"}`. Open each pair side by side and confirm the framing matches. If one doesn't, pick another base from `out/stills/` that does (`24` ↔ `13c_vestidor_v2.png`).
- [ ] **Step 2: Write the failing test.**

```python
def test_optimize_makes_three_sizes_under_budget(tmp_path):
    src = tmp_path / "a.jpg"; Image.new("RGB", (3840, 2160), (180, 150, 120)).save(src)
    out = optimize(src, tmp_path / "o", "p01")
    assert sorted(p.name for p in out) == ["p01-1600.webp", "p01-2400.webp", "p01-960.webp"]
    assert Image.open(tmp_path / "o" / "p01-1600.webp").width == 1600

def test_optimize_never_upscales(tmp_path):
    src = tmp_path / "s.jpg"; Image.new("RGB", (1678, 937)).save(src)
    assert [p.name for p in optimize(src, tmp_path / "o", "p01")] == ["p01-960.webp", "p01-1600.webp"]
```

- [ ] **Step 3: Run** `python3 -m pytest tests/test_optimize.py -v`. Expected: FAIL (no module).
- [ ] **Step 4: Implement `optimize`** with Pillow `Image.thumbnail` + `save(format="WEBP", quality=82, method=6)`, plus the CLI reading `photos.json`.
- [ ] **Step 5: Run the tests (PASS), then** `python3 tools/optimize.py && find dist/img -name '*-1600.webp' -size +400k`. Expected: no output (every 1600 file is under 400 KB; lower to quality 76 for any that fail).
- [ ] **Step 6: Commit** `feat: image pipeline and photo selection`.

### Task 2: Bilingual build + content + checks

**Files:**
- Create: `build.py`, `src/strings.json`, `src/config.json`, `src/index.html` (structure only, styled in Task 3)
- Test: `tests/test_build.py`

**Interfaces:**
- Consumes: `photos.json`, `dist/img/*` (Task 1).
- Produces: `build(lang: str) -> str`, which returns the filled HTML; `main()` writes `dist/index.html` (es), `dist/en/index.html` (en) and copies `src/static/*` (Task 3) into `dist/`.
- Produces: `check_dist(dist: Path) -> list[str]`, which returns problems: any `TODO`, any `{{`, any `<img` without a non-empty `alt`. `main()` exits 1 if the list is non-empty.
- Template tokens: `{{t.key}}` = string, `{{c.key}}` = config, `{{gallery}}` / `{{pairs}}` / `{{hero}}` = HTML generated from `photos.json` (`<img srcset=... sizes=... alt="{{t.alt_<id>}}">`).
- `config.json` keys: `whatsapp` (digits only, e.g. `34600000000`), `email`, `cal_user`, `site_url` (`https://wep-emet.vercel.app`). Ship them as `"TODO"` and ask Alvaro for the real values before Task 5.

- [ ] **Step 1: Write `strings.json`** as `{"es": {...}, "en": {...}}` with keys: `title`, `description`, `nav_work`, `nav_services`, `nav_contact`, `hero_title`, `hero_sub`, `cta_quote`, `ba_title`, `ba_sub`, `gallery_title`, `svc_render_title`, `svc_render_body`, `svc_tour_title`, `svc_tour_body`, `steps_title`, `step1`, `step2`, `step3`, `contact_title`, `contact_sub`, `btn_whatsapp`, `btn_email`, `btn_call`, `wa_message`, `lang_other` ("English"/"Español"), `alt_<id>` for every gallery/hero/pair id (describe the room, e.g. "Salón comedor con cocina abierta de nogal"). The ES copy is written first. Plain, confident, no numbers (Global Constraints).
- [ ] **Step 2: Write the failing tests.**

```python
def test_both_languages_have_same_keys():
    s = json.load(open("src/strings.json")); assert s["es"].keys() == s["en"].keys()

def test_build_fills_every_token():
    for lang in ("es", "en"): assert "{{" not in build(lang)

def test_lang_attrs_and_alternates():
    es, en = build("es"), build("en")
    assert '<html lang="es"' in es and '<html lang="en"' in en
    for html in (es, en):
        assert 'hreflang="es" href="https://wep-emet.vercel.app/"' in html
        assert 'hreflang="en" href="https://wep-emet.vercel.app/en/"' in html
    assert 'href="/en/"' in es and 'href="/"' in en   # toggle points to the other language

def test_whatsapp_link_is_wa_me_with_encoded_text():
    assert re.search(r'href="https://wa\.me/\d+\?text=[^" ]+"', build("es"))

def test_check_dist_flags_todo_and_missing_alt(tmp_path):
    (tmp_path / "index.html").write_text('<a href="mailto:TODO"></a><img src="x.webp">')
    assert len(check_dist(tmp_path)) == 2
```

(For the wa.me test, monkeypatch `config.json` values to `34600000000` etc. so it doesn't depend on the real file.)

- [ ] **Step 3: Run** `python3 -m pytest tests/test_build.py -v`. Expected: FAIL.
- [ ] **Step 4: Implement `build.py`** with `str.replace` / one `re.sub(r"\{\{(t|c)\.(\w+)\}\}", ...)`, raising `KeyError` on an unknown key. The WhatsApp href is `f"https://wa.me/{c['whatsapp']}?text={urllib.parse.quote(t['wa_message'])}"`, the call href `https://cal.com/{cal_user}` (`target="_blank" rel="noopener"`). Write `src/index.html` with the section order from the spec, `<head>` with title/description, canonical, hreflang ×2, `og:title`/`og:description`/`og:image` (= `{{c.site_url}}/img/p03-1600.webp`), `<link rel="icon" href="/favicon.svg">`.
- [ ] **Step 5: Run the tests.** Expected: PASS. Then run `python3 build.py`. Expected: exit 1, listing the `TODO`s (correct until the real config arrives).
- [ ] **Step 6: Commit** `feat: bilingual build with content checks`.

### Task 3: Look and interaction

Load `emet-skills:design-taste-frontend` first, and take its look-and-fix loop on screenshots.

**Files:**
- Create: `src/static/style.css`, `src/static/site.js`, `src/static/favicon.svg`, `src/static/404.html` (bilingual one-liner + link home, same CSS)
- Modify: `src/index.html` (classes and markup only)

**Interfaces:**
- Consumes: the markup from Task 2. The lightbox hooks onto `[data-lightbox]` gallery buttons (each wraps one `<img>`) and a single `<dialog id="lightbox">`. The slider is `.ba` containing two images and `<input type="range" class="ba-range" min="0" max="100" value="50" aria-label="{{t.ba_title}}">`, driving the CSS variable `--pos`.
- Produces: `site.js` (no dependencies, under 60 lines) with the lightbox (click/Enter opens and shows the 2400 px version, Esc/backdrop/close button closes, arrow keys go to the previous/next photo) and the slider (`input` event sets `--pos`; the base image is clipped with `clip-path: inset(0 calc(100% - var(--pos)) 0 0)`).

- [ ] **Step 1:** Style it mobile first: full-bleed hero with the title over a dark gradient for contrast, a 2-col gallery on phones and 3-col from 900 px, 16 px side gutter, visible `:focus-visible`, and `@media (prefers-reduced-motion: reduce)` that removes transitions. Make the favicon a simple "W" monogram SVG.
- [ ] **Step 2:** Write `site.js` per the Interfaces block.
- [ ] **Step 3: Verify:** set temporary real-looking values in `config.json` locally (do not commit them), run `python3 build.py && python3 -m http.server -d dist 8000`, and take screenshots at 375×812 and 1440×900 of `/` and `/en/`. Fix anything the design skill's checklist flags. Then restore `TODO`.
- [ ] **Step 4: Commit** `feat: site styling, lightbox and before/after slider`.

### Task 4: End-to-end browser tests

**Files:**
- Test: `tests/test_e2e.py` (Playwright sync API; a fixture builds with test config values into a tmp dist and serves it with `http.server` on a free port)

- [ ] **Step 1: Write the tests.**

```python
def test_no_console_errors_and_hero_visible(page, url):
    errors = []; page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(url + "/"); assert page.locator("h1").is_visible(); assert errors == []

def test_no_horizontal_scroll_on_phone(page, url):
    page.set_viewport_size({"width": 375, "height": 812}); page.goto(url + "/")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

def test_lightbox_opens_with_enter_closes_with_esc(page, url):
    page.goto(url + "/"); page.locator("[data-lightbox]").first.focus(); page.keyboard.press("Enter")
    assert page.locator("#lightbox").evaluate("d => d.open"); page.keyboard.press("Escape")
    assert not page.locator("#lightbox").evaluate("d => d.open")

def test_slider_moves_reveal(page, url):
    page.goto(url + "/"); page.locator(".ba-range").first.fill("20")
    assert page.locator(".ba").first.evaluate("e => e.style.getPropertyValue('--pos')") == "20%"

def test_english_page_and_404(page, url):
    page.goto(url + "/en/"); assert page.locator("html").get_attribute("lang") == "en"
    assert page.goto(url + "/404.html").ok
```

- [ ] **Step 2: Run** `python3 -m pytest tests/ -v`. Expected: all PASS (fix the code, not the tests, if one fails).
- [ ] **Step 3: Commit** `test: browser checks for layout, lightbox, slider, i18n`.

### Task 5: Go live (free)

- [ ] **Step 1:** Get the real WhatsApp number, email and Cal.com username from Alvaro. Alvaro creates the free Cal.com account (event "Llamada 20 min"). Put them in `config.json` and commit.
- [ ] **Step 2:** `python3 tools/optimize.py && python3 build.py`. Expected: exit 0 (no TODO, every alt present). Then `python3 -m pytest tests/ -v`: PASS.
- [ ] **Step 3:** Ask Alvaro before pushing, then run `gh repo create alvaroli01/wep-emet-web --private --source . --push`.
- [ ] **Step 4:** `cd dist && npx vercel deploy --prod --name wep-emet` (Hobby). Confirm the URL is `wep-emet.vercel.app`; if the name is taken, ask Alvaro for an alternative (`wepemet`, `wep-emet-studio`).
- [ ] **Step 5: Verify live:** open `/` and `/en/` on the real URL at phone and desktop size, tap WhatsApp/email/call (they open the right targets), and share the URL in a WhatsApp chat to check that the preview image appears.
- [ ] **Step 6:** Save the URL in memory (`wep-3d.md`) and the emet vault. Optional later step: buy a domain (~€10/yr) and add it in Vercel → Domains.
