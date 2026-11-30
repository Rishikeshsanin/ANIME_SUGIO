"""One-shot public endpoint browser acceptance; no load testing or keepalive."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
BASE="https://anime-sugio.onrender.com"
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    context=browser.new_context(viewport={"width":1366,"height":900})
    page=context.new_page()
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    with page.expect_response(lambda response: response.url==BASE+"/api/bootstrap" and response.status==200,timeout=120000) as bootstrap:
        page.goto(BASE,wait_until="domcontentloaded",timeout=120000)
    data=bootstrap.value.json()
    assert data["health"]["titles"]==31011
    assert len(data["page"]["items"])==24
    expect(page.locator("#catalog-retry")).to_be_hidden()
    print("Verified repaired deployment: bootstrap returned 31,011 catalog records and 24 initial titles")
    expect(page.locator("#catalog-status")).to_contain_text("31,011",timeout=120000)
    expect(page.locator("article.card").first).to_be_visible(timeout=90000)
    print("Hosted catalog loaded:",page.locator("article.card").count())
    page.get_by_label("Search the catalog").fill("Cowboy Bebop")
    page.get_by_role("button",name="Search",exact=True).click()
    card=page.locator("article.card").filter(has=page.get_by_role("heading",name="Cowboy Bebop",exact=True))
    expect(card).to_have_count(1,timeout=90000)
    card.get_by_role("button",name="Details").click()
    expect(page.get_by_role("dialog")).to_contain_text("First release:")
    page.get_by_role("button",name="Close anime details").click()
    card.get_by_role("button",name="Favorite",exact=True).click()
    card.get_by_role("button",name="Use as seed").click()
    expect(page.locator("article.card").first).to_be_visible(timeout=90000)
    assert not page.get_by_role("heading",name="Cowboy Bebop",exact=True).count()
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_role("heading",name="Cowboy Bebop",exact=True)).to_be_visible()
    page.reload(wait_until="domcontentloaded")
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_role("heading",name="Cowboy Bebop",exact=True)).to_be_visible(timeout=90000)
    page.get_by_role("button",name="Discover",exact=True).click()
    expect(page.locator("article.card").first).to_be_visible(timeout=90000)
    Path("hosted-evidence").mkdir(exist_ok=True)
    page.screenshot(path="hosted-evidence/desktop.png",full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path="hosted-evidence/mobile.png",full_page=True)
    assert not errors,errors
    browser.close()
    print("PUBLIC HTTPS browser smoke passed: catalog, search, details, recommendations, saved library, reload and mobile")
