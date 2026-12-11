"""THC on Base pages for hempcoin.org: official addresses, how to buy, the bridge, and live reserves.

Everything reads web/official.json, so the official address is written in exactly one place.
Called from make_site.py with its page() and hero() helpers.
"""
import html, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'official.json')))
LIVE = bool(CFG['launched'] and CFG['token'] and CFG['bridge_vault'])
TOKEN = CFG['token']
VAULT = CFG['bridge_vault']

CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\' \'unsafe-inline\'; '
       'style-src \'self\' \'unsafe-inline\' https://fonts.googleapis.com; font-src \'self\' https://fonts.gstatic.com data:; '
       'img-src \'self\' data:; connect-src \'self\' ' + CFG['base_rpc'].split('/')[0] + '//' + CFG['base_rpc'].split('/')[2] + ' '
       + CFG['explorer_api'].split('/')[0] + '//' + CFG['explorer_api'].split('/')[2] + '; base-uri \'self\'; form-action \'self\'">')
STYLE = '''<style>
.bx{max-width:980px;margin:0 auto;padding:3.5rem 6vw}
.bx h2{margin-top:2.2rem;font-family:Syne,sans-serif;font-size:clamp(1.5rem,3vw,2.1rem);margin:0 0 1rem}
.bx p,.bx li{color:#a8ddb0;line-height:1.75}
.bx a:not(.btn-p):not(.btn-o){color:#7fe08b;text-decoration:underline;text-underline-offset:3px}
.bx h3{font-family:Syne,sans-serif;font-size:1.15rem;color:#e2f0e4;margin:1.8rem 0 .7rem}
.bx ul{padding-left:1.3rem}
.card2{border:1px solid rgba(108,196,120,.25);border-radius:16px;padding:1.4rem 1.5rem;background:rgba(15,46,20,.5);margin:1rem 0}
.addr{font-family:ui-monospace,Menlo,monospace;font-size:clamp(.95rem,2.4vw,1.35rem);color:#7fe08b;word-break:break-all;margin:.4rem 0 1rem}
.warn{border:1px solid rgba(226,77,139,.55);background:rgba(90,20,45,.35);border-radius:16px;padding:1.2rem 1.4rem;margin:1rem 0;color:#ffd0e2}
.warn b{color:#ff9cc3}
.ok{border-color:rgba(108,196,120,.6)}
.steps{counter-reset:s;list-style:none;padding:0}
.steps li{counter-increment:s;position:relative;padding:0 0 1rem 2.6rem}
.steps li:before{content:counter(s);position:absolute;left:0;top:0;width:1.8rem;height:1.8rem;border-radius:50%;background:#3daa4a;color:#071a0a;font-weight:800;display:flex;align-items:center;justify-content:center;font-family:Syne,sans-serif}
.kv{display:grid;grid-template-columns:180px 1fr;gap:.4rem 1rem;color:#cfe8d3}.kv div:nth-child(odd){color:#6cc478}
@media(max-width:640px){.kv{grid-template-columns:1fr}}
.inp{width:100%;padding:.8rem 1rem;border-radius:10px;border:1px solid rgba(108,196,120,.35);background:#0b1f0e;color:#e2f0e4;font-size:1rem;margin:.3rem 0 .8rem}
.big{font-family:Syne,sans-serif;font-size:2.2rem;color:#fff}
</style>'''


def copy_js():
    return '''<script>
function thcCopy(id,btn){var t=document.getElementById(id).textContent.trim();
 try{navigator.clipboard.writeText(t);btn.textContent='Copied';setTimeout(function(){btn.textContent='Copy'},1500)}catch(e){}}
</script>'''


def addr_card(label, value, scan=None, cid='a1'):
    if not value:
        return ''
    link = f' <a class="btn-o" href="{scan}" target="_blank" rel="noopener">View on Basescan</a>' if scan else ''
    return f'''<div class="card2 ok"><div class="s-label">{label}</div><div class="addr" id="{cid}">{html.escape(value)}</div>
<button class="btn-p" onclick="thcCopy('{cid}',this)">Copy</button>{link}</div>'''


def qr_svg(text):
    """QR code drawn at build time as inline SVG (no outside service, fits the page's CSP)."""
    import io, qrcode, qrcode.image.svg
    buf = io.BytesIO()
    qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2).save(buf)
    svg = buf.getvalue().decode()
    return '<div class="qr" style="background:#fff;display:inline-block;padding:8px;border-radius:10px;width:200px">' + svg[svg.index('<svg'):].replace('<svg', '<svg style="width:184px;height:184px;display:block"', 1) + '</div>'


def add_token_js():
    """One click "Add THC to my wallet" (EIP-747 wallet_watchAsset). The address comes only from official.json at build time,
    is checked against the expected format before the request, and the wallet always asks the user to approve."""
    return f'''<script>
var THC_OFFICIAL={{address:"{TOKEN}",symbol:"THC",decimals:8,image:"https://hempcoin.org/images/hempcoin-logo-512.png",chainId:"0x{CFG['chain_id']:x}"}};
async function thcAdd(btn){{var out=document.getElementById('addmsg');
 if(!/^0x[0-9a-fA-F]{{40}}$/.test(THC_OFFICIAL.address)){{out.textContent='Official address missing.';return}}
 if(!window.ethereum){{out.innerHTML='No wallet found in this browser. On a phone, open this page inside the Coinbase Wallet, MetaMask or Phantom app browser, or add the token by pasting the address.';return}}
 try{{var c=await window.ethereum.request({{method:'eth_chainId'}});
  if(c!==THC_OFFICIAL.chainId){{await window.ethereum.request({{method:'wallet_switchEthereumChain',params:[{{chainId:THC_OFFICIAL.chainId}}]}})}}
  var ok=await window.ethereum.request({{method:'wallet_watchAsset',params:{{type:'ERC20',options:{{address:THC_OFFICIAL.address,symbol:THC_OFFICIAL.symbol,decimals:THC_OFFICIAL.decimals,image:THC_OFFICIAL.image}}}}}});
  out.textContent=ok?'THC added. Check the address in your wallet matches this page.':'Not added.';
 }}catch(e){{out.textContent='Your wallet said: '+(e&&e.message?e.message:e)}}}}
</script>'''


def add_box():
    if not LIVE:
        return ''
    swap = f'https://app.uniswap.org/swap?chain=base&outputCurrency={TOKEN}'
    return (add_token_js() + f'''<div class="card2 ok"><div class="s-label">The easy way</div>
<p><button class="btn-p" onclick="thcAdd(this)">Add THC to my wallet</button>
<a class="btn-o" href="{swap}" target="_blank" rel="noopener">Buy on Uniswap</a></p>
<p id="addmsg" style="min-height:1.4em"></p>
<p>The button asks your wallet (MetaMask, Coinbase Wallet, Rabby and most others) to add official THC on Base with the right name, symbol,
decimals and logo. Your wallet shows the address and asks you to approve. This page can only ever add the one official address.</p>
<div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap">{qr_svg(TOKEN)}<p style="max-width:420px">On your phone, scan this
with your wallet to get the official address without typing it.</p></div></div>''')


WALLET_HELP = '''<h2>Adding THC by hand</h2>
<p>If the button does not work in your wallet, paste the official address yourself. Never choose THC by name from a search list.</p>
<ol class="steps"><li><b>MetaMask:</b> switch to Base, open Tokens, choose Import tokens, paste the address. Name THC and 8 decimals fill in by themselves.</li>
<li><b>Coinbase Wallet:</b> switch to Base, tap Manage or Add token, paste the address.</li>
<li><b>Phantom:</b> open the token list, tap Manage, search by pasting the address, and turn THC on.</li>
<li><b>Rabby:</b> open Tokens, Add custom token, choose Base, paste the address.</li></ol>
<p>THC on Base is a normal Base token. The post quantum vault protections only apply to THC on the HempCoin chain itself.</p>'''


NOT_LIVE = '''<div class="warn"><b>THC on Base is not live yet.</b> It launches after the HempCoin mainnet. Until this page shows an
address, <b>any token on Base, Ethereum or Solana calling itself THC or HempCoin is fake.</b> Do not buy it, and do not connect your
wallet to any site offering it.</div>'''

SCAMS = '''<h2>How to spot a fake</h2>
<p>Anyone can make a token with the name HempCoin, the symbol THC and our logo. Those prove nothing. <strong>The contract address is the
only thing a scammer can't copy.</strong> Check it every time, every character.</p>
<ul>
<li>The official address is built into the HempCoin wallet (THC Tools, Official THC on Base). A website, message or search result can't change it.</li>
<li>It is the same on this page, on the HempCoin listing at CoinMarketCap and CoinGecko, and in the pinned post on X and Telegram.</li>
<li>There is no presale, no airdrop and no "claim" website. Holders already have their coins in their old keys.</li>
<li>HempCoin will never message you first, never ask for your seed phrase or private key, and never ask you to send coins to "verify" or "bridge for you".</li>
<li>Seen a fake? Report it on Telegram so we can warn everyone.</li>
</ul>'''


def official(page, hero):
    body = STYLE + copy_js() + hero('Official addresses', 'One real THC. <span class="ac">One address.</span>',
                                    'Copy the official THC address from here or from your HempCoin wallet. If an address does not match, it is fake.',
                                    '<a href="buy.html" class="btn-p">How to buy</a><a href="reserves.html" class="btn-o">Check the reserves</a>')
    body += '<section class="bx">'
    if LIVE:
        body += addr_card('THC token on Base', TOKEN, f'https://basescan.org/token/{TOKEN}', 'tok')
        body += f'''<div class="card2"><div class="kv"><div>Network</div><div>Base (chain {CFG['chain_id']})</div><div>Name</div><div>HempCoin</div>
<div>Symbol</div><div>THC</div><div>Decimals</div><div>8, the same as THC on its own chain</div>
<div>Backed by</div><div>THC locked in the bridge vault <span style="word-break:break-all">{html.escape(VAULT)}</span>, one for one</div></div></div>'''
        body += add_box()
    else:
        body += NOT_LIVE
    body += SCAMS + '</section>'
    return page('Official THC Address on Base | HempCoin',
                'The one official HempCoin (THC) contract address on Base. Anything else using the THC name is fake. How to check before you buy.',
                'official.html', body)


def buy(page, hero):
    swap = f'https://app.uniswap.org/swap?chain=base&outputCurrency={TOKEN}' if LIVE else '#'
    tok = f'<div class="addr" id="tok">{html.escape(TOKEN)}</div><button class="btn-p" onclick="thcCopy(\'tok\',this)">Copy the official address</button>' if LIVE else ''
    body = STYLE + copy_js() + hero('How to buy THC', 'Buy THC with the app <span class="ac">you already use</span>',
                                    'THC trades on Base, so it works in the Coinbase app, Coinbase Wallet, MetaMask, Phantom and Uniswap. No new exchange account.',
                                    '<a href="official.html" class="btn-p">Official address</a><a href="bridge.html" class="btn-o">Move THC to Base</a>')
    body += '<section class="bx">'
    body += (f'<div class="card2 ok"><div class="s-label">Step zero: the official address</div><p>Every way below starts by pasting this address. '
             f'Never pick THC from a search list by its name.</p>{tok}</div>' if LIVE else NOT_LIVE)
    body += add_box()
    body += '''<h2>In the Coinbase app</h2>
<ol class="steps"><li>Open the Coinbase app. Trading tokens on Base works for most US customers (not New York).</li>
<li>Search, and paste the official THC address instead of typing the name.</li>
<li>Check the result says HempCoin, THC, on Base, and that the address matches every character.</li>
<li>Choose the amount and buy. A small Base network fee applies.</li></ol>
<h2>In Coinbase Wallet, MetaMask or Phantom</h2>
<ol class="steps"><li>Switch the wallet to the Base network and have some ETH or USDC on Base.</li>
<li>Open Swap and paste the official THC address as the token to receive.</li>
<li>Check the name, symbol and address, then swap.</li></ol>
<h2>On Uniswap</h2>
<ol class="steps"><li>Use our direct link, which already has the official address filled in.</li>
<li>Connect your wallet, check the token address shown, and swap.</li></ol>'''
    body += f'<p><a class="btn-p" href="{swap}" target="_blank" rel="noopener">Open Uniswap with official THC</a></p>' if LIVE else ''
    body += WALLET_HELP if LIVE else ''
    body += '''<h2>Already hold THC on the HempCoin chain?</h2>
<p>Use <strong>Send to Base</strong> in the HempCoin wallet (THC Tools). It locks your THC in the bridge vault and the same amount arrives at your
Base address in about an hour. You can bring it back any time from the <a href="bridge.html">bridge page</a>.</p>
<div class="warn"><b>Know what you are buying.</b> THC is a cryptocurrency. Its price can rise or fall sharply and you can lose all of it.
Nothing here is investment advice and HempCoin makes no promise about price. Only use money you can afford to lose.</div>'''
    body += SCAMS + '</section>'
    return page('How to Buy HempCoin (THC) | Coinbase, Phantom, MetaMask',
                'Buy HempCoin (THC) on Base in the Coinbase app, Coinbase Wallet, MetaMask, Phantom or Uniswap. Always use the official contract address.',
                'buy.html', body)


def bridge(page, hero):
    body = STYLE + copy_js() + hero('The bridge', 'Move THC between <span class="ac">HempCoin and Base</span>',
                                    'Every THC on Base is backed by one THC locked on the HempCoin chain. Move either way at any time.',
                                    '<a href="reserves.html" class="btn-p">Live reserves</a><a href="official.html" class="btn-o">Official address</a>')
    body += '<section class="bx">'
    if not LIVE:
        body += NOT_LIVE
    body += '''<h2>To Base</h2>
<ol class="steps"><li>Open the HempCoin wallet, THC Tools, Send to Base.</li>
<li>Paste your Base address (starts with 0x) from Coinbase Wallet, MetaMask or Phantom, and the amount.</li>
<li>After 120 confirmations, about an hour, the same amount of THC appears at your Base address.</li></ol>
<p>The wallet only ever sends to the official bridge vault. Never send THC to a person or website that offers to bridge it for you.</p>
<h2>Back to the HempCoin chain</h2>
<p>Burn THC on Base and name a HempCoin address (thc1 or T). The bridge releases the same amount there, less 0.05 THC for the HempCoin
network fee, after two independent signers check the burn on Base. Use a thc1z vault address. If the address you name can not be paid, your THC is refunded on Base automatically, less the same 0.05 THC fee. One redeem can be at most one day of the bridge limit.</p>'''
    if LIVE:
        body += f'''<div class="card2"><div id="rd-status">Connect a wallet on Base to redeem.</div>
<button class="btn-p" id="rd-connect">Connect wallet</button>
<div id="rd-form" style="display:none;margin-top:1rem">
<div>Your THC on Base: <strong id="rd-bal">...</strong></div>
<input class="inp" id="rd-amt" placeholder="Amount of THC (at least 1)">
<input class="inp" id="rd-to" placeholder="Your HempCoin vault address (thc1z...)">
<button class="btn-p" id="rd-go">Redeem to the HempCoin chain</button></div></div>
<script>
(function(){{
var TOKEN="{TOKEN}",CHAIN="0x{CFG['chain_id']:x}",acct=null;
function el(i){{return document.getElementById(i)}}
function hex32(n){{return n.toString(16).padStart(64,'0')}}
function say(t){{el('rd-status').textContent=t}}
async function bal(){{var r=await ethereum.request({{method:'eth_call',params:[{{to:TOKEN,data:'0x70a08231'+hex32(BigInt(acct))}},'latest']}});
 el('rd-bal').textContent=(Number(BigInt(r))/1e8).toLocaleString('en-US',{{maximumFractionDigits:8}})+' THC'}}
el('rd-connect').onclick=async function(){{
 if(!window.ethereum){{say('No browser wallet found. Open this page in Coinbase Wallet, MetaMask or Phantom.');return}}
 acct=(await ethereum.request({{method:'eth_requestAccounts'}}))[0];
 try{{await ethereum.request({{method:'wallet_switchEthereumChain',params:[{{chainId:CHAIN}}]}})}}catch(e){{say('Switch your wallet to Base and try again.');return}}
 say('Connected: '+acct);el('rd-form').style.display='block';bal()}};
el('rd-go').onclick=async function(){{
 var a=el('rd-amt').value.trim(),to=el('rd-to').value.trim();
 to=to.toLowerCase();
 if(!/^thc1[zry9][02-9ac-hj-np-z]{{20,90}}$/.test(to)){{say('Use a HempCoin vault address from your wallet: it starts with thc1z (or thc1y, thc1r, thc19). Old style T addresses can not receive bridge payouts.');return}}
 var mm=/^([0-9]{{1,9}})(?:\\.([0-9]{{1,8}}))?$/.exec(a);if(!mm){{say('Type the amount as a plain number, for example 250 or 12.5, without commas.');return}}
 var amt=BigInt(mm[1])*100000000n+BigInt((mm[2]||'').padEnd(8,'0'));if(amt<100000000n){{say('Redeem at least 1 THC.');return}}
 if(!confirm('Burn '+a+' THC on Base and receive it at '+to+' on the HempCoin chain (less 0.05 THC network fee)?'))return;
 var b=new TextEncoder().encode(to),h='';b.forEach(function(x){{h+=x.toString(16).padStart(2,'0')}});
 var data='0x24b76fd5'+hex32(amt)+hex32(64n)+hex32(BigInt(b.length))+h.padEnd(Math.ceil(h.length/64)*64,'0');
 try{{var tx=await ethereum.request({{method:'eth_sendTransaction',params:[{{from:acct,to:TOKEN,data:data}}]}});
  say('Sent. Base transaction '+tx+'. Your THC arrives on the HempCoin chain after the bridge checks it, usually within an hour.');bal()}}
 catch(e){{say('Not sent: '+(e.message||e))}}}};
}})();
</script>'''
    body += '''<h2>The safety rules</h2>
<ul><li>Creating THC on Base takes two separate keys held by two different people. The second checks every deposit on the HempCoin chain itself. Each deposit counts once, within a daily limit, and the total can never pass 300 million.</li>
<li>Releasing THC on the HempCoin chain also takes two signers, and the second checks every burn on Base itself, through two independent providers.</li>
<li>Every release records on the HempCoin chain which Base burn it pays, so anyone can match them one to one.</li>
<li>A 2 of 3 guardian group can pause the bridge in an emergency, but can never create THC or move anyone's coins.</li>
<li>Replacing a bridge key or raising the limit is announced on chain and waits two days, and can be cancelled.</li>
<li>Anyone can check the backing at any time on the <a href="reserves.html">reserves page</a>.</li></ul>
<p>Every security review of the bridge, and how each problem was fixed, is on the <a href="security.html">security page</a>.</p>
</section>'''
    return page('THC Bridge | Move HempCoin Between Its Chain and Base',
                'Move THC between the HempCoin chain and Base. Fully backed one for one, two signers on every release, and a public reserves check.',
                'bridge.html', body)


def reserves(page, hero):
    body = STYLE + hero('Proof of reserves', 'Every THC on Base, <span class="ac">backed one for one</span>',
                        'This page checks both chains live, from your own browser: THC locked in the bridge vault against THC on Base.',
                        '<a href="bridge.html" class="btn-p">The bridge</a><a href="official.html" class="btn-o">Official address</a>')
    body += '<section class="bx">'
    if not LIVE:
        body += NOT_LIVE + '</section>'
    else:
        body += f'''<div class="card2"><div class="kv">
<div>Locked on HempCoin</div><div class="big" id="rv-locked">...</div>
<div>THC on Base</div><div class="big" id="rv-base">...</div>
<div>Status</div><div class="big" id="rv-ok">checking</div></div>
<p style="margin-top:1rem;font-size:.9rem">Bridge vault <span style="word-break:break-all">{html.escape(VAULT)}</span>.
Token <span style="word-break:break-all">{html.escape(TOKEN)}</span> on Base. Locked can be a little higher than on Base: the release fee stays in the vault.</p></div>
<script>
(async function(){{
 function el(i){{return document.getElementById(i)}}
 function f(x){{return x.toLocaleString('en-US',{{maximumFractionDigits:8}})+' THC'}}
 try{{
  var s=await fetch('{CFG['base_rpc']}',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{jsonrpc:'2.0',id:1,method:'eth_call',params:[{{to:'{TOKEN}',data:'0x18160ddd'}},'latest']}})}}).then(r=>r.json());
  var onBase=Number(BigInt(s.result))/1e8;el('rv-base').textContent=f(onBase);
  var r=await fetch('{CFG['explorer_api']}/reserves').then(r=>r.json());el('rv-locked').textContent=f(r.locked);
  var ok=r.locked+1e-9>=onBase;el('rv-ok').textContent=ok?'Fully backed':'NOT fully backed, the bridge is being checked';
  el('rv-ok').style.color=ok?'#7fe08b':'#ff9cc3';
 }}catch(e){{el('rv-ok').textContent='Could not reach both chains right now. Try again in a minute.'}}
}})();
</script></section>'''
    return page('THC Proof of Reserves | HempCoin on Base',
                'Live check that every THC on Base is backed one for one by THC locked in the bridge vault on the HempCoin chain.',
                'reserves.html', body)


def build(page, hero, write):
    # The money pages get a content policy in their head: scripts only from this site, and network calls only to
    # Base and our explorer. It limits where data can go; it does not stop script injected into this site itself,
    # because the pages use inline script. The real defense against a hacked site is the address built into the wallet.
    for name, fn in (('official.html', official), ('buy.html', buy), ('bridge.html', bridge), ('reserves.html', reserves)):
        write(name, fn(page, hero).replace('<head>', '<head>\n' + CSP, 1))
    import security_page
    write('security.html', security_page.security(page, hero, STYLE, os.path.join(HERE, 'hempcoin_site')).replace('<head>', '<head>\n' + CSP, 1))
