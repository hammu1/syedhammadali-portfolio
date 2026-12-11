"""Verification suite: every nav tab, button, form field, theme and viewport."""
import re
import sys
from playwright.sync_api import sync_playwright

_re_uuid = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

URL = "http://127.0.0.1:8899/index.html"
passes, fails = [], []


def check(name, ok, detail=""):
    (passes if ok else fails).append(name)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


with sync_playwright() as p:
    browser = p.chromium.launch()

    # ======================= DESKTOP =======================
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(900)

    check("Loads with no JS errors", not errors, "; ".join(errors[:3]))
    check("Title set", "Syed Hammad Ali" in page.title())
    check("JSON-LD structured data present",
          page.locator("script[type='application/ld+json']").count() == 1)
    check("Meta description present",
          len(page.get_attribute("meta[name='description']", "content") or "") > 80)
    check("OG image set", bool(page.get_attribute("meta[property='og:image']", "content")))

    # ---- nav tabs ----
    links = page.eval_on_selector_all(
        ".nav-links > a[href^='#']", "els => els.map(e => e.getAttribute('href'))")
    check("Nav has 6 tabs", len(links) == 6, str(links))
    for href in links:
        check(f"Nav target {href} exists", page.locator(href).count() > 0)

    nav_h = page.evaluate(
        "parseInt(getComputedStyle(document.documentElement).getPropertyValue('--nav-h'))")
    for href in links:
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(220)
        page.click(f".nav-links > a[href='{href}']")
        page.wait_for_timeout(1000)
        check(f"Tab {href} scrolls", page.evaluate("window.scrollY") > 50)
        h = page.locator(f"{href} h2").first
        if h.count():
            box = h.bounding_box()
            if box:
                check(f"Tab {href} heading clears navbar", box["y"] >= nav_h - 2,
                      f"y={box['y']:.0f}")
        active = page.eval_on_selector_all(
            ".nav-links > a.active", "els => els.map(e => e.getAttribute('href'))")
        check(f"Tab {href} active state", active == [href], f"active={active}")

    # ---- reveal ----
    for sel in links:
        page.locator(sel).scroll_into_view_if_needed()
        page.wait_for_timeout(380)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(1000)
    hidden = page.eval_on_selector_all(
        ".reveal", "els => els.filter(e => getComputedStyle(e).opacity !== '1').length")
    check("All reveal content visible", hidden == 0, f"{hidden} hidden")

    # ---- every button / link is wired ----
    dead = page.eval_on_selector_all(
        "a[href='#'], a[href=''], a:not([href])", "els => els.length")
    check("No dead links", dead == 0, f"{dead} found")
    bad_rel = page.eval_on_selector_all(
        "a[target='_blank']",
        "els => els.filter(e => !(e.rel||'').includes('noopener')).map(e => e.href)")
    check("All _blank links safe (noopener)", not bad_rel, str(bad_rel))
    unlabelled = page.eval_on_selector_all(
        "button",
        "els => els.filter(e => !e.getAttribute('aria-label') && !e.textContent.trim()).length")
    check("All buttons have accessible names", unlabelled == 0, f"{unlabelled} unlabelled")

    # Hire Me CTA jumps to contact
    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(250)
    page.click(".nav-resume"); page.wait_for_timeout(1000)
    check("Nav 'Hire Me' button reaches contact",
          page.locator("#contact").evaluate(
              "e => e.getBoundingClientRect().top < 200 && e.getBoundingClientRect().bottom > 0"))

    # Hero CTAs
    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(250)
    page.click(".hero-actions a[href='#projects']"); page.wait_for_timeout(1000)
    check("Hero 'View Projects' works", page.evaluate("window.scrollY") > 100)
    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(250)
    page.click(".hero-actions a[href='#contact']"); page.wait_for_timeout(1000)
    check("Hero 'Contact Me' works", page.evaluate("window.scrollY") > 100)

    # Footer links
    page.click(".footer-links a[href='#skills']"); page.wait_for_timeout(900)
    check("Footer nav link works", page.evaluate("window.scrollY") > 100)

    # ---- stats ----
    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(1200)
    stats = page.eval_on_selector_all(".stat-num", "els => els.map(e => e.textContent.trim())")
    check("Stat counters finished", stats == ["5+", "8+", "3", "5"], str(stats))

    # ---- theme toggle (OS-preference aware: don't assume a default) ----
    start_theme = page.get_attribute("html", "data-theme")
    check("Theme resolved on load", start_theme in ("dark", "light"), str(start_theme))

    page.click("#themeToggle"); page.wait_for_timeout(450)
    flipped = page.get_attribute("html", "data-theme")
    check("Theme toggle flips theme", flipped != start_theme, f"{start_theme} -> {flipped}")

    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    expected_bg = "247, 249, 252" if flipped == "light" else "11, 17, 32"
    check("Toggled theme repaints background", expected_bg in bg, bg)
    check("theme-color meta matches theme",
          page.get_attribute("meta[name='theme-color']", "content")
          == ("#f7f9fc" if flipped == "light" else "#0b1120"))

    page.reload(wait_until="load"); page.wait_for_timeout(600)
    check("Theme persists across reload",
          page.get_attribute("html", "data-theme") == flipped,
          page.get_attribute("html", "data-theme"))

    # No flash of the wrong theme: html must carry the theme before body paints
    check("Theme applied pre-paint (no FOUC)",
          page.evaluate(
              "document.querySelector('head script').textContent.includes('sha-theme')"))

    page.click("#themeToggle"); page.wait_for_timeout(400)
    check("Theme toggles back", page.get_attribute("html", "data-theme") == start_theme)

    # Both light and dark must keep text readable against the surface
    for th in ("light", "dark"):
        page.evaluate(f"document.documentElement.setAttribute('data-theme','{th}')")
        page.wait_for_timeout(250)
        vals = page.evaluate(
            "() => { const s = getComputedStyle(document.documentElement);"
            " return [s.getPropertyValue('--text').trim(),"
            " s.getPropertyValue('--bg').trim()]; }")
        check(f"Theme '{th}' defines text and bg tokens",
              all(v for v in vals), str(vals))
    page.evaluate(f"document.documentElement.setAttribute('data-theme','{start_theme}')")

    # ---- back to top ----
    page.evaluate("window.scrollTo(0, 2000)"); page.wait_for_timeout(600)
    check("Back-to-top appears", page.locator("#toTop.show").count() == 1)
    page.click("#toTop"); page.wait_for_timeout(1200)
    check("Back-to-top works", page.evaluate("window.scrollY") < 10)

    # ---- CONTACT FORM ----
    page.locator("#contactForm").scroll_into_view_if_needed(); page.wait_for_timeout(500)
    check("Form posts to Web3Forms",
          page.get_attribute("#contactForm", "action") == "https://api.web3forms.com/submit")
    check("Form works without JS (has method=POST + action)",
          page.get_attribute("#contactForm", "method").upper() == "POST")
    check("Form has an access_key field",
          page.locator("#contactForm input[name='access_key']").count() == 1)
    real_key = page.get_attribute("#cf-access-key", "value")
    check("access_key is a real UUID, not a placeholder",
          bool(_re_uuid.match(real_key or "")), str(real_key))
    # The guard must validate by shape, so a find-and-replace of the key can't
    # silently rewrite the check itself (this actually happened once).
    check("Config guard does not compare against the live key",
          page.content().count(real_key) == 1,
          f"key appears {page.content().count(real_key)}x in source")
    check("Form has botcheck honeypot",
          page.locator("#contactForm input[name='botcheck']").count() == 1)
    check("Honeypot is hidden from humans",
          not page.locator("#contactForm input[name='botcheck']").is_visible())
    for f in ["name", "email", "subject", "message"]:
        check(f"Form field '{f}' present",
              page.locator(f"#contactForm [name='{f}']").count() == 1)
    labels_ok = page.eval_on_selector_all(
        "#contactForm input:not([type=hidden]):not([name='botcheck']), #contactForm textarea",
        "els => els.every(e => !!document.querySelector(`label[for='${e.id}']`))")
    check("All visible form fields have labels", labels_ok)

    # Empty submit -> blocks + shows 3 errors
    page.click("#cfSubmit"); page.wait_for_timeout(700)
    shown = page.locator(".field-error.show").count()
    check("Empty submit shows validation errors", shown == 3, f"{shown} errors")
    check("Empty submit shows status message",
          page.locator("#formStatus.show.err").count() == 1)
    check("Invalid fields marked aria-invalid",
          page.eval_on_selector_all("#contactForm [aria-invalid='true']", "e => e.length") == 3)

    # Bad email -> only email error
    page.fill("#cf-name", "Recruiter Test")
    page.fill("#cf-message", "This is a long enough test message for validation.")
    page.fill("#cf-email", "not-an-email")
    page.click("#cfSubmit"); page.wait_for_timeout(600)
    check("Invalid email rejected", page.locator("#err-email").is_visible())
    check("Valid fields cleared of errors", page.locator(".field-error.show").count() == 1)

    # Fix email -> error clears live
    page.fill("#cf-email", "recruiter@example.com")
    page.wait_for_timeout(400)
    check("Error clears when corrected", page.locator(".field-error.show").count() == 0)

    # Valid submit. Real network calls are blocked in tests, so stub the endpoint
    # and assert the success path end-to-end.
    page.evaluate(
        "document.getElementById('cf-access-key').value = "
        "'00000000-1111-2222-3333-444444444444'")
    page.route("https://api.web3forms.com/submit", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body='{"success": "true", "message": "Email sent successfully"}'))
    page.click("#cfSubmit"); page.wait_for_timeout(2000)
    check("Successful submit shows success status",
          page.locator("#formStatus.show.ok").count() == 1,
          page.inner_text("#formStatus")[:70])
    check("Form clears after a successful send",
          page.input_value("#cf-name") == "" and page.input_value("#cf-message") == "")
    check("Submit button re-enabled after send",
          not page.locator("#cfSubmit").is_disabled())
    check("Spinner hidden after send",
          not page.locator("#cfSubmit").evaluate("e => e.classList.contains('loading')"))

    # Server-side rejection must surface, not fail silently
    page.route("https://api.web3forms.com/submit", lambda r: r.fulfill(
        status=400, content_type="application/json",
        body='{"success": "false", "message": "Invalid access key"}'))
    page.fill("#cf-name", "Recruiter Test")
    page.fill("#cf-email", "recruiter@example.com")
    page.fill("#cf-message", "This is a long enough test message for validation.")
    page.click("#cfSubmit"); page.wait_for_timeout(2000)
    err_txt = page.inner_text("#formStatus")
    check("Rejected submit shows an error",
          page.locator("#formStatus.show.err").count() == 1, err_txt[:60])
    check("Rejection surfaces the API reason", "Invalid access key" in err_txt, err_txt[:80])
    check("Rejection offers a mailto fallback", "email me directly" in err_txt)

    # Network failure must also degrade gracefully
    page.route("https://api.web3forms.com/submit", lambda r: r.abort())
    page.click("#cfSubmit"); page.wait_for_timeout(2000)
    check("Network failure degrades to mailto fallback",
          "email me directly" in page.inner_text("#formStatus"))
    check("Submit re-enabled after network failure",
          not page.locator("#cfSubmit").is_disabled())
    page.unroute("https://api.web3forms.com/submit")

    # A malformed / missing key must be caught before any network call is made
    page.evaluate("document.getElementById('cf-access-key').value = 'not-a-real-key'")
    page.fill("#cf-name", "Recruiter Test")
    page.fill("#cf-email", "recruiter@example.com")
    page.fill("#cf-message", "This is a long enough test message for validation.")
    page.click("#cfSubmit"); page.wait_for_timeout(900)
    check("Malformed access key reported, no network call",
          "not configured" in page.inner_text("#formStatus").lower(),
          page.inner_text("#formStatus")[:60])
    page.reload(wait_until="load"); page.wait_for_timeout(600)

    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(500)
    page.screenshot(path="shots/desktop-hero.png")
    page.screenshot(path="shots/desktop-full.png", full_page=True)
    page.locator("#contact").scroll_into_view_if_needed(); page.wait_for_timeout(700)
    page.screenshot(path="shots/desktop-contact.png")
    page.click("#themeToggle"); page.wait_for_timeout(500)
    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(400)
    page.screenshot(path="shots/desktop-light.png")

    # Keyboard: a fresh page, so sequential focus starts at the document top
    kb = browser.new_page(viewport={"width": 1440, "height": 900})
    kb.goto(URL, wait_until="load")
    kb.wait_for_timeout(600)
    kb.keyboard.press("Tab")
    kb.wait_for_timeout(450)  # let the reveal transition settle before measuring
    check("Skip link is first tab stop",
          kb.evaluate("document.activeElement.className") == "skip-link",
          kb.evaluate("document.activeElement.className || document.activeElement.tagName"))
    check("Skip link becomes visible on focus",
          kb.evaluate(
              "() => { const e = document.querySelector('.skip-link');"
              " const r = e.getBoundingClientRect();"
              " return r.top >= 0 && r.bottom > 0; }"),
          kb.evaluate("document.querySelector('.skip-link').getBoundingClientRect().top"))

    # Tab order must then walk the nav tabs, in page order
    order = []
    for _ in range(9):
        kb.keyboard.press("Tab")
        order.append(kb.evaluate(
            "document.activeElement.getAttribute('href') || "
            "document.activeElement.getAttribute('aria-label') || "
            "document.activeElement.tagName"))
    check("All 6 nav tabs keyboard reachable",
          all(h in order for h in
              ["#skills", "#ai", "#experience", "#projects", "#credentials", "#contact"]),
          str(order[:7]))

    # Skip link actually jumps to main content
    kb.goto(URL, wait_until="load"); kb.wait_for_timeout(500)
    kb.keyboard.press("Tab"); kb.wait_for_timeout(300)
    kb.keyboard.press("Enter"); kb.wait_for_timeout(500)
    check("Skip link jumps to #main",
          kb.evaluate("location.hash") == "#main", kb.evaluate("location.hash"))
    kb.close()

    # ==================== SECURITY ====================
    page.goto(URL, wait_until="load"); page.wait_for_timeout(500)

    # No secrets or credentials baked into the page
    src = page.content()
    import re as _re
    for pat, label in [
        (r"(?i)\bpassword\s*[:=]\s*['\"][^'\"]{3,}", "password literal"),
        (r"(?i)\b(secret|api[_-]?key|apikey)\s*[:=]\s*['\"][^'\"]{8,}", "secret/api key"),
        (r"sk-[A-Za-z0-9]{20,}", "OpenAI-style key"),
        (r"(?i)bearer\s+[A-Za-z0-9._-]{20,}", "bearer token"),
        (r"AKIA[0-9A-Z]{16}", "AWS access key"),
        (r"gh[pous]_[A-Za-z0-9]{20,}", "GitHub token"),
    ]:
        check(f"No {label} in page source", not _re.search(pat, src))

    # The only embedded key is the Web3Forms public access key, which is
    # designed to be public. Make sure nothing else is exposed.
    check("No inline event handlers (onclick/onerror) in markup",
          not _re.search(r"\son(click|error|load|mouseover)\s*=", src))
    check("No javascript: URLs", "javascript:" not in src.lower())
    check("No document.write", "document.write" not in src)
    check("No eval()", not _re.search(r"\beval\s*\(", src))

    # XSS: a malicious API error must be escaped, not executed.
    # Stub a key so the request reaches the network path rather than the
    # "not configured" guard.
    page.locator("#contactForm").scroll_into_view_if_needed(); page.wait_for_timeout(400)
    page.evaluate(
        "document.getElementById('cf-access-key').value = "
        "'00000000-1111-2222-3333-444444444444'")
    page.route("https://api.web3forms.com/submit", lambda r: r.fulfill(
        status=400, content_type="application/json",
        body='{"success": "false", "message": "<img src=x onerror=window.__xss=1>"}'))
    page.fill("#cf-name", "XSS Probe")
    page.fill("#cf-email", "xss@example.com")
    page.fill("#cf-message", "Attempting to inject a script via the API response.")
    page.click("#cfSubmit"); page.wait_for_timeout(1800)
    check("Malicious API message does not execute (XSS blocked)",
          page.evaluate("window.__xss === undefined"))
    check("Malicious API message has no injected element",
          page.evaluate("document.querySelectorAll('#formStatus img').length") == 0)
    check("Malicious API message is shown escaped as text",
          "<img" in page.inner_text("#formStatus"),
          page.inner_text("#formStatus")[:80])
    page.unroute("https://api.web3forms.com/submit")

    # XSS via the visitor's own input into the mailto fallback
    page.route("https://api.web3forms.com/submit", lambda r: r.abort())
    page.fill("#cf-name", '"><img src=x onerror=window.__xss2=1>')
    page.fill("#cf-email", "probe@example.com")
    page.fill("#cf-message", '"><script>window.__xss2=1</script> injection attempt here')
    page.click("#cfSubmit"); page.wait_for_timeout(1800)
    check("Visitor input cannot inject via mailto fallback",
          page.evaluate("window.__xss2 === undefined"))
    check("No injected element from visitor input",
          page.evaluate("document.querySelectorAll('#formStatus img, #formStatus script').length") == 0)
    page.unroute("https://api.web3forms.com/submit")

    # External resources must be HTTPS only
    insecure = _re.findall(r'(?:src|href|action)="http://[^"]+', src)
    check("No plaintext http:// resources", not insecure, str(insecure[:3]))

    # Third-party origins should be a short, known list
    origins = sorted(set(_re.findall(r'https://([a-z0-9.-]+)', src)))
    allowed = {"fonts.googleapis.com", "fonts.gstatic.com", "api.web3forms.com", "web3forms.com", "avatars.githubusercontent.com", "github.com",
               "www.linkedin.com", "syedhammadali.netlify.app",
               "schema.org", "www.sitemaps.org", "www.w3.org"}
    unexpected = [o for o in origins if o not in allowed]
    check("No unexpected third-party origins", not unexpected, str(unexpected))

    # ============ RELOAD MUST LAND AT THE TOP ============
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(500)
    page.evaluate("window.scrollTo(0, 3500)")
    page.wait_for_timeout(700)
    check("Scrolled down before reload", page.evaluate("window.scrollY") > 3000)
    page.reload(wait_until="load")
    page.wait_for_timeout(1200)
    check("Reload lands at top of page",
          page.evaluate("window.scrollY") < 10,
          f"scrollY={page.evaluate('window.scrollY')}")
    check("scrollRestoration set to manual",
          page.evaluate("history.scrollRestoration") == "manual")

    # A real deep link must still work
    page.goto(URL + "#projects", wait_until="load")
    page.wait_for_timeout(1200)
    check("Deep link #projects still honoured",
          page.evaluate("window.scrollY") > 100,
          f"scrollY={page.evaluate('window.scrollY')}")
    # ...and reloading a deep link keeps you there
    page.reload(wait_until="load")
    page.wait_for_timeout(1200)
    check("Reloading a deep link stays on that section",
          page.evaluate("window.scrollY") > 100)

    # A stale #main hash on a FRESH load must not strand the visitor mid-page.
    # (Navigate via a clean URL first so #main is a real document load, not a
    # same-document fragment change, which by design does not re-run the script.)
    page.goto("about:blank")
    page.goto(URL + "#main", wait_until="load")
    page.wait_for_timeout(1000)
    check("Stale #main hash is cleaned and lands at top",
          page.evaluate("window.scrollY") < 10 and page.evaluate("location.hash") == "",
          f"y={page.evaluate('window.scrollY')} hash={page.evaluate('location.hash')}")

    # ============ CONTACT DETAILS ============
    page.goto(URL, wait_until="load"); page.wait_for_timeout(400)
    page.locator("#contact").scroll_into_view_if_needed(); page.wait_for_timeout(700)
    labels = page.eval_on_selector_all(
        "#contact .contact-row-label", "els => els.map(e => e.textContent.trim())")
    for want in ["Email", "Phone", "LinkedIn", "GitHub", "Location", "Availability"]:
        check(f"Contact section shows '{want}'", want in labels, str(labels))
    li = page.locator("#contact a[href*='linkedin.com']").first
    check("Contact LinkedIn row is a working link",
          li.get_attribute("href") == "https://www.linkedin.com/in/syed-hammad-ali-8ab074151")
    check("Contact LinkedIn URL is visible text",
          "syed-hammad-ali-8ab074151" in page.inner_text("#contact"))
    check("Contact GitHub row links to hammu1",
          page.locator("#contact a[href='https://github.com/hammu1']").count() >= 1)

    # ============ NO INVENTED DATA IN HERO ============
    hero = page.inner_text("#home")
    for fake in ["passed", "all green", "0 failed", "qa-suite"]:
        check(f"Hero contains no mock test data ('{fake}')", fake not in hero.lower())
    check("Hero toolkit card lists real tools",
          "Claude API" in hero and "Playwright" in hero and "JMeter" in hero)

    # ======================= MOBILE =======================
    m = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                         has_touch=True, device_scale_factor=2)
    merr = []
    m.on("pageerror", lambda e: merr.append(str(e)))
    m.goto(URL, wait_until="load")
    m.wait_for_timeout(900)

    check("Mobile: no JS errors", not merr, "; ".join(merr[:2]))
    check("Mobile: hamburger visible", m.locator("#navToggle").is_visible())
    check("Mobile: drawer starts closed",
          not m.locator("#navLinks").evaluate("e => e.classList.contains('open')"))

    m.click("#navToggle"); m.wait_for_timeout(600)
    check("Mobile: hamburger opens drawer",
          m.locator("#navLinks").evaluate("e => e.classList.contains('open')"))
    check("Mobile: aria-expanded true",
          m.locator("#navToggle").get_attribute("aria-expanded") == "true")

    # The bug from the earlier build: drawer must be fully opaque
    drawer_bg = m.evaluate(
        "getComputedStyle(document.getElementById('navLinks')).backgroundColor")
    check("Mobile: drawer background is opaque (no ghosting)",
          "rgba" not in drawer_bg or drawer_bg.endswith(", 1)"), drawer_bg)

    vis = m.eval_on_selector_all(
        ".nav-links > a[href^='#']",
        "els => els.filter(e => e.getBoundingClientRect().height > 0).length")
    check("Mobile: all 6 tabs tappable", vis == 6, f"{vis} visible")
    check("Mobile: drawer exposes social + theme buttons",
          m.locator(".nav-drawer-extra").is_visible())

    m.click(".nav-links > a[href='#projects']"); m.wait_for_timeout(1100)
    check("Mobile: tapping tab scrolls", m.evaluate("window.scrollY") > 50)
    check("Mobile: tapping tab closes drawer",
          not m.locator("#navLinks").evaluate("e => e.classList.contains('open')"))

    m.click("#navToggle"); m.wait_for_timeout(400)
    m.keyboard.press("Escape"); m.wait_for_timeout(400)
    check("Mobile: Escape closes drawer",
          not m.locator("#navLinks").evaluate("e => e.classList.contains('open')"))

    # Mobile theme toggle inside drawer
    m.click("#navToggle"); m.wait_for_timeout(500)
    before = m.get_attribute("html", "data-theme")
    m.click("#themeToggleMobile"); m.wait_for_timeout(500)
    after = m.get_attribute("html", "data-theme")
    check("Mobile: drawer theme toggle flips theme", after != before, f"{before} -> {after}")
    m.click("#themeToggleMobile"); m.wait_for_timeout(400)
    check("Mobile: drawer theme toggle restores",
          m.get_attribute("html", "data-theme") == before)
    m.keyboard.press("Escape"); m.wait_for_timeout(300)

    ow = m.evaluate("document.documentElement.scrollWidth")
    check("Mobile: no horizontal scroll", ow <= 391, f"scrollWidth={ow}")

    # Mobile form usable + tap targets
    m.locator("#contactForm").scroll_into_view_if_needed(); m.wait_for_timeout(500)
    small = m.eval_on_selector_all(
        "#contactForm input:not([type=hidden]):not([name='botcheck']), #contactForm textarea, #cfSubmit",
        "els => els.filter(e => e.getBoundingClientRect().height < 40).length")
    check("Mobile: form controls meet tap-target size", small == 0, f"{small} too small")
    m.fill("#cf-name", "Mobile Tester")
    m.fill("#cf-email", "m@example.com")
    m.fill("#cf-message", "Checking the mobile contact form works correctly.")
    check("Mobile: form accepts input",
          m.input_value("#cf-name") == "Mobile Tester")

    m.evaluate("window.scrollTo(0,0)"); m.wait_for_timeout(400)
    m.screenshot(path="shots/mobile-hero.png")
    m.click("#navToggle"); m.wait_for_timeout(700)
    m.screenshot(path="shots/mobile-menu.png")
    m.keyboard.press("Escape"); m.wait_for_timeout(400)
    m.locator("#contactForm").scroll_into_view_if_needed(); m.wait_for_timeout(600)
    m.screenshot(path="shots/mobile-form.png")

    # ======================= TABLET =======================
    t = browser.new_page(viewport={"width": 820, "height": 1100})
    t.goto(URL, wait_until="load"); t.wait_for_timeout(700)
    check("Tablet: hamburger shown at 820px", t.locator("#navToggle").is_visible())
    check("Tablet: no horizontal scroll",
          t.evaluate("document.documentElement.scrollWidth") <= 821)
    t.screenshot(path="shots/tablet.png")

    # ============ OS COLOR-SCHEME PREFERENCE ============
    for scheme, want in (("dark", "dark"), ("light", "light")):
        ctx = browser.new_context(color_scheme=scheme)
        pg = ctx.new_page()
        pg.goto(URL, wait_until="load")
        pg.wait_for_timeout(500)
        check(f"OS prefers {scheme} -> site renders {want}",
              pg.get_attribute("html", "data-theme") == want,
              pg.get_attribute("html", "data-theme"))
        if scheme == "dark":
            pg.screenshot(path="shots/desktop-dark.png")
        ctx.close()

    # ======================= NO-JS =======================
    nj = browser.new_context(java_script_enabled=False).new_page()
    nj.goto(URL, wait_until="load"); nj.wait_for_timeout(500)
    body = nj.inner_text("body")
    for kw in ["Technical Skills", "QA Projects", "Professional Experience", "Send me a message"]:
        check(f"No-JS: '{kw}' readable", kw in body)
    op = nj.eval_on_selector_all(
        ".reveal", "els => els.filter(e => getComputedStyle(e).opacity !== '1').length")
    check("No-JS: nothing invisible", op == 0, f"{op} invisible")
    check("No-JS: form still POSTs to Web3Forms",
          nj.get_attribute("#contactForm", "method").upper() == "POST"
          and nj.get_attribute("#contactForm", "action")
              == "https://api.web3forms.com/submit")
    check("No-JS: redirect target present for non-JS submit",
          nj.locator("#contactForm input[name='redirect']").count() == 1)
    nj.screenshot(path="shots/nojs.png", full_page=True)

    browser.close()

print(f"\n{'='*62}\nPASSED {len(passes)}   FAILED {len(fails)}")
if fails:
    print("\nFailures:")
    for f in fails:
        print("  -", f)
sys.exit(1 if fails else 0)
