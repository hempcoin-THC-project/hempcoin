"""Print thc-whitepaper.html to HempCoin_THC_Whitepaper.pdf (needs: pip install playwright && playwright install chromium)."""
import os
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1280, 'height': 900})
    pg.goto('file://' + os.path.join(HERE, 'thc-whitepaper.html')); pg.wait_for_timeout(1200)
    pg.pdf(path=os.path.join(HERE, 'HempCoin_THC_Whitepaper.pdf'), format='Letter', print_background=True,
           margin={'top': '0.5in', 'bottom': '0.5in', 'left': '0.4in', 'right': '0.4in'})
    b.close()
print('wrote HempCoin_THC_Whitepaper.pdf')
