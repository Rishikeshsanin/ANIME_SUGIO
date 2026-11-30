"""Regression for first-load blank screen, API errors and retry.
Real app routes are used except one deliberately injected bootstrap failure.
"""
from playwright.sync_api import sync_playwright,expect

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={"width":390,"height":844})
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/api/bootstrap",lambda route:route.fulfill(status=503,content_type="application/json",body='{"detail":"Temporary catalog unavailable"}'))
    page.goto("http://127.0.0.1:8001")
    expect(page.locator("#catalog-status")).to_have_text("Temporary catalog unavailable")
    expect(page.locator("#catalog-retry")).to_be_visible()
    expect(page.get_by_text("Catalog unavailable. Your library is still accessible.")).to_be_visible()
    page.get_by_role("button",name="My library",exact=True).click()
    expect(page.get_by_text("Your library is empty.",exact=False)).to_be_visible()
    page.unroute("**/api/bootstrap")
    page.get_by_role("button",name="Retry connection").first.click()
    expect(page.locator("#catalog-status")).to_contain_text("31,011",timeout=90000)
    page.get_by_role("button",name="Discover",exact=True).click()
    expect(page.locator("article.card").first).to_be_visible()
    assert not errors,errors
    browser.close()
    print("Startup regression: explicit failure, offline library access, recovery and real catalog cards passed")
