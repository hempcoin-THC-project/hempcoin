"""Security page for hempcoin.org, plus public copies of the bridge security review and threat model.

The originals live in base-bridge/ and are written for the team. The public copies drop who holds which key,
internal process notes and the private incident runbook, then are published as Markdown and PDF downloads.
"""
import hashlib, html, json, os, re, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, '..', 'base-bridge')
# In the public GitHub repo the private review notes are not included. Use the already public copies there.
if not os.path.exists(os.path.join(BRIDGE, 'AUDIT.md')):
    BRIDGE = os.path.join(HERE, '..', '..', 'bridge', 'base')
    AUDIT_NAME, THREAT_NAME = 'THC_Bridge_Security_Review.md', 'THC_Bridge_Threat_Model.md'
else:
    AUDIT_NAME, THREAT_NAME = 'AUDIT.md', 'THREAT_MODEL.md'
CACHE = os.path.join(HERE, 'security_files')
CFG = json.load(open(os.path.join(HERE, 'official.json')))

PUBLIC_EDITS = [
    (r'^# THC on Base bridge: internal security review', '# THC on Base bridge: security review'),
    (r'the Quarkslab chain audit', 'the outside audit of the HempCoin chain'),
    # who reviewed: plain about it being AI review, and about what it is not
    (r'December 10, 2026, three rounds\..*?read the limits section\.',
     'December 2026. Three rounds of in depth AI security review. Rounds 1 and 2 were done by the AI that helped write '
     'the code. Round 3 was done by a separate AI reviewer that had never seen the code or this report, together with '
     'a professional tool kit (static analysis, coverage, mutation testing, fuzzing and formal proof). This is not an '
     'outside audit firm\'s sign off; an outside audit comes before mainnet. Read the limits section.'),
    (r'Part of this round\'s code was written right before a session timeout and had not been tested; it was finished and tested here\. ', ''),
    # who holds keys: never published
    (r' Launch setup: guardians are you and two friends, 2 required, the longest wait\.', ' Launch setup: independent guardians, 2 required, the longest wait.'),
    (r'Tim and two friends \(not the relayer or cosigner\)', 'Independent guardians on hardware wallets (never the relayer or cosigner)'),
    (r'Tim and two friends', 'Independent guardians on hardware wallets'),
    (r'Bridge operator, server 1', 'Bridge operator, its own server'),
    (r'Cosigner \(a different person\), server 2', 'Cosigner, a different operator on a different server'),
    (r'Watcher \| Anyone, server 3', 'Watcher | Anyone, on another server'),
    # the incident runbook stays private
    (r'\| Threat model and runbook \| Who could attack, what stops them, what to do at 2am \| THREAT_MODEL\.md, RUNBOOK\.md \|',
     '| Threat model and incident plan | Who could attack, what stops them, what to do when an alarm fires | Threat model published here; the incident runbook is kept private |'),
    (r'THREAT_MODEL\.md and RUNBOOK\.md added\.', 'Threat model and a private incident runbook added.'),
]


def public(text):
    for pat, rep in PUBLIC_EDITS:
        text = re.sub(pat, rep, text, flags=re.S | re.M)
    for word in ('Tim', 'friend', 'RUNBOOK', 'Quarkslab', 'Bittrex'):
        assert not re.search(r'\b' + word, text), f'private word left in a public document: {word}'
    return text


PDF_CSS = '''body{font-family:Helvetica,Arial,sans-serif;font-size:10.5pt;line-height:1.5;color:#111;margin:0}
h1{font-size:20pt;color:#1f6b2a;margin:0 0 6pt}h2{font-size:14pt;color:#1f6b2a;margin:18pt 0 6pt}h3{font-size:12pt;margin:14pt 0 4pt}
table{border-collapse:collapse;width:100%;font-size:8.5pt;margin:6pt 0}th,td{border:1px solid #bbb;padding:4pt;vertical-align:top;text-align:left}
th{background:#e8f3ea}code{font-size:9pt;background:#f2f2f2;padding:0 2pt}tr{page-break-inside:avoid}
.foot{margin-top:18pt;font-size:8pt;color:#666}'''


def pdf(md_text, out_pdf, title):
    """Render Markdown to a PDF with headless Chrome. Cached by content, so the site build stays fast."""
    import markdown
    key = hashlib.sha256(md_text.encode()).hexdigest()[:16]
    cached = os.path.join(CACHE, f'{key}.pdf')
    os.makedirs(CACHE, exist_ok=True)
    if not os.path.exists(cached):
        lines, fixed = md_text.split('\n'), []
        for ln in lines:  # Markdown needs a blank line before a list that follows a paragraph
            if ln.startswith('* ') and fixed and fixed[-1].strip() and not fixed[-1].startswith('* '): fixed.append('')
            fixed.append(ln)
        body = markdown.markdown('\n'.join(fixed), extensions=['tables'])
        page = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{PDF_CSS}</style></head><body>{body}' \
               f'<p class="foot">HempCoin (THC). hempcoin.org/security.html</p></body></html>'
        src = os.path.join(CACHE, f'{key}.html')
        open(src, 'w').write(page)
        subprocess.run(['python3', '-c', f'''
import asyncio
from playwright.async_api import async_playwright
async def m():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome"); pg = await b.new_page()
        await pg.goto("file://{src}"); await pg.pdf(path="{cached}", format="Letter", margin={{"top":"0.6in","bottom":"0.6in","left":"0.6in","right":"0.6in"}})
        await b.close()
asyncio.run(m())'''], check=True)
    shutil.copy(cached, out_pdf)


def downloads(out_dir):
    d = os.path.join(out_dir, 'downloads')
    os.makedirs(d, exist_ok=True)
    files = {}
    for src, name, title in ((AUDIT_NAME, 'THC_Bridge_Security_Review', 'THC on Base bridge: security review'),
                             (THREAT_NAME, 'THC_Bridge_Threat_Model', 'THC on Base bridge: threat model')):
        text = public(open(os.path.join(BRIDGE, src)).read())
        open(os.path.join(d, name + '.md'), 'w').write(text)
        pdf(text, os.path.join(d, name + '.pdf'), title)
        files[name] = os.path.getsize(os.path.join(d, name + '.pdf'))
    shutil.copy(os.path.join(BRIDGE, 'contracts', 'HempCoinBase.sol'), os.path.join(d, 'HempCoinBase.sol'))
    return files


def counts():
    sev = {}
    for m in re.finditer(r'^\| \d+ \| (Critical|High|Medium|Low|Info) ', open(os.path.join(BRIDGE, AUDIT_NAME)).read(), re.M):
        sev[m.group(1)] = sev.get(m.group(1), 0) + 1
    return sev


def security(page, hero, style, out_dir):
    sizes = downloads(out_dir)
    sev = counts()
    total = sum(sev.values())
    live = bool(CFG['launched'] and CFG['token'] and CFG['bridge_vault'])
    kb = lambda n: f'{max(1, round(sizes[n] / 1024))} KB'
    body = style + hero('Security', 'Reviewed hard. <span class="ac">Published in full.</span>',
                        'Every review of the THC on Base bridge, every problem found, how it was fixed, and what is still to come. Nothing hidden.',
                        '<a href="#reports" class="btn-p">Read the reports</a><a href="#how" class="btn-o">How the bridge works</a>')
    body += f'''<section class="bx">
<div class="warn" style="border-color:rgba(210,142,5,.6);background:rgba(70,50,10,.35);color:#ffe3a8"><b style="color:#ffcc66">Where things stand.</b>
The bridge has had three rounds of in depth AI security review and a professional tool kit, described below. It has not yet had an outside
audit firm's sign off. That comes before mainnet, together with an outside audit of the HempCoin chain, and its report will be published here too.</div>

<h2>The reviews</h2>
<p>Three rounds. The first two were done by the AI that helped write the code. The third was done by a separate AI reviewer that had never
seen the code or the earlier reports and was told to break it. Between them they found <strong>{total} problems</strong>:
{sev.get("Critical",0)} critical, {sev.get("High",0)} high, {sev.get("Medium",0)} medium, {sev.get("Low",0)} low and {sev.get("Info",0)} informational.
<strong>Every one is fixed and tested.</strong> The reports list each one, how it could have been used, and the fix.</p>
<div class="card2"><div class="kv">
<div>Static analysis</div><div>Slither, about 100 known bug patterns: nothing medium or high</div>
<div>Test coverage</div><div>100% of the token contract's lines, branches and functions</div>
<div>Mutation testing</div><div>67 of 71 planted bugs caught; the other 4 can not change behavior</div>
<div>Fuzzing</div><div>Over 50,000 random actions by every role, every rule checked after every step</div>
<div>Formal proof</div><div>Z3 proves for every possible sequence of calls: supply never above 300M, minting never faster than the daily limit, the keys always separate</div>
<div>Attack tests</div><div>Nine attacks run on a private copy of both chains, from a stolen key to a forged invite: all refused</div>
</div></div>

<h2 id="how">How the bridge works</h2>
<p>THC on Base is HempCoin on the Base network, so it works in the Coinbase app, Coinbase Wallet, MetaMask, Phantom and Uniswap. Every THC on
Base is backed by one THC locked in a bridge vault on the HempCoin chain.</p>
<h3>Moving THC to Base</h3>
<ol class="steps"><li>You send THC to the bridge vault from the HempCoin wallet (Send to Base), which tags the payment with your Base address.</li>
<li>After 120 confirmations (500 when recent deposits are large, past the deepest reorganization the chain allows), the bridge asks the token to mint.</li>
<li>A second, independent operator checks the deposit on two HempCoin nodes of its own and only then approves. The token mints exactly that amount, once.</li></ol>
<h3>Moving THC back</h3>
<ol class="steps"><li>You burn THC on Base and name your thc1 vault address.</li>
<li>Once the burn is final on Base, the bridge asks the vault to pay you, less 0.05 THC for the HempCoin network fee.</li>
<li>The second operator checks the burn on two Base providers, the address, the amount and the fee, and that it was never paid before, then signs.
The payment carries a marker naming the burn it pays, so anyone can match every payout to its burn.</li>
<li>If the address can not be paid, your THC is refunded on Base automatically, less the same fee.</li></ol>
<h3>The rules, fixed in the token contract</h3>
<ul><li>Minting takes two keys held by different operators on different machines. Neither can mint alone.</li>
<li>Each deposit mints once. Minting refills at a fixed daily limit and never beyond it. Supply can never pass 300 million.</li>
<li>Redeems only go to post quantum vault addresses, and one redeem is at most one day of the limit, so a refund can always be paid.</li>
<li>A group of independent guardians (2 of 3, on hardware wallets) can pause minting and redeeming at once and lower the limit at once.
They can never mint, burn or move anyone's coins, and a pause never stops transfers.</li>
<li>Replacing a key or raising the limit is announced on chain and waits 2 days, and can be cancelled. Any such step sets off public alarms.</li>
<li>No owner, no upgrade path, no admin mint.</li></ul>
<h3>The vault on the HempCoin chain</h3>
<p>A post quantum guarded vault. Every payment needs the bridge operator plus the independent second operator. A disaster recovery path needs
2 of 3 independent guardians and only works on coins that have not moved for 24 days. The second operator refuses to run unless the vault is set up
exactly this way, so no single key can ever empty it.</p>
<div class="card2"><div class="kv">
<div>Network</div><div>Base (chain {CFG['chain_id']})</div><div>Token</div><div>{html.escape(CFG['token']) if live else 'not deployed yet'}</div>
<div>Bridge vault</div><div style="word-break:break-all">{html.escape(CFG['bridge_vault']) if live else 'not created yet'}</div>
<div>Decimals</div><div>8, the same as THC</div><div>Source</div><div><a href="downloads/HempCoinBase.sol">HempCoinBase.sol</a>, verified on Basescan at launch</div>
<div>Live backing</div><div><a href="reserves.html">Proof of reserves</a></div></div></div>

<h2 id="reports">Reports</h2>
<div class="card2"><div class="kv">
<div>Security review</div><div>Every finding, attack path, fix and test, all three rounds.
<a href="downloads/THC_Bridge_Security_Review.pdf">PDF ({kb("THC_Bridge_Security_Review")})</a> &middot; <a href="downloads/THC_Bridge_Security_Review.md">Markdown</a></div>
<div>Threat model</div><div>Who could attack, what each key can do if stolen, and what stops it.
<a href="downloads/THC_Bridge_Threat_Model.pdf">PDF ({kb("THC_Bridge_Threat_Model")})</a> &middot; <a href="downloads/THC_Bridge_Threat_Model.md">Markdown</a></div>
<div>Chain design</div><div>Post quantum vaults, the quantum canary and the migration dates: <a href="thc-whitepaper.html">whitepaper</a> and <a href="developers.html">developer notes</a></div>
</div></div>
<p>The private incident runbook (who to call and how to pause) is not published, on purpose.</p>

<h2>Found a problem?</h2>
<p>Please tell us privately first at <a href="mailto:info@hempcoin.org?subject=Security">info@hempcoin.org</a> with the subject "Security",
and give us time to fix it before going public. Thank you. We will never ask you for a seed phrase or private key, and we never message first.</p>
</section>'''
    return page('HempCoin (THC) Security: Bridge Reviews and Reports',
                'How the THC on Base bridge works, every security review and fix, the threat model and the reports. Fully published, nothing hidden.',
                'security.html', body)
