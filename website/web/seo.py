#!/usr/bin/env python3
"""SEO pass over the built hempcoin.org site. Run after make_site.py (it calls this at the end).

Per page: one clean head block (title, description, canonical, robots, Open Graph, X card, a 1200x630
share card), page specific structured data, inline base64 images moved to cacheable files with
width, height and lazy loading. Site wide: a visible FAQ on the home page, sitemap, robots.txt,
llms.txt for AI search, an IndexNow key, a web app manifest and faster, safer .htaccess rules.
"""
import base64, hashlib, html, json, os, re, shutil, struct

ROOT = os.environ.get('THC_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'web', 'hempcoin_site')
SITE = 'https://hempcoin.org/'
TODAY = '2026-12-09'
INDEXNOW_KEY = 'b3f1c8e2a94d4e6f8a1c2d3e4f5a6b7c'

ORG = {
    '@type': 'Organization', '@id': SITE + '#organization', 'name': 'HempCoin', 'alternateName': ['HempCoin THC', 'THC'],
    'url': SITE, 'logo': {'@type': 'ImageObject', 'url': SITE + 'img/coin256.png', 'width': 256, 'height': 256},
    'foundingDate': '2013-11', 'founder': {'@type': 'Person', 'name': 'Tim Renzetti', 'jobTitle': 'Founder'},
    'description': 'HempCoin (THC) is a fair launch cryptocurrency created in 2013, upgrading to its own post quantum proof of stake layer 1.',
    'sameAs': ['https://x.com/thehempcoin', 'https://t.me/HempCoinOfficial', 'https://github.com/hempcoin-THC-project/hempcoin', 'https://github.com/hempcoin-project/THC',
               'https://coinmarketcap.com/currencies/hempcoin/', 'https://www.coingecko.com/en/coins/hempcoin',
               'https://bitcointalk.org/index.php?topic=506320.0'],
}
WEBSITE = {'@type': 'WebSite', '@id': SITE + '#website', 'name': 'HempCoin', 'alternateName': ['HempCoin THC', 'hempcoin.org'],
           'url': SITE, 'inLanguage': 'en', 'publisher': {'@id': SITE + '#organization'}}

FAQ = [
    ('What is HempCoin (THC)?',
     'HempCoin is a fair launch cryptocurrency created in November 2013 and launched on BitcoinTalk in March 2014, with no premine and no ICO. '
     'In 2026 it is upgrading from a Komodo asset chain to its own proof of stake layer 1 with smart contracts and NIST post quantum signatures from block 0.'),
    ('What happens to my THC from the Komodo chain?',
     'Every address holding THC at Komodo era block 3,296,715 (January 2, 2026) carries over, plus a proportional share of coins returned from old exchange and reserve wallets. '
     'Your old Komodo private key opens the same coins on the new chain. There is no swap portal.'),
    ('How do I claim my coins?',
     'Install the HempCoin wallet, import your Komodo era private key (it starts with U) with Import Old Keys, then press Claim Old Coins. '
     'The coins move into a post quantum vault address that starts with thc1z.'),
    ('What does post quantum mean for HempCoin?',
     'Vault addresses can only be spent with NIST FIPS 204 (ML DSA) or FIPS 205 (SLH DSA) signatures, which are designed to resist attacks by future quantum computers. '
     'Every node enforces this from block 0. Old style addresses keep working until a set migration date, and a public quantum canary freezes them early if their cryptography is ever broken.'),
    ('What is the maximum supply of THC?',
     '300,000,000 THC. No vote, key or person can ever raise the 300M cap.'),
    ('Is there a premine, presale or team allocation?',
     'No. There is no premine, presale, venture funding, treasury, team pool or admin key.'),
    ('Can I stake THC?',
     'Yes. Any holder can stake from block 730, from a normal wallet, a post quantum vault, or a cold staking vault that keeps the spending key offline.'),
    ('Do coins from the 2014 or PIVX era chains carry over?',
     'Only balances on the Komodo era chain carry over. If your coins moved to the Komodo chain in 2019, they are included.'),
    ('When does the new chain launch?',
     'The public testnet, Seedling, went live on December 11, 2026, so anyone can try the wallet with test coins. An outside security audit comes next. Mainnet follows when the audit is clean, with at least a week of notice.'),
    ('Where is the HempCoin whitepaper?',
     'At hempcoin.org/thc-whitepaper.html, with a PDF on the developers page.'),
]

PAGES = {
    'index.html': dict(path='', og='home', title='HempCoin (THC) | Post Quantum Layer 1 Since 2013',
        desc='HempCoin (THC) is upgrading to its own post quantum layer 1. Komodo holders carry over, NIST vaults from block 0, staking and a 300M cap no one can raise.',
        kw='HempCoin, THC, hemp coin, post quantum cryptocurrency, quantum resistant blockchain, ML DSA, NIST FIPS 204, proof of stake, Komodo THC, HempTRAC'),
    'testnet.html': dict(path='testnet.html', og='home', title='Seedling Testnet | Try the HempCoin (THC) Wallet',
        desc='The Seedling testnet is live. Download the HempCoin wallet, get free test THC from the faucet, claim practice coins into a post quantum vault and stake.',
        kw='HempCoin testnet, THC testnet, Seedling, test THC faucet, post quantum wallet', crumb='Testnet'),
    'thc-whitepaper.html': dict(path='thc-whitepaper.html', og='whitepaper', type='article', title='HempCoin (THC) Whitepaper v3.0 | Post Quantum Layer 1',
        desc='The HempCoin THC whitepaper: NIST post quantum vaults, the carried over genesis, a fixed 300M cap, staking, HempTRAC, risks and the roadmap.',
        kw='HempCoin whitepaper, THC whitepaper, post quantum blockchain whitepaper, ML DSA, SLH DSA, tokenomics, HempTRAC', crumb='Whitepaper'),
    'numbers.html': dict(path='numbers.html', og='numbers', title='THC by the Numbers | HempCoin Holders and Supply',
        desc='Real HempCoin snapshot data: 1,027,968 addresses, holders by size, wallets untouched since 2019, and a checker for your launch balance.',
        kw='HempCoin holders, THC supply, THC rich list, dormant wallets, launch balance checker', crumb='THC by the Numbers'),
    'wallets.html': dict(path='wallets.html', og='wallets', title='HempCoin (THC) Wallet | Post Quantum Vaults by Default',
        desc='The HempCoin wallet: post quantum thc1z vaults by default, staking from a vault, encrypted messages, guarded savings, scam shield and old key import.',
        kw='HempCoin wallet, THC wallet, post quantum wallet, quantum vault, staking wallet, import Komodo key', crumb='Wallets'),
    'developers.html': dict(path='developers.html', og='developers', title='HempCoin (THC) for Exchanges and Developers',
        desc='List or integrate THC: watch only vault deposits, offline PSBT signing, confirmations, fees and address types, plus consensus rules, RPC and AI agents.',
        kw='THC exchange integration, HempCoin RPC, PSBT, vault deposits, x402, MCP server', crumb='Developers'),
    'tools.html': dict(path='tools.html', og='tools', title='HempCoin (THC) Tools | Private Keys and Genesis Check',
        desc='Free offline tools: pull your private keys from an old Komodo era THC wallet, verify every launch balance, and set up post quantum vaults.',
        kw='THC private key, Komodo wallet.dat keys, verify genesis, HempCoin tools', crumb='Tools'),
    'official.html': dict(path='official.html', og='official', title='Official THC Address on Base | HempCoin',
        desc='The one official HempCoin (THC) contract address on Base. Anything else using the THC name is fake. How to check before you buy.',
        kw='HempCoin contract address, THC Base contract, official THC token, fake THC token', crumb='Official Address'),
    'buy.html': dict(path='buy.html', og='buy', title='How to Buy HempCoin (THC) | Coinbase, Phantom, MetaMask',
        desc='Buy HempCoin (THC) on Base in the Coinbase app, Coinbase Wallet, MetaMask, Phantom or Uniswap. Always use the official contract address.',
        kw='how to buy HempCoin, buy THC coin, THC Coinbase, THC Phantom, THC Uniswap, THC Base', crumb='Buy THC'),
    'bridge.html': dict(path='bridge.html', og='bridge', title='THC Bridge | Move HempCoin Between Its Chain and Base',
        desc='Move THC between the HempCoin chain and Base. Fully backed one for one, two signers on every release, and a public reserves check.',
        kw='THC bridge, HempCoin Base bridge, wrapped THC, redeem THC', crumb='Bridge'),
    'reserves.html': dict(path='reserves.html', og='bridge', title='THC Proof of Reserves | HempCoin on Base',
        desc='Live check that every THC on Base is backed one for one by THC locked in the bridge vault on the HempCoin chain.',
        kw='THC proof of reserves, HempCoin reserves, THC backing', crumb='Reserves'),
    'security.html': dict(path='security.html', og='bridge', title='HempCoin (THC) Security: Bridge Reviews and Reports',
        desc='How the THC on Base bridge works, every security review and fix, the threat model and the reports. Fully published, nothing hidden.',
        kw='HempCoin security, THC bridge security review, THC audit, HempCoin threat model', crumb='Security'),
    '404.html': dict(path=None, og='home', title='Page not found | HempCoin (THC)', desc='This page moved. Find the whitepaper, wallets, tools and numbers on hempcoin.org.'),
}

# ---------------------------------------------------------------- helpers
STRIP = [
    r'<!--\s*═+.*?═+\s*-->',
    r'<meta (?:name|property)="(?:description|keywords|author|robots|googlebot|rating|distribution|revisit-after|pinterest|geo\.[a-z]+|ICBM|article:[a-z]+|og:[a-z:_]+|twitter:[a-z:_]+|theme-color)"[^>]*>',
    r'<link rel="canonical"[^>]*>',
    r'<script type="application/ld\+json">.*?</script>',
    r'<link rel="(?:icon|apple-touch-icon|shortcut icon)"[^>]*>',
    r'<link rel="manifest"[^>]*>',
]


def dims(data, ext):
    if ext == 'png' and data[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', data[16:24])
    if ext == 'svg':
        s = data[:600].decode('utf-8', 'ignore')
        w = re.search(r'\bwidth="([\d.]+)', s)
        h = re.search(r'\bheight="([\d.]+)', s)
        if w and h:
            return int(float(w.group(1))), int(float(h.group(1)))
    return None


def externalize(doc):
    """Move data: URI images into files (cacheable, indexable), add size and lazy loading."""
    os.makedirs(os.path.join(OUT, 'img', 'x'), exist_ok=True)
    count = [0]

    def fix(m):
        tag = m.group(0)
        count[0] += 1
        src = re.search(r'src="(data:image/(png|svg\+xml|jpeg);base64,([^"]+))"', tag)
        if src:
            ext = {'png': 'png', 'svg+xml': 'svg', 'jpeg': 'jpg'}[src.group(2)]
            data = base64.b64decode(src.group(3))
            name = hashlib.sha256(data).hexdigest()[:12] + '.' + ext
            path = os.path.join(OUT, 'img', 'x', name)
            if not os.path.exists(path):
                open(path, 'wb').write(data)
            tag = tag.replace(src.group(1), 'img/x/' + name)
            d = dims(data, ext)
            if d and 'width=' not in tag:
                tag = tag.replace('<img ', f'<img width="{d[0]}" height="{d[1]}" ', 1)
        if count[0] > 2 and 'loading=' not in tag:
            tag = tag.replace('<img ', '<img loading="lazy" decoding="async" ', 1)
        return tag

    return re.sub(r'<img\b[^>]*>', fix, doc)


def head_block(name, cfg):
    url = SITE + cfg['path'] if cfg['path'] is not None else None
    img = SITE + f"img/og/{cfg['og']}.jpg"
    t, d = html.escape(cfg['title']), html.escape(cfg['desc'])
    robots = 'noindex, follow' if url is None else 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1'
    lines = [f'<meta name="description" content="{d}">']
    if cfg.get('kw'):
        lines.append(f'<meta name="keywords" content="{html.escape(cfg["kw"])}">')
    lines += [f'<meta name="robots" content="{robots}">', '<meta name="author" content="Tim Renzetti">']
    if url:
        lines.append(f'<link rel="canonical" href="{url}">')
    lines += [
        f'<meta property="og:type" content="{cfg.get("type", "website")}">',
        f'<meta property="og:site_name" content="HempCoin">',
        f'<meta property="og:title" content="{t}">', f'<meta property="og:description" content="{d}">',
        f'<meta property="og:url" content="{url or SITE}">', f'<meta property="og:image" content="{img}">',
        '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{t}">', '<meta property="og:locale" content="en_US">',
        '<meta name="twitter:card" content="summary_large_image">', '<meta name="twitter:site" content="@thehempcoin">',
        f'<meta name="twitter:title" content="{t}">', f'<meta name="twitter:description" content="{d}">',
        f'<meta name="twitter:image" content="{img}">', f'<meta name="twitter:image:alt" content="{t}">',
        '<link rel="icon" href="favicon.ico?v=3" sizes="any">', '<link rel="icon" type="image/png" sizes="32x32" href="favicon.png?v=3">',
        '<link rel="apple-touch-icon" href="img/coin256.png">', '<link rel="manifest" href="site.webmanifest">',
        '<meta name="theme-color" content="#0f2e14">',
    ]
    if url:
        lines.append('<script type="application/ld+json">' + json.dumps(structured(name, cfg, url, img), ensure_ascii=False) + '</script>')
    return '\n'.join(lines) + '\n'


def structured(name, cfg, url, img):
    graph = [ORG, WEBSITE]
    page = {'@type': 'WebPage', '@id': url + '#webpage', 'url': url, 'name': cfg['title'], 'description': cfg['desc'],
            'isPartOf': {'@id': SITE + '#website'}, 'about': {'@id': SITE + '#organization'}, 'inLanguage': 'en',
            'primaryImageOfPage': {'@type': 'ImageObject', 'url': img, 'width': 1200, 'height': 630}, 'dateModified': TODAY}
    if cfg.get('crumb'):
        graph.append({'@type': 'BreadcrumbList', '@id': url + '#breadcrumb', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE},
            {'@type': 'ListItem', 'position': 2, 'name': cfg['crumb'], 'item': url}]})
        page['breadcrumb'] = {'@id': url + '#breadcrumb'}
    graph.append(page)
    if name == 'index.html':
        graph.append({'@type': 'FAQPage', '@id': url + '#faq', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in FAQ]})
    if name == 'thc-whitepaper.html':
        graph.append({'@type': 'TechArticle', '@id': url + '#article', 'headline': 'HempCoin (THC) Whitepaper',
                      'alternativeHeadline': 'Post quantum layer 1, carried over genesis, tokenomics and roadmap',
                      'description': cfg['desc'], 'version': '3.0', 'datePublished': '2026-12-05', 'dateModified': TODAY,
                      'author': {'@type': 'Person', 'name': 'Tim Renzetti', 'jobTitle': 'HempCoin Founder'},
                      'publisher': {'@id': SITE + '#organization'}, 'image': img, 'mainEntityOfPage': {'@id': url + '#webpage'},
                      'inLanguage': 'en', 'encoding': {'@type': 'MediaObject', 'contentUrl': SITE + 'downloads/HempCoin_THC_Whitepaper.pdf',
                                                       'encodingFormat': 'application/pdf'},
                      'keywords': cfg['kw']})
    if name == 'numbers.html':
        graph.append({'@type': 'Dataset', '@id': url + '#dataset', 'name': 'HempCoin (THC) launch snapshot statistics',
                      'description': 'Balances of all 1,027,968 addresses at Komodo era block 3,296,715 (January 2, 2026) that carry over to the HempCoin layer 1: '
                                     'holders by size, concentration, and 8,897 wallets untouched since 2019, with a per address launch balance checker.',
                      'creator': {'@id': SITE + '#organization'}, 'temporalCoverage': '2014/2026-01-02', 'url': url,
                      'isAccessibleForFree': True, 'keywords': ['HempCoin', 'THC', 'blockchain snapshot', 'token holders', 'supply']})
    if name == 'tools.html':
        graph.append({'@type': 'SoftwareApplication', 'name': 'THC Get Private Keys', 'applicationCategory': 'FinanceApplication',
                      'operatingSystem': 'Any (runs offline in a web browser)', 'isAccessibleForFree': True,
                      'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
                      'description': 'Reads an old Komodo era HempCoin wallet.dat offline and shows every private key and the THC each address holds at launch. Sends nothing anywhere.',
                      'downloadUrl': SITE + 'downloads/THC_Get_Private_Keys.zip', 'publisher': {'@id': SITE + '#organization'}})
    return {'@context': 'https://schema.org', '@graph': graph}


def faq_section():
    items = '\n'.join(f'<details class="faq-q"><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>' for q, a in FAQ)
    return f'''<section class="faq-section" id="faq" style="padding:5rem 6vw;max-width:1100px;margin:0 auto">
<div class="s-label">Questions</div>
<h2 style="font-family:Syne,sans-serif;font-size:clamp(1.8rem,3.4vw,2.6rem);margin:.4rem 0 1.6rem">HempCoin, <span class="ac">answered</span></h2>
<style>.faq-q{{border:1px solid rgba(108,196,120,.22);border-radius:14px;padding:1rem 1.25rem;margin:.7rem 0;background:rgba(15,46,20,.45)}}
.faq-q summary{{cursor:pointer;font-family:Syne,sans-serif;font-weight:700;font-size:1.05rem;color:#d6f0da;list-style:none}}
.faq-q summary::-webkit-details-marker{{display:none}}.faq-q summary:after{{content:'+';float:right;color:#6cc478}}
.faq-q[open] summary:after{{content:'\\2212'}}.faq-q p{{margin:.8rem 0 .2rem;color:#a8ddb0;line-height:1.7}}</style>
{items}
</section>
<hr class="div">
'''


def process(name, cfg):
    p = os.path.join(OUT, name)
    doc = open(p, encoding='utf-8').read()
    hi = doc.index('</head>')
    head, rest = doc[:hi], doc[hi:]
    for pat in STRIP:
        head = re.sub(pat, '', head, flags=re.S)
    head = re.sub(r'<title>.*?</title>', lambda m: f'<title>{html.escape(cfg["title"])}</title>\n' + head_block(name, cfg), head, count=1, flags=re.S)
    head = re.sub(r'\n\s*\n+', '\n', head)
    doc = head + rest
    if name == 'index.html' and 'id="faq"' not in doc:
        doc = doc.replace('<section class="c-section" id="contact">', faq_section() + '<section class="c-section" id="contact">', 1)
    doc = externalize(doc)
    open(p, 'w', encoding='utf-8').write(doc)


def site_files():
    og = os.path.join(OUT, 'img', 'og')
    os.makedirs(og, exist_ok=True)
    for f in os.listdir(os.path.join(ROOT, 'web', 'og')):
        if f.endswith('.jpg'):
            shutil.copy(os.path.join(ROOT, 'web', 'og', f), os.path.join(og, f))
    urls = [('', '1.0'), ('thc-whitepaper.html', '0.9'), ('numbers.html', '0.8'), ('wallets.html', '0.8'), ('testnet.html', '0.8'),
            ('developers.html', '0.7'), ('tools.html', '0.7'), ('buy.html', '0.9'), ('official.html', '0.9'),
            ('bridge.html', '0.6'), ('reserves.html', '0.6'), ('security.html', '0.7'), ('downloads/HempCoin_THC_Whitepaper.pdf', '0.5')]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for u, pr in urls:
        ogn = PAGES.get(u or 'index.html', {}).get('og')
        img = f'<image:image><image:loc>{SITE}img/og/{ogn}.jpg</image:loc></image:image>' if ogn else ''
        sm.append(f'  <url><loc>{SITE}{u}</loc><lastmod>{TODAY}</lastmod><priority>{pr}</priority>{img}</url>')
    sm.append('</urlset>')
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write('\n'.join(sm) + '\n')
    open(os.path.join(OUT, 'robots.txt'), 'w').write(
        'User-agent: *\nAllow: /\nDisallow: /data/\n\n'
        '# AI search and assistants are welcome to read the public site\n'
        'User-agent: GPTBot\nAllow: /\nUser-agent: ClaudeBot\nAllow: /\nUser-agent: PerplexityBot\nAllow: /\nUser-agent: Google-Extended\nAllow: /\n\n'
        f'Sitemap: {SITE}sitemap.xml\n')
    open(os.path.join(OUT, INDEXNOW_KEY + '.txt'), 'w').write(INDEXNOW_KEY)
    open(os.path.join(OUT, 'site.webmanifest'), 'w').write(json.dumps({
        'name': 'HempCoin (THC)', 'short_name': 'HempCoin', 'start_url': '/', 'display': 'browser',
        'background_color': '#071a0a', 'theme_color': '#0f2e14',
        'icons': [{'src': 'img/coin128.png', 'sizes': '128x128', 'type': 'image/png'},
                  {'src': 'img/coin256.png', 'sizes': '256x256', 'type': 'image/png'}]}, indent=1))
    faq_md = '\n'.join(f'- **{q}** {a}' for q, a in FAQ)
    open(os.path.join(OUT, 'llms.txt'), 'w').write(f'''# HempCoin (THC)

> HempCoin is a fair launch cryptocurrency created in November 2013. In 2026 it is upgrading from a Komodo asset chain to its own proof of stake layer 1 (built on Bitcoin Core 30 and Qtum 30.3) with NIST post quantum signatures (ML DSA, FIPS 204, and SLH DSA, FIPS 205) enforced from block 0. Every Komodo chain balance carries over. Supply cap: 300,000,000 THC. No vote, key or person can ever raise the 300M cap. No premine, presale, treasury, team pool or admin key.

Status: public testnet and an outside security audit come before mainnet. The code is not yet independently audited.

## Key pages
- [Whitepaper]({SITE}thc-whitepaper.html): design, post quantum security, carried over genesis, tokenomics, HempTRAC, risks, roadmap
- [THC by the Numbers]({SITE}numbers.html): snapshot statistics and a launch balance checker
- [Wallets]({SITE}wallets.html): vault addresses, claiming old coins, staking, messaging, guarded vaults
- [Developers and exchanges]({SITE}developers.html): integration guide, consensus rules, RPC commands, AI agent server and x402
- [Tools]({SITE}tools.html): offline private key tool, genesis verification kit

## Facts
- Ticker THC, 8 decimals, 32 second blocks, proof of stake from block 730
- Address types: thc1z (ML DSA vault, the default), thc1r (SLH DSA hash vault), thc1y (script vault), thc19 (cold staking vault), legacy T addresses until the migration dates
- Snapshot: Komodo era block 3,296,715, January 2, 2026, 1,027,968 addresses
- Source: https://github.com/hempcoin-THC-project/hempcoin (new chain); original code https://github.com/hempcoin-project/THC

## Questions
{faq_md}
''')


HTACCESS_EXTRA = '''
# ---- SEO and speed (added by seo.py) ----
<IfModule mod_rewrite.c>
  RewriteEngine On
  RewriteCond %{HTTPS} !=on
  RewriteCond %{HTTP:X-Forwarded-Proto} !=https
  RewriteRule ^ https://hempcoin.org%{REQUEST_URI} [L,R=301]
  RewriteCond %{HTTP_HOST} ^www\\.hempcoin\\.org$ [NC]
  RewriteRule ^ https://hempcoin.org%{REQUEST_URI} [L,R=301]
</IfModule>
<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/css text/plain text/xml application/javascript application/json image/svg+xml text/markdown
</IfModule>
<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType text/html "access plus 1 hour"
  ExpiresByType image/png "access plus 1 month"
  ExpiresByType image/jpeg "access plus 1 month"
  ExpiresByType image/svg+xml "access plus 1 month"
  ExpiresByType image/x-icon "access plus 1 month"
  ExpiresByType application/octet-stream "access plus 1 week"
</IfModule>
<IfModule mod_headers.c>
  Header always set X-Content-Type-Options "nosniff"
  Header always set Referrer-Policy "strict-origin-when-cross-origin"
  Header always set X-Frame-Options "SAMEORIGIN"
  Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains" env=HTTPS
  Header always set Permissions-Policy "camera=(), microphone=(), geolocation=()"
  <FilesMatch "\\.(bin)$">
    Header set X-Robots-Tag "noindex"
  </FilesMatch>
</IfModule>
'''


def run():
    for name, cfg in PAGES.items():
        if os.path.exists(os.path.join(OUT, name)):
            process(name, cfg)
    site_files()
    ht = os.path.join(OUT, '.htaccess')
    s = open(ht).read() if os.path.exists(ht) else ''
    if 'added by seo.py' not in s:
        open(ht, 'w').write(s.rstrip() + '\n' + HTACCESS_EXTRA)


if __name__ == '__main__':
    for n, c in PAGES.items():
        assert len(c['title']) <= 60, (n, len(c['title']))
        assert 110 <= len(c['desc']) <= 160 or n == '404.html', (n, len(c['desc']))
    run()
    print('seo pass done')
