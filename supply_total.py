import sys, struct, collections
import os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,'shims')); sys.path.insert(1,os.path.join(H,'..'))
import parse_chainstate as p
d=open(sys.argv[1],'rb').read(); i=0; tot=0; cb_tot=0; n=0; maxh=0; best=None; cc_cb=0; cc_cb_n=0
while i<len(d):
    (a,)=struct.unpack_from('<I',d,i); k=d[i+4:i+4+a]; i+=4+a
    (b,)=struct.unpack_from('<I',d,i); v=d[i+4:i+4+b]; i+=4+b
    if k==b'B': best=v[::-1].hex(); continue
    if k[:1]!=b'c' or len(k)!=33: continue
    r=p.Reader(v); r.varint(); code=r.varint(); cb=code&1
    avail=[(code&2)!=0,(code&4)!=0]; mask=(code//8)+(0 if (code&6) else 1)
    while mask>0:
        ch=r.byte(); avail+=[bool(ch&(1<<q)) for q in range(8)]
        if ch: mask-=1
    outs=[(p.decompress_amount(r.varint()),p.read_script(r)) for av in avail if av]
    h=r.varint(); s=sum(x[0] for x in outs); tot+=s; n+=1; maxh=max(maxh,h)
print('best',best,'maxh',maxh,'txs',n,'total_sats',tot,'THC',f'{tot/1e8:,.8f}')
