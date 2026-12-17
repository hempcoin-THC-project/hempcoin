#!/usr/bin/env python3
"""Render the chain audit report and appendices A to C into the body of hempcoin.org/audit.html.

Uses the same small markdown renderer and CSS classes as website/web/make_site.py (md, inline, .md, table.jt, .toc2),
so the page matches the rest of the site once it is wrapped in the live site's header and footer.
"""
import html, re, sys

SRC = sys.argv[1:] or ['report.md', 'A.md', 'B.md', 'C.md']


def slug(t):
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:48]


def inline(t):
    t = html.escape(t, quote=False).replace('\\_', '_')
    t = re.sub(r'`([^`]+)`', lambda m: '<code>' + m.group(1) + '</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
    return t


def md(text, hshift=1, toc=None):
    lines = [re.sub(r'^\* ', '- ', ln) for ln in text.split('\n')]
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        m = re.match(r'(#+) (.*)', ln)
        if m:
            lvl = min(len(m.group(1)) + hshift, 4)
            sid = slug(m.group(2))
            if toc is not None and lvl == 3: toc.append((sid, m.group(2)))
            out.append(f'<h{lvl} id="{sid}">{inline(m.group(2))}</h{lvl}>'); i += 1; continue
        if ln.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
            hdr, body_rows = rows[0], [r for r in rows[1:] if not set(''.join(r)) <= set('-: ')]
            out.append('<div style="overflow-x:auto"><table class="jt"><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in hdr) + '</tr>' +
                       ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in body_rows) + '</table></div>')
            continue
        if re.match(r'\d+\. ', ln):
            items = []
            while i < len(lines) and (re.match(r'\d+\. ', lines[i]) or (lines[i].startswith('   ') and items)):
                if re.match(r'\d+\. ', lines[i]): items.append(re.sub(r'^\d+\. ', '', lines[i]))
                else: items[-1] += ' ' + lines[i].strip()
                i += 1
            out.append('<ol>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ol>'); continue
        if ln.startswith('- '):
            items = []
            while i < len(lines) and (lines[i].startswith('- ') or (lines[i].startswith('  ') and items)):
                if lines[i].startswith('- '): items.append(lines[i][2:])
                else: items[-1] += ' ' + lines[i].strip()
                i += 1
            out.append('<ul>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ul>'); continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r'(#+ |\||\d+\. |- )', lines[i]):
            para.append(lines[i]); i += 1
        out.append('<p>' + inline(' '.join(para)) + '</p>')
    return '\n'.join(out)


toc, parts = [], []
for n, f in enumerate(SRC):
    text = open(f).read()
    if n == 0:
        text = text.split('\n', 1)[1]                       # the page hero carries the title
    else:
        text = text.replace('# Appendix', '## Appendix', 1)  # appendices sit at the same level as sections
        text = re.sub(r'\n## ([A-C])\.(\d)', r'\n### \1.\2', text)
    parts.append(md(text, hshift=1, toc=toc))

hero = '''<section class="hero" style="min-height:auto;padding-top:9rem"><div class="hero-content">
<div class="pill"><div class="dot"></div>Chain audit · December 2026</div>
<h1>The HempCoin chain, checked in the open</h1>
<p class="hero-sub">Supply cap proved for every block, jackpot fairness, consensus attacks, fuzzing, an independent code review,
the same coins on Windows, macOS and Linux, and every finding with its fix. Every check has its script and raw output, so anyone can run it again.</p>
<div class="btns"><a class="btn-p" href="downloads/THC_Chain_Audit.md">Download the report</a><a class="btn-o" href="downloads/THC_Exchange_Integration_Guide.md">Exchange guide</a><a class="btn-o" href="security.html">Bridge reviews</a></div>
</div></section>
<hr class="div">
'''
warn = '''<div class="warn" style="border-color:rgba(210,142,5,.6);background:rgba(70,50,10,.35);color:#ffe3a8"><b style="color:#ffcc66">Where things stand.</b>
This is an in house audit: machine checks, math proofs, attack tests, fuzzing and an independent code review by a reviewer that had never seen the code.
An outside audit firm reviews the chain before mainnet, and its report will be published here too.</div>
'''
pills = '<div class="toc2">' + ''.join(f'<a href="#{sid}">{inline(t)}</a>' for sid, t in toc) + '</div>'
body = hero + '<section class="bx"><div class="md">\n' + warn + pills + '\n' + '\n'.join(parts) + '\n</div></section>\n'
open('audit_body.html', 'w').write(body)
print(len(body), 'bytes;', len(toc), 'sections')
