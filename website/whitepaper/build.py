#!/usr/bin/env python3
"""Builds thc-whitepaper.html: one self contained page for hempcoin.org/thc-whitepaper.html."""
import base64, os
import charts as C

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = base64.b64encode(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'brand', 'coin256.png'), 'rb').read()).decode()
FAV = base64.b64encode(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'brand', 'coin32.png'), 'rb').read()).decode()

parts = C.yearly_parts()
year1 = sum(parts.values())
limit = C.limit_supply()
s8 = dict(C.supply_curve(8))[8]

# Build 22 full run, December 28, 2026: 41 test files, every check passing, grouped for reading.
SUITES = [('Wallet: vaults, sends, backups, restore', 121), ('Staking, rewards and jackpots', 83), ('Script vaults, cold staking, canary', 71),
          ('Network: attacks, sync, storage, scale', 64), ('THC names, contracts, badges', 58), ('Carried over coins and claims', 46),
          ('Hash vault and EVM verifier', 28), ('Quantum vault spends', 21), ('Messaging and Bitcoin anchors', 6)]

sig_chart = C.hbar([
    ('Elliptic curve (today)', 105, 'ECDSA: about 72 byte signature plus 33 byte public key. Breakable by a large quantum computer.'),
    ('thc1z vault, FIPS 204', 3732, 'ML DSA 44: 2,420 byte signature plus 1,312 byte public key. Lattice based, NIST standard.'),
    ('thc1r hash vault, FIPS 205', 7888, 'SLH DSA: 7,856 byte signature plus 32 byte public key. Rests on SHA256 alone.'),
], value_fmt=lambda v: f'{v:,} bytes', title='Bytes a spend carries', label_w=240)

tests_chart = C.hbar([(n, v, f'{n}: {v} of {v} checks pass') for n, v in SUITES], value_fmt=lambda v: f'{v} of {v}',
                     title='Automated checks by suite', label_w=330, row_h=40, color=C.G)

issuance_chart = C.hbar([(k.split(' (')[0], v, f'{k}: {v:,.0f} THC a year in years 1 to 8') for k, v in parts.items()],
                        value_fmt=lambda v: f'{v/1e3:,.0f}K THC', title='Yearly new supply by source, years 1 to 8', label_w=200, color=C.G)

launch_seg = C.segbar([
    ('Komodo balances', C.OLD_BALANCES, C.G, 'Balances on the old chain at the snapshot block, a block Komodo notarized: about 201.79M THC'),
    ('Pool split to holders', C.POOL_SPLIT, C.B, 'Coins in the old Bittrex exchange wallet and other reserve wallets, returned to every holder pro rata: about 71.55M THC'),
    ('Rewards over decades', limit - C.LAUNCH_SUPPLY, C.Y, f'Every block reward ever, halving every 8 years: about {(limit-C.LAUNCH_SUPPLY)/1e6:.2f}M THC'),
    ('Never issued', C.CAP - limit, C.M, f'Room under the cap that halvings never reach: about {(C.CAP-limit)/1e6:.2f}M THC'),
], C.CAP, title='Where all 300M THC come from')

history = C.timeline([
    ('Nov 2013', 'HempCoin created', 'Created as a community coin for the hemp and agriculture economy', C.G),
    ('Mar 2014', 'Fair launch', 'Launched on BitcoinTalk with zero premine, mined by its community', C.G),
    ('Before 2019', 'Proof of stake', 'Moved to a PIVX based proof of stake chain, same supply', C.B),
    ('May 2019', 'Komodo asset chain', 'Moved to its own Komodo asset chain, 100% proof of stake, old keys imported', C.B),
    ('Dec 2025', 'Snapshot block', 'Block 3,031,022 of the chain Komodo notarized; Komodo notarized THC until January 7, 2026', C.M),
    ('2026', 'Post quantum layer 1', 'Upgrade to its own layer 1 with post quantum vaults from block 0', C.Y),
])

FIG = 0


def figure(svg, caption, table_rows=None, table_head=None, wide=False):
    global FIG
    FIG += 1
    t = ''
    if table_rows:
        head = ''.join(f'<th>{h}</th>' for h in table_head)
        body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in table_rows)
        t = f'<details class="data"><summary>Show the numbers</summary><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></details>'
    return f'<figure class="fig{" wide" if wide else ""}"><div class="svgwrap">{svg}</div><figcaption><b>Figure {FIG}.</b> {caption}</figcaption>{t}</figure>'


def card(title, body, tag='', tagcls=''):
    tg = f'<span class="tag {tagcls}">{tag}</span>' if tag else ''
    return f'<div class="card">{tg}<h4>{title}</h4><p>{body}</p></div>'


supply_rows = [(f'Year {y}', f'{v/1e6:,.2f}M') for y, v in C.supply_curve(48) if y % 8 == 0]

HTML = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HempCoin THC Whitepaper · Post Quantum Layer 1 Since 2013</title>
<meta name="description" content="The HempCoin THC whitepaper: thirteen years of history, the upgrade to a post quantum layer 1, tokenomics, security, use cases and roadmap.">
<meta property="og:title" content="HempCoin THC Whitepaper">
<meta property="og:description" content="HempCoin since 2013, fair launched in 2014, upgraded to its own post quantum layer 1. 300M hard cap, no admin key, every Komodo holder carried over.">
<meta property="og:type" content="article">
<meta property="og:url" content="https://hempcoin.org/thc-whitepaper.html">
<link rel="canonical" href="https://hempcoin.org/thc-whitepaper.html">
<link rel="icon" type="image/png" href="data:image/png;base64,{FAV}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@600;700;800&family=Instrument+Serif:ital@0;1&family=DM+Sans:wght@400;500;700&display=swap" rel="stylesheet">
<style>
:root{{--dark:#060e07;--surface:#0c1e0e;--card:rgba(15,35,18,.85);--txt:#e2f0e4;--muted:#9cc5a3;--faint:#5d8a63;--g:#3daa4a;--g3:#6cc478;--b:#338ced;--y:#d28e05;--gold:#c9a84c;--m:#e24d8b;--line:rgba(61,170,74,.22);--line2:rgba(61,170,74,.42)}}
*{{box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{margin:0;background:var(--dark);color:var(--txt);font:17px/1.7 'DM Sans',system-ui,sans-serif;-webkit-font-smoothing:antialiased}}
a{{color:var(--g3);text-decoration:none;border-bottom:1px solid rgba(108,196,120,.35)}} a:hover{{border-color:var(--g3)}}
h1,h2,h3,h4{{font-family:Syne,sans-serif;line-height:1.15;margin:0}}
.serif{{font-family:'Instrument Serif',serif;font-weight:400}}
/* cover */
.cover{{position:relative;min-height:100vh;display:flex;align-items:center;overflow:hidden;border-bottom:1px solid var(--line);
  background:radial-gradient(1200px 700px at 78% 20%,rgba(61,170,74,.22),transparent 60%),radial-gradient(900px 600px at 10% 90%,rgba(51,140,237,.12),transparent 60%),var(--dark)}}
.cover:before{{content:"";position:absolute;inset:0;background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:56px 56px;mask-image:radial-gradient(ellipse at 70% 30%,#000 10%,transparent 70%);opacity:.5}}
.cover .in{{position:relative;max-width:1180px;margin:0 auto;padding:80px 32px;display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,.7fr);gap:56px;align-items:center}}
.kicker{{font:700 13px/1 Syne,sans-serif;letter-spacing:.22em;color:var(--g3);text-transform:uppercase}}
.cover h1{{font-size:clamp(46px,7vw,92px);font-weight:800;letter-spacing:-.02em;margin:22px 0 10px}}
.cover h1 em{{font-family:'Instrument Serif',serif;font-style:italic;font-weight:400;color:var(--g3)}}
.cover .lead{{font-size:21px;color:#cfe6d3;max-width:620px}}
.cover .meta{{margin-top:30px;color:var(--muted);font-size:14px;letter-spacing:.04em}}
.coin{{width:min(330px,100%);justify-self:center;filter:drop-shadow(0 30px 80px rgba(61,170,74,.45));animation:float 7s ease-in-out infinite}}
@keyframes float{{50%{{transform:translateY(-14px) rotate(-3deg)}}}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);border-radius:18px;overflow:hidden;margin-top:44px}}
.stat{{background:rgba(10,24,12,.92);padding:20px 18px}}
.stat b{{display:block;font:800 25px/1.15 Syne,sans-serif;color:#fff;white-space:nowrap}}
.stat span{{font-size:13px;line-height:1.35;color:var(--muted);display:block;margin-top:6px}}
/* layout */
.wrap{{max-width:1180px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:230px 1fr;gap:56px}}
nav.toc{{position:sticky;top:24px;align-self:start;padding-top:72px;font-size:14px}}
nav.toc b{{font:700 12px Syne,sans-serif;letter-spacing:.18em;color:var(--faint);display:block;margin-bottom:10px}}
nav.toc a{{display:block;border:0;color:var(--muted);padding:5px 0 5px 12px;border-left:2px solid transparent}}
nav.toc a:hover,nav.toc a.on{{color:#fff;border-left-color:var(--g)}}
main{{min-width:0;padding-bottom:80px}}
section{{padding:72px 0 8px;border-bottom:1px solid var(--line)}}
.num{{font:800 15px Syne,sans-serif;color:var(--g);letter-spacing:.16em}}
section h2{{font-size:clamp(32px,4vw,48px);font-weight:800;letter-spacing:-.01em;margin:10px 0 18px}}
section h2 em{{font-family:'Instrument Serif',serif;font-style:italic;font-weight:400;color:var(--g3)}}
section h3{{font-size:22px;margin:34px 0 10px}}
p{{margin:0 0 16px}}
.big{{font-size:21px;color:#d9ecdc}}
.pull{{font-family:'Instrument Serif',serif;font-size:32px;line-height:1.25;color:#fff;border-left:3px solid var(--g);padding:6px 0 6px 26px;margin:34px 0}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:18px}} .grid3{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px 22px 8px;position:relative;transition:border-color .2s,transform .2s}}
.card:hover{{border-color:var(--line2);transform:translateY(-2px)}}
.card h4{{font-size:17px;margin:0 0 8px;color:#fff}} .card p{{font-size:15px;color:#c3dcc7}}
.tag{{display:inline-block;font:700 10.5px/1 Syne,sans-serif;letter-spacing:.14em;text-transform:uppercase;padding:6px 9px;border-radius:99px;margin-bottom:12px;background:rgba(61,170,74,.16);color:var(--g3);border:1px solid var(--line2)}}
.tag.plan{{background:rgba(51,140,237,.12);color:#8fc1f5;border-color:rgba(51,140,237,.4)}} .tag.explore{{background:rgba(210,142,5,.12);color:#f0c46a;border-color:rgba(210,142,5,.45)}}
table{{width:100%;border-collapse:collapse;font-size:15px;margin:10px 0 22px}}
th{{text-align:left;font:700 12px Syne,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);padding:10px 12px;border-bottom:1px solid var(--line2)}}
td{{padding:11px 12px;border-bottom:1px solid var(--line);vertical-align:top}} td:first-child{{color:#fff;font-weight:500}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.9em;color:#bfe7c5;word-break:break-all}}
.fig{{margin:30px 0 34px;background:linear-gradient(180deg,rgba(12,30,14,.9),rgba(8,20,10,.9));border:1px solid var(--line);border-radius:20px;padding:28px 26px 18px}}
.svgwrap svg{{width:100%;height:auto;display:block;overflow:visible}}
figcaption{{font-size:14px;color:var(--muted);margin-top:16px}} figcaption b{{color:#fff}}
details.data{{margin-top:8px}} details.data summary{{cursor:pointer;color:var(--g3);font-size:13.5px}} details.data table{{font-size:13.5px}}
.callout{{border:1px solid rgba(210,142,5,.45);background:rgba(210,142,5,.07);border-radius:16px;padding:20px 24px;margin:26px 0;font-size:15.5px}}
.callout b{{color:#f0c46a}}
.never{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:24px 0}}
.never div{{border:1px solid var(--line2);border-radius:14px;padding:16px 12px;text-align:center;background:rgba(61,170,74,.06)}}
.never b{{display:block;font:800 26px Syne,sans-serif;color:var(--g3)}} .never span{{font-size:13px;color:var(--muted)}}
.cap{{text-align:center;font-family:'Instrument Serif',serif;font-style:italic;font-size:34px;color:#fff;padding:30px 0 10px}}
.road{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:26px 0 40px;counter-reset:st}}
.stage{{border:1.5px dashed rgba(61,170,74,.55);border-radius:16px;padding:18px 16px 8px;background:rgba(61,170,74,.05);position:relative}}
.stage.done{{border-style:solid;border-color:var(--g);background:rgba(61,170,74,.14)}} .stage.b{{border-color:rgba(51,140,237,.6);background:rgba(51,140,237,.06)}} .stage.y{{border-color:rgba(210,142,5,.6);background:rgba(210,142,5,.06)}}
.stage small{{font:700 11px Syne,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}}
.stage h4{{font-size:20px;margin:6px 0 12px;color:#fff}} .stage ul{{list-style:none;padding:0;margin:0}} .stage li{{font-size:14px;padding:0 0 10px 20px;position:relative;color:#d3e8d6;line-height:1.4}}
.stage li:before{{content:"○";position:absolute;left:0;color:var(--muted)}} .stage.done li:before{{content:"✓";color:var(--g3);font-weight:700}}
.tip{{cursor:help}}
#tt{{position:fixed;pointer-events:none;z-index:50;max-width:320px;background:#0a170c;border:1px solid var(--line2);color:var(--txt);font-size:13.5px;line-height:1.45;padding:10px 12px;border-radius:10px;box-shadow:0 12px 40px rgba(0,0,0,.5);opacity:0;transition:opacity .12s}}
footer{{text-align:center;color:var(--faint);font-size:13.5px;padding:50px 20px 70px}}
.refs li{{margin-bottom:8px;font-size:15px}}
@media (max-width:980px){{.road{{grid-template-columns:1fr 1fr}} .wrap{{grid-template-columns:minmax(0,1fr)}} nav.toc{{display:none}} .cover .in{{grid-template-columns:minmax(0,1fr)}} .coin{{width:150px;order:-1}} .cover{{min-height:auto}} .stats{{grid-template-columns:repeat(2,1fr)}} .grid3{{grid-template-columns:1fr 1fr}} .never{{grid-template-columns:repeat(2,1fr)}}}}
@media (max-width:640px){{.road{{grid-template-columns:1fr}} .stat b{{font-size:21px}} .cover h1{{font-size:clamp(30px,10.5vw,44px)}} body{{font-size:16px}} .grid2,.grid3{{grid-template-columns:1fr}} .fig{{padding:18px 12px 12px}} .pull{{font-size:25px}} .wrap,.cover .in{{padding-left:18px;padding-right:18px}}}}
@media print{{h2,h3,.sec-num,.kicker{{break-after:avoid;page-break-after:avoid}} .road,.stage,.fig,.card,table,tr,.note{{break-inside:avoid;page-break-inside:avoid}} section{{break-before:auto}} *{{-webkit-print-color-adjust:exact;print-color-adjust:exact}} nav.toc,#tt{{display:none}} .wrap{{grid-template-columns:1fr}} .cover{{min-height:auto;page-break-after:always}} .coin{{animation:none}} section{{page-break-inside:auto}} .fig,.card,table{{break-inside:avoid}} details.data{{display:none}}}}
</style>
</head>
<body>
<div id="tt"></div>
<header class="cover"><div class="in">
 <div>
  <div class="kicker">Whitepaper · Version 3.1 · December 2026</div>
  <h1>HempCoin <em>THC</em></h1>
  <p class="lead">HempCoin since 2013, fair launched in 2014, and now upgraded to its own post quantum layer 1. Every holder carried over. No premine, no admin key, and a supply cap no one can raise.</p>
  <div class="stats">
   <div class="stat"><b>2014</b><span>Fair launch, zero premine</span></div>
   <div class="stat"><b>690,127</b><span>Addresses carried over</span></div>
   <div class="stat"><b>300M</b><span>Hard cap, fixed in consensus</span></div>
   <div class="stat"><b>Block 0</b><span>Post quantum vaults live</span></div>
  </div>
  <div class="meta">hempcoin.org · Ticker THC · Built on Bitcoin Core 30 and Qtum 30.3</div>
 </div>
 <img class="coin" alt="HempCoin logo" src="data:image/png;base64,{LOGO}">
</div></header>

<div class="wrap">
<nav class="toc"><b>CONTENTS</b>
 <a href="#summary">Summary</a><a href="#story">Thirteen years</a><a href="#why">Why upgrade now</a><a href="#arch">Architecture</a>
 <a href="#quantum">Post quantum security</a><a href="#defense">Defense in depth</a><a href="#tokenomics">Tokenomics</a>
 <a href="#genesis">Carried over genesis</a><a href="#usecases">Use cases</a><a href="#hemptrac">HempTRAC</a><a href="#connect">Connections</a>
 <a href="#governance">Governance</a><a href="#roadmap">Roadmap</a><a href="#founder">Founder</a><a href="#risks">Risks</a><a href="#refs">References</a>
</nav>
<main>

<section id="summary"><div class="num">01</div><h2>Summary</h2>
<p class="big">HempCoin (THC) has lived through three blockchains, two market cycles and thirteen years. In 2026 it upgrades to its own layer 1, built on the most reviewed code in crypto, and becomes one of the few chains where coins can be protected by NIST standard post quantum signatures from the first block.</p>
<div class="grid2">
 {card('Its own chain', 'THC runs its own proof of stake layer 1 with smart contracts, based on Bitcoin Core 30 and Qtum 30.3. It is not a token on someone else\'s network.')}
 {card('Every Komodo holder carried over', 'Balances at block 3,031,022 of the Komodo era chain, a block Komodo itself notarized, are paid to all 690,127 addresses in 229 opening blocks that every node enforces. Old Komodo era keys open the same coins.')}
 {card('Post quantum from block 0', 'Vault addresses use NIST FIPS 204 and FIPS 205 signatures. Vault coins stake, sign blocks, and can be shared, inherited or swapped across chains.')}
 {card('Rules nobody can bend', 'No admin key, no premine, no treasury, no presale. The 300M cap and the quantum migration dates are consensus rules with no switch behind them.')}
</div>
<div class="pull">Bitcoin is still debating its quantum plan. THC ships one, tested, at launch.</div>
</section>

<section id="story"><div class="num">02</div><h2>Thirteen years, <em>three chains</em></h2>
<p>HempCoin began as a community coin for the hemp and agriculture economy. It was created in November 2013 and fair launched on BitcoinTalk in March 2014 with no premine: every coin was mined or staked by its community. It has since moved twice to stronger technology, each time carrying its holders and its supply forward.</p>
{figure(history, 'HempCoin from creation to the post quantum upgrade. Hover a point for detail.')}
<p>Each move kept faith with holders. The move to a PIVX based proof of stake chain kept the same supply. The 2019 move to a Komodo asset chain let holders import their old keys. The 2026 upgrade does the same again: the final Komodo block is the snapshot, and Komodo era keys work on the new chain with the coins already in place.</p>
<div class="grid3">
 {card('Fair launch', 'No ICO, no premine and no outside funding at launch. The kind of start exchanges and regulators read as a commodity style coin, like Bitcoin and Dogecoin.')}
 {card('Survived the cycles', 'THC outlasted the 2014, 2018 and 2022 downturns that ended most coins of its generation, with its community and its ticker intact.')}
 {card('A real holder base', '690,127 addresses held THC at the snapshot block. History like that cannot be manufactured.')}
</div>
</section>

<section id="why"><div class="num">03</div><h2>Why upgrade <em>now</em></h2>
<p>Almost every blockchain today protects coins with elliptic curve signatures. A large enough quantum computer could forge them and take the coins of any address whose public key has been seen. Nobody knows when such a machine will exist, but the industry now treats the risk as real: Bitcoin merged its first quantum resistant address proposal, BIP 360, into its proposal repository in February 2026, and one of its authors estimates a full migration would take about seven years. Ethereum has set 2029 as its target for full post quantum protection.<sup><a href="#refs">1,2,3</a></sup></p>
<p>Large chains move slowly because they must reach agreement among millions of users. THC can move now. Its upgrade was also necessary for a plainer reason: Komodo's notaries recorded the THC chain for the last time on January 7, 2026. The upgrade turns that ending into a fresh start on stronger ground.</p>
<div class="callout"><b>Two kinds of math, on purpose.</b> In December 2026 new research described a theoretical quantum attack on the structured lattices behind FIPS 204. Its authors and outside cryptographers state that it is not practical against the standard parameters.<sup><a href="#refs">4</a></sup> THC still offers a second vault type, thc1r, whose security rests on SHA256 alone. Holders choose; the chain supports both.</div>
</section>

<section id="arch"><div class="num">04</div><h2>Architecture</h2>
<p>THC stands on decades of public engineering. Bitcoin Core provides the transaction model, networking, wallet and RPC that exchanges already run. Qtum adds proof of stake and an Ethereum compatible contract engine. THC adds its own rules on top, each covered by automated tests.</p>
{figure(C.stack_diagram(), 'The THC software stack, from Bitcoin Core at the base to the apps people use.')}
<table><thead><tr><th>Parameter</th><th>Value</th></tr></thead><tbody>
<tr><td>Consensus</td><td>Proof of stake, open to any holder; vault coins stake with post quantum block signatures</td></tr>
<tr><td>Block time</td><td>32 seconds (about 2,700 blocks a day)</td></tr>
<tr><td>Smart contracts</td><td>Ethereum compatible virtual machine, Solidity, plus a FIPS 204 signature verifier at address 0x87</td></tr>
<tr><td>Addresses</td><td>Legacy addresses start with T; vaults start with thc1z, thc1r, thc1y or thc19</td></tr>
<tr><td>Supply cap</td><td>300,000,000 THC, 8 decimals</td></tr>
<tr><td>Network</td><td>P2P port 36777, RPC port 36778, SLIP44 coin type 113</td></tr>
<tr><td>Code base</td><td>Bitcoin Core 30 and Qtum 30.3, open source</td></tr>
</tbody></table>
</section>

<section id="quantum"><div class="num">05</div><h2>Post quantum <em>security</em></h2>
<p class="big">A vault is an address whose coins can only move with a post quantum signature. Every node enforces it from block 0, with no activation switch.</p>
<table><thead><tr><th>Vault</th><th>Signature</th><th>What it is for</th></tr></thead><tbody>
<tr><td><span class="mono">thc1z</span> vault</td><td>FIPS 204 (ML DSA 44), lattice based</td><td>Everyday holding, payments and staking. The wallet makes these by default.</td></tr>
<tr><td><span class="mono">thc1r</span> hash vault</td><td>FIPS 205 (SLH DSA), SHA256 only</td><td>Long term storage on the most conservative assumption in cryptography. The wallet makes them from the same 24 words as its other vaults.</td></tr>
<tr><td><span class="mono">thc1y</span> script vault</td><td>Post quantum checks only</td><td>Guarded savings, multisig for teams and exchanges, inheritance, and atomic swap locks that work with Bitcoin and Ethereum.</td></tr>
<tr><td><span class="mono">thc19</span> cold staking vault</td><td>Two FIPS 204 keys</td><td>The staking server can only restake; it can never send coins or keep rewards. The spend key stays offline.</td></tr>
</tbody></table>
{figure(sig_chart, 'Post quantum security costs bytes: what one spend carries. THC prices this honestly in fees and sizes its blocks for it.')}
<h3>Staking that a quantum computer cannot hijack</h3>
<p>On most proof of stake chains, a broken elliptic curve key would let an attacker stake with someone else\'s coins and steer the chain. On THC, vault coins stake with post quantum keys and sign each block with a FIPS 204 signature carrying its own context, so a transaction signature can never be replayed as a block signature. The more coins move into vaults, the less a quantum attacker can do even to consensus itself.</p>
<h3>A migration path with dates, not debates</h3>
{figure(C.quantum_timeline(), 'From launch to the freeze. Carried over coins move only into vaults; Phase A ends new single key addresses; the canary or the backstop freezes what is left.')}
<p>The canary deserves a word. Block 729 holds a coin locked by a public key that nobody holds the private key for; the key is derived from a published phrase so anyone can check that no one chose it. A valid signature for it can only come from breaking elliptic curve cryptography. Anyone can add to its bounty, and the bounty can only be taken by whoever spends the canary. The moment it moves, every old style coin freezes from the next block, while vault coins carry on.</p>
<p>A word of honesty: the canary catches a break that is used in the open. Someone who breaks elliptic curve keys in secret could leave it alone. The real protection is moving into vaults early, which is why the wallet does it by default and Phase A pushes everyone else.</p>
</section>

<section id="defense"><div class="num">06</div><h2>Defense <em>in depth</em></h2>
<p>A small chain must assume it will be attacked. THC stacks independent protections so that no single failure is enough.</p>
{figure(C.defense_diagram(), 'Six layers of protection, from the first block to the post quantum freeze.')}
<h3>Tested like it matters</h3>
<p>Every rule in this paper has an automated test that tries to break it. Every post quantum signature the node produced was also recomputed by independent reference code and matched byte for byte. On top of the counted checks below, 3,800 randomly corrupted vault spends and blocks were all refused, and nodes stayed healthy.</p>
{figure(tests_chart, f'{sum(v for _, v in SUITES)} automated checks in 41 test files, all passing on the build 22 code, plus functional tests for messaging, guarded vaults and their recovery. Qtum\'s own staking and segwit tests also pass.')}
<div class="callout"><b>Not yet independently audited.</b> The code has been through two internal review rounds that found and fixed real issues. An outside security firm will review it before mainnet, and the report will be published.</div>
</section>

<section id="tokenomics"><div class="num">07</div><h2>Tokenomics</h2>
<div class="cap">“No vote, key or person can ever raise the 300M cap.”</div>
<div class="never"><div><b>0</b><span>Premine at the 2014 launch</span></div><div><b>0</b><span>Presale or ICO</span></div><div><b>0</b><span>Venture funding</span></div><div><b>0</b><span>Treasury or team pool</span></div><div><b>0</b><span>Admin keys</span></div></div>
{figure(launch_seg, 'Where every possible THC comes from. About 91.4% exists at launch, held by the community; the rest arrives as block rewards over decades.',
        [(r'Komodo balances', '201.79M'), ('Pool split to holders', '71.55M'), ('Rewards over decades', f'{(limit-C.LAUNCH_SUPPLY)/1e6:.2f}M'), ('Never issued', f'{(C.CAP-limit)/1e6:.2f}M'), ('Cap', '300.00M')], ['Part', 'THC'])}
<h3>Rewards with a little luck in them</h3>
<p>Stakers earn 0.9 THC per block. Some blocks pay more, drawn from the hash of the block 100 blocks earlier plus the height, so no one can choose them. Every reward halves every 8 years.</p>
<table><thead><tr><th>Block</th><th>How often</th><th>Pays</th></tr></thead><tbody>
<tr><td>Normal</td><td>Most blocks</td><td>0.9 THC</td></tr>
<tr><td>Lucky</td><td>1 in 200</td><td>3x the normal reward</td></tr>
<tr><td>Wildcard</td><td>1 in 2,700, about once a day</td><td>1,000 THC extra</td></tr>
<tr><td>Mega</td><td>1 in 27,000, about every 10 days</td><td>9,000 THC extra</td></tr>
</tbody></table>
{figure(issuance_chart, f'New supply in each of the first 8 years: about {year1/1e6:.2f}M THC, roughly {year1/C.LAUNCH_SUPPLY*100:.2f}% of supply, then half that in each later 8 year era.')}
{figure(C.supply_line(), f'Total supply over 48 years. It reaches about {s8/1e6:.1f}M after 8 years and levels off near {limit/1e6:.1f}M, always under the 300M cap.', supply_rows, ['Year', 'Supply'])}
</section>

<section id="genesis"><div class="num">08</div><h2>The carried over <em>genesis</em></h2>
<p>No claim portal, no swap form, no third party. The new chain starts with every Komodo era balance already in place, and every node checks it.</p>
{figure(C.genesis_flow(), 'How the opening supply is built and how anyone can prove it.')}
<table><thead><tr><th>Item</th><th>Value</th></tr></thead><tbody>
<tr><td>Snapshot block</td><td>Komodo era block 3,031,022, notarized by Komodo (KMD transaction c7e2ef4a…051b)</td></tr>
<tr><td>Paid at launch</td><td>273,345,514.07657541 THC to 690,127 addresses</td></tr>
<tr><td>Pool split</td><td>About 71.55M THC from the old Bittrex exchange wallet and other reserve wallets, split across every holder in proportion, about 1.355x each</td></tr>
<tr><td>Rewards contract locks</td><td>All 7 returned to their owners</td></tr>
<tr><td>Snapshot file SHA256</td><td class="mono">b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a</td></tr>
<tr><td>Genesis hash</td><td class="mono">0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999</td></tr>
</tbody></table>
<p>Most of the pool comes from one place. Bittrex listed THC in March 2014 and was its home market for years, one of the most trusted US exchanges of its day. Its THC wallet held a large share of all coins, and after Bittrex wound down those coins sat untouched. Rather than leave them idle, the upgrade returns them, along with the other reserve wallets, to every holder in proportion. That is why each holder starts the new chain with about 1.357x their Komodo era balance, and why no one, the founder included, receives any special allocation.</p>
<p>Holders open their coins with their Komodo era private key, which starts with U. The wallet then moves carried over coins into a post quantum vault with one button; the chain itself only lets them move into vaults, so every carried over coin becomes protected on its first move.</p>
</section>

<section id="usecases"><div class="num">09</div><h2>What THC <em>does</em></h2>
<p>A chain is worth what people can build and do on it. THC combines money, smart contracts and post quantum custody on one network, with a focus on the hemp and agriculture economy that gave it its name.</p>
<div class="grid3">
 {card('Payments and savings', 'Fast, final payments every 32 seconds, with change kept in post quantum vaults by default. Payments too large for one transaction go out in parts by themselves, and holders can pick which coins pay.', 'At launch')}
 {card('Staking', 'Any holder can stake, from a normal wallet, a vault, or a cold staking vault with the spend key offline.', 'At launch')}
 {card('Smart contracts and tokens', 'Solidity contracts and tokens on an Ethereum compatible engine, with a built in post quantum signature verifier. Vault coins call contracts directly, so contracts keep working after old style coins freeze.', 'At launch')}
 {card('Team and exchange custody', 'Post quantum multisig up to 15 keys, watch only wallets and offline PSBT signing.', 'Built')}
 {card('Inheritance', 'A vault the owner controls, which passes to an heir if the coins sit unmoved for a set time.', 'Built')}
 {card('Cross chain swaps', 'Hash time locked vaults compatible with Bitcoin and Ethereum atomic swaps.', 'Built')}
 {card('OG badges', 'Free Genesis Holder, Old Guard and Day One badges that can never be sold or moved.', 'Built')}
 {card('AI agent access', 'A server that lets AI assistants read the THC chain. Sending stays off unless the user allows it.', 'Built')}
 {card('Quantum Canary bounty', 'A public prize locked to a key nobody holds. Anyone can add to it. If someone ever claims it, the world learns elliptic curve keys have fallen, and THC freezes old style coins at once.', 'At launch')}
 {card('Encrypted messaging', 'Messages between wallets, encrypted with ML KEM (NIST FIPS 203) so they stay private after quantum computers arrive. Notes on payments, invoices and HempTRAC chat.', 'Built')}
 {card('THC names', 'Pay tim.thc instead of a long address. Names are paid by the year; every fee stays locked in the names contract forever, and the wallet warns when a name is brand new. No admin key: prices change only by a holder vote.', 'Built')}
 {card('Sign in with THC', 'Website login with a post quantum signature from your wallet. No password to steal.', 'Built')}
 {card('Document notary', 'Stamp the fingerprint of any file on THC as proof it existed and has not changed. Check any file against its stamp in the wallet.', 'Built')}
 {card('Payment links and QR', 'Request links and QR codes for shops, farms and dispensaries, with an amount, a note and a receipt.', 'Built')}
 {card('Guarded vaults', 'Savings that need a second approval to move, and guardians who can recover them if a wallet is lost. Approvals arrive as encrypted messages, and the owner\'s 24 words bring the vault back on a new computer.', 'Built')}
 {card('Scam shield', 'Every send is checked for lookalike addresses, first time payees, very large sends and a daily limit before it goes out.', 'Built')}
 {card('AI agent payments', 'Let an AI assistant pay small amounts in THC, only within limits the owner sets.', 'Built')}
 {card('Provable randomness', 'A public random feed from the lucky block draw, for fair games, drops and contests.', 'Planned', 'plan')}
 {card('Proof of reserves', 'A tool for exchanges and custodians to prove they hold the THC they owe customers.', 'Planned', 'plan')}
 {card('HempTRAC records', 'Seed to sale compliance records for growers, fingerprinted on chain. See the next section.', 'Planned', 'plan')}
 {card('Tokenized agriculture', 'Records for land, harvests and seed genetics, with royalties paid to breeders by contract.', 'Planned', 'plan')}
 {card('Open research', 'A collaborative research platform for hemp and agriculture science, funded by partners and sponsors, never by a protocol treasury.', 'Exploring', 'explore')}
 {card('Carbon and sustainability', 'Transparent records for verified carbon and sustainability credits issued by recognized bodies.', 'Exploring', 'explore')}
</div>
</section>

<section id="hemptrac"><div class="num">10</div><h2>HempTRAC: <em>seed to sale</em></h2>
<p>Hemp growers must keep detailed records for regulators: where plants came from, how many are growing, what was destroyed, what was harvested and how it tested. Today those records live in spreadsheets and private databases that can be edited after the fact. HempTRAC gives every record a permanent, time stamped fingerprint on the THC chain.</p>
{figure(C.hemptrac_flow(), 'Each stage of a crop leaves a fingerprint on chain. The records stay private; the fingerprints prove they were never changed.')}
<div class="grid2">
 {card('What gets recorded', 'Farm name and GPS location, seed or clone source and genetics, active plant counts, destruction of plants that miss guidelines, harvest date and yield, and lab test results for the final product.')}
 {card('Why on chain', 'A regulator, buyer or lab can check any record against its fingerprint without trusting the grower\'s software vendor. Data integrity without a middleman.')}
 {card('Privacy by design', 'Only fingerprints go on chain. The farm\'s data stays with the farm and is shared only with whom it chooses.')}
 {card('Status', 'The platform design is complete. Grower pilots follow mainnet, connecting to existing cultivation management systems through their APIs.', 'Planned', 'plan')}
</div>
</section>

<section id="connect"><div class="num">11</div><h2>Built to <em>connect</em></h2>
<p>A coin is only useful where people can reach it. THC speaks the protocols that exchanges, wallets and developers already use.</p>
{figure(C.hub_diagram(), 'Where THC connects today and next. Solid lines are built; dashed lines are planned.')}
<div class="grid2">
 {card('For exchanges', 'Standard Bitcoin Core RPC and PSBT. Exchanges run a watch only wallet with vault deposit addresses and sign withdrawals offline. A full integration guide is available.')}
 {card('For trackers', 'Public supply endpoints for CoinMarketCap and CoinGecko, and an open explorer showing vault totals, the canary state and the migration countdown.')}
</div>
</section>

<section id="governance"><div class="num">12</div><h2>Governance</h2>
<p>THC separates what must never change from what may need tuning.</p>
<div class="grid2">
 {card('Fixed forever', 'The 300M cap, the reward schedule, the post quantum rules and the migration dates. No vote, key or person can change them.')}
 {card('THC name prices: a holder vote', 'Holders lock THC in the names contract to vote. Each price moves at most 2x per vote and at most once every 180 days, votes last 30 days, enough THC must take part, and years already paid never change. Locked THC comes back after the vote.', 'Built')}
 {card('Proposed: a network settings vote', 'Technical settings within hard limits, at most a 2x change per vote, a majority of all stake, notice plus two weeks of voting plus a two week delay, ending after 4 years. Waiting on community feedback before anything is final.', 'Proposed', 'explore')}
</div>
</section>

<section id="roadmap"><div class="num">13</div><h2>Roadmap</h2>
<p>The order matters more than the dates: prove it, then launch it, then connect it.</p>
<div class="road">
 <div class="stage done"><small>December 2026</small><h4>Built</h4><ul><li>Quantum upgrade</li><li>Vault wallet</li><li>Script and cold vaults</li><li>Messaging and guarded vaults</li><li>Scam shield, payment links, sign in, notary</li><li>THC names</li><li>Contract calls from vaults</li><li>Every wallet vault back from 24 words</li><li>Explorer and kits</li></ul></div>
 <div class="stage"><small>Now</small><h4>Prove it</h4><ul><li>Public testnet, live December 11</li><li>Outside security audit</li><li>Hedged signing</li><li>Reproducible builds</li><li>Bug bounty, live since December 18</li></ul></div>
 <div class="stage b"><small>Mainnet</small><h4>Upgrade</h4><ul><li>Genesis from the snapshot</li><li>Seed nodes</li><li>Early stakers</li><li>Quantum Canary bounty page</li><li>Tracker updates</li></ul></div>
 <div class="stage b"><small>After launch</small><h4>Connect</h4><ul><li>THC phone wallet</li><li>Wrapped THC on Base and Solana</li><li>THC in MetaMask (Snap)</li><li>Exchange listings</li></ul></div>
 <div class="stage y"><small>Ongoing</small><h4>Build out</h4><ul><li>Randomness feed</li><li>Proof of reserves</li><li>HempTRAC pilots</li><li>Ledger app</li><li>Gift links and jackpot cards</li><li>Home staking box</li></ul></div>
</div>
</section>

<section id="founder"><div class="num">14</div><h2>The <em>founder</em></h2>
<p>Tim Renzetti created HempCoin in 2013. His background is in technology and government contracting, including IT management for NASA facilities in Huntsville and years of work with Department of Defense contractors. He has kept THC running through every chain move, and leads the 2026 upgrade.</p>
<p>THC remains a community coin. The founder holds no special keys: no admin key exists, the founders reward wallet from the Komodo era is split to all holders with everyone else\'s pool coins, and the rules above bind him like everyone else.</p>
</section>

<section id="risks"><div class="num">15</div><h2>Risks and <em>disclosures</em></h2>
<p>Serious readers deserve plain risks.</p>
<ul>
<li><b>New cryptography.</b> Post quantum signatures are newer than elliptic curve signatures. FIPS 204 and FIPS 205 are NIST standards, but research continues, which is why THC offers both.</li>
<li><b>Not yet audited.</b> The upgrade has passed internal reviews and extensive automated testing. The public testnet, Seedling, went live on December 11, 2026. An independent audit comes before mainnet.</li>
<li><b>Young network.</b> A new proof of stake network is most exposed in its early months. The protections in section 06 are designed for that period.</li>
<li><b>Bigger transactions.</b> Post quantum signatures are larger, so vault spends cost more in fees than old style spends.</li>
<li><b>Old style coins.</b> Coins left on old style addresses stay exposed to a future quantum attacker until they move into vaults or freeze.</li>
<li><b>Regulation.</b> Laws on digital assets and on hemp differ by country and change over time. Planned services will launch only where they are allowed.</li>
<li><b>Plans can change.</b> Items marked planned or exploring describe intent, not commitments. Built items are tested but not yet running on mainnet.</li>
</ul>
<div class="callout"><b>Not an offer or advice.</b> This paper describes technology. It is not an offer to sell anything, not investment, legal or tax advice, and makes no promise about the value of THC.</div>
</section>

<section id="refs"><div class="num">16</div><h2>References</h2>
<ol class="refs">
<li>Bitcoin Magazine, BIP 360 merged into the Bitcoin Improvement Proposals repository: <a href="https://bitcoinmagazine.com/news/bitcoin-advances-toward-quantum-resistance">bitcoinmagazine.com</a></li>
<li>Cointelegraph Magazine, BIP 360 co author on a seven year migration: <a href="https://magazine.cointelegraph.com/?p=57600">cointelegraph.com</a></li>
<li>Ethereum Foundation blog, protocol priorities and the December 2029 target: <a href="https://blog.ethereum.org/2026/09/07/protocol-priorities">blog.ethereum.org</a></li>
<li>The Block, lattice cryptography research and its practical limits, December 2026: <a href="https://www.theblock.co/news/ecosystems/2026-12-01-a-complete-nothingburger-anthropic-releases-lattice-cryptography-research-says-findings-pose-no-practical-threat-today-448218">theblock.co</a></li>
<li>NIST FIPS 204, Module Lattice Based Digital Signature Standard: <a href="https://csrc.nist.gov/pubs/fips/204/final">csrc.nist.gov</a></li>
<li>NIST FIPS 205, Stateless Hash Based Digital Signature Standard: <a href="https://csrc.nist.gov/pubs/fips/205/final">csrc.nist.gov</a></li>
<li>HempCoin launch thread, March 2014: <a href="https://bitcointalk.org/index.php?topic=506320.0">bitcointalk.org</a></li>
<li>Bitcoin Core: <a href="https://bitcoincore.org">bitcoincore.org</a> · Qtum: <a href="https://qtum.org">qtum.org</a></li>
</ol>
</section>
</main></div>
<footer><img src="data:image/png;base64,{LOGO}" width="54" height="54" alt=""><br>HempCoin THC Whitepaper · Version 3.1 · December 2026 · <a href="https://hempcoin.org">hempcoin.org</a><br>Only download THC software from hempcoin.org. Nobody from HempCoin will ever ask for your keys or seed words.</footer>
<script>
(function(){{
 var tt=document.getElementById('tt');
 document.addEventListener('mousemove',function(e){{
  var g=e.target.closest&&e.target.closest('.tip');
  if(!g){{tt.style.opacity=0;return;}}
  tt.textContent=g.getAttribute('data-tip'); tt.style.opacity=1;
  var x=e.clientX+16,y=e.clientY+16; if(x+330>innerWidth)x=e.clientX-336; if(y+90>innerHeight)y=e.clientY-90;
  tt.style.left=x+'px'; tt.style.top=y+'px';
 }});
 var links=[].slice.call(document.querySelectorAll('nav.toc a')), secs=links.map(function(a){{return document.querySelector(a.getAttribute('href'))}});
 addEventListener('scroll',function(){{var i=0;secs.forEach(function(s,k){{if(s&&s.getBoundingClientRect().top<160)i=k}});links.forEach(function(a,k){{a.classList.toggle('on',k===i)}})}},{{passive:true}});
}})();
</script>
</body></html>'''

open(os.path.join(HERE, 'thc-whitepaper.html'), 'w').write(HTML)
print('ok', len(HTML), 'bytes; first 8 years', round(year1), 'limit', round(limit), 'after 8y', round(s8))
