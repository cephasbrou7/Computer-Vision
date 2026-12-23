"""Exporte docs/architecture.html en PNG et en PDF. Demande Playwright et Chromium."""

from pathlib import Path

from playwright.sync_api import sync_playwright

DOSSIER = Path(__file__).resolve().parent.parent / "docs"

with sync_playwright() as playwright:
    navigateur = playwright.chromium.launch()
    page = navigateur.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
    page.goto((DOSSIER / "architecture.html").as_uri())
    page.evaluate("document.fonts.ready")
    page.screenshot(path=DOSSIER / "architecture.png")
    page.pdf(path=DOSSIER / "architecture.pdf", prefer_css_page_size=True, print_background=True)
    navigateur.close()
