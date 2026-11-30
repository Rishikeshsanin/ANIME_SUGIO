"""Cross-engine smoke using isolated local catalog and synthetic guest profile.
No public load, no external providers, no real accounts or personal data.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

BASE="http://127.0.0.1:8001"
engine=os.environ.get("SUGIO_BROWSER","chromium")
assert engine in {"chromium","firefox","webkit"}
with sync_playwright() as p:
    browser=getattr(p,engine).launch(headless=True)
    context=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
    page=context.new_page()
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(BASE)
    expect(page.locator("#catalog-status")).to_contain_text("31,011",timeout=90000)
    expect(page.locator("article.card").first).to_be_visible()
    page.get_by_role("button",name="Release center",exact=True).click()
    page.get_by_label("Release season").select_option("2026-FALL")
    expect(page.locator(".release-summary")).to_be_visible()
    page.get_by_role("button",name="Discover",exact=True).click()
    page.get_by_role("button",name="Clear filters",exact=True).click()
    page.get_by_label("Search the catalog").fill("Cowboy Bebop")
    page.get_by_role("button",name="Search",exact=True).click()
    card=page.locator("article.card").filter(has=page.get_by_role("heading",name="Cowboy Bebop",exact=True))
    expect(card).to_have_count(1)
    card.get_by_role("button",name="Details",exact=True).click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).not_to_be_visible()
    card.get_by_role("button",name="Favorite",exact=True).click()
    card.get_by_role("button",name="Use as seed",exact=True).click()
    expect(page.locator("article.card").first).to_be_visible(timeout=90000)
    assert page.get_by_role("heading",name="Cowboy Bebop",exact=True).count()==0
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_role("heading",name="Cowboy Bebop",exact=True)).to_be_visible()
    page.reload()
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_role("heading",name="Cowboy Bebop",exact=True)).to_be_visible()
    page.get_by_role("button",name="Discover",exact=True).click()
    expect(page.locator("article.card").first).to_be_visible()
    for width in (320,390,768,1366):
        page.set_viewport_size({"width":width,"height":900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{engine}: overflow at {width}"
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement !== document.body"), "No keyboard focus target"
    Path("cross-browser-evidence").mkdir(exist_ok=True)
    page.screenshot(path=f"cross-browser-evidence/{engine}-desktop.png",full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path=f"cross-browser-evidence/{engine}-mobile.png",full_page=True)
    assert not errors,errors
    browser.close()
    print(f"{engine}: catalog, release center, keyboard dialog dismissal, recommendations, library persistence and four viewport widths passed")
