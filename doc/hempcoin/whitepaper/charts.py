"""SVG charts and diagrams for the THC whitepaper. Every number is computed from the chain parameters."""
import math

G, B, Y, M = '#3daa4a', '#338ced', '#d28e05', '#e24d8b'   # validated on #0c1e0e (dark)
TXT, MUTED, GRID = '#e2f0e4', '#9cc5a3', 'rgba(162,214,170,0.16)'
FONT = "font-family:'DM Sans',system-ui,sans-serif"

# ---- chain parameters (match kernel/chainparams.cpp and the project record) ----
BLOCKS_PER_YEAR = 985_500
BASE = 0.9
LUCKY_ODDS, LUCKY_MULT = 200, 3
WILD_ODDS, WILD_EXTRA = 2700, 1000
MEGA_ODDS, MEGA_EXTRA = 27000, 9000
HALVING_YEARS = 8
LAUNCH_SUPPLY = 273_345_514.07657541
OLD_BALANCES = 201.79e6
POOL_SPLIT = LAUNCH_SUPPLY - OLD_BALANCES
CAP = 300e6


def yearly_parts():
    n = BLOCKS_PER_YEAR
    return {
        'Base reward (0.9 THC every block)': n * BASE,
        'Lucky blocks (1 in 200, pay 3x)': n / LUCKY_ODDS * BASE * (LUCKY_MULT - 1),
        'Wildcard blocks (1 in 2,700, +1,000)': n / WILD_ODDS * WILD_EXTRA,
        'Mega blocks (1 in 27,000, +9,000)': n / MEGA_ODDS * MEGA_EXTRA,
    }


def yearly_issuance(year_index):
    return sum(yearly_parts().values()) / (2 ** (year_index // HALVING_YEARS))


def supply_curve(years=48):
    pts, s = [(0, LAUNCH_SUPPLY)], LAUNCH_SUPPLY
    for y in range(years):
        s += yearly_issuance(y)
        pts.append((y + 1, s))
    return pts


def limit_supply():
    return LAUNCH_SUPPLY + yearly_issuance(0) * HALVING_YEARS * 2


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def fmt(n, d=0):
    return f'{n:,.{d}f}'


# ---------------------------------------------------------------------------------------------
def hbar(rows, unit='', w=760, row_h=46, label_w=250, title='', note='', value_fmt=None, color=G, maxv=None):
    """Horizontal bars, one series. rows = [(label, value, tooltip)]."""
    maxv = maxv or max(v for _, v, _ in rows)
    plot_w = w - label_w - 120
    h = row_h * len(rows) + 30
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}" style="{FONT}">']
    for i in range(5):
        x = label_w + plot_w * i / 4
        out.append(f'<line x1="{x:.1f}" y1="6" x2="{x:.1f}" y2="{h-24}" stroke="{GRID}" stroke-width="1"/>')
    for i, (lab, v, tip) in enumerate(rows):
        y = 10 + i * row_h
        bw = max(3, plot_w * v / maxv)
        vf = value_fmt(v) if value_fmt else f'{fmt(v)}{unit}'
        out.append(f'<text x="{label_w-14}" y="{y+row_h/2-2}" fill="{TXT}" font-size="14" text-anchor="end" dominant-baseline="middle">{esc(lab)}</text>')
        out.append(f'<g class="tip" data-tip="{esc(tip)}"><rect x="{label_w}" y="{y+6}" width="{plot_w+110}" height="{row_h-12}" fill="transparent"/>'
                   f'<rect x="{label_w}" y="{y+10}" width="{bw:.1f}" height="{row_h-24}" rx="4" fill="{color}"/></g>')
        out.append(f'<text x="{label_w+bw+10:.1f}" y="{y+row_h/2-2}" fill="{TXT}" font-size="14" font-weight="600" dominant-baseline="middle">{esc(vf)}</text>')
    out.append('</svg>')
    return '\n'.join(out)


def segbar(parts, total, w=760, title=''):
    """One 100% bar with labelled segments. parts = [(label, value, color, tip)]."""
    h = 150
    x, out = 0.0, [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}" style="{FONT}">']
    for i, (lab, v, col, tip) in enumerate(parts):
        pw = w * v / total
        gap = 2 if i < len(parts) - 1 else 0
        out.append(f'<g class="tip" data-tip="{esc(tip)}"><rect x="{x:.1f}" y="18" width="{max(pw-gap,1):.1f}" height="46" rx="4" fill="{col}"/></g>')
        x += pw
    # legend under the bar, in reading order
    lx = 0
    for lab, v, col, tip in parts:
        out.append(f'<rect x="{lx}" y="92" width="12" height="12" rx="3" fill="{col}"/>')
        out.append(f'<text x="{lx+18}" y="102" fill="{TXT}" font-size="13">{esc(lab)}</text>')
        out.append(f'<text x="{lx+18}" y="122" fill="{MUTED}" font-size="12.5">{fmt(v/1e6,2)}M THC · {v/total*100:.1f}%</text>')
        lx += w / len(parts)
    out.append('</svg>')
    return '\n'.join(out)


def supply_line(w=760, h=360):
    pts = supply_curve(48)
    lo, hi = 270e6, 301e6
    L, R, T, Bm = 70, 24, 20, 44
    pw, ph = w - L - R, h - T - Bm
    X = lambda yr: L + pw * yr / 48
    Yv = lambda v: T + ph * (1 - (v - lo) / (hi - lo))
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="THC supply over 48 years" style="{FONT}">']
    for v in range(270, 302, 5):
        yy = Yv(v * 1e6)
        out.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{w-R}" y2="{yy:.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{L-10}" y="{yy+4:.1f}" fill="{MUTED}" font-size="12" text-anchor="end">{v}M</text>')
    for yr in range(0, 49, 8):
        out.append(f'<text x="{X(yr):.1f}" y="{h-18}" fill="{MUTED}" font-size="12" text-anchor="middle">Year {yr}</text>')
        if yr:
            out.append(f'<line x1="{X(yr):.1f}" y1="{T}" x2="{X(yr):.1f}" y2="{h-Bm}" stroke="{GRID}" stroke-dasharray="3 4"/>')
    capy = Yv(CAP)
    out.append(f'<line x1="{L}" y1="{capy:.1f}" x2="{w-R}" y2="{capy:.1f}" stroke="{Y}" stroke-width="2" stroke-dasharray="7 5"/>')
    out.append(f'<text x="{w-R}" y="{capy-8:.1f}" fill="{TXT}" font-size="13" text-anchor="end" font-weight="600">300M hard cap, fixed in consensus</text>')
    d = 'M' + ' L'.join(f'{X(a):.1f},{Yv(b):.1f}' for a, b in pts)
    area = d + f' L{X(48):.1f},{h-Bm} L{X(0):.1f},{h-Bm} Z'
    out.append(f'<path d="{area}" fill="url(#gfill)" opacity="0.55"/>')
    out.append(f'<defs><linearGradient id="gfill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{G}" stop-opacity="0.45"/><stop offset="1" stop-color="{G}" stop-opacity="0"/></linearGradient></defs>')
    out.append(f'<path d="{d}" fill="none" stroke="{G}" stroke-width="2.5" stroke-linejoin="round"/>')
    for a, b in pts:
        tip = f'End of year {a}: {fmt(b/1e6,2)}M THC in existence' if a else f'Launch: {fmt(b/1e6,2)}M THC carried over'
        out.append(f'<g class="tip" data-tip="{esc(tip)}"><circle cx="{X(a):.1f}" cy="{Yv(b):.1f}" r="9" fill="transparent"/>'
                   f'<circle cx="{X(a):.1f}" cy="{Yv(b):.1f}" r="{4 if a % 8 == 0 else 0}" fill="{G}" stroke="#0c1e0e" stroke-width="2"/></g>')
    s8 = dict(pts)[8]
    out.append(f'<text x="{X(8)+8:.1f}" y="{Yv(s8)+20:.1f}" fill="{TXT}" font-size="12.5">{fmt(s8/1e6,1)}M after the first halving era</text>')
    out.append(f'<text x="{X(0)+8:.1f}" y="{Yv(LAUNCH_SUPPLY)-10:.1f}" fill="{TXT}" font-size="12.5">{fmt(LAUNCH_SUPPLY/1e6,1)}M at launch</text>')
    out.append('</svg>')
    return '\n'.join(out)


def timeline(events, w=830, h=150):
    """Horizontal milestone line. events = [(date, title, detail, color)]."""
    n = len(events)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="HempCoin history" style="{FONT}">']
    y = 62
    out.append(f'<line x1="30" y1="{y}" x2="{w-30}" y2="{y}" stroke="url(#tl)" stroke-width="4" stroke-linecap="round"/>')
    out.append(f'<defs><linearGradient id="tl" x1="0" x2="1"><stop offset="0" stop-color="{G}" stop-opacity="0.35"/><stop offset="1" stop-color="{G}"/></linearGradient></defs>')
    for i, (date, title, detail, col) in enumerate(events):
        x = 70 + (w - 140) * i / (n - 1)
        out.append(f'<g class="tip" data-tip="{esc(title + ": " + detail)}"><circle cx="{x:.1f}" cy="{y}" r="18" fill="transparent"/>'
                   f'<circle cx="{x:.1f}" cy="{y}" r="10" fill="{col}" stroke="#0c1e0e" stroke-width="3"/></g>')
        out.append(f'<text x="{x:.1f}" y="{y-30}" fill="{Y if i == n-1 else MUTED}" font-size="12.5" font-weight="700" text-anchor="middle" letter-spacing="0.06em">{esc(date.upper())}</text>')
        words, lines, cur = title.split(), [], ''
        for wd in words:
            if len(cur + ' ' + wd) > 13 and cur: lines.append(cur); cur = wd
            else: cur = (cur + ' ' + wd).strip()
        lines.append(cur)
        for k, ln in enumerate(lines):
            out.append(f'<text x="{x:.1f}" y="{y+40+k*19}" fill="{TXT}" font-size="15" font-weight="600" text-anchor="middle">{esc(ln)}</text>')
    out.append('</svg>')
    return '\n'.join(out)


def box(x, y, w, h, title, sub='', col=G, fill='rgba(61,170,74,0.10)', tip=''):
    t = [f'<g class="tip" data-tip="{esc(tip or (title + (": " + sub if sub else "")))}">',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{col}" stroke-width="1.5"/>',
         f'<text x="{x+w/2}" y="{y+(h/2 - (8 if sub else -5))}" fill="{TXT}" font-size="15" font-weight="700" text-anchor="middle">{esc(title)}</text>']
    if sub:
        t.append(f'<text x="{x+w/2}" y="{y+h/2+14}" fill="{MUTED}" font-size="12.5" text-anchor="middle">{esc(sub)}</text>')
    t.append('</g>')
    return '\n'.join(t)


def arrow(x1, y1, x2, y2, col=MUTED):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2" marker-end="url(#ah)"/>'


ARROW_DEF = f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker></defs>'


def stack_diagram(w=830):
    layers = [
        ('Apps and tools', 'Wallets · explorer · HempTRAC · OG badges · AI agent server · exchange flow', B),
        ('THC rules', 'Carried over genesis · rewards · post quantum vaults · claim rule · canary · anchors', Y),
        ('Smart contract engine', 'Ethereum compatible virtual machine · Solidity · FIPS 204 verifier at address 0x87', M),
        ('Proof of stake chain', 'Qtum 30.3: staking, offline staking, 32 second blocks, segwit', G),
        ('Bitcoin Core 30', 'The most reviewed node code in crypto: UTXO, P2P, script, wallet, RPC', '#7aaa82'),
    ]
    h = 86 * len(layers) + 10
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="THC software stack" style="{FONT}">']
    for i, (t, s, c) in enumerate(layers):
        y = 6 + i * 86
        inset = i * 14
        out.append(f'<g class="tip" data-tip="{esc(t + ": " + s)}"><rect x="{inset}" y="{y}" width="{w-2*inset}" height="74" rx="14" fill="{c}" fill-opacity="0.13" stroke="{c}" stroke-width="1.6"/>'
                   f'<rect x="{inset}" y="{y}" width="8" height="74" rx="4" fill="{c}"/></g>')
        out.append(f'<text x="{inset+28}" y="{y+31}" fill="{TXT}" font-size="17" font-weight="700">{esc(t)}</text>')
        out.append(f'<text x="{inset+28}" y="{y+55}" fill="{MUTED}" font-size="13">{esc(s)}</text>')
    out.append('</svg>')
    return '\n'.join(out)


def genesis_flow(w=830, h=210):
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="How the carried over genesis is built and checked" style="{FONT}">', ARROW_DEF]
    steps = [('Komodo chain', 'block 3,031,022', 'The snapshot is block 3,031,022 of the THC chain Komodo notarized, recorded in KMD on December 21, 2025.'),
             ('Snapshot file', 'hashed, published', 'Every balance at that block, written to one file whose SHA256 is published.'),
             ('229 blocks', 'pay every address', 'Blocks 1 to 229 pay every address. Each block\'s payout is fixed in the code.'),
             ('Every node checks', 'no other payout', 'Every node rejects any opening block that differs by a single satoshi.'),
             ('Anyone rebuilds', 'open verify kit', 'Run the open kit against old chain data and get the identical result.')]
    gap = 20
    bw = (w - 4 * gap) / 5
    for i, (t, s, tip) in enumerate(steps):
        x = i * (bw + gap)
        out.append(box(x, 50, bw, 96, t, s, col=[B, B, G, G, Y][i], tip=tip))
        if i < 4:
            out.append(arrow(x + bw + 4, 98, x + bw + gap - 6, 98))
    out.append(f'<text x="0" y="24" fill="{MUTED}" font-size="13" letter-spacing="0.08em">OLD CHAIN</text>')
    out.append(f'<text x="{w}" y="24" fill="{MUTED}" font-size="13" text-anchor="end" letter-spacing="0.08em">NEW CHAIN, CHECKED BY EVERY NODE</text>')
    out.append(f'<text x="{w/2}" y="{h-14}" fill="{MUTED}" font-size="13.5" text-anchor="middle">The math is public, the inputs are public, the result must match.</text>')
    out.append('</svg>')
    return '\n'.join(out)


def quantum_timeline(w=830, h=232):
    L, R = 10, 10
    span = 3.4
    X = lambda yr: L + (w - L - R) * yr / span
    y = 76
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="The quantum migration path" style="{FONT}">']
    segs = [(0, 1.5, G, 'Claim window', 'Carried over coins can only move into vaults.'),
            (1.5, 3, B, 'Phase A: no new single key outputs', 'From block 1,480,000 payments can no longer create new single key old style outputs. Old coins still move, into vaults.'),
            (3, span, Y, 'Frozen', 'Old style coins freeze at block 2,960,000, never before January 1, 2030, if the canary never fell first. Late owners can still move them into a vault by commit and reveal.')]
    for a0, a1, c, t, tip in segs:
        out.append(f'<g class="tip" data-tip="{esc(tip)}"><rect x="{X(a0)+1:.1f}" y="{y-16}" width="{X(a1)-X(a0)-2:.1f}" height="32" rx="7" fill="{c}" fill-opacity="0.88"/></g>')
        if a1 - a0 > 0.9:
            out.append(f'<text x="{(X(a0)+X(a1))/2:.1f}" y="{y+5}" fill="#06120a" font-size="13.5" font-weight="700" text-anchor="middle">{esc(t)}</text>')
    # labels: launch and backstop above, Phase A below so they never touch
    out.append(f'<text x="{X(0)}" y="{y-50}" fill="{TXT}" font-size="15" font-weight="700">Launch</text>')
    out.append(f'<text x="{X(0)}" y="{y-31}" fill="{MUTED}" font-size="12.5">Vaults live from block 0</text>')
    out.append(f'<text x="{X(3)}" y="{y-50}" fill="{TXT}" font-size="15" font-weight="700" text-anchor="end">Backstop</text>')
    out.append(f'<text x="{X(3)}" y="{y-31}" fill="{MUTED}" font-size="12.5" text-anchor="end">Block 2,960,000, not before Jan 1, 2030</text>')
    out.append(f'<line x1="{X(1.5):.1f}" y1="{y+16}" x2="{X(1.5):.1f}" y2="{y+34}" stroke="{TXT}" stroke-width="1.5"/>')
    out.append(f'<text x="{X(1.5)-6:.1f}" y="{y+50}" fill="{TXT}" font-size="15" font-weight="700">Phase A</text>')
    out.append(f'<text x="{X(1.5)-6:.1f}" y="{y+68}" fill="{MUTED}" font-size="12.5">Block 1,480,000, about 18 months</text>')
    cy = y + 112
    out.append(f'<rect x="{X(0)}" y="{cy-2}" width="{X(span)-X(0):.1f}" height="4" rx="2" fill="{M}" opacity="0.55"/>')
    out.append(f'<g class="tip" data-tip="The canary: a coin in block 729 locked by a key nobody holds. If it is ever spent, old style coins freeze from the next block, whenever that happens."><circle cx="{X(2.3):.1f}" cy="{cy}" r="9" fill="{M}" stroke="#0c1e0e" stroke-width="3"/></g>')
    out.append(f'<text x="{X(0)}" y="{cy-14}" fill="{TXT}" font-size="14" font-weight="700">Quantum canary, at any time</text>')
    out.append(f'<text x="{X(0)}" y="{cy+26}" fill="{MUTED}" font-size="12.5">If it is ever spent, old style coins freeze from the next block. Vault coins never freeze.</text>')
    out.append('</svg>')
    return '\n'.join(out)


def defense_diagram(w=830, h=300):
    layers = [('1  Independent stakers from block 730', 'Several servers stake from the first reward block', G),
              ('2  Checkpoint at block 729', 'The opening blocks are fixed in the release code', G),
              ('3  500 block reorganization limit', 'Nodes refuse any rewrite deeper than 500 blocks', B),
              ('4  Bitcoin anchored checkpoints', 'THC block hashes written into Bitcoin', B),
              ('5  Post quantum block signatures', 'Vault stakers sign blocks with FIPS 204 keys', Y),
              ('6  Quantum canary and freeze', 'A public tripwire that stops stolen old style keys', M)]
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Defense in depth" style="{FONT}">']
    for i, (t, s, c) in enumerate(layers):
        col, row = i % 2, i // 2
        x, y = col * (w / 2 + 6), row * 98
        bw = w / 2 - 6
        out.append(f'<g class="tip" data-tip="{esc(t[3:] + ": " + s)}"><rect x="{x:.1f}" y="{y}" width="{bw:.1f}" height="86" rx="14" fill="{c}" fill-opacity="0.11" stroke="{c}" stroke-opacity="0.8"/></g>')
        out.append(f'<text x="{x+22:.1f}" y="{y+36}" fill="{TXT}" font-size="16" font-weight="700">{esc(t)}</text>')
        out.append(f'<text x="{x+22:.1f}" y="{y+62}" fill="{MUTED}" font-size="12.5">{esc(s)}</text>')
    out.append('</svg>')
    return '\n'.join(out)


def hub_diagram(w=830, h=420):
    cx, cy = w / 2, h / 2
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Where THC connects" style="{FONT}">']
    spokes = [('Bitcoin', 'Anchored checkpoints', G, 'Built'),
              ('Exchanges', 'RPC, PSBT, watch only vaults', G, 'Built'),
              ('Ethereum tools', 'Solidity, FIPS 204 verifier', G, 'Built'),
              ('AI assistants', 'Agent server reads the chain', G, 'Built'),
              ('Base', 'Wrapped THC and bridge', B, 'Planned'),
              ('Komodo Wallet', 'Atomic swaps', B, 'Planned'),
              ('Bitcoin, Ethereum', 'HTLC atomic swap locks', G, 'Built'),
              ('Trackers', 'Supply endpoints for CMC', G, 'Built')]
    n = len(spokes)
    for i, (t, s, c, st) in enumerate(spokes):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x, y = cx + math.cos(a) * 300, cy + math.sin(a) * 160
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{c}" stroke-opacity="0.5" stroke-width="2" {"stroke-dasharray=\"6 6\"" if st == "Planned" else ""}/>')
    for i, (t, s, c, st) in enumerate(spokes):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x, y = cx + math.cos(a) * 300, cy + math.sin(a) * 160
        out.append(f'<g class="tip" data-tip="{esc(t + ": " + s + " (" + st.lower() + ")")}"><rect x="{x-104:.1f}" y="{y-30:.1f}" width="208" height="60" rx="12" fill="#0c1e0e" stroke="{c}" stroke-width="1.5" {"stroke-dasharray=\"5 4\"" if st == "Planned" else ""}/></g>')
        out.append(f'<text x="{x:.1f}" y="{y-6:.1f}" fill="{TXT}" font-size="14.5" font-weight="700" text-anchor="middle">{esc(t)}</text>')
        out.append(f'<text x="{x:.1f}" y="{y+14:.1f}" fill="{MUTED}" font-size="12" text-anchor="middle">{esc(s)}</text>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="62" fill="#132f17" stroke="{G}" stroke-width="2.5"/>')
    out.append(f'<text x="{cx}" y="{cy-4}" fill="{TXT}" font-size="24" font-weight="800" text-anchor="middle" style="font-family:Syne,sans-serif">THC</text>')
    out.append(f'<text x="{cx}" y="{cy+18}" fill="{MUTED}" font-size="12" text-anchor="middle">layer 1</text>')
    out.append('</svg>')
    return '\n'.join(out)


def hemptrac_flow(w=830, h=200):
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="HempTRAC seed to sale record" style="{FONT}">', ARROW_DEF]
    steps = [('Seed', 'source, genetics'), ('Plant', 'GPS, counts'), ('Grow', 'inputs, culls'),
             ('Harvest', 'date, yield'), ('Lab test', 'test results'), ('Sale', 'buyer, payment')]
    gap = 18
    bw = (w - 5 * gap) / 6
    for i, (t, s) in enumerate(steps):
        x = i * (bw + gap)
        out.append(box(x, 40, bw, 84, t, s, col=G if i < 5 else Y))
        out.append(f'<g><rect x="{x+bw/2-48:.1f}" y="138" width="96" height="26" rx="13" fill="{B}" fill-opacity="0.18" stroke="{B}"/>'
                   f'<text x="{x+bw/2:.1f}" y="155" fill="{TXT}" font-size="12" text-anchor="middle">hash on chain</text></g>')
        if i < 5:
            out.append(arrow(x + bw + 2, 82, x + bw + gap - 3, 82))
    out.append(f'<text x="0" y="22" fill="{MUTED}" font-size="13" letter-spacing="0.08em">EACH STAGE LEAVES A PERMANENT, TIME STAMPED FINGERPRINT</text>')
    out.append('</svg>')
    return '\n'.join(out)


def roadmap(w=1000, h=330):
    stages = [('Built', 'December 2026', ['Quantum upgrade', 'Vault wallet', 'Script and cold vaults', 'Explorer and kits', 'Exchange guide'], G, True),
              ('Prove it', 'Next', ['Public testnet, 4+ weeks', 'Outside security audit', 'Reproducible builds', 'Bug bounty'], G, False),
              ('Upgrade', 'Mainnet', ['Genesis from snapshot', 'Seed nodes', 'Early stakers', 'Tracker updates'], B, False),
              ('Connect', 'After launch', ['Wrapped THC on Base', 'Komodo Wallet swaps', 'Exchange listings', 'Wallet connectors'], B, False),
              ('Build out', 'Ongoing', ['HempTRAC pilots', 'Contract calls from vaults', 'Hedged signing', 'Hardware signers'], Y, False)]
    bw, gap = 184, (w - 5 * 184) / 4
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Roadmap" style="{FONT}">', ARROW_DEF]
    for i, (t, when, items, c, done) in enumerate(stages):
        x = i * (bw + gap)
        out.append(f'<rect x="{x}" y="10" width="{bw}" height="{h-20}" rx="16" fill="{c}" fill-opacity="{0.16 if done else 0.07}" stroke="{c}" stroke-width="{2 if done else 1.2}" {"" if done else "stroke-dasharray=\"6 5\""}/>')
        out.append(f'<text x="{x+18}" y="44" fill="{MUTED}" font-size="12" letter-spacing="0.1em">{esc(when.upper())}</text>')
        out.append(f'<text x="{x+18}" y="74" fill="{TXT}" font-size="21" font-weight="800" style="font-family:Syne,sans-serif">{esc(t)}</text>')
        for k, it in enumerate(items):
            yy = 112 + k * 40
            mark = '✓' if done else '○'
            out.append(f'<text x="{x+18}" y="{yy}" fill="{c}" font-size="14" font-weight="700">{mark}</text>')
            out.append(f'<text x="{x+38}" y="{yy}" fill="{TXT}" font-size="13.5">{esc(it)}</text>')
        if i < 4:
            out.append(arrow(x + bw + 2, h / 2, x + bw + gap - 3, h / 2))
    out.append('</svg>')
    return '\n'.join(out)
