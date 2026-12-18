#!/usr/bin/env python3
"""Build audit_patch.json: the additions from the Dec 16 to 18 audit work, in the live audit.html markup.

The live page (hempcoin.org/audit.html) has its own design and Dec 18 content. This patch only ADDS to it:
checklist rows 24 to 32, new findings, sections 11 and 12, Appendices A to K, nav links, and a few count updates.
apply_patch.js applies it to the live HTML in the browser.
"""
import json, re, sys
sys.argv = [sys.argv[0]]
exec(open('make_audit_body.py').read().split('\ntoc, parts = [], []')[0])  # reuse slug, inline, md

rep = open('report.md').read()


def table_rows(section_title):
    s = rep.split('## ' + section_title, 1)[1].split('\n## ', 1)[0]
    return [[c.strip() for c in ln.strip().strip('|').split('|')] for ln in s.split('\n')
            if ln.startswith('|') and not set(ln) <= set('|-: ')][1:]


def status_split(t):
    m = re.match(r'([A-Z][A-Z ]*[A-Z](?: (?:for|in|on|with|after)[^.:]*)?)[.:]?\s*(.*)', t)
    if not m or not m.group(1).split()[0].isupper():
        return '', t
    st, rest = m.group(1), m.group(2)
    if ' (' in st:
        st, extra = st.split(' (', 1)
        rest = '(' + extra + (' ' + rest if rest else '')
    return st, rest


def cls(word):
    return 'ok' if word.startswith(('PASS', 'FIXED', 'DONE', 'DECIDED', 'ADDRESSED')) else 'warm'


rows = []
for num, item, result in table_rows('Exchange listing checklist'):
    if int(num) < 24:
        continue
    st, rest = status_split(result)
    rows.append(f'<tr>\n<td>{num}</td>\n<td>{inline(item)}</td>\n<td><span class="st {cls(st)}">{inline(st)}</span>{inline(rest)}</td>\n</tr>')

new_ids = ('S-', 'N-', 'G-', 'W-', 'J-', 'K-')
frows = []
for fid, sev, finding, status in table_rows('Findings and fixes'):
    if not fid.startswith(new_ids):
        continue
    sc = sev.split()[0].lower()
    st, rest = status_split(status)
    frows.append(f'<tr>\n<td>{fid}</td>\n<td><span class="sev {sc}">{inline(sev)}</span></td>\n<td>{inline(finding)}</td>\n'
                 f'<td><span class="st {cls(st)}">{inline(st)}</span>{inline(rest)}</td>\n</tr>')


def band(sid, title, body, alt):
    return (f'<section class="band{" alt" if alt else ""}" id="{sid}"><div class="in"><div class="head"><div><h2>{inline(title)}</h2></div>'
            f'<div></div></div><div class="bx audit">\n{body}\n</div></div></section>\n')


sections, nav = [], []
for n, title in enumerate(['11. Live upgrade of the test network (December 16, 2026)', '12. Testing record, December 16 to 18, 2026']):
    body = rep.split('## ' + title, 1)[1].split('\n## ', 1)[0]
    sid = ['upgrade', 'record'][n]
    sections.append(band(sid, title, md(body, hshift=1), n % 2 == 0))
    nav.append((sid, ['Testnet upgrade', 'Dec 16 to 18 tests'][n]))
for k, L in enumerate('ABCDEFGHIJK'):
    f = [x for x in __import__('os').listdir('.') if x == L + '.md'][0]
    text = open(f).read()
    title, body = text.split('\n', 1)
    title = title.lstrip('# ').strip()
    body = re.sub(r'\n## ([A-Z])\.(\d)', r'\n### \1.\2', '\n' + body)
    sid = 'appendix-' + L.lower()
    sections.append(band(sid, title, md(body, hshift=0), k % 2 == 1))
    nav.append((sid, 'Appendix ' + L))

navhtml = '<p class="anav"><span>December 16 to 18 additions:</span>' + ''.join(f'<a href="#{s}">{inline(t)}</a>' for s, t in nav) + '</p>\n'

patch = {
    'version': '2026-12-18',
    'checklist_rows': '\n'.join(rows) + '\n',
    'finding_rows': '\n'.join(frows) + '\n',
    'sections': ''.join(sections),
    'nav': navhtml,
    'replace': [
        ['the 23 point exchange listing checklist', 'the 32 point exchange listing checklist'],
        ['<b>23</b><span>exchange listing checks covered', '<b>32</b><span>exchange listing checks covered'],
        ['The 23 things an exchange checks', 'The 32 things an exchange checks'],
        ['Seedling testnet build 17 and its fixes, plus the earlier testing record.',
         'Seedling testnet builds 17 to 19 and their fixes, the December 16 to 18 additions (sections 11 and 12 and Appendices A to K), plus the earlier testing record.'],
    ],
}
json.dump(patch, open('audit_patch.json', 'w'), ensure_ascii=False)
print(len(rows), 'checklist rows;', len(frows), 'findings;', len(sections), 'sections;', len(json.dumps(patch)), 'bytes')
