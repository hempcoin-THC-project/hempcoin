# Patch M2: replace Appendix M with the KMD evidence version, update rows 34, P-6, P-7, add P-8, fix the January 2 date.
import json, re, sys
sys.argv = [sys.argv[0]]
exec(open('make_audit_body.py').read().split('\ntoc, parts = [], []')[0])
rep = open('report.md').read()
def table_rows(title):
    s = rep.split('## ' + title, 1)[1].split('\n## ', 1)[0]
    return [[c.strip() for c in ln.strip().strip('|').split('|')] for ln in s.split('\n') if ln.startswith('|') and not set(ln) <= set('|-: ')][1:]
def status_split(t):
    m = re.match(r'([A-Z][A-Z ]*[A-Z](?: (?:for|in|on|with|after)[^.:]*)?)[.:]?\s*(.*)', t)
    if not m or not m.group(1).split()[0].isupper(): return '', t
    st, rest = m.group(1), m.group(2)
    if ' (' in st:
        st, extra = st.split(' (', 1); rest = '(' + extra + (' ' + rest if rest else '')
    return st, rest
cls = lambda w: 'ok' if w.startswith(('PASS', 'FIXED', 'DONE', 'DECIDED', 'ADDRESSED')) else 'warm'
ck = {r[0]: r for r in table_rows('Exchange listing checklist')}
fd = {r[0]: r for r in table_rows('Findings and fixes')}
def ckrow(n):
    num, item, result = ck[n]; st, rest = status_split(result)
    return f'<tr>\n<td>{num}</td>\n<td>{inline(item)}</td>\n<td><span class="st {cls(st)}">{inline(st)}</span>{inline(rest)}</td>\n</tr>'
def frow(i):
    fid, sev, finding, status = fd[i]; st, rest = status_split(status)
    return f'<tr>\n<td>{fid}</td>\n<td><span class="sev {sev.split()[0].lower()}">{inline(sev)}</span></td>\n<td>{inline(finding)}</td>\n<td><span class="st {cls(st)}">{inline(st)}</span>{inline(rest)}</td>\n</tr>'
text = open('M.md').read(); title, body = text.split('\n', 1)
body = re.sub(r'\n## ([A-Z])\.(\d)', r'\n### \1.\2', '\n' + body)
sec_inner = (f'<div class="in"><div class="head"><div><h2>{inline(title.lstrip("# ").strip())}</h2></div><div></div></div>'
             f'<div class="bx audit">\n{md(body, hshift=0)}\n</div></div>')
kmd_li = [l for l in rep.split('\n') if l.startswith('* KMD chain: THC notarizations')][0][2:]
dates = json.load(open('/tmp/date_repl.json'))
patch = {'version': '2026-12-18-M2', 'm_inner': sec_inner, 'row34': ckrow('34'), 'p6': frow('P-6'), 'p7': frow('P-7'), 'p8': frow('P-8'),
         'kmd_li': '<li>' + inline(kmd_li) + '</li>\n',
         'replace': [[inline(a), inline(b)] for a, b in dates] + [[
             'The genesis rebuild from the old chain is done and matched to the satoshi.',
             'The genesis rebuild from the old chain is done and matched to the satoshi. The KMD chain confirms that chain up to block 3,031,350 (January 7, 2026); the blocks after it are finding P-8.']]}
json.dump(patch, open('audit_patch_M2.json', 'w'), ensure_ascii=False)
print('ok', len(json.dumps(patch)))
