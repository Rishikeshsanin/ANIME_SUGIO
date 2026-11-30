"""Native Chromium smoke of the actual v2 app and full copied catalog."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={"width":1366,"height":900},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8000")
    expect(page.locator("#catalog-status")).to_contain_text("12,017")
    page.get_by_label("Search the catalog").fill("One Punch Man")
    page.get_by_role("button",name="Search",exact=True).click()
    first=page.locator("article.card").filter(has=page.get_by_role("heading",name="One Punch Man",exact=True))
    expect(first).to_have_count(1)
    first.get_by_role("button",name="Details").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.get_by_role("button",name="Close anime details").click()
    first.get_by_role("button",name="Favorite",exact=True).click()
    first.get_by_role("button",name="Use as seed").click()
    expect(page.get_by_role("heading",name="Your recommendations")).to_be_visible()
    expect(page.locator("article.card").first).to_be_visible(timeout=15000)
    assert not page.get_by_role("heading",name="One Punch Man",exact=True).count()
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_role("heading",name="One Punch Man",exact=True)).to_be_visible()
    page.get_by_label("Status").select_option("watching")
    expect(page.get_by_label("Favorite One Punch Man")).to_be_checked()
    page.get_by_label("Personal rating").select_option("9")
    page.get_by_label("Episodes watched for One Punch Man").fill("3")
    page.get_by_label("Episodes watched for One Punch Man").press("Tab")
    page.reload()
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_label("Episodes watched for One Punch Man")).to_have_value("3")
    expect(page.get_by_label("Personal rating")).to_have_value("9")
    expect(page.get_by_label("Favorite One Punch Man")).to_be_checked()
    with page.expect_download() as d:
        page.get_by_role("button",name="Export library").click()
    assert d.value.suggested_filename=="sugio-library.json"
    page.get_by_role("button",name="Taste Lab",exact=True).click()
    expect(page.get_by_role("heading",name="Taste DNA")).to_be_visible()
    expect(page.get_by_text("Episodes logged: 3")).to_be_visible()
    for width in (320,390,768,1366):
        page.set_viewport_size({"width":width,"height":900})
        page.get_by_role("button",name="Discover",exact=True).click()
        expect(page.locator("article.card").first).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}"
    assert not errors, errors
    browser.close()
    print("Chromium: search, detail, seed, recommendation, persistent library, export, taste and responsive widths passed")
