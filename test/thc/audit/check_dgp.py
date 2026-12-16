"""Does the HempCoin chain carry Qtum's governance (DGP) contracts at 0x80 to 0x84? If a contract is there, its
admins could change block size, gas price and gas limits by vote. Checked on a fresh regtest chain."""
import os, sys, importlib.util, shutil
sys.path.insert(0, '/home/claude/hempcoin/test/thc')
spec = importlib.util.spec_from_file_location('t', '/home/claude/hempcoin/test/thc/thc_regtest.py'); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN); t.ROOT = '/tmp/thcGOV'
shutil.rmtree(t.ROOT, ignore_errors=True); os.makedirs(t.ROOT)
a = t.Node('G', 45); a.start()
try:
    t.ensure_wallet(a); addr = a.rpc('getnewaddress', '', 'legacy', wallet='w'); a.rpc('generatetoaddress', 600, addr, 10_000_000)
    for i in range(0x80, 0x86):
        ad = '%040x' % i
        try:
            info = a.rpc('getaccountinfo', ad); code = info.get('code', '')
            print(ad, 'CONTRACT PRESENT, code bytes', len(code) // 2)
        except RuntimeError as e:
            print(ad, 'no contract:', str(e)[:80])
    print("dgpinfo", a.rpc("getdgpinfo"))
    import json
    st = a.rpc("getstorage", "%040x" % 0x84)
    json.dump(st, open("/home/claude/audit/governance/storage_84.json","w"), indent=1)
    for i in range(0x80,0x85):
        st = a.rpc("getstorage", "%040x" % i); print(hex(i), "storage slots", sum(len(v) for v in st.values()))
finally:
    a.stop()
