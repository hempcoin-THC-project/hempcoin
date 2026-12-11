import csv,hashlib,json,os,struct
from decimal import Decimal
B58='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def dec(a):
    n=0
    for c in a: n=n*58+B58.index(c)
    b=n.to_bytes(25,'big'); return b[0],b[1:21]
E='/home/claude/thc/explorer/'
dorm=set(open(E+'dormant_since_2019.txt').read().split())
rows=[]
for r in csv.DictReader(open(E+'genesis_balances.csv')):
    o=int(Decimal(r['old_balance'])*100000000); b=int(Decimal(r['migration_bonus'])*100000000); n=int(Decimal(r['new_balance'])*100000000)
    rows.append((r['old_address'],r['new_address'],o,b,n,r['new_address'] in dorm))
H=sum(x[2] for x in rows); P=sum(x[3] for x in rows); T=sum(x[4] for x in rows)
assert H+P==T
# shards: key = hash160[:6], value u64 = old | plus1<<62 | dormant<<63
shards={i:[] for i in range(256)}
for oa,na,o,b,n,d in rows:
    v,h=dec(oa); q=o*P//H; plus=b-q; assert plus in (0,1),plus
    shards[h[0]].append((h[:6],o|(plus<<62)|(int(d)<<63)))
os.makedirs('bal',exist_ok=True)
for i,lst in shards.items():
    lst.sort()
    open(f'bal/{i:02x}.bin','wb').write(b''.join(k+struct.pack('<Q',v) for k,v in lst))
S=lambda x:round(x/1e8,2)
bal=sorted([x[4] for x in rows],reverse=True)
dm=[x for x in rows if x[5]]
top100=sorted(rows,key=lambda x:-x[4])[:100]
def band(v):
    t=v/1e8
    return 'Over 1M' if t>=1e6 else '100K to 1M' if t>=1e5 else '10K to 100K' if t>=1e4 else '1K to 10K' if t>=1e3 else '100 to 1K' if t>=100 else '1 to 100' if t>=1 else 'Under 1'
order=['Over 1M','100K to 1M','10K to 100K','1K to 10K','100 to 1K','1 to 100','Under 1']
tiers={k:[0,0] for k in order}; dt={k:[0,0] for k in order}
for x in rows:
    k=band(x[4]); tiers[k][0]+=1; tiers[k][1]+=x[4]
    if x[5]: dt[k][0]+=1; dt[k][1]+=x[4]
d=dict(holders_sats=H,pool_sats=P,total_sats=T,addresses=len(rows),
 ge1=sum(1 for v in bal if v>=1e8), ge1000=sum(1 for v in bal if v>=1000e8),
 dormant_addresses=len(dm),dormant_thc=S(sum(x[4] for x in dm)),
 top={str(k):round(sum(bal[:k])/T*100,2) for k in (10,100,1000,10000)},
 top100_dormant=sum(1 for x in top100 if x[5]), top100_dormant_thc=S(sum(x[4] for x in top100 if x[5])),
 tiers=[[k,tiers[k][0],S(tiers[k][1])] for k in order],
 dormant_tiers=[[k,dt[k][0],S(dt[k][1])] for k in order if dt[k][0]],
 median=S(bal[len(bal)//2]), multiplier=T/H)
json.dump(d,open('stats.json','w'),indent=1); print(json.dumps(d,indent=1))
