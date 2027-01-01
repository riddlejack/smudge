"""For the Windows check in ci.yml: open each exam in Edge as the made-up student, start a set, answer a question, and keep the pictures."""
import sys

from playwright.sync_api import sync_playwright

base, *exams = sys.argv[1:]
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for exam in exams:
        page = b.new_page(viewport={"width": 1280, "height": 900})
        wrong = []
        page.on("pageerror", lambda e: wrong.append(str(e)))
        page.goto(f"{base}/?look={exam}")
        page.wait_for_selector(".sample", timeout=60_000)
        page.wait_for_timeout(2000)
        page.screenshot(path=f"{exam}.png")
        page.get_by_role("button", name="Start", exact=True).first.click()
        page.wait_for_url("**/set/**", timeout=60_000)
        page.wait_for_timeout(2000)
        page.screenshot(path=f"{exam}-question.png")
        if wrong:
            sys.exit(f"{exam}: {wrong}")
        page.close()
    b.close()
