import pickle, hashlib, datetime, collections
rows=pickle.load(open('side_index.pkl','rb')); main=pickle.load(open('txidx.pkl','rb'))
A='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def b58(b):
    n=int.from_bytes(b,'big'); s=''
    while n: n,r=divmod(n,58); s=A[r]+s
    return '1'*(len(b)-len(b.lstrip(b'\0')))+s
def addr(sc):
    b=bytes.fromhex(sc)
    if len(b)==25 and b[:3]==b'\x76\xa9\x14': h=b[3:23]
    elif b and b[-1]==0xac and len(b) in (35,67): h=hashlib.new('ripemd160',hashlib.sha256(b[1:-1]).digest()).digest()
    else: return 'other:'+sc[:20]
    p=bytes([60])+h; return b58(p+hashlib.sha256(hashlib.sha256(p).digest()).digest()[:4])
outs={r[3]:r[6] for r in rows}
def prev(txid,n):
    if txid in outs: o=outs[txid]
    elif txid in main: o=main[txid][2]
    else: return None
    return o[n] if n<len(o) else None
C=1e8; big=[]; stats=collections.Counter()
for H,t,cb,txid,onmain,ins,os_ in rows:
    if cb or onmain: continue
    ia=set(); iv=0; unk=0
    for p,n in ins:
        x=prev(p,n)
        if x is None: unk+=1; continue
        ia.add(addr(x[1])); iv+=x[0]
    to_others=sum(v for v,s in os_ if addr(s) not in ia)
    tot=sum(v for v,s in os_)
    stats['txs']+=1
    if to_others==0 and not unk: stats['self']+=1; continue
    stats['to_others']+=1
    if to_others>=1000*C or (unk and tot>=1000*C):
        big.append((to_others/C,tot/C,H,datetime.datetime.utcfromtimestamp(t).date(),txid,sorted(ia),[(addr(s),v/C) for v,s in os_ if addr(s) not in ia],unk))
print(stats)
big.sort(reverse=True)
print('side branch only txs sending >=1000 THC to another address:',len(big),'total',round(sum(b[0] for b in big),2))
for b in big: print(f"{b[0]:>14,.2f} to others | h {b[2]} {b[3]} | {b[4][:16]} | from {','.join(a[:10] for a in b[5])} | to {[(a[:10],round(v,2)) for a,v in b[6]][:4]} unk_in={b[7]}")
allx=[]
for H,t,cb,txid,onmain,ins,os_ in rows:
    if cb or onmain: continue
    ia=set(); unk=0
    for p,n in ins:
        x=prev(p,n)
        if x is None: unk+=1; continue
        ia.add(addr(x[1]))
    to=sum(v for v,s in os_ if addr(s) not in ia)
    if to: allx.append((to/C,H,txid,unk))
allx.sort(reverse=True)
print('transfers to others: count',len(allx),'total THC',round(sum(a[0] for a in allx),2),'largest',[ (round(a[0],2),a[1],a[2][:12]) for a in allx[:10]])
import bisect
for lim in (1,10,100,500): print('>=',lim,sum(a[0]>=lim for a in allx))
print('unknown-input txs',sum(1 for a in allx if a[3]))
# reverse: notarized-chain txs after split not on side branch
sidet={r[3] for r in rows}
rev=[]
for txid,(H,ins,os_) in main.items():
    if H<2974010 or H>3031022 or txid in sidet: continue
    if ins and ins[0][0]=='0'*64: continue
    ia=set()
    for p,n in ins:
        x=main.get(p)
        if x and n<len(x[2]): ia.add(addr(x[2][n][1]))
    to=sum(v for v,s in os_ if addr(s) not in ia)
    if to>=1000*C: rev.append((to/C,H,txid,sorted(ia),[(addr(s),v/C) for v,s in os_ if addr(s) not in ia]))
rev.sort(reverse=True)
print('notarized-only transfers >=1000 THC:',len(rev))
for r in rev: print(f"{r[0]:>14,.2f} | h {r[1]} | {r[2][:16]} | from {[a[:12] for a in r[3]]} | to {[(a[:12],round(v,2)) for a,v in r[4]][:4]}")
