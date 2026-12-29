#!/usr/bin/env python3
"""Build the complete hempcoin.org static site into web/hempcoin_site/.
Starts from the current site2 pages, brings them in line with the upgrade plan and the
whitepaper, and adds wallets.html, developers.html, the whitepaper and redirects."""
import html, os, re, shutil, subprocess

ROOT = os.environ.get('THC_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'web', 'hempcoin_site')
idx = open(os.path.join(ROOT, 'site2', 'index.html')).read()
tools = open(os.path.join(ROOT, 'site2', 'tools.html')).read()


def sub(s, a, b, count=1):
    if a not in s:
        raise SystemExit('missing: ' + a[:90])
    return s.replace(a, b, count)


def cut(s, start, end):
    """Remove from marker start up to (not including) marker end."""
    i, j = s.index(start), s.index(end)
    return s[:i] + s[j:]


def between(s, start, end):
    i = s.index(start)
    return s[i:s.index(end, i)]


# ---------------------------------------------------------------- shared pieces
NAV_LINKS = '''<div class="nav-links">
<a href="index.html#plan">The Plan</a><a href="index.html#quantum">Quantum</a><a href="wallets.html">Wallets</a><a href="index.html#hemptrac">HempTRAC</a>
<a href="numbers.html">Numbers</a><a href="developers.html">Developers</a><a href="tools.html">Tools</a><a href="buy.html">Buy THC</a><a href="https://play.hempcoin.org" target="_blank" rel="noopener">Play</a>
<a href="thc-whitepaper.html" class="nav-cta">Whitepaper</a>
</div>'''

FT_LINKS = '''<div class="ft-links">
    <a href="thc-whitepaper.html">Whitepaper</a><a href="downloads/HempCoin_THC_Whitepaper.pdf">Whitepaper PDF</a>
    <a href="numbers.html">Numbers</a><a href="wallets.html">Wallets</a><a href="developers.html">Developers</a><a href="developers.html#exchanges">Exchanges</a>
    <a href="index.html#roadmap">Roadmap</a><a href="index.html#hemptrac">HempTRAC</a><a href="tools.html">Tools</a>
    <a href="buy.html">Buy THC</a><a href="official.html">Official Address</a><a href="bridge.html">Bridge</a><a href="reserves.html">Reserves</a><a href="security.html">Security</a>
    <a href="https://x.com/thehempcoin" target="_blank" rel="noopener">X</a><a href="https://t.me/HempCoinOfficial" target="_blank" rel="noopener">Telegram</a>
    <a href="https://play.hempcoin.org" target="_blank" rel="noopener">Play Bud Empire</a><a href="index.html#say">Your Say</a></div>'''

EXTRA_CSS = '''<style>
.nav-links a{white-space:nowrap}
.wpband{display:grid;grid-template-columns:1.2fr .8fr;gap:2.5rem;align-items:center;background:linear-gradient(135deg,rgba(15,46,20,.85),rgba(8,22,10,.9));border:1px solid var(--g600);border-radius:20px;padding:2.6rem}
.wpband h2{margin-bottom:1rem}.wpband ul{list-style:none;padding:0;margin:1.2rem 0 0;display:grid;gap:.55rem}
.wpband li{color:var(--muted);font-size:.95rem;padding-left:1.5rem;position:relative}.wpband li:before{content:"✓";position:absolute;left:0;color:var(--g300);font-weight:700}
.wpcover{background:#0c1e0e;border:1px solid var(--border2);border-radius:16px;padding:2rem;text-align:center}
.wpcover img{width:96px;height:96px}.wpcover b{display:block;font-family:Syne,sans-serif;font-size:1.5rem;color:#fff;margin:.9rem 0 .2rem}
.wpcover span{font-size:.8rem;color:var(--g300);letter-spacing:.12em;text-transform:uppercase}
.wpcover .btn-p,.wpcover .btn-o{display:block;margin-top:.8rem}
.rm5{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.8rem;margin-top:2rem}
.rm5 .st{border:1.5px dashed rgba(61,170,74,.5);border-radius:14px;padding:1.1rem 1rem .6rem;background:rgba(61,170,74,.04)}
.rm5 .st.done{border-style:solid;border-color:var(--g600);background:rgba(45,138,58,.14)}
.rm5 small{font-size:.7rem;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.rm5 h4{font-family:Syne,sans-serif;color:#fff;font-size:1.05rem;margin:.35rem 0 .7rem}
.rm5 ul{list-style:none;padding:0;margin:0}.rm5 li{font-size:.85rem;color:var(--muted);padding:0 0 .55rem 1.2rem;position:relative;line-height:1.45}
.rm5 li:before{content:"○";position:absolute;left:0}.rm5 .done li:before{content:"✓";color:var(--g300);font-weight:700}
.md{max-width:900px}.md h3{font-family:Syne,sans-serif;color:#fff;font-size:1.25rem;margin:2.4rem 0 .8rem}
.md h4{font-family:Syne,sans-serif;color:var(--g200);font-size:1rem;margin:1.6rem 0 .5rem}
.md p,.md li{color:var(--muted);font-size:.97rem;line-height:1.75}.md p{margin:.8rem 0}.md ol,.md ul{padding-left:1.4rem;margin:.6rem 0}
.md strong{color:#fff;font-weight:500}.md table.jt{margin-top:1.2rem}
.md code,.cmd code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.84em;background:rgba(61,170,74,.1);border:1px solid rgba(61,170,74,.22);border-radius:5px;padding:.08rem .35rem;color:var(--g200);word-break:break-word}
.md pre{background:#060e07;border:1px solid var(--border2);border-radius:10px;padding:1rem 1.2rem;overflow-x:auto}
.md pre code{background:none;border:0;padding:0}
.toc2{display:flex;flex-wrap:wrap;gap:.6rem;margin:1.6rem 0 0}.toc2 a{font-size:.85rem;border:1px solid var(--border2);border-radius:100px;padding:.4rem .9rem;color:var(--g200);text-decoration:none}
.toc2 a:hover{border-color:var(--g300)}
.dlrow{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem;margin-top:1.6rem}
.dl{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:1.3rem 1.4rem;display:flex;flex-direction:column;gap:.5rem}
.dl h4{font-family:Syne,sans-serif;color:#fff;font-size:1rem;margin:0}.dl p{font-size:.88rem;color:var(--muted);margin:0;flex:1}
.dl .btn-p,.dl .btn-o{align-self:flex-start;margin-top:.5rem;font-size:.85rem}
.soon{display:inline-block;font-size:.78rem;color:var(--gold);border:1px solid rgba(201,168,76,.35);border-radius:100px;padding:.3rem .8rem;margin-top:.5rem;align-self:flex-start}
@media(max-width:1100px){.rm5{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:768px){.stats{grid-template-columns:repeat(2,minmax(0,1fr))!important}.stat{min-width:0}.stat-n{font-size:clamp(1.3rem,7vw,2rem)!important}section [style*="grid-template-columns"]{grid-template-columns:1fr!important}section *{min-width:0}html,body{overflow-x:clip}.hero h1{font-size:clamp(2rem,9.5vw,3rem)!important;overflow-wrap:break-word}.wpband{grid-template-columns:1fr;padding:1.6rem}.rm5{grid-template-columns:1fr}.md table.jt{display:block;overflow-x:auto}}
</style>
'''


def fix_head(h, title, desc, path):
    h = re.sub(r'<title>.*?</title>', f'<title>{html.escape(title)}</title>', h, flags=re.S)
    for name in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        h = re.sub(r'(<meta ' + name + r' content=")[^"]*', lambda m: m.group(1) + html.escape(desc), h)
    h = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + html.escape(title), h)
    h = re.sub(r'(<meta name="twitter:title" content=")[^"]*', lambda m: m.group(1) + html.escape(title), h)
    h = re.sub(r'(<link rel="canonical" href=")[^"]*', r'\g<1>https://hempcoin.org/' + path, h)
    h = re.sub(r'(<meta property="og:url" content=")[^"]*', r'\g<1>https://hempcoin.org/' + path, h)
    if EXTRA_CSS not in h:
        h = h.replace('</head>', EXTRA_CSS + '</head>', 1)
    return h


# ---------------------------------------------------------------- text cleaner
def clean(doc):
    """No em dashes, no hyphens between words in visible prose. Code, pre, scripts, styles and tags untouched."""
    parts = re.split(r'(<script.*?</script>|<style.*?</style>|<pre.*?</pre>|<code.*?</code>|<[^>]+>)', doc, flags=re.S)
    out = []
    for p in parts:
        if p.startswith('<'):
            out.append(p)
            continue
        p = p.replace(' — ', ', ').replace('—', ', ').replace(' – ', ' to ').replace('–', ' to ')
        p = re.sub(r'(?<=[A-Za-z0-9])-(?=[A-Za-z])', ' ', p)
        out.append(p)
    return ''.join(out)


# ================================================================ INDEX
head_i, body_i = idx[:idx.index('<!-- NAV -->')], idx[idx.index('<!-- NAV -->'):]
head_i = fix_head(head_i, 'HempCoin (THC) | Since 2013, now its own post quantum layer 1',
                  'HempCoin (THC) is upgrading from Komodo to its own layer 1, built on Bitcoin Core 30 and Qtum 30.3. Komodo chain holders carry over, post quantum vaults and vault staking from block 0, a 300M cap no one can raise. Read the whitepaper.', '')
head_i = head_i.replace('"text": "No. There is no swap portal. Import your old private key into the new HempCoin wallet and the same coins appear."',
                        '"text": "No. There is no swap portal. Import your Komodo era private key (it starts with U) into the HempCoin wallet, then claim the coins into a post quantum vault with one button."')
head_i = head_i.replace('"name": "What is the THC supply cap?"', '"name": "Where is the HempCoin whitepaper?"', 1)
head_i = head_i.replace('"text": "300,000,000 THC. No vote, key or person can ever raise it."',
                        '"text": "At https://hempcoin.org/thc-whitepaper.html. The THC supply cap is 300,000,000 and no vote, key or person can ever raise it."')

b = body_i
nav_old = re.search(r'<div class="nav-links">.*?</div>', b, re.S).group(0)
b = b.replace(nav_old, NAV_LINKS, 1)
b = sub(b, '<a href="#" class="nav-logo">', '<a href="index.html" class="nav-logo">')

# hero
b = sub(b, '<h1>One of the <span class="ac">first coins</span><br>is coming back.<br><span class="gd">Before we launch, we want your say.</span></h1>',
        '<h1>Since 2013.<br>Now its <span class="ac">own layer 1,</span><br><span class="gd">post quantum from block 0.</span></h1>')
b = re.sub(r'<p class="hero-sub">.*?</p>', '''<p class="hero-sub">
HempCoin (THC) is a fair launched coin from the same era as Bitcoin, Litecoin and Dogecoin. Now it is upgrading from Komodo to <strong>its own layer 1,</strong> built on Bitcoin Core 30. Komodo chain holders carry over, old Komodo keys still work, and every coin has a path into a <strong>NIST post quantum vault.</strong> No premine, no admin key, and a 300M cap no one can raise.
</p>''', b, count=1, flags=re.S)
b = sub(b, '<div class="btns"><a href="#say" class="btn-p">Share Your Ideas</a><a href="#plan" class="btn-o">Read the Plan →</a><a href="tools.html" class="btn-o">Get Your Old Keys</a></div>',
        '<div class="btns"><a href="thc-whitepaper.html" class="btn-p">Read the Whitepaper</a><a href="wallets.html" class="btn-o">The New Wallet →</a><a href="tools.html" class="btn-o">Get Your Old Keys</a></div>')
b = b.replace('<a href="https://bitcointalk.org/index.php?topic=468641.0" target="_blank" class="trust-badge">₿ BitcoinTalk ANN 2013</a>',
              '<a href="https://bitcointalk.org/index.php?topic=506320.0" target="_blank" class="trust-badge">₿ BitcoinTalk ANN 2014</a>')
b = b.replace('<a href="https://bitcointalk.org/index.php?topic=468641.0" target="_blank" class="trust-badge">₿ BitcoinTalk</a>',
              '<a href="https://bitcointalk.org/index.php?topic=506320.0" target="_blank" class="trust-badge">₿ BitcoinTalk</a>')

# stats
b = sub(b, '<div class="stat"><span class="stat-n g">Top 30</span><span class="stat-l">First Blockchains Ever</span></div>',
        '<div class="stat"><span class="stat-n g">32s</span><span class="stat-l">Block Time</span></div>')

# whitepaper band, right after the stats
WPBAND = '''<!-- WHITEPAPER -->
<section class="partner-section" id="whitepaper" style="text-align:left"><div class="wpband"><div>
<div class="s-label">Whitepaper, Version 3.1</div>
<h2>Twelve years of history,<br><span class="ac">the path forward</span></h2>
<p class="intro" style="max-width:none">The full technical and project paper: the architecture, post quantum security, tokenomics with every number computed from the chain itself, the carried over genesis, use cases, governance, roadmap and the risks, stated plainly.</p>
<ul><li>13 figures, interactive on the web</li><li>Supply limit about 299.6M, always under the 300M cap</li><li>498 automated checks, all passing</li><li>Written for exchanges, auditors, funders and holders</li></ul>
</div><div class="wpcover"><img src="img/coin256.png" alt="HempCoin"><b>HempCoin THC</b><span>Whitepaper · December 2026</span>
<a href="thc-whitepaper.html" class="btn-p">Read Online</a><a href="downloads/HempCoin_THC_Whitepaper.pdf" class="btn-o" download>Download PDF</a></div></div></section>
<hr class="div">
'''
TEASE = '''<!-- NUMBERS TEASER -->
<section class="partner-section" style="text-align:left;padding-top:0"><div class="callx" style="display:flex;gap:1.5rem;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:0">
<div><b style="font-family:Syne,sans-serif;font-size:1.6rem;color:#fff">23.4% of launch supply</b><br>sits in 8,896 wallets that have not moved since 2019. See every number from the snapshot, and check what any old address holds at launch.</div>
<a href="numbers.html" class="btn-p">THC by the Numbers</a></div></section>
'''
b = sub(b, '<!-- THE PLAN -->', WPBAND + TEASE + '<!-- THE PLAN -->')

# plan
b = sub(b, 'Smart contracts, NFTs, HempTRAC and a future stablecoin all live on one chain.', 'Payments, staking, smart contracts, NFTs and HempTRAC all live on one chain.')
b = sub(b, 'This is the plan as it stands today. Nothing is final until launch, and the questions at the bottom of this page are genuinely open.',
        'Built and tested in December 2026. The whitepaper has every detail, and the questions at the bottom of this page are genuinely open.')
b = sub(b, '<h4>Pool Coins Go Back to Holders</h4><p>Coins in the old exchange, reserve and rewards wallets are split across every holder in proportion to what they hold.',
        '<h4>Pool Coins Go Back to Holders</h4><p>About 71.6M THC from the old exchange and reserve wallets is split across every holder in proportion to what they hold.')
# rewards
b = sub(b, 'Total supply levels off near 299.7M, under the 300M hard cap.', 'Total supply levels off near 299.6M, always under the 300M hard cap.')

# quantum
b = sub(b, '<p class="intro">In December 2026 the NSA, the White House and eight of the biggest tech companies told the world to move to NIST post quantum standards fast. THC already runs on them. Built, tested and enforced by every node from the first block.</p>',
        '<p class="intro">Bitcoin merged its first quantum resistance proposal in 2026 and its authors expect a migration to take years. Ethereum targets 2029. THC is already built on the NIST post quantum standards, tested and enforced by every node from the first block.</p>')
b = sub(b, 'Nothing is quantum proof, and we will never say it is. What THC can say:', 'No system is safe from every future attack, and we will not claim otherwise. What THC can say:')
b = sub(b, 'Moving to a vault <strong>never seizes anyone\'s coins.</strong> Code goes through an outside review before mainnet.',
        'Vault coins <strong>never freeze,</strong> and the wallet puts coins in vaults by default. The code goes through an outside security review before mainnet. <a href="thc-whitepaper.html#quantum" style="color:var(--g300)">Read the details →</a>')

# drop the 2018 price screenshot, the stablecoin and treasury sections
_proof = between(b, '<!-- PROOF', '<!-- HEMPTRAC DEEP DIVE')
_k = _proof.index('src="data:image/jpeg;base64,') + len('src="data:image/jpeg;base64,')
_img = _proof[_k:_proof.index('"', _k)]
assert len(_img) > 100000
b = b.replace(_proof, '''<!-- ARCHIVE 2018 -->
<section class="proof-section" id="archive" style="text-align:center">
  <div class="s-label">From the Archive</div>
  <h2>HempCoin on CoinMarketCap,<br><span class="ac">January 2018</span></h2>
  <p class="intro" style="margin:0 auto 2.4rem">A page from our history. Years before this upgrade, a fair launched coin with no premine, no ICO and no VC reached the global top 100 on community support alone. Shared as history, not as a prediction or a promise of future value.</p>
  <div class="proof-img-wrap" style="max-width:560px;margin:0 auto">
    <img class="proof-img" loading="lazy" src="data:image/jpeg;base64,''' + _img + '''" alt="HempCoin THC on CoinMarketCap, January 2018">
    <div class="proof-badge">January 2018, CoinMarketCap</div>
  </div>
  <p style="margin-top:1.6rem"><a href="https://coinmarketcap.com/currencies/hempcoin/historical-data/" target="_blank" rel="noopener" class="dl-badge">CoinMarketCap historical data →</a></p>
</section>

<hr class="div">

''', 1)
b = cut(b, '<!-- STABLECOIN -->', '<!-- BUILDERS -->')

# GitHub: the new chain and the original code
b = b.replace('<a href="https://github.com/hempcoin-project/THC" target="_blank" class="trust-badge">⌥ GitHub</a>',
              '<a href="https://github.com/hempcoin-THC-project/hempcoin" target="_blank" rel="noopener" class="trust-badge">⌥ GitHub (new chain)</a> <a href="https://github.com/hempcoin-project/THC" target="_blank" rel="noopener" class="trust-badge">⌥ GitHub (original 2014)</a>')
# origin
b = sub(b, ' No premine. No ICO. No corporate entity. Among the first 30 blockchains ever created.</p>', ' No premine. No ICO. No corporate entity.</p>')
b = sub(b, 'First industry validation that THC was a legitimate Layer 1 blockchain in the same class as BTC, LTC, and DOGE.', 'An early sign the market took THC seriously.')
b = sub(b, 'then one of the <strong>most trusted US exchanges.</strong> An early sign the market took THC seriously.', 'then one of the <strong>most trusted US exchanges.</strong> Bittrex was THC\'s home market for years and an early sign the market took THC seriously.')
b = sub(b, '<strong>Your input shapes it.</strong>', '<a href="thc-whitepaper.html#story" style="color:var(--g300)">The full history →</a>')

# builders
BUILD = '''<!-- BUILDERS -->
<section class="partner-section" id="builders" style="text-align:left"><div class="s-label">For Exchanges, Funds, Enterprises and Developers</div><h2>Built for the people who<br><span class="ac">list, hold and build</span></h2><p class="intro">What the big players ask for first. <a href="developers.html" style="color:var(--g300)">Developer and exchange docs →</a></p><div class="p-grid">''' + ''.join(
    f'<div class="p-card"><span class="tagx {c}">{t}</span><h4>{h}</h4><p>{p}</p></div>' for c, t, h, p in [
        ('live', 'Built', 'Standard Node', 'Built on Bitcoin Core 30 and Qtum 30.3, with the JSON RPC calls exchanges already integrate.'),
        ('live', 'Built', 'Exchange Integration Guide', 'Watch only vault deposits, offline PSBT signing, confirmations, fees and the migration dates. <a href="developers.html#exchanges" style="color:var(--g300)">Read it</a>.'),
        ('live', 'Built', 'Vault Wallet', 'Vault addresses from the wallet\'s own key, vault change by default, 24 word backup. <a href="wallets.html" style="color:var(--g300)">See the wallet</a>.'),
        ('live', 'Built', 'Verifiable Genesis', 'One script rebuilds every launch balance from the old chain. <a href="tools.html#verify" style="color:var(--g300)">Get the kit</a>.'),
        ('live', 'Built', 'Full Explorer', 'Claims, jackpots, vault totals, the canary and migration countdowns, rich list and an open API.'),
        ('live', 'Built', 'Supply Endpoints', 'Plain number total and circulating supply for CoinMarketCap and CoinGecko.'),
        ('live', 'Built', 'Solidity Contracts', 'An Ethereum compatible engine on the same chain, with a built in post quantum signature verifier.'),
        ('plan', 'Next', 'Outside Security Audit', 'An independent firm reviews the code before mainnet, and the report is published.'),
        ('plan', 'Next', 'Bug Bounty', 'Paid in THC for anyone who finds a real issue before or after launch.'),
    ]) + '</div></section>\n<hr class="div">\n'
b = b[:b.index('<!-- BUILDERS -->')] + BUILD + b[b.index('<!-- TECHNOLOGY -->'):]

# technology: roadmap matches the whitepaper
b = sub(b, 'Solidity contracts run natively, so tokens, NFTs, HempTRAC records and a future stablecoin live on one chain.', 'Solidity contracts run natively, so tokens, NFTs and HempTRAC records live on one chain.')
RM = '''<h3 id="roadmap" style="font-family:Syne,sans-serif;font-size:.92rem;font-weight:700;color:var(--g300);margin-bottom:1rem;text-transform:uppercase;letter-spacing:.06em">Roadmap</h3>
<div class="roadmap">
<div class="rm"><div class="rm-ph">December 2026</div><h4>Built</h4><p>Quantum upgrade, vault wallet, script and cold vaults, encrypted messaging, guarded vaults, scam shield, payment links, sign in, notary, AI agent payments, THC names, contract calls from vaults, every wallet vault back from 24 words, explorer and kits.</p><span class="rm-st s-live">✓ Built</span></div>
<div class="rm now"><div class="rm-ph">Now</div><h4>Prove It</h4><p>Public testnet live since December 11, bug bounty live since December 18. Next: outside security audit, hedged signing, reproducible builds.</p><span class="rm-st s-now">Now</span></div>
<div class="rm"><div class="rm-ph">Mainnet</div><h4>Upgrade</h4><p>Genesis from the snapshot, seed nodes, early stakers, the Quantum Canary bounty page, tracker updates.</p><span class="rm-st s-plan">→ Mainnet</span></div>
<div class="rm"><div class="rm-ph">After Launch</div><h4>Connect</h4><p>THC phone wallet, wrapped THC on Base and Solana (so it shows in Phantom, MetaMask, Coinbase Wallet and Trust), native THC in MetaMask, Komodo Wallet swaps, exchange listings.</p><span class="rm-st s-plan">→ After</span></div>
<div class="rm"><div class="rm-ph">Ongoing</div><h4>Build Out</h4><p>Ledger app, gift links, jackpot share cards, recurring payments, home staking box, randomness feed, proof of reserves, HempTRAC pilots.</p><span class="rm-st s-plan">→ Ongoing</span></div>
</div><p style="margin-top:1rem;font-size:.85rem;color:var(--muted)">The order matters more than the dates: prove it, then launch it, then connect it.</p>'''
b = re.sub(r'<h3 style="font-family:Syne,sans-serif;font-size:\.92rem;font-weight:700;color:var\(--g300\);margin-bottom:1rem;text-transform:uppercase;letter-spacing:\.06em">Roadmap</h3>\s*<div class="roadmap">.*?</div></div></div>\s*</section>',
           lambda m: RM + '</div></div>\n</section>', b, count=1, flags=re.S)
assert 'id="roadmap"' in b

# tools / wallets section: only links that exist
TOOLS = '''<!-- TOOLS -->
<section class="wallet-section" id="wallets"><div class="s-label">Get Started</div>
<h2>Find your old THC.<br><span class="ac">Bring it into a vault.</span></h2>
<p class="intro">If you held THC on the Komodo chain at its final block, your coins are waiting on the new chain under the same keys. These free tools help you get them, and the new wallet moves them into a post quantum vault.</p>
<div class="wallet-grid">
<div class="wallet-card"><div class="wallet-icon">🛡️</div><h4>The HempCoin Wallet</h4><p>Vault addresses by default, one backup for everything, Import Old Keys, Claim Old Coins and staking from a vault. Built and tested; downloads open with the public testnet.</p><div class="wallet-meta">Windows · Mac · Linux</div><a href="wallets.html" class="btn-p">See the Wallet</a></div>
<div class="wallet-card"><div class="wallet-icon">🔑</div><h4>THC Get Private Keys</h4><p>Drop in an old Komodo era wallet.dat and see every private key, plus the THC each address holds at launch. Encrypted or not. Nothing leaves your computer.</p><div class="wallet-meta">One HTML file · Works offline · 6.6 MB</div><a href="tools.html#keys" class="btn-p">Get the Tool</a></div>
<div class="wallet-card"><div class="wallet-icon">✅</div><h4>Verify Genesis Kit</h4><p>Rebuild every launch balance from the old chain yourself and compare it with what the new chain enforces. Change one balance anywhere and it fails.</p><div class="wallet-meta">Python · Open source</div><a href="tools.html#verify" class="btn-p">Get the Kit</a></div>
</div>
<div style="margin-top:2.5rem;display:flex;gap:1rem;flex-wrap:wrap;justify-content:center">
<a href="tools.html" class="dl-badge">🧰 All Tools</a>
<a href="numbers.html" class="dl-badge">📊 Check Your Address</a>
<a href="thc-whitepaper.html" class="dl-badge">📄 Whitepaper</a>
<a href="developers.html" class="dl-badge">⚙️ Developer Docs</a>
<a href="developers.html#exchanges" class="dl-badge">🏦 Exchange Guide</a>
<a href="https://github.com/hempcoin-THC-project/hempcoin" target="_blank" rel="noopener" class="dl-badge">⌥ GitHub (new chain)</a>
<a href="https://github.com/hempcoin-project/THC" target="_blank" rel="noopener" class="dl-badge">⌥ GitHub (original 2014)</a>
</div>
</section>
<hr class="div">
'''
b = b[:b.index('<!-- TOOLS -->')] + TOOLS + b[b.index('<!-- VOTE -->'):]

# just for fun: Bud Empire
PLAY = '''<!-- PLAY -->
<section class="partner-section" id="play" style="text-align:left"><div class="wpband" style="grid-template-columns:.9fr 1.1fr">
<a href="https://play.hempcoin.org" target="_blank" rel="noopener" style="display:block;border-radius:16px;overflow:hidden;border:1px solid var(--border2)"><img src="img/bud-empire.jpg" alt="Bud Empire farm" style="display:block;width:100%;height:auto" loading="lazy"></a>
<div><div class="s-label">Just for Fun</div>
<h2>Bud Empire.<br><span class="ac">Grow big or go home.</span></h2>
<p class="intro" style="max-width:none">A free farming game from the HempCoin community. Plant, grow, cure and sell your harvest, fill dispensary orders, breed strains in the Seed Lab and visit your neighbors' farms. Plays in your browser or installs on your phone.</p>
<p style="font-size:.85rem;color:var(--muted);margin:1rem 0 1.4rem">Ages 21 and up. Coins and THC inside the game are play credits, not real THC.</p>
<a href="https://play.hempcoin.org" target="_blank" rel="noopener" class="btn-p">Play Bud Empire</a></div></div></section>
<hr class="div">
'''
b = sub(b, '<!-- VOTE -->', PLAY + '<!-- VOTE -->')

# your say
b = b.replace('What would make you trust a relaunch?', 'What would make you trust the upgrade?')
# partner, next steps, founder
b = sub(b, 'Add HempPAY to your platform and offer your cannabis clients a compliant, low cost payment solution.', 'Offer your cannabis clients a low cost payment option on a public chain.')
b = sub(b, 'A standard node, supply endpoints, a full explorer and a listing kit make it simple.', 'A standard node, supply endpoints, a full explorer and an <a href="developers.html#exchanges" style="color:var(--g300)">integration guide</a> make it simple.')
b = sub(b, '<a href="https://hempcoin.org/wp-content/uploads/2024/04/THC-WHITEPAPER.pdf" target="_blank" class="btn-o">Download Whitepaper</a>',
        '<a href="thc-whitepaper.html" class="btn-o">Read the Whitepaper</a>')
b = sub(b, 'showing exactly how THC\'s payment, compliance, and treasury infrastructure would integrate with your existing operations. Specific. Concrete. Numbers.',
        'showing exactly how THC payments and HempTRAC records would fit your existing operations. Specific and concrete.')
b = re.sub(r'<p class="founder-text"><strong>I don\'t need this to be a billion dollar project.*?</p>\s*',
           '<p class="founder-text"><strong>I need it to be useful.</strong> I need it to solve real problems for real companies with real banking and compliance challenges, and to give every holder a safe place for their coins for the next decade.</p>\n      ', b, count=1, flags=re.S)
b = sub(b, 'or you just want to understand what 13 years of fair launch blockchain history is worth, let\'s talk.', 'or you just want to understand what 13 years of fair launch blockchain history means, let\'s talk.')
b = sub(b, 'Then Bittrex collapsed and we lost our exchange.', 'Then Bittrex, our home exchange since 2014, wound down, and a large share of all THC sat untouched in its old exchange wallet.')
b = sub(b, 'in January 2026 the old chain produced its final block.</p>', 'in January 2026 the old chain produced its final block. The upgrade puts those idle coins back to work: the old Bittrex wallet and the other reserve wallets are split across every holder in proportion, which is why each holder starts the new chain with about 1.36x their Komodo balance.</p>')

# footer
ft_old = re.search(r'<div class="ft-links">.*?</div>', b, re.S).group(0)
b = b.replace(ft_old, FT_LINKS, 1)
b = sub(b, '<a href="https://hempcoin.org" target="_blank">hempcoin.org</a>', '<a href="index.html">hempcoin.org</a>')

# small images that a crawler or share card asks for
b = b.replace('<img src="DATA"', '<img src="DATA"')
index_html = head_i + clean(b)

# ================================================================ shared shell for new pages
NAV = between(index_html, '<!-- NAV -->', '<!-- HERO -->')
FOOTER = index_html[index_html.index('<footer>'):]
tools_head = tools[:tools.index('<nav>')] if '<!-- NAV -->' not in tools else tools[:tools.index('<!-- NAV -->')]


def page(title, desc, path, body):
    h = fix_head(tools_head, title, desc, path)
    return h + NAV + clean(body) + '\n' + FOOTER


def hero(pill, h1, sub_, btns):
    return f'''<section class="hero" style="min-height:auto;padding-top:9rem"><div class="hero-content">
<div class="pill"><div class="dot"></div>{pill}</div>
<h1>{h1}</h1>
<p class="hero-sub">{sub_}</p>
<div class="btns">{btns}</div>
</div></section>
<hr class="div">
'''


# ---------------------------------------------------------------- tiny markdown renderer
def inline(t):
    t = html.escape(t, quote=False).replace('\\_', '_')
    t = re.sub(r'`([^`]+)`', lambda m: '<code>' + m.group(1) + '</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
    return t


def md(text, hshift=1):
    lines, out, i = text.split('\n'), [], 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        m = re.match(r'(#+) (.*)', ln)
        if m:
            lvl = min(len(m.group(1)) + hshift, 4)
            out.append(f'<h{lvl}>{inline(m.group(2))}</h{lvl}>'); i += 1; continue
        if ln.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
            hdr, body_rows = rows[0], [r for r in rows[1:] if not set(''.join(r)) <= set('-: ')]
            out.append('<table class="jt"><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in hdr) + '</tr>' +
                       ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in body_rows) + '</table>')
            continue
        if re.match(r'\d+\. ', ln):
            items = []
            while i < len(lines) and re.match(r'\d+\. ', lines[i]):
                items.append(re.sub(r'^\d+\. ', '', lines[i])); i += 1
            out.append('<ol>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ol>'); continue
        if ln.startswith('- '):
            items = []
            while i < len(lines) and lines[i].startswith('- '):
                items.append(lines[i][2:]); i += 1
            out.append('<ul>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ul>'); continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r'(#+ |\||\d+\. |- )', lines[i]):
            para.append(lines[i]); i += 1
        out.append('<p>' + inline(' '.join(para)) + '</p>')
    return '\n'.join(out)


def prose_fix(t):
    for a, c in [('ML-DSA-44', 'ML DSA 44'), ('SLH-DSA-SHA2-128s', 'SLH DSA SHA2 128s'), ('SLH-DSA', 'SLH DSA'), ('SHA-256', 'SHA256'),
                 ('hempcoind and hempcoin-cli', '`hempcoind` and `hempcoin-cli`'), ('dilithium-py', '`dilithium-py`'), ('the slh-dsa package', 'the `slh-dsa` package')]:
        t = t.replace(a, c)
    return t


exg = prose_fix(open(os.path.join(ROOT, 'web', 'exchange_guide.md')).read())
exg = exg.split('\n', 3)[3]  # drop title and the date/byline line
qup = prose_fix(open(os.path.join(ROOT, 'QUANTUM_UPGRADE.md')).read())
qup = qup.split('\n', 3)[3]

# ================================================================ developers.html
dev_body = hero('Bitcoin Core 30 · Qtum 30.3 · NIST FIPS 204 and 205',
                'Built on code exchanges<br><span class="ac">already run.</span>',
                'THC runs a Bitcoin Core style node with the standard JSON RPC, so a Bitcoin integration carries over. The new part is post quantum vault addresses, and the node\'s own wallet handles them, including watch only wallets and offline PSBT signing.',
                '<a href="#exchanges" class="btn-p">Exchange Guide</a><a href="#technical" class="btn-o">Technical Notes →</a><a href="#downloads" class="btn-o">Downloads</a>') + f'''
<section class="partner-section" id="exchanges" style="text-align:left"><div class="s-label">Exchange Integration Guide</div>
<h2>Listing THC,<br><span class="ac">step by step</span></h2>
<div class="toc2"><a href="#exchanges">Integration guide</a><a href="#technical">Consensus rules and commands</a><a href="#agents">AI agents</a><a href="#downloads">Downloads</a><a href="thc-whitepaper.html">Whitepaper</a><a href="index.html#contact">Contact</a></div>
<div class="md">{md(exg)}</div>
<div class="callx">Not yet independently audited. The code has passed two internal review rounds that found and fixed real issues. An outside security firm reviews it before mainnet, and the report will be published. The THC on Base bridge has had three rounds of in depth AI security review; every finding and fix is on the <a href="security.html">security page</a>.</div>
</section>
<hr class="div">
<section class="tech-section" id="technical"><div class="s-label">Technical Notes</div>
<h2>What changed in the chain,<br><span class="ac">and how it was tested</span></h2>
<div class="md">{md(qup)}</div>
</section>
<hr class="div">
<section class="tech-section" id="agents"><div class="s-label">AI Agents</div>
<h2>Let AI assistants use THC,<br><span class="ac">inside limits you set</span></h2>
<p class="intro" style="max-width:none">The THC agent server lets Claude, ChatGPT and any assistant that supports MCP read the THC chain. If you allow it, the assistant can also pay websites that ask for payment with x402 (HTTP 402 Payment Required), in THC.</p>
<p class="intro" style="max-width:none">Paying is off by default. To turn it on, make a separate wallet that holds only pocket money and set <code>THC_ALLOW_SEND=1</code>, the sites it may pay in <code>THC_X402_SITES</code>, a per payment cap in <code>THC_MAX_SEND</code> and a daily cap in <code>THC_DAILY_MAX</code>. Every payment is logged, and the website broadcasts the payment, so nothing leaves unless the site accepts it.</p>
<p class="intro" style="max-width:none">Selling data or an API? The seller kit checks that a payment covers your price, that your node accepts it and that it was never used before, then serves the page.</p>
<div class="dlrow">
<div class="dl"><h4>THC Agent Server</h4><p>One Python file, no dependencies. Chain tools, sends and x402 paying with limits.</p><a href="downloads/thc_mcp_server.py" class="btn-p" download>Download .py</a></div>
<div class="dl"><h4>x402 Seller Kit</h4><p>Accept THC from AI agents on your site or API. Includes a demo shop.</p><a href="downloads/thc_x402.py" class="btn-p" download>Download .py</a></div>
</div>
</section>
<hr class="div">
<section class="stable-section" id="downloads"><div class="s-label">Downloads</div>
<h2>Documents and kits</h2>
<div class="dlrow">
<div class="dl"><h4>Whitepaper</h4><p>Version 3.1, December 2026. The full project and technical paper.</p><a href="thc-whitepaper.html" class="btn-p">Read Online</a><a href="downloads/HempCoin_THC_Whitepaper.pdf" class="btn-o" download>PDF</a></div>
<div class="dl"><h4>Exchange Integration Guide</h4><p>The guide on this page as a Markdown file for your integration team.</p><a href="downloads/THC_Exchange_Integration_Guide.md" class="btn-p" download>Download .md</a></div>
<div class="dl"><h4>Quantum Upgrade Notes</h4><p>Consensus rules, commands, tests and known limits, as a Markdown file.</p><a href="downloads/THC_Quantum_Upgrade.md" class="btn-p" download>Download .md</a></div>
<div class="dl"><h4>Verify Genesis Kit</h4><p>Rebuild every launch balance from the old chain and compare with the new chain.</p><a href="downloads/THC_Verify_Genesis.zip" class="btn-p" download>Download .zip</a></div>
<div class="dl"><h4>Node and Wallet Builds</h4><p>Release binaries with published checksums and reproducible builds open with the public testnet.</p><span class="soon">With the public testnet</span></div>
<div class="dl"><h4>Source Code</h4><p>The HempCoin project on GitHub.</p><a href="https://github.com/hempcoin-THC-project/hempcoin" target="_blank" rel="noopener" class="btn-o">GitHub</a></div>
</div>
<div class="callx">Integration questions: <a href="mailto:tim@hempcoin.org" style="color:var(--g300)">tim@hempcoin.org</a>. Only download THC software from hempcoin.org. Nobody from HempCoin will ever ask for your keys or seed words.</div>
</section>
'''
developers_html = page('HempCoin (THC) Developers and Exchanges | Integration guide, consensus rules, commands',
                       'Exchange integration guide for HempCoin THC: watch only vault deposits, offline PSBT signing, confirmations, fees, address types and migration dates, plus consensus rules, RPC commands and tests.',
                       'developers.html', dev_body)

# ================================================================ wallets.html
def card(tag, cls, h, p):
    return f'<div class="p-card"><span class="tagx {cls}">{tag}</span><h4>{h}</h4><p>{p}</p></div>'


wal_body = hero('Built and tested · Downloads open with the public testnet',
                'Your wallet,<br><span class="ac">post quantum by default.</span>',
                'The HempCoin wallet makes thc1z vault addresses from its own key, sends change into vaults, and backs everything up in one file or 24 words. Import your Komodo key, claim your coins into a vault, and stake from it.',
                '<a href="#steps" class="btn-p">From Komodo to a Vault</a><a href="#types" class="btn-o">Vault Types →</a><a href="tools.html#keys" class="btn-o">Get Your Old Keys</a>') + '''
<section class="partner-section" id="features" style="text-align:left"><div class="s-label">The HempCoin Wallet</div>
<h2>Everything a holder needs,<br><span class="ac">in one wallet</span></h2><div class="p-grid">''' + ''.join([
    card('Built', 'live', 'Vault Addresses by Default', 'Receive gives you a thc1z address. Coins there only move with a NIST FIPS 204 post quantum signature, enforced by every node.'),
    card('Built', 'live', 'Vault Change', 'When you send, the change goes back into a vault, so your coins stay protected without thinking about it.'),
    card('Built', 'live', 'One Backup Covers All', 'Vault keys come from the wallet\'s own HD key, so a normal wallet backup recovers every vault. You can also write them down as 24 words; they bring back your vaults, maximum safety vaults and guarded vaults.'),
    card('Built', 'live', 'Pay a Name', 'Type a name like tim.thc in Send instead of a long address. The wallet shows where it goes and warns you when a name is brand new.'),
    card('Built', 'live', 'Get Your Own Name', 'THC Tools, Get a name like tim.thc: pick a name, pay by the year, renew, point it at another address or give it away. Every fee stays locked forever.'),
    card('Built', 'live', 'Maximum Safety Vault', 'Move savings into a thc1r hash vault made from your 24 words. Its security rests on SHA256 alone. It does not stake.'),
    card('Built', 'live', 'Choose Which Coins Pay', 'Tick the coins or addresses that should pay. Payments too big for one transaction go out in parts by themselves.'),
    card('Built', 'live', 'Import Old Keys', 'Paste your Komodo era private key (it starts with U). Your carried over coins show up at once. No portal, no swap form.'),
    card('Built', 'live', 'Claim Old Coins', 'One button moves carried over coins into a vault. The chain only lets them move into vaults, so every carried over coin ends up protected.'),
    card('Built', 'live', 'Stake From a Vault', 'Vault coins earn staking rewards. Each block is signed with a post quantum key and the reward goes back into the same vault.'),
    card('Built', 'live', 'No Stuck Payments', 'The wallet never uses carried over coins for a payment the network would refuse. It just works.'),
    card('Built', 'live', 'Encrypted and Lockable', 'An encrypted wallet keeps the vault seed encrypted. A locked wallet still hands out receive addresses, but cannot sign.'),
    card('Built', 'live', 'Exchange Grade', 'Watch only wallets and offline signing with standard PSBTs. <a href="developers.html#exchanges" style="color:var(--g300)">Exchange guide</a>.'),
]) + '''</div></section>
<hr class="div">
<section class="tech-section" id="steps"><div class="s-label">Step by Step</div>
<h2>From the Komodo chain<br><span class="ac">to a post quantum vault</span></h2>
<div class="tech-grid"><ol class="stepx" style="margin-top:0">
<li><b>Get your keys.</b> Open your old Komodo era wallet.dat with the free <a href="tools.html#keys" style="color:var(--g300)">Get Private Keys</a> tool. It works offline and shows what each address holds at launch.</li>
<li><b>Install the HempCoin wallet</b> from hempcoin.org when downloads open. Check the published checksum.</li>
<li><b>Import Old Keys</b> in THC Tools. Your carried over balance appears.</li>
<li><b>Claim Old Coins.</b> One click moves them into a new thc1z vault.</li>
<li><b>Back up.</b> Save a wallet backup and write the 24 vault words on paper. Keep them offline.</li>
<li><b>Stake.</b> Turn on Stake From Vault. Claim before block 230 and your coins are ready when rewards begin at block 730.</li>
</ol><div class="callx" style="margin-top:0">Never send your private keys, seed words or wallet files to anyone. Not us, not support, not a DM. <strong>Nobody from HempCoin will ever ask.</strong> Anyone with your 24 words can spend your vaults, and losing them and your backup loses the coins.</div></div>
</section>
<hr class="div">
<section class="stable-section" id="types"><div class="s-label">Address Types</div>
<h2>Five kinds of address,<br><span class="gd">four of them post quantum</span></h2>
<table class="jt"><tr><th>Address</th><th>Signature</th><th>What it is for</th></tr>
<tr><td><b>thc1z</b> vault</td><td>NIST FIPS 204 (ML DSA 44)</td><td>Everyday holding, payments and staking. The wallet default.</td></tr>
<tr><td><b>thc1r</b> hash vault</td><td>NIST FIPS 205 (SLH DSA), rests on SHA256 alone</td><td>The most conservative long term storage. Larger to spend, does not stake.</td></tr>
<tr><td><b>thc1y</b> script vault</td><td>Post quantum checks only</td><td>Multisig up to 15 keys, inheritance, and atomic swap locks that work with Bitcoin and Ethereum.</td></tr>
<tr><td><b>thc19</b> cold staking vault</td><td>Two FIPS 204 keys</td><td>The staking computer can only restake; the spend key stays offline.</td></tr>
<tr><td><b>T</b> legacy</td><td>Elliptic curve, like Bitcoin today</td><td>Still works. New ones end at Phase A; move coins into vaults early.</td></tr></table>
</section>
<hr class="div">
<section class="partner-section" id="dates" style="text-align:left"><div class="s-label">Migration Dates</div>
<h2>Dates, not debates.<br><span class="ac">Vault coins never freeze.</span></h2>
<table class="jt"><tr><th>When</th><th>What happens</th></tr>
<tr><td><b>Launch</b></td><td>Vaults live from block 0. Carried over coins can only move into vaults.</td></tr>
<tr><td><b>Block 1,480,000</b>, about 18 months</td><td>Phase A: payments can no longer create new single key old style outputs. Old coins still move, into vaults.</td></tr>
<tr><td><b>Any time</b></td><td>The quantum canary: block 729 holds a coin locked by a key nobody has. If it is ever spent, old style coins freeze from the next block.</td></tr>
<tr><td><b>Block 9,860,000</b>, about 10 years</td><td>The backstop: old style coins freeze if the canary never fell first.</td></tr></table>
<p class="intro" style="max-width:none;margin-top:1.4rem">No vote, key or person can move these dates. Check the live state any time with <code class="mono">getquantumstatus</code>. <a href="thc-whitepaper.html#quantum" style="color:var(--g300)">Why this design →</a></p>
</section>
<hr class="div">
<section class="tech-section" id="console"><div class="s-label">For Power Users</div>
<h2>Console commands</h2>
<table class="jt cmd"><tr><th>Command</th><th>What it does</th></tr>
<tr><td><code>getnewvaultaddress</code></td><td>A new thc1z vault address from this wallet.</td></tr>
<tr><td><code>getvaultinfo</code></td><td>Vault setup, address pools, and whether change goes to vaults.</td></tr>
<tr><td><code>getvaultphrase</code> · <code>restorevaultphrase</code></td><td>Show the vault seed as 24 words, or restore from them.</td></tr>
<tr><td><code>getvaultstakinginfo</code></td><td>Vaults staking, coins, weight and blocks staked.</td></tr>
<tr><td><code>createscriptvault</code></td><td>A thc1y vault: multisig, inheritance, hash time lock or custom.</td></tr>
<tr><td><code>createcoldstakingvault</code></td><td>A thc19 vault with separate stake and spend keys.</td></tr>
<tr><td><code>createhashvault</code></td><td>A thc1r hash vault on NIST FIPS 205.</td></tr>
<tr><td><code>getquantumstatus</code></td><td>Phase A, the canary state and whether old style coins are frozen.</td></tr></table>
<p class="intro" style="max-width:none;margin-top:1.2rem">The full list is in the <a href="developers.html#technical" style="color:var(--g300)">technical notes</a>.</p>
</section>
<hr class="div">
<section class="wallet-section" id="downloads"><div class="s-label">Downloads</div>
<h2>Get the wallet</h2>
<div class="dlrow">
<div class="dl"><h4>Windows</h4><p>HempCoin desktop wallet with staking and vaults.</p><span class="soon">Opens with the public testnet</span></div>
<div class="dl"><h4>Mac</h4><p>HempCoin desktop wallet with staking and vaults.</p><span class="soon">Opens with the public testnet</span></div>
<div class="dl"><h4>Linux</h4><p>Desktop wallet and the hempcoind node.</p><span class="soon">Opens with the public testnet</span></div>
<div class="dl"><h4>THC Get Private Keys</h4><p>Pull the keys out of an old Komodo era wallet.dat, offline.</p><a href="downloads/THC_Get_Private_Keys.zip" class="btn-p" download>Download (6.6 MB)</a></div>
</div>
<div class="callx">Every release will ship with SHA256 checksums and reproducible builds. Only download THC software from hempcoin.org.</div>
</section>
'''
wallets_html = page('HempCoin (THC) Wallets | Post quantum vaults by default',
                    'The HempCoin wallet: thc1z post quantum vault addresses by default, vault change, one backup or 24 words, Import Old Keys, Claim Old Coins and staking from a vault.',
                    'wallets.html', wal_body)

# ================================================================ numbers.html
import sys; sys.path.insert(0, os.path.join(ROOT, 'web')); import numbers_page
numbers_html = page('THC by the Numbers | HempCoin launch supply, holders and wallets untouched since 2019',
                    'Real figures from the Komodo chain snapshot: 273.3M THC to 690,127 addresses, 23.4% untouched since 2019, holders by size, concentration, and a launch balance checker for any old address.',
                    'numbers.html', numbers_page.body(hero))

# ================================================================ tools.html
t_head, t_body = tools_head, tools[len(tools_head):]
t_body = t_body.replace(re.search(r'<div class="nav-links">.*?</div>', t_body, re.S).group(0), NAV_LINKS, 1)
t_body = t_body.replace('<a href="#" class="nav-logo">', '<a href="index.html" class="nav-logo">')
t_body = t_body.replace('handles wallets with tens of thousands of staking addresses.</p>', 'handles wallets with tens of thousands of staking addresses.</p>\n<div style="margin:1.2rem 0;padding:1rem 1.2rem;border:1px solid rgba(226,77,139,.55);background:rgba(90,20,45,.35);border-radius:14px;color:#ffd0e2;max-width:820px"><b style="color:#ff9cc3">Keep your keys to yourself.</b> HempCoin will never ask you to paste a private key into any website, form, chat or email, and there is no claim site. This tool runs offline and sends nothing. Your keys only ever go into your own HempCoin wallet.</div>', 1)
t_body = sub(t_body, '8,897 wallets have not moved since 2019. If you ever held THC, your coins are waiting on the new chain under the same keys. These free tools help you get them.',
             'If you held THC on the Komodo chain at the snapshot block, block 3,031,022 (a block Komodo itself notarized), your coins are waiting on the new chain under the same keys. 8,896 of those wallets have not moved since 2019. These free tools help you get them.')
t_body = sub(t_body, '<div class="btns"><a href="#keys" class="btn-p">Get Your Private Keys</a><a href="#verify" class="btn-o">Verify Genesis →</a></div>',
             '<div class="btns"><a href="#keys" class="btn-p">Get Your Private Keys</a><a href="#verify" class="btn-o">Verify Genesis →</a><a href="wallets.html" class="btn-o">The New Wallet</a></div>')
QV = '''<section class="tech-section" id="quantum"><div class="s-label">Quantum Vault</div>
<h2>Claim, protect and stake<br><span class="ac">with post quantum keys</span></h2>
<div class="tech-grid"><ol class="stepx" style="margin-top:0">
<li><b>Import Old Keys</b> in THC Tools in the HempCoin wallet. Your carried over balance appears.</li>
<li><b>Claim Old Coins</b> moves your whole carried over balance into a thc1z vault from the wallet\'s own key. Coins from the Komodo chain can only move into vaults, so this is their first move.</li>
<li><b>Back up.</b> A wallet backup covers every vault. Also write the 24 vault words on paper and keep them offline.</li>
<li><b>Stake From Vault.</b> Your vault stakes with NIST FIPS 204 block signatures and rewards go back into the same vault. Claimed coins can stake once they are 500 blocks old.</li>
<li><b>Want the strongest option?</b> A thc1r hash vault uses NIST FIPS 205, which rests on SHA256 alone. It costs more to spend and does not stake.</li>
<li><b>Everyday use.</b> Receive gives you a vault address and change returns to a vault, so nothing more is needed.</li>
</ol><div class="callx" style="margin-top:0">Every node enforces vault signatures from the first block. Old style coins freeze the block after the quantum canary is spent, or at the ten year backstop if it never is, so claim early. Vault coins never freeze. <strong>Treat your 24 words like cash.</strong><br><br>Console users: <code class="mono">getnewvaultaddress</code>, <code class="mono">getvaultphrase</code>, <code class="mono">getquantumstatus</code>. <a href="wallets.html#console" style="color:var(--g300)">All commands →</a></div></div>
</section>
'''
t_body = re.sub(r'<section class="tech-section" id="quantum">.*?</section>\s*', lambda m: QV, t_body, count=1, flags=re.S)
t_body = sub(t_body, '<h4>Desktop Wallet</h4><p>The full HempCoin wallet with staking, Import Old Keys, Claim Old Coins, Stake From Vault and hash vaults. Built on Linux, Windows and Mac next.</p>',
             '<h4>Desktop Wallet</h4><p>The full HempCoin wallet with vaults by default, Import Old Keys, Claim Old Coins and Stake From Vault. <a href="wallets.html" style="color:var(--g300)">See it</a>.</p>')
t_body = sub(t_body, '<span class="tagx plan">In Progress</span><h4>Desktop Wallet</h4>', '<span class="tagx live">Built</span><h4>Desktop Wallet</h4>')
t_body = t_body.replace(re.search(r'<div class="ft-links">.*?</div>', t_body, re.S).group(0), FT_LINKS, 1)
t_body = t_body.replace('<a href="https://hempcoin.org" target="_blank">hempcoin.org</a>', '<a href="index.html">hempcoin.org</a>')
tools_html = fix_head(t_head, 'HempCoin (THC) Tools | Get your private keys, verify genesis, quantum vaults',
                      'Free HempCoin THC tools: pull your private keys out of an old Komodo era wallet.dat offline, verify every launch balance yourself, and move coins into a post quantum vault.', 'tools.html') + clean(t_body)

# ================================================================ write the site
if os.path.exists(OUT):
    shutil.rmtree(OUT)
for d in ('downloads', 'img', 'images', 'whitepaper', 'roadmap', 'hemptrac', 'wallet', 'wallets', 'tools', 'developers', 'exchanges',
          'wp-content/uploads/2024/04'):
    os.makedirs(os.path.join(OUT, d), exist_ok=True)


# Seedling public testnet. Flip on only once blocks are really being made: TESTNET_LIVE=1 python3 make_site.py
TESTNET_LIVE = os.environ.get('TESTNET_LIVE') == '1'
REL = 'https://github.com/hempcoin-THC-project/hempcoin/releases/latest/download/'
REL_PAGE = 'https://github.com/hempcoin-THC-project/hempcoin/releases/latest'
EXPLORER = 'https://explorer.hempcoin.org'


def testnet_live(p, s):
    if not TESTNET_LIVE: return s
    soon = '<span class="soon">Opens with the public testnet</span>'
    for os_name, f in (('Windows', 'HempCoin-win64.zip'), ('Mac', 'HempCoin-macos.tar.gz'), ('Linux', 'HempCoin-linux64.tar.gz')):
        s = s.replace(f'<h4>{os_name}</h4><p>', f'<h4>{os_name} (testnet)</h4><p>', 1)
        s = s.replace(soon, f'<a href="{REL}{f}" class="btn-p" rel="noopener">Download</a><a href="testnet.html" class="btn-o">How to start</a>', 1)
    s = s.replace('<span class="soon">With the public testnet</span>', f'<a href="{REL_PAGE}" class="btn-p" target="_blank" rel="noopener">Seedling builds</a>')
    s = s.replace('Release binaries with published checksums and reproducible builds open with the public testnet.',
                  'Seedling testnet builds for Windows, Mac and Linux with SHA256 checksums. Reproducible mainnet builds come with the launch.')
    s = s.replace('Built and tested · Downloads open with the public testnet', 'Seedling testnet is live · Download and try it')
    s = s.replace('Built and tested; downloads open with the public testnet.', 'The Seedling testnet is live: download it and try everything with practice coins.')
    s = s.replace('Since 2013 · No Premine · No ICO · No VC</div>', 'Since 2013 · No Premine · No ICO · No VC</div>\n<div class="pill" style="margin-top:.6rem"><div class="dot"></div><a href="testnet.html" style="color:inherit">Seedling testnet is live. Try it with practice coins →</a></div>', 1)
    s = s.replace('<a href="index.html#say">Your Say</a></div>', '<a href="testnet.html">Testnet</a><a href="index.html#say">Your Say</a></div>', 1)
    if p == 'wallets.html':
        lk = 'color:var(--g300);text-decoration:underline'
        box = (f'''<div id="get" style="margin:0 0 1.8rem;padding:1.3rem 1.5rem;border:1px solid rgba(61,170,74,.5);border-radius:16px;background:rgba(61,170,74,.08);max-width:760px">
<div style="font-weight:700;font-size:1.05rem;margin-bottom:.9rem">Download the HempCoin wallet · Seedling testnet</div>
<div class="btns" style="margin:0"><a href="{REL}HempCoin-win64.zip" class="btn-p" rel="noopener">Windows</a><a href="{REL}HempCoin-macos.tar.gz" class="btn-p" rel="noopener">Mac</a><a href="{REL}HempCoin-linux64.tar.gz" class="btn-p" rel="noopener">Linux</a></div>
<div style="font-size:.88rem;margin-top:.9rem;opacity:.9"><a href="testnet.html" style="{lk}">How to start</a> · <a href="{REL}SHA256SUMS.txt" style="{lk}" rel="noopener">SHA256 checksums</a> · <a href="{REL_PAGE}" style="{lk}" target="_blank" rel="noopener">All files on GitHub</a> · <a href="downloads/THC_Get_Private_Keys.zip" style="{lk}" download>Old key tool</a></div>
<div style="font-size:.85rem;margin-top:.7rem;opacity:.85">Windows: if it says it protected your PC, click More info, then Run anyway. Mac: right click the app and choose Open the first time. The test build is not signed yet.</div>
<div style="font-size:.85rem;margin-top:.5rem;opacity:.85"><b>Stay safe.</b> Only download the wallet from hempcoin.org. Nobody from HempCoin will ever ask for your wallet file, keys or 24 words. Keep your old wallet.dat until your coins show in your vault and you have a backup.</div>
</div>''')
        a1 = '<div class="btns"><a href="#steps" class="btn-p">From Komodo to a Vault</a>'
        assert s.count(a1) == 1, 'wallet hero buttons moved'
        s = s.replace(a1, box + '\n<div class="btns"><a href="#steps" class="btn-o">From Komodo to a Vault</a>')
        a2 = '<div class="callx">Every release will ship with SHA256 checksums and reproducible builds. Only download THC software from hempcoin.org.</div>'
        assert s.count(a2) == 1
        s = s.replace(a2, f'<div class="callx">Check your download against the <a href="{REL}SHA256SUMS.txt" style="{lk}" rel="noopener">SHA256 checksums</a>, or see <a href="{REL_PAGE}" style="{lk}" target="_blank" rel="noopener">all files on GitHub</a>. Reproducible builds come with mainnet. Only download THC software from hempcoin.org.</div>')
    return s


def w(p, s):
    open(os.path.join(OUT, p), 'w').write(testnet_live(p, s))


w('index.html', index_html)
w('tools.html', tools_html)
w('wallets.html', wallets_html)
w('developers.html', developers_html)
w('numbers.html', numbers_html)
if TESTNET_LIVE:
    tn_body = hero('Seedling · public testnet · practice coins',
                   'Try HempCoin <span class="ac">before it counts.</span>',
                   'Seedling runs the same rules as mainnet: post quantum vaults, claiming old coins, vault staking and jackpots. The coins are worthless on purpose. Break it, report it, learn it.',
                   f'<a href="wallets.html#downloads" class="btn-p">Download the Wallet</a><a href="{EXPLORER}" class="btn-o" target="_blank" rel="noopener">Explorer and Faucet →</a>') + f'''
<section class="wallet-section"><div class="callx" style="margin:0 0 1.5rem"><b>Build 22 is out: update before block 56,500.</b> At block 56,500 (about January 1) the testnet turns on two fixes that keep coins safe when a vault pays a contract. Wallets and nodes older than build 22 stop following the chain at that block. After it, THC names (tim.thc) come to Seedling.</div>
<div class="s-label">Start in three steps</div><h2>Join the testnet</h2>
<div class="p-grid">
<div class="p-card"><h4>1. Download</h4><p>Get the wallet for <a href="{REL}HempCoin-win64.zip">Windows</a>, <a href="{REL}HempCoin-macos.tar.gz">Mac</a> or <a href="{REL}HempCoin-linux64.tar.gz">Linux</a>. Check the file against <a href="{REL}SHA256SUMS.txt">SHA256SUMS.txt</a>.</p></div>
<div class="p-card"><h4>2. Start it in testnet mode</h4><p>Windows: unzip, then open <b>Start HempCoin Testnet.exe</b>. If Windows says it protected your PC, click More info, then Run anyway (the test build is not signed yet). Mac: unzip, right click hempcoin-qt and choose Open the first time (the test build is not notarized), or run <code>./hempcoin-qt -testnet</code> in Terminal. Linux: <code>./hempcoin-qt -testnet</code>.</p></div>
<div class="p-card"><h4>3. Get practice coins</h4><p>Copy a receive address (it starts with tthc1) and paste it into the faucet at <a href="{EXPLORER}" target="_blank" rel="noopener">explorer.hempcoin.org</a> for 100 test THC a day.</p></div>
</div></section>
<hr class="div">
<section class="wallet-section"><div class="s-label">Protect and stake</div><h2>Vault and staking in two clicks</h2>
<p class="intro">Open <b>THC Tools</b> in the wallet. The <b>Start Here</b> row walks you through it, and the <b>IN YOUR VAULT</b> card shows how much is protected and how much is not.</p>
<div class="p-grid">
<div class="p-card"><h4>1. Protect your coins</h4><p>Press <b>Move Into My Vault</b>. Every coin not in a vault moves into a vault of your own wallet, protected by post quantum keys. Vault addresses start with tthc1z on the testnet and thc1z on mainnet.</p></div>
<div class="p-card"><h4>2. Start staking</h4><p>Press <b>Start Staking</b> and leave the wallet open. Tick <b>Start staking when I open the wallet</b> and it turns itself on next time.</p></div>
<div class="p-card"><h4>3. Wait for your coins to rest</h4><p>A coin can stake once it is 500 blocks old, about 4.5 hours, and rests again after it wins. Each win pays at least 0.9 THC into your vault, plus the chance of a jackpot block.</p></div>
<div class="p-card"><h4>4. Back up</h4><p>After every move into your vault the wallet asks you to back up. Save a backup file or write down your 24 words; the wallet checks 3 of them so a wrong copy is caught early. Either one brings back every vault coin.</p></div>
</div>
<p class="intro" style="margin-top:1rem"><b>Old wallet?</b> Use <b>Open My Old Wallet</b> in THC Tools. Pick your old wallet.dat or paste your keys, and the coins move straight into a new vault. Your old file is only read, never changed. <b>Stay safe:</b> nobody from HempCoin will ever ask for your wallet file, keys or 24 words, and the wallet only comes from hempcoin.org.</p></section>
<hr class="div">
<section class="wallet-section"><div class="s-label">Practice the upgrade</div><h2>Claim old coins like it is launch day</h2>
<p class="intro">Twenty practice keys in the old Komodo format are published in <a href="https://github.com/hempcoin-THC-project/hempcoin/blob/claude/seedling/contrib/seedling/practice_keys.json" target="_blank" rel="noopener">practice_keys.json</a>, each holding 10,000 test THC. Import one with Import Old Keys, then press Claim Old Coins and watch the coins move into your vault. First come, first served. Then try Stake My Wallet\'s Vaults: a coin can stake once it is 500 blocks old, about 4.4 hours.</p>
</section>
<hr class="div">
<section class="wallet-section"><div class="s-label">Rules of the road</div><h2>Good to know</h2>
<p class="intro">Testnet coins have no value and are never swapped for real THC. Seedling can be reset at any time. Never type a real Komodo key or real seed words into a testnet wallet. Found a bug? Report it on <a href="https://github.com/hempcoin-THC-project/hempcoin/issues" target="_blank" rel="noopener">GitHub</a>. Nobody from HempCoin will ever ask for your keys.</p>
<p class="intro">Run a node on a server: <code>curl -fsSL https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling/install.sh | sudo bash -s -- node</code></p>
</section>
'''
    w('testnet.html', page('HempCoin Seedling Testnet | Try THC with practice coins',
                           'Join the HempCoin Seedling public testnet: download the wallet, get practice coins from the faucet, claim old style coins into post quantum vaults and stake.',
                           'testnet.html', tn_body))
import sys as _s; _s.path.insert(0, os.path.join(ROOT, 'web'))
import base_pages
base_pages.build(page, hero, w)
shutil.copytree(os.path.join(ROOT, 'web', 'numbers', 'bal'), os.path.join(OUT, 'data', 'bal'))

# whitepaper: rebuild so its links point home, then copy to the exact CMC path
shutil.copy(os.path.join(ROOT, 'whitepaper', 'thc-whitepaper.html'), os.path.join(OUT, 'thc-whitepaper.html'))
shutil.copy(os.path.join(ROOT, 'whitepaper', 'HempCoin_THC_Whitepaper.pdf'), os.path.join(OUT, 'downloads', 'HempCoin_THC_Whitepaper.pdf'))
shutil.copy(os.path.join(ROOT, 'whitepaper', 'HempCoin_THC_Whitepaper.pdf'), os.path.join(OUT, 'wp-content/uploads/2024/04/THC-WHITEPAPER.pdf'))
for f in ('THC_Get_Private_Keys.zip', 'THC_Verify_Genesis.zip'):
    shutil.copy(os.path.join(ROOT, 'site2', 'downloads', f), os.path.join(OUT, 'downloads', f))
open(os.path.join(OUT, 'downloads', 'THC_Exchange_Integration_Guide.md'), 'w').write(prose_fix(open(os.path.join(ROOT, 'web', 'exchange_guide.md')).read()).replace('Dec 5, 2026 · @Renzetti', 'December 2026 · hempcoin.org'))
for f in ('thc_mcp_server.py', 'thc_x402.py'):
    shutil.copy(os.path.join(ROOT, 'mcp', f), os.path.join(OUT, 'downloads', f))
open(os.path.join(OUT, 'downloads', 'THC_Quantum_Upgrade.md'), 'w').write(prose_fix(open(os.path.join(ROOT, 'QUANTUM_UPGRADE.md')).read()))
for f in ('coin32.png', 'coin64.png', 'coin128.png', 'coin256.png'):
    shutil.copy(os.path.join(ROOT, 'brand', f), os.path.join(OUT, 'img', f))
subprocess.run(['python3', '-c', f"from PIL import Image; Image.open('{ROOT}/brand/coin1000.png').convert('RGBA').resize((512,512), Image.LANCZOS).save('{OUT}/images/hempcoin-logo-512.png')"], check=True)
shutil.copy(os.path.join(ROOT, 'brand', 'coin32.png'), os.path.join(OUT, 'favicon.png'))
subprocess.run(['python3', '-c', f"from PIL import Image; Image.open('{ROOT}/bud/thumb.jpg').convert('RGB').resize((900,473), Image.LANCZOS).save('{OUT}/img/bud-empire.jpg', quality=82, optimize=True)"], check=True)
subprocess.run(['python3', '-c', f"from PIL import Image; Image.open('{ROOT}/brand/coin64.png').save('{OUT}/favicon.ico', sizes=[(16,16),(32,32),(48,48),(64,64)])"], check=True)


def redirect(path, target, title):
    depth = path.count('/')
    rel = '../' * depth + target
    w(path, f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<meta http-equiv="refresh" content="0; url={rel}"><link rel="canonical" href="https://hempcoin.org/{target}">
<meta name="robots" content="noindex"><script>location.replace({rel!r} + location.hash)</script></head>
<body style="background:#0a160c;color:#cfe8d3;font-family:sans-serif;padding:3rem">Moved to <a style="color:#7fd38a" href="{rel}">{title}</a>.</body></html>''')


redirect('whitepaper/index.html', 'thc-whitepaper.html', 'HempCoin THC Whitepaper')
redirect('roadmap/index.html', 'index.html#roadmap', 'HempCoin Roadmap')
redirect('hemptrac/index.html', 'index.html#hemptrac', 'HempTRAC')
redirect('wallet/index.html', 'wallets.html', 'HempCoin Wallets')
redirect('wallets/index.html', 'wallets.html', 'HempCoin Wallets')
redirect('tools/index.html', 'tools.html', 'HempCoin Tools')
redirect('developers/index.html', 'developers.html', 'HempCoin Developers')
redirect('exchanges/index.html', 'developers.html#exchanges', 'HempCoin Exchange Integration Guide')

w('404.html', page('Page not found | HempCoin (THC)', 'This page moved.', '404.html', hero('404', 'This page <span class="ac">moved.</span>',
  'The site has been rebuilt for the upgrade. Try the whitepaper, the wallet or the tools.',
  '<a href="index.html" class="btn-p">Home</a><a href="thc-whitepaper.html" class="btn-o">Whitepaper</a><a href="wallets.html" class="btn-o">Wallets</a><a href="tools.html" class="btn-o">Tools</a>')))
w('robots.txt', 'User-agent: *\nAllow: /\nSitemap: https://hempcoin.org/sitemap.xml\n')
urls = ['', 'thc-whitepaper.html', 'numbers.html', 'wallets.html', 'developers.html', 'tools.html', 'downloads/HempCoin_THC_Whitepaper.pdf']
w('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  ''.join(f'  <url><loc>https://hempcoin.org/{u}</loc><lastmod>2026-12-05</lastmod></url>\n' for u in urls) + '</urlset>\n')
w('.htaccess', '''# hempcoin.org (Apache). Harmless on hosts that ignore it.
DirectoryIndex index.html
ErrorDocument 404 /404.html
Redirect 301 /whitepaper /thc-whitepaper.html
Redirect 301 /whitepaper/ /thc-whitepaper.html
Redirect 301 /roadmap /index.html#roadmap
Redirect 301 /hemptrac /index.html#hemptrac
AddType text/markdown .md
<IfModule mod_headers.c>
  <FilesMatch "\\.(zip|pdf|md)$">
    Header set Content-Disposition attachment
  </FilesMatch>
</IfModule>
''')
w('README.txt', '''HempCoin website, December 2026

Upload everything in this folder to the root of hempcoin.org, replacing the old site.
Every link is relative, so the site also works when opened from a local folder.

  index.html               Home
  thc-whitepaper.html      The whitepaper. This is the exact path on CoinMarketCap:
                           https://hempcoin.org/thc-whitepaper.html  Do not rename it.
  wallets.html             The HempCoin wallet and vault types
  developers.html          Exchange integration guide, consensus rules, commands, downloads
  numbers.html             THC by the Numbers and the launch balance checker (reads data/bal/)
  tools.html               Get Private Keys tool, Verify Genesis kit, quantum vault steps
  downloads/               Whitepaper PDF, tools and guides
  whitepaper/ roadmap/ hemptrac/ ...   Redirects so old links keep working
  wp-content/uploads/2024/04/THC-WHITEPAPER.pdf   Old PDF link, now serves the new paper
  .htaccess                Optional redirects and 404 page for Apache hosts
  404.html, robots.txt, sitemap.xml, favicon

Before the public testnet: the wallet download buttons show "Opens with the public testnet".
When release builds exist, put them in downloads/ and replace those labels in wallets.html.
The suggestion form opens the visitor's email app until a free Web3Forms key is pasted
into index.html (search for WEB3FORMS_KEY).
''')
import sys
sys.path.insert(0, os.path.join(ROOT, 'web'))
import seo
seo.run()
print('built', OUT)
