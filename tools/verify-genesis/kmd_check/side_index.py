import sys, struct, hashlib, pickle, glob, datetime
sys.path.insert(0,'.'); from blkscan import blocks, varint
dsha=lambda b: hashlib.sha256(hashlib.sha256(b).digest()).digest()[::-1].hex()
M=pickle.load(open('hmap.pkl','rb'))  # height->(hash,t,file,prev)
# side chain: walk from max height
top=max(M); side={}
byhash={v[0]:(h,v) for h,v in M.items()}
h=top
while h in M:
    side[M[h][0]]=h; p=M[h][3]
    if p in byhash: h=byhash[p][0]
    else: break
print('side chain from',min(side.values()),'to',max(side.values()))
main=pickle.load(open('txidx.pkl','rb'))
rows=[]
for f in sorted(glob.glob('/mnt/user-data/uploads/blocks/blk*.dat')):
  for m,blk in blocks(f):
    n,o=varint(blk,140); o+=n; hh=dsha(blk[:o])
    if hh not in side: continue
    H=side[hh]
    if H<2974010: continue
    t=struct.unpack_from('<I',blk,100)[0]
    ntx,o=varint(blk,o)
    for k in range(ntx):
        s=o; ver=struct.unpack_from('<I',blk,o)[0]; o+=4; ov=ver>>31; v=ver&0x7fffffff
        if ov: o+=4
        nin,o=varint(blk,o); ins=[]
        for _ in range(nin): ins.append((blk[o:o+32][::-1].hex(),struct.unpack_from('<I',blk,o+32)[0])); o+=36; l,o=varint(blk,o); o+=l+4
        nout,o=varint(blk,o); outs=[]
        for _ in range(nout):
            val=struct.unpack_from('<q',blk,o)[0]; o+=8; l,o=varint(blk,o); outs.append((val,blk[o:o+l].hex())); o+=l
        o+=4
        if ov and v>=3: o+=4
        if ov and v>=4:
            o+=8; ns,o=varint(blk,o); o+=ns*384; no,o=varint(blk,o); o+=no*948
        if v>=2:
            nj,o=varint(blk,o); o+=nj*(1698 if (ov and v>=4) else 1802)
            if nj: o+=96
        txid=dsha(blk[s:o])
        rows.append((H,t,k==0,txid,txid in main,ins,outs))
pickle.dump(rows,open('side_index.pkl','wb'))
print('txs',len(rows),'coinbase',sum(r[2] for r in rows),'non-coinbase',sum(not r[2] for r in rows),'non-coinbase also on notarized',sum((not r[2]) and r[4] for r in rows))
