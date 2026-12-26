"""Test docs locally or verify a Pages deployment against the checked-out commit."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import which
from subprocess import check_output
from threading import Thread
from time import sleep
from urllib.request import urlopen
import sys

ROOT = Path(__file__).parent / 'docs'


@contextmanager
def server():
    with ThreadingHTTPServer(('127.0.0.1', 0),
                             partial(SimpleHTTPRequestHandler, directory=str(ROOT))) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        try:
            yield 'http://127.0.0.1:%d/' % http.server_port
        finally:
            http.shutdown()


def verify_bytes(url):
    sha = check_output(['git', 'rev-parse', 'HEAD']).strip().decode()
    files = {'revision.txt': (sha+'\n').encode()}
    files.update({('' if f.name == 'index.html' else f.name): f.read_bytes()
                  for f in ROOT.iterdir() if f.is_file()})
    for path, expected in files.items():
        for attempt in range(30):
            try:
                with urlopen(f'{url}{path}?sha={sha}&try={attempt}', timeout=20) as res:
                    payload = res.read()
                    if res.status != 200 or payload != expected:
                        raise ValueError(f'{path} differs from {sha}')
                    print(res.status, path or 'index.html', len(payload), 'bytes')
                    break
            except (OSError, ValueError) as error:
                if attempt == 29:
                    raise
                print('Waiting for Pages', error, flush=True)
                sleep(6)


def check_document(html):
    """The canonical URL must serve the artifact, even after byte checks pass."""
    if html != (ROOT / 'index.html').read_bytes():
        if b'content="Jekyll' in html:
            raise AssertionError('A branch build published Jekyll at the root. '
                                 'Select GitHub Actions in Settings > Pages before pushing.')
        raise AssertionError(f'Browser received {len(html)} bytes at the root, '
                             'different from docs/index.html')


def check_equations(page):
    assert page.locator('.eq').count() == 6
    assert page.locator('.katex-error').count() == 0
    targets = page.locator('[data-tex]')
    missing = targets.evaluate_all("""nodes => nodes
        .filter(n => !n.querySelector('.katex-html') || !n.querySelector('math'))
        .map(n => n.dataset.tex)""")
    assert not missing, f'KaTeX failed to render {missing}'
    assert targets.count() >= 35
    assert page.locator('.terms .katex-display').count() == 9
    page.evaluate('document.fonts.ready')
    # Measure against the available row, including any italic glyph overhang.
    assert page.locator('.terms .katex-display').evaluate_all("""nodes => nodes.every(n => {
        const box = n.getBoundingClientRect();
        const row = n.closest('.terms').getBoundingClientRect();
        return box.height > 0 && box.width > 0 && box.left >= row.left &&
               box.left + n.scrollWidth <= row.right && row.right <= innerWidth;
    })""")
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def browser_check(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium') or which('google-chrome'))
        page = browser.new_page(viewport={'width': 1350, 'height': 940})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: print(m.type, m.text, flush=True)
                if m.type in ('error', 'warning') else None)
        page.on('requestfailed', lambda r: print('Request failed', r.url, r.failure, flush=True))
        response = page.goto(url)
        assert response.status == 200
        check_document(response.body())
        canvas = page.locator('#sums canvas')
        canvas.wait_for()
        page.locator('#signals canvas').wait_for()
        check_equations(page)
        assert page.locator('#sums .legend [aria-pressed=true]').count() == 6
        # Test actual drawn pixels, independent of legend labels or canvas size.
        counts = canvas.evaluate("""c => {
            const a = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
            const lines = [0x215be5,0x008473,0xd14828,0x8e54d8,0xce3783,0xb47a00];
            const counts = lines.map(()=>0);
            for (let i=0;i<a.length;i+=4) {
                const j = lines.indexOf(a[i]*65536+a[i+1]*256+a[i+2]);
                if (j>=0 && a[i+3]>200) counts[j]++;
            }
            return counts;
        }""")
        print('Six trace pixel counts', counts)
        assert min(counts) > 100
        page.screenshot(path='waveforms.png')
        canvas.hover()
        assert page.locator('#sums .tip').inner_text().count('kV') == 6
        for b in page.locator('#sums .ranges button').all():
            b.click()
            assert b.get_attribute('aria-pressed') == 'true'
        trace = page.locator('#sums .legend button').first
        trace.click()
        assert trace.get_attribute('aria-pressed') == 'false'
        trace.click()
        for index, count in enumerate([2, 6, 3, 3, 1, 1, 2, 6]):
            page.select_option('select', index=index)
            assert page.locator('#signals .legend button').count() == count
        page.set_viewport_size({'width': 390, 'height': 880})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        for width, filename in [(1350, 'equations.png'), (344, 'equations-344.png')]:
            page.set_viewport_size({'width': width, 'height': 940})
            check_equations(page)
            page.locator('details').screenshot(path=filename)
        assert not errors, errors
        fallback = browser.new_page(java_script_enabled=False)
        check_document(fallback.goto(url).body())
        assert fallback.locator('.terms [data-tex]').evaluate_all(
            'nodes => nodes.length === 9 && nodes.every(n => n.innerText.trim())')
        assert fallback.locator('.graph img').evaluate_all(
            'imgs => imgs.length===2 && imgs.every(i=>i.complete && i.naturalWidth>1000)')
        browser.close()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        base = sys.argv[1].rstrip('/') + '/'
        verify_bytes(base)
        if '--bytes-only' not in sys.argv:
            browser_check(base)
    else:
        with server() as local:
            browser_check(local)
