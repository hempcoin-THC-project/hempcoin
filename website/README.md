# hempcoin.org website and whitepaper: source

Everything needed to rebuild hempcoin.org and the whitepaper from scratch.

## Folders

| Folder | What it is |
|---|---|
| site2/ | The original hand made pages (index.html, tools.html) and downloads. make_site.py edits these with exact text swaps. |
| web/ | The builders. make_site.py builds the site into web/hempcoin_site/. seo.py adds titles, meta tags, structured data and the sitemap. linkcheck.py checks every link. |
| web/base_pages.py | Builds buy, official, bridge, reserves and security pages. Base token buttons stay hidden until web/official.json says launched. |
| web/numbers/ | Snapshot stats and the balance files for the launch balance checker. |
| web/og/ | Social share images. |
| whitepaper/ | build.py writes thc-whitepaper.html (charts in charts.py). make_pdf.py prints the PDF. |
| brand/ | Coin logo files. |
| bud/ | Bud Empire thumbnail for the home page. |
| mcp/ | AI agent server files offered as downloads. |

## Build

Python 3 with Pillow. Playwright with Chromium is needed for the PDFs.

```
cd website
python3 whitepaper/build.py
python3 whitepaper/make_pdf.py
TESTNET_LIVE=1 python3 web/make_site.py
python3 web/seo.py
python3 web/linkcheck.py web/hempcoin_site
```

TESTNET_LIVE=1 must stay on while the Seedling testnet runs. It adds testnet.html, the download buttons and the testnet links.

Rule for edits: make_site.py fails loudly ("missing: ...") when a text swap no longer matches. Fix the swap, do not remove the check.

## Upload

The site is on Namecheap shared hosting (cPanel, premium220.web-hosting.com). The live folder is /home/webtkmtw/hempcoin.org. The owner signs in to cPanel himself.

1. Zip only the changed files from web/hempcoin_site, keeping their folders.
2. In cPanel File Manager, open the hempcoin.org folder, then Upload, tick Overwrite, and upload the zip.
3. Extract it in place, then delete the zip.

## Public repo

This folder is public. Never add keys, passwords, wallet files with real coins, or the private bridge review notes. The security page uses the already public copies in bridge/base when the private notes are missing.
