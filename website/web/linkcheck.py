import os,re,sys,html
from urllib.parse import urlparse,unquote
R=sys.argv[1]; bad=[]; ext=set()
ids={}
pages=[]
for d,_,fs in os.walk(R):
    for f in fs:
        if f.endswith('.html'):
            p=os.path.join(d,f); s=open(p).read(); pages.append((p,s))
            ids[os.path.normpath(p)]=set(re.findall(r'\bid="([^"]+)"',s))
for p,s in pages:
    s2=re.sub(r'<script.*?</script>','',s,flags=re.S)
    for attr,u in re.findall(r'\b(href|src)="([^"]*)"',s2):
        u=html.unescape(u)
        if u.startswith(('data:','mailto:','tel:','javascript:')): continue
        if u.startswith(('http://','https://')): ext.add(u); continue
        if u=='' : bad.append((p,u,'empty')); continue
        path,_,frag=u.partition('#'); path=path.split('?')[0]
        tgt=os.path.normpath(os.path.join(os.path.dirname(p),unquote(path))) if path else os.path.normpath(p)
        if os.path.isdir(tgt): tgt=os.path.join(tgt,'index.html')
        if not os.path.exists(tgt): bad.append((p,u,'missing file')); continue
        if frag and tgt.endswith('.html') and frag not in ids.get(os.path.normpath(tgt),set()): bad.append((p,u,'missing anchor'))
    for u in re.findall(r"location.replace\('([^']*)'",s):
        path=u.partition('#')[0]
        if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(p),path))): bad.append((p,u,'redirect target'))
for b in bad: print('BAD',os.path.relpath(b[0],R),b[1],b[2])
print(len(bad),'bad;',len(pages),'pages')
for u in sorted(ext): print('EXT',u[:120])
