from playwright.sync_api import sync_playwright,expect

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={"width":390,"height":844})
    page.goto("http://127.0.0.1:8001")
    expect(page.locator("#catalog-status")).to_contain_text("31,011")
    page.get_by_role("button",name="Watch together",exact=True).click()
    expect(page.get_by_role("button",name="Find group matches")).to_be_disabled()
    for number in (1,2):
        person=page.locator(".group-person").nth(number-1)
        person.get_by_label(f"Person {number} anime search").fill("Cowboy Bebop")
        person.get_by_role("button",name="Find favorite").click()
        person.get_by_role("button",name="Cowboy Bebop",exact=True).click()
    page.get_by_role("button",name="Find group matches").click()
    expect(page.locator("article.card").first).to_be_visible()
    expect(page.locator("article.card").first.get_by_label("Person 1 content similarity")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.reload()
    page.get_by_role("button",name="Watch together",exact=True).click()
    expect(page.get_by_role("button",name="Find group matches")).to_be_disabled()
    browser.close()
    print("Watch together Chromium: two-person search, recommendations, per-person fit, mobile width and session-only selections passed")
