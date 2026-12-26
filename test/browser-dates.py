"""Run with uv run --no-project python test/browser-dates.py ARTIFACT_DIR."""

import json
import pathlib
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


def check_sort(page, artifacts, locale):
    original = "検証レポート"
    newer = "後から作成したレポート"
    titles = page.locator("#reports .report-row strong")
    sort = page.locator("#sort")
    expect(sort).to_have_value("updated_desc")
    expect(titles).to_have_text([original, newer])

    page.screenshot(path=artifacts / f"{locale}-cards.png")
    rows = page.locator("#reports .report-row")
    assert rows.first.bounding_box()["x"] < rows.last.bounding_box()["x"]
    page.get_by_role("button", name="リスト", exact=True).click()
    page.reload()
    expect(page.locator("#list")).to_have_attribute("aria-pressed", "true")
    expect(titles).to_have_text([original, newer])
    assert rows.first.bounding_box()["y"] < rows.last.bounding_box()["y"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for value, label, order in (
        ("created_desc", "作成日が新しい順", [newer, original]),
        ("created_asc", "作成日が古い順", [original, newer]),
        ("updated_asc", "更新日が古い順", [newer, original]),
        ("updated_desc", "更新日が新しい順", [original, newer]),
    ):
        with page.expect_response(
            lambda response: urlsplit(response.url).path.endswith("/api/reports")
            and parse_qs(urlsplit(response.url).query).get("sort") == [value]
        ) as listing:
            sort.select_option(label=label)
        assert listing.value.ok
        expect(sort).to_have_value(value)
        expect(titles).to_have_text(order)
    page.screenshot(path=artifacts / f"{locale}-sort.png")


def check_dates(browser, ui, artifacts, locale, timezone, width, dates, revision_dates):
    page = browser.new_page(
        locale=locale, timezone_id=timezone, viewport={"width": width, "height": 900}
    )
    try:
        page.goto(ui)
        check_sort(page, artifacts, locale)
        row = page.locator("#reports .report-row").filter(has_text="検証レポート")
        for date in dates:
            expect(row).to_contain_text(date)
        row.screenshot(path=artifacts / f"{locale}-list.png")
        row.click()
        page.get_by_role("button", name="詳細・操作").click()
        metadata = page.locator("#report-dates")
        expect(metadata).to_be_visible()
        for date in dates:
            expect(metadata).to_contain_text(date)
        expect(page.locator("#report-meta")).to_contain_text(revision_dates[1])

        page.locator("#version").select_option("1")
        expect(page.locator("#report-meta")).to_contain_text(revision_dates[0])
        for date in dates:
            expect(metadata).to_contain_text(date)
        page.locator("#report-details").screenshot(path=artifacts / f"{locale}-details.png")
        page.get_by_role("button", name="一覧へ").click()
        expect(row).to_be_visible()
        expect(page.locator("#list")).to_have_attribute("aria-pressed", "true")
        page.locator("#cards").click()
        expect(page.locator("#cards")).to_have_attribute("aria-pressed", "true")
    finally:
        page.close()


artifacts = pathlib.Path(sys.argv[1]).resolve()
artifacts.mkdir(parents=True, exist_ok=True)
with subprocess.Popen(
    ["node", "test/browser-fixture.mjs", "--report-dates"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
) as fixture:
    try:
        ui = json.loads(fixture.stdout.readline())["base"] + "/api/extensions/xangi-report/ui"
        with sync_playwright() as p:
            browser = p.chromium.launch()
            check_dates(
                browser, ui, artifacts, "ja-JP", "Asia/Tokyo", 1366,
                ("作成日：2026/11/14", "更新日：2026/12/2"),
                ("版の作成日時：2026/11/16 9:15:00", "版の作成日時：2026/12/2 9:15:00"),
            )
            check_dates(
                browser, ui, artifacts, "en-US", "America/Los_Angeles", 390,
                ("Created: 11/13/2026", "Updated: 12/1/2026"),
                ("Revision created: 11/15/2026, 4:15:00 PM", "Revision created: 12/1/2026, 4:15:00 PM"),
            )
            browser.close()
    finally:
        fixture.stdin.close()
        fixture.wait(timeout=15)
print("Report date and sort browser checks passed (ja-JP desktop and en-US mobile)")
