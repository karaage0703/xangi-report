"""Run with uv run --no-project python test/browser-navigation.py ARTIFACT_DIR [chromium webkit]."""
import json
import pathlib
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

ORIGINAL = """<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{font:16px system-ui;margin:16px}a{display:inline-flex;align-items:center;min-height:44px}
h2{width:fit-content}.spacer{height:1400px}</style>
<h1 id="contents">レポートの目次</h1>
<a id="jump" href="#%E8%A9%B3%E7%B4%B0"><span>詳細へ</span></a>
<a id="same-url" href="view?presentation=1#別の見出し">次の項目へ</a>
<a id="control" href="#詳細" onclick="event.preventDefault()">JS操作</a>
<a id="external" href="https://example.invalid/#詳細" target="_blank">外部の項目</a>
<div class="spacer"></div><h2 id="詳細">項目の詳しい説明</h2>
<a id="return" href="#contents">目次へ戻る</a>
<button id="grow" onclick="document.body.style.paddingBottom='900px'">追記を表示</button>
<div class="spacer"></div><h2 id="別の見出し">次の項目の説明</h2>
<div style="height:650px"></div></html>"""

SCRIPTED = ORIGINAL.replace('#%E8%A9%B3%E7%B4%B0', '#詳細').replace('</html>', """
<script>
// Model a report whose handler focuses its destination, with no ancestor scrolling.
Element.prototype.scrollIntoView = () => {};
document.getElementById('jump').addEventListener('click', (event) => {
  event.preventDefault();
  const target = document.getElementById('詳細');
  target.scrollIntoView({block:'start'});
  target.tabIndex = -1;
  target.focus({preventScroll:true});
});
</script></html>""")

artifacts = pathlib.Path(sys.argv[1]).resolve()
artifacts.mkdir(parents=True, exist_ok=True)


def verify_heading(page, heading):
    expect(heading).to_be_in_viewport(ratio=0.9)
    box = heading.bounding_box()
    viewport = page.locator("#report-viewport").bounding_box()
    assert viewport["y"] - 2 <= box["y"]
    assert box["y"] + box["height"] <= viewport["y"] + viewport["height"]
    return round(box["y"], 2)


def verify_messages(page, frame):
    # A valid-looking request from the top window must not move the reader.
    old_scroll = page.locator("#report-viewport").evaluate("e => e.scrollTop")
    page.evaluate("""() => {
      const frame = document.getElementById('report-frame');
      window.postMessage({type: 'xangi-report-fragment', url: frame.src, x: 0, y: 700}, '*');
    }""")
    frame.locator("body").evaluate("""() => {
      const fragment = {type: 'xangi-report-fragment', url: location.href, x: 0, y: 700};
      for (const changes of [
        {url: location.href.replace('presentation=1', 'presentation=0')},
        {url: 'https://example.invalid/'}, {y: Infinity}, {x: '0'}, {x: NaN}, {y: -20},
        {y: 999999}, {type: 'unknown'}
      ]) parent.postMessage({...fragment, ...changes}, '*');
    }""")
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert page.locator("#report-viewport").evaluate("e => e.scrollTop") == old_scroll


def run(browser, base, engine, mode, width, touch):
    page = browser.new_page(viewport={"width": width, "height": 844}, locale="ja-JP",
                            is_mobile=touch, has_touch=touch,
                            color_scheme="dark" if mode == "mobile" else "light")
    errors = []
    external = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    def block_external(route):
        external.append(route.request.url)
        route.abort()

    page.route("https://example.invalid/**", block_external)
    api = base + "service/api/reports"
    created = page.request.post(api, data={"title": "ナビゲーション検証", "content": ORIGINAL})
    assert created.ok, created.status
    rid = created.json()["id"]
    report = f"{api}/{rid}"
    for previous, content in enumerate((SCRIPTED, "<h1>最新版の本文</h1>"), start=1):
        assert page.request.put(report, data={"expectedRevision": previous, "title": "ナビゲーション検証", "content": content}).ok

    def activate(locator):
        (locator.tap if touch else locator.click)()

    frame = page.frame_locator("#report-frame")
    notice = page.locator("#revision-notice")
    for revision in (1, 2):
        url = f"{base}ui#report={rid}&revision={revision}"
        page.goto(url)
        expect(frame.locator("#contents")).to_be_visible()
        page.wait_for_function("() => document.getElementById('report-frame').offsetHeight > 3000")
        verify_messages(page, frame)
        activate(frame.locator("#control"))
        verify_heading(page, frame.locator("#contents"))
        activate(frame.locator("#external"))
        dialog = page.locator("#external-link-dialog")
        expect(dialog).to_be_visible()
        assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
        if revision == 1:
            page.screenshot(path=str(artifacts / f"{engine}-{mode}-external.png"))
        activate(dialog.get_by_role("button", name="キャンセル"))
        expect(dialog).to_be_hidden()
        verify_heading(page, frame.locator("#contents"))
        assert not external
        if revision == 1 and mode == "desktop":
            frame.locator("#jump").focus()
            page.keyboard.press("Enter")
        else:
            activate(frame.locator("#jump"))
        y = verify_heading(page, frame.locator("#詳細"))
        assert page.url == url
        expect(notice).to_contain_text(f"第{revision}版を表示中")
        expect(notice).to_contain_text("最新版（第3版）を開く")
        if revision == 2:
            page.screenshot(path=str(artifacts / f"{engine}-{mode}-heading.png"))
        frame_height = page.locator("#report-frame").evaluate("e => e.offsetHeight")
        activate(frame.locator("#grow"))
        page.wait_for_function("(height) => document.getElementById('report-frame').offsetHeight > height", arg=frame_height)
        activate(frame.locator("#return"))
        verify_heading(page, frame.locator("#contents"))
        # A relative URL with the same path and query still refers to this document.
        page.locator("#viewer-zoom").select_option("1.25")
        activate(frame.locator("#same-url"))
        verify_heading(page, frame.locator("#別の見出し"))
        page.locator("#viewer-zoom").select_option("width")

        # Keep the former WindowProxy and verify it can't control the next revision.
        page.evaluate(r"""() => {
          const frame = document.getElementById('report-frame');
          window.oldReportWindow = frame.contentWindow;
          window.oldReportMessage = new MessageEvent('message', {
            source: oldReportWindow, origin: 'null',
            data: {
              type: 'xangi-report-size', url: frame.src.replace(/versions\/[12]\//, 'versions/3/'),
              width: 5000, height: 9000
            }
          });
        }""")
        latest = notice.get_by_role("link")
        if mode == "desktop":
            latest.focus()
            page.keyboard.press("Enter")
            expect(page.locator("#report-viewport")).to_be_focused()
        else:
            activate(latest)
        expect(frame.get_by_role("heading", name="最新版の本文")).to_be_in_viewport()
        expect(notice).to_be_hidden()
        assert page.url == f"{base}ui#report={rid}"
        if revision == 2:
            page.screenshot(path=str(artifacts / f"{engine}-{mode}-latest.png"))
        page.evaluate("""() => {
          const frame = document.getElementById('report-frame');
          if (oldReportWindow === frame.contentWindow) throw Error('Report frame was reused');
          if (oldReportMessage.data.url !== frame.src) throw Error('Incorrect test URL');
          dispatchEvent(oldReportMessage);
          if (frame.offsetHeight >= 9000) throw Error('An old report resized the reader');
        }""")
        page.go_back()
        expect(notice).to_contain_text(f"第{revision}版を表示中")
        assert page.url == url
        if revision == 2:
            page.screenshot(path=str(artifacts / f"{engine}-{mode}-older.png"))
        print(json.dumps(dict(engine=engine, mode=mode, revision=revision, heading_y=y,
                              latest=True, back=True, rejected_messages=True)), flush=True)

    page.goto(f"{base}ui#report={rid}&revision=3")
    expect(frame.get_by_role("heading", name="最新版の本文")).to_be_in_viewport()
    expect(notice).to_be_hidden()
    for revision, original in enumerate((ORIGINAL, SCRIPTED), start=1):
        for endpoint in ("view", "download"):
            response = page.request.get(f"{report}/versions/{revision}/{endpoint}")
            assert response.ok and response.text() == original
    assert not errors, errors
    page.close()


with subprocess.Popen(["node", "test/browser-fixture.mjs"], stdin=subprocess.PIPE,
                      stdout=subprocess.PIPE, text=True) as fixture:
    try:
        base = json.loads(fixture.stdout.readline())["base"] + "/api/extensions/xangi-report/"
        with sync_playwright() as p:
            for name in sys.argv[2:] or ("chromium", "webkit"):
                with getattr(p, name).launch() as browser:
                    for mode, width, touch in (("desktop", 1280, False), ("mobile", 390, False), ("touch", 390, True)):
                        run(browser, base, name, mode, width, touch)
    finally:
        fixture.stdin.close()
