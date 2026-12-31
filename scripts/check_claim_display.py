"""Browser smoke test. Requires Playwright, Chromium and assay-ai."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright
from assay.keystore import AssayKeyStore
from assay.proof_pack import ProofPack

DOCS = Path(__file__).resolve().parents[1] / "docs"


def check(page, url, sample, expected, claim, pack=None):
    page.goto(url + ("?sample=" + sample if sample else ""))
    if pack:
        page.locator("#fileInput").set_input_files(
            [str(p) for p in pack.iterdir() if p.is_file()]
        )
    label = page.locator("#verdictLabel")
    label.wait_for(state="visible", timeout=10000)
    actual = label.text_content()
    assert actual == expected, (actual, expected)
    assert "<dt>Signer-reported claims</dt><dd>" + claim + "</dd>" in page.locator("#metaGrid").inner_html()
    page.locator("#copyBtn").click()
    page.wait_for_function("typeof window.copied === 'string'")
    copied = page.evaluate("window.copied")
    assert "Verdict:     " + expected in copied, copied
    assert "Claims:      " + claim + " (signer-reported only, no independent rule check)" in copied, copied
    print("OK", expected)


def main():
    handler = partial(SimpleHTTPRequestHandler, directory=str(DOCS))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, TemporaryDirectory() as tmp:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/verify.html"
        receipt = dict(receipt_id="q", type="session_metadata", _trace_id="unevaluated",
                       timestamp="2026-12-30T01:00:00Z", schema_version="3.0")
        pack = ProofPack(run_id="unevaluated", entries=[receipt], claims=None).build(
            Path(tmp) / "pack", AssayKeyStore(Path(tmp) / "keys")
        )
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.add_init_script("""
                Object.defineProperty(navigator, 'clipboard', {
                    value: {writeText: async value => { window.copied = value }}
                })
            """)
            check(page, url, "pass", "SIGNER REPORTED PASS", "PASS")
            check(page, url, "honest-fail", "SIGNER REPORTED FAIL", "FAIL")
            check(page, url, "tampered", "TAMPERED", "N/A")
            check(page, url, None, "INTACT, NOT EVALUATED", "N/A", pack)
            browser.close()
        server.shutdown()


if __name__ == "__main__":
    main()
