import base64, sys
from playwright.sync_api import sync_playwright
coin = base64.b64encode(open('/home/claude/thc/brand/coin1000.png','rb').read()).decode()
CARDS = {
 'home':       ('Since 2013', 'HempCoin is now its own<br>post quantum layer 1', 'NIST vaults from block 0 · Komodo holders carry over · 300M cap'),
 'whitepaper': ('Whitepaper v3.0', 'The HempCoin THC<br>Whitepaper', 'Post quantum design, carried over genesis, tokenomics, roadmap'),
 'numbers':    ('THC by the Numbers', '1,027,968 addresses<br>carried over', '8,897 wallets untouched since 2019 · check your launch balance'),
 'wallets':    ('The THC Wallet', 'Post quantum vaults<br>by default', 'Staking · encrypted messages · guarded savings · scam shield'),
 'developers': ('Exchanges and Developers', 'List THC,<br>step by step', 'Watch only vault deposits · offline signing · RPC · AI agents'),
 'buy':        ('How to buy THC', 'Buy THC with the app<br>you already use', 'Coinbase app · Coinbase Wallet · MetaMask · Phantom · Uniswap'),
 'official':   ('Official address', 'One real THC.<br>One address.', 'If the contract address does not match, it is fake'),
 'bridge':     ('THC on Base', 'Backed one for one,<br>checked live', 'Two signers on every release · public proof of reserves'),
 'tools':      ('Free Tools', 'Your old keys,<br>your coins', 'Get private keys offline · verify genesis · set up vaults'),
}
TPL = '''<html><head><style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=DM+Sans:wght@400;500&display=block');
body{margin:0;width:1200px;height:630px;background:radial-gradient(circle at 80% 30%,#1a4d22 0,#0f2e14 45%,#071a0a 100%);font-family:'DM Sans',sans-serif;color:#edf8ef;overflow:hidden;position:relative}
.wrap{position:absolute;left:80px;top:70px;bottom:120px;width:730px;display:flex;flex-direction:column;justify-content:center}
.k{font-family:Syne,sans-serif;font-weight:700;font-size:26px;letter-spacing:.14em;text-transform:uppercase;color:#6cc478}
h1{margin:22px 0 26px;font-family:Syne,sans-serif;font-weight:800;font-size:58px;line-height:1.08}
p{margin:0;font-size:27px;color:#a8ddb0;line-height:1.4}
.u{position:absolute;left:80px;bottom:62px;font-family:Syne,sans-serif;font-weight:700;font-size:30px;color:#fff}
.u b{color:#6cc478}
img{position:absolute;right:70px;top:150px;width:330px;height:330px;filter:drop-shadow(0 20px 60px rgba(61,170,74,.45))}
.bar{position:absolute;left:0;bottom:0;width:100%;height:10px;background:linear-gradient(90deg,#3daa4a,#338ced,#d28e05,#e24d8b)}
</style></head><body><div class="wrap"><div class="k">KICK</div><h1>TITLE</h1><p>SUB</p></div><div class="u">hempcoin<b>.org</b></div>
<img src="data:image/png;base64,COIN"><div class="bar"></div></body></html>'''
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg = b.new_page(viewport={'width':1200,'height':630})
    for name,(k,t,s) in CARDS.items():
        pg.set_content(TPL.replace('KICK',k).replace('TITLE',t).replace('SUB',s).replace('COIN',coin), wait_until='networkidle')
        pg.wait_for_timeout(600)
        pg.screenshot(path=f'{name}.jpg', type='jpeg', quality=88)
    b.close()
