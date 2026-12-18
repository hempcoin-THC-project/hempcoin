import os
"""THC by the Numbers: real figures from the Komodo chain snapshot, plus a launch balance checker."""
import json

S = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'numbers', 'stats.json')))
TOTAL = S['total_sats'] / 1e8
DORM = S['dormant_thc']
ACTIVE = TOTAL - DORM
POOL = S['pool_sats'] / 1e8
HOLD = S['holders_sats'] / 1e8


def m(x, d=1):
    return f'{x / 1e6:,.{d}f}M'


def bars(rows, total_thc, label_count='wallets'):
    mx = max(r[2] for r in rows)
    out = []
    for name, n, thc in rows:
        w = max(thc / mx * 100, 0.6)
        out.append(f'''<div class="br"><div class="bl">{name}</div><div class="bt"><div class="bf" style="width:{w:.2f}%"></div></div>
<div class="bv"><b>{m(thc, 2) if thc >= 1e5 else f"{thc:,.0f}"}</b> THC · {n:,} {label_count} · {thc / total_thc * 100:.1f}%</div></div>''')
    return '<div class="bars">' + ''.join(out) + '</div>'


def conc():
    out = []
    for k, v in S['top'].items():
        out.append(f'''<div class="br"><div class="bl">Top {int(k):,}</div><div class="bt"><div class="bf" style="width:{v}%"></div></div><div class="bv"><b>{v:.1f}%</b> of launch supply</div></div>''')
    return '<div class="bars">' + ''.join(out) + '</div>'


CSS = '''<style>
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem;margin-top:2rem}
.kpi{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:1.3rem 1.4rem}
.kpi b{display:block;font-family:Syne,sans-serif;font-size:clamp(1.5rem,3vw,2.1rem);color:#fff;line-height:1.1;white-space:nowrap}
.kpi span{display:block;font-size:.85rem;color:var(--muted);margin-top:.45rem;line-height:1.4}
.kpi.hl{border-color:var(--gold);background:linear-gradient(135deg,rgba(201,168,76,.12),rgba(10,30,12,.6))}.kpi.hl b{color:var(--gold)}
.split{display:flex;height:56px;border-radius:12px;overflow:hidden;margin:1.6rem 0 .8rem;gap:2px}
.split div{display:flex;align-items:center;padding:0 1rem;font-size:.85rem;font-weight:600;color:#06120a;white-space:nowrap;overflow:hidden}
.split .a{background:#3daa4a}.split .d{background:#d28e05}
.legend{display:flex;gap:1.6rem;flex-wrap:wrap;font-size:.88rem;color:var(--muted)}.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:.45rem;vertical-align:-1px}
.bars{display:grid;gap:.7rem;margin-top:1.6rem}
.br{display:grid;grid-template-columns:120px minmax(0,1fr) minmax(0,300px);gap:1rem;align-items:center}
.bl{font-size:.88rem;color:#fff;text-align:right}.bt{height:22px;background:rgba(61,170,74,.08);border-radius:5px;overflow:hidden}
.bf{height:100%;background:#3daa4a;border-radius:0 5px 5px 0}.bars.gold .bf{background:#d28e05}
.bv{font-size:.84rem;color:var(--muted)}.bv b{color:#fff;font-weight:600}
.chk{display:flex;gap:.8rem;flex-wrap:wrap;margin-top:1.6rem;max-width:760px}
.chk input{flex:1 1 320px;padding:1rem 1.1rem;border-radius:10px;border:1px solid var(--border2);background:rgba(6,14,7,.85);color:var(--txt);font:inherit;font-size:1rem;font-family:ui-monospace,Menlo,Consolas,monospace}
.chk button{cursor:pointer;min-height:48px}
#res{margin-top:1.4rem;max-width:760px}
.res{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:1.4rem 1.6rem}
.res .row{display:flex;justify-content:space-between;gap:1rem;padding:.55rem 0;border-bottom:1px solid var(--border);font-size:.95rem;color:var(--muted)}
.res .row:last-child{border-bottom:0}.res .row b{color:#fff;font-weight:600;text-align:right;word-break:break-all}
.res .big b{font-family:Syne,sans-serif;font-size:1.35rem;color:var(--g200)}
.flag{display:inline-block;margin-top:.9rem;font-size:.85rem;color:var(--gold);border:1px solid rgba(201,168,76,.4);border-radius:100px;padding:.35rem .9rem}
.src{font-size:.8rem;color:var(--muted);margin-top:1.2rem}
@media(max-width:900px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.br{grid-template-columns:minmax(0,1fr)}.bl{text-align:left}}
</style>
'''


def body(hero):
    act_pct = ACTIVE / TOTAL * 100
    d_pct = DORM / TOTAL * 100
    return CSS + hero('From the notarized Komodo chain snapshot, block 3,031,022',
                      'THC by the<br><span class="ac">numbers.</span>',
                      'Every figure on this page comes from block 3,031,022 of the Komodo chain, a block Komodo itself notarized, the same snapshot the new chain is built from. Check any old address, see where the coins sit, and verify it yourself.',
                      '<a href="#check" class="btn-p">Check an Address</a><a href="#untouched" class="btn-o">Untouched Since 2019 →</a><a href="tools.html#verify" class="btn-o">Verify It Yourself</a>') + f'''
<section class="partner-section" id="overview" style="text-align:left"><div class="s-label">At Launch</div>
<h2>Where every coin <span class="ac">starts</span></h2>
<div class="kpis">
<div class="kpi"><b>{TOTAL:,.0f}</b><span>THC at launch, carried over from the Komodo chain</span></div>
<div class="kpi"><b>{S["addresses"]:,}</b><span>addresses carried over, {S["ge1"]:,} of them with 1 THC or more</span></div>
<div class="kpi hl"><b>{d_pct:.1f}%</b><span>of launch supply ({m(DORM)} THC) in {S["dormant_addresses"]:,} wallets untouched since 2019</span></div>
<div class="kpi"><b>300M</b><span>hard cap. No vote, key or person can ever raise it</span></div>
<div class="kpi"><b>{S["ge1000"]:,}</b><span>addresses holding 1,000 THC or more</span></div>
<div class="kpi"><b>{m(POOL)}</b><span>THC from old exchange, reserve and rewards wallets, returned to holders</span></div>
<div class="kpi"><b>0</b><span>premine, presale, treasury or team pool</span></div>
<div class="kpi"><b>1.59M</b><span>new THC a year from staking for the first 8 years, then half</span></div>
</div></section>
<hr class="div">
<section class="stable-section" id="check"><div class="s-label">Launch Balance Checker</div>
<h2>What does your<br><span class="gd">old address hold?</span></h2>
<p class="intro">Type an old Komodo chain THC address (it starts with R) or its new T address. This page only looks up public addresses. Never type a private key or seed words anywhere.</p>
<form class="chk" onsubmit="return look(event)"><input id="addr" autocomplete="off" spellcheck="false" placeholder="R... or T..."><button class="btn-p" type="submit">Check</button></form>
<div id="res"></div>
</section>
<hr class="div">
<section class="partner-section" id="untouched" style="text-align:left"><div class="s-label">Untouched Since 2019</div>
<h2>{m(DORM)} THC has not moved<br><span class="ac">in over six years</span></h2>
<p class="intro">{S["dormant_addresses"]:,} wallets have not sent or received a single THC since 2019. Together they hold {d_pct:.1f}% of launch supply. Many of those keys are likely lost.</p>
<div class="split"><div class="a" style="flex:{act_pct:.2f}">Moved since 2019 · {m(ACTIVE)}</div><div class="d" style="flex:{d_pct:.2f}">{m(DORM)}</div></div>
<div class="legend"><span><i style="background:#3daa4a"></i>Moved since 2019: {m(ACTIVE)} THC ({act_pct:.1f}%)</span><span><i style="background:#d28e05"></i>Untouched since 2019: {m(DORM)} THC ({d_pct:.1f}%)</span></div>
<h3 style="font-family:Syne,sans-serif;color:#fff;font-size:1.15rem;margin-top:2.6rem">Untouched wallets by size</h3>
<div class="gold">{bars(S["dormant_tiers"], DORM).replace('class="bars"', 'class="bars gold"')}</div>
<div class="callx"><b style="color:#fff">What this means for supply.</b> These coins still belong to their owners, and anyone with the key can claim them. But on THC carried over coins can only move into a post quantum vault, and any old style coin still unclaimed when the freeze comes stays frozen for good. That happens the block after the quantum canary is spent, or at the backstop about ten years in. So coins whose keys are truly lost leave circulation permanently. The explorer tracks every wallet that wakes up, live.</div>
</section>
<hr class="div">
<section class="tech-section" id="holders"><div class="s-label">Holders</div>
<h2>Who holds THC<br><span class="ac">at launch</span></h2>
<p class="intro">Launch supply by wallet size. Most of the 690,127 addresses hold small amounts; {S["ge1000"]:,} hold 1,000 THC or more. The median address holds {S["median"]:,.2f} THC.</p>
{bars(S["tiers"], TOTAL)}
<h3 style="font-family:Syne,sans-serif;color:#fff;font-size:1.15rem;margin-top:2.6rem">Concentration</h3>
<p class="intro" style="max-width:none">Share of launch supply held by the largest addresses. {S["top100_dormant"]} of the top 100 are untouched since 2019, holding {m(S["top100_dormant_thc"])} THC.</p>
{conc()}
</section>
<hr class="div">
<section class="stable-section" id="genesis"><div class="s-label">How Launch Balances Were Set</div>
<h2>One snapshot,<br><span class="gd">checked by every node</span></h2>
<table class="jt"><tr><th>Item</th><th>Value</th></tr>
<tr><td><b>Snapshot</b></td><td>Komodo chain block 3,031,022, notarized by Komodo (KMD transaction c7e2ef4a…051b)</td></tr>
<tr><td><b>Holder balances</b></td><td>{HOLD:,.8f} THC</td></tr>
<tr><td><b>Returned pool coins</b></td><td>{POOL:,.8f} THC, split across every holder in proportion to what they held. Most of it sat in the old Bittrex exchange wallet, the largest THC wallet, frozen since Bittrex wound down. The rest came from reserve and rewards wallets.</td></tr>
<tr><td><b>Result</b></td><td>Every holder gets {S["multiplier"]:.4f}x their Komodo balance</td></tr>
<tr><td><b>Rewards contract locks</b></td><td>All 7 returned to their owners</td></tr>
<tr><td><b>Total at launch</b></td><td>{TOTAL:,.8f} THC to {S["addresses"]:,} addresses in 229 blocks</td></tr>
<tr><td><b>Snapshot file SHA256</b></td><td class="mono">b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a</td></tr></table>
<p class="intro" style="max-width:none;margin-top:1.4rem">Don't trust this page. The <a href="tools.html#verify" style="color:var(--g300)">Verify Genesis kit</a> rebuilds every balance from the old chain and compares it with what the new chain enforces. The <a href="thc-whitepaper.html#tokenomics" style="color:var(--g300)">whitepaper</a> has the full supply schedule.</p>
</section>
<script>
{{
const B58='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
const H=20179197038167612n, P=7155354369489929n;
function b58d(s){{let n=0n;for(const c of s){{const i=B58.indexOf(c);if(i<0)return null;n=n*58n+BigInt(i)}}let h=n.toString(16);if(h.length%2)h='0'+h;let b=[];for(let i=0;i<h.length;i+=2)b.push(parseInt(h.substr(i,2),16));let z=0;for(const c of s){{if(c==='1')z++;else break}}return new Uint8Array([...Array(z).fill(0),...b])}}
function sha(m){{const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
let h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];const l=m.length,L=((l+9+63)>>6)<<6,d=new Uint8Array(L);d.set(m);d[l]=0x80;const bl=l*8;for(let i=0;i<4;i++)d[L-1-i]=(bl>>>(8*i))&255;
const w=new Uint32Array(64),r=(x,n)=>(x>>>n)|(x<<(32-n));for(let o=0;o<L;o+=64){{for(let i=0;i<16;i++)w[i]=(d[o+4*i]<<24)|(d[o+4*i+1]<<16)|(d[o+4*i+2]<<8)|d[o+4*i+3];for(let i=16;i<64;i++){{const s0=r(w[i-15],7)^r(w[i-15],18)^(w[i-15]>>>3),s1=r(w[i-2],17)^r(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)|0}}
let[a,b,c,e,f,g,k,x]=h;for(let i=0;i<64;i++){{const S1=r(f,6)^r(f,11)^r(f,25),ch=(f&g)^(~f&k),t1=(x+S1+ch+K[i]+w[i])|0,S0=r(a,2)^r(a,13)^r(a,22),mj=(a&b)^(a&c)^(b&c),t2=(S0+mj)|0;x=k;k=g;g=f;f=(e+t1)|0;e=c;c=b;b=a;a=(t1+t2)|0}}h=[h[0]+a|0,h[1]+b|0,h[2]+c|0,h[3]+e|0,h[4]+f|0,h[5]+g|0,h[6]+k|0,h[7]+x|0]}}
const out=new Uint8Array(32);h.forEach((v,i)=>{{out[4*i]=v>>>24;out[4*i+1]=(v>>>16)&255;out[4*i+2]=(v>>>8)&255;out[4*i+3]=v&255}});return out}}
function chk(p){{return sha(sha(p)).slice(0,4)}}
function b58e(b){{let n=0n;for(const x of b)n=n*256n+BigInt(x);let s='';while(n>0n){{s=B58[Number(n%58n)]+s;n/=58n}}for(const x of b){{if(x===0)s='1'+s;else break}}return s}}
function enc(v,h){{const p=new Uint8Array([v,...h]);return b58e(new Uint8Array([...p,...chk(p)]))}}
const fmt=s=>{{const w=s/100000000n,f=(s%100000000n).toString().padStart(8,'0').replace(/0+$/,'');return w.toLocaleString('en-US')+(f?'.'+f:'')}};
const esc=t=>String(t).replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
const cache={{}};
window.look=async function(e){{e.preventDefault();const R=document.getElementById('res');const a=document.getElementById('addr').value.trim();
 const b=b58d(a);if(!b||b.length!==25){{R.innerHTML='<div class="res">That does not look like a THC address. It should start with R or T.</div>';return false}}
 const v=b[0],h=b.slice(1,21),c=chk(b.slice(0,21));if(c.some((x,i)=>x!==b[21+i])||![60,65,85].includes(v)){{R.innerHTML='<div class="res">That address has a typo or is not a THC address. Check it and try again.</div>';return false}}
 const sh=h[0].toString(16).padStart(2,'0');R.innerHTML='<div class="res">Looking up…</div>';
 try{{if(!cache[sh]){{const r=await fetch('data/bal/'+sh+'.bin');if(!r.ok)throw 0;cache[sh]=new Uint8Array(await r.arrayBuffer())}}}}catch(x){{R.innerHTML='<div class="res">The lookup data could not load. Open this page from hempcoin.org and try again.</div>';return false}}
 const d=cache[sh],n=d.length/14;let lo=0,hi=n-1,f=-1;const key=h.slice(0,6);
 while(lo<=hi){{const mid=(lo+hi)>>1;let cmp=0;for(let i=0;i<6&&!cmp;i++)cmp=d[mid*14+i]-key[i];if(!cmp){{f=mid;break}}if(cmp<0)lo=mid+1;else hi=mid-1}}
 const oldA=enc(v===85?85:60,h),newA=enc(v===85?85:65,h);
 if(f<0){{R.innerHTML='<div class="res"><div class="row"><span>Address</span><b>'+esc(oldA)+'</b></div><div class="row"><span>At launch</span><b>0 THC</b></div><p style="margin:.8rem 0 0;color:var(--muted)">This address held no THC at Komodo block 3,031,022. Only Komodo chain balances carry over.</p></div>';return false}}
 let x=0n;for(let i=7;i>=0;i--)x=(x<<8n)|BigInt(d[f*14+6+i]);
 const dorm=(x>>63n)&1n,plus=(x>>62n)&1n,old=x&((1n<<62n)-1n),bonus=old*P/H+plus,neu=old+bonus;
 R.innerHTML='<div class="res"><div class="row"><span>Old address (Komodo chain)</span><b>'+oldA+'</b></div><div class="row"><span>New address</span><b>'+newA+'</b></div><div class="row"><span>Komodo chain balance</span><b>'+fmt(old)+' THC</b></div><div class="row"><span>Share of returned pool coins</span><b>+'+fmt(bonus)+' THC</b></div><div class="row big"><span>At launch</span><b>'+fmt(neu)+' THC</b></div>'+(dorm?'<span class="flag">Untouched since 2019</span>':'')+'<p style="margin:.9rem 0 0;color:var(--muted);font-size:.9rem">To claim after launch: import the private key in the HempCoin wallet and press Claim Old Coins. <a href="wallets.html#steps" style="color:var(--g300)">How it works</a>.</p></div>';
 return false}};
}}
</script>
'''
