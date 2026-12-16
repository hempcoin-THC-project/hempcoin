"""After claiming admin with setInitialAdmin(), can one user alone change the chain's block size?
Params contract: returns 600,000 for getBlockSize() and also stores it in slot 0 (both DGP read modes)."""
import importlib.util, os, shutil
spec = importlib.util.spec_from_file_location('t', '/home/claude/hempcoin/test/thc/thc_regtest.py'); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', '/home/claude/work/hempcoin/build/bin/qtumd'); t.ROOT = '/tmp/thcGOV'
shutil.rmtree(t.ROOT, ignore_errors=True); os.makedirs(t.ROOT)
BS = '%040x' % 0x81
INIT = '620927c0600055' + '600c6013600039600c6000f3' + '620927c060005260206000f3'
a = t.Node('G', 45); a.start()
pad = lambda h: h.rjust(64, '0')
try:
    t.ensure_wallet(a)
    addr = a.rpc('getnewaddress', '', 'legacy', wallet='w'); a.rpc('generatetoaddress', 2100, addr, 10_000_000)
    hexaddr = a.rpc('gethexaddress', addr)
    print('block size before', a.rpc('getdgpinfo')['maxblocksize'])
    a.rpc('sendtocontract', BS, '6fb81cbb', 0, 250000, 0.0000004, addr, wallet='w'); a.rpc('generatetoaddress', 1, addr, 10_000_000)
    c = a.rpc('createcontract', INIT, 250000, 0.0000004, addr, wallet='w'); a.rpc('generatetoaddress', 1, addr, 10_000_000)
    params = c['address']; print('params contract', params, 'returns', a.rpc('callcontract', params, '92ac3c62')['executionResult']['output'][-8:])
    a.rpc('sendtocontract', BS, 'bf5f1e83' + pad(params) + pad('2'), 0, 500000, 0.0000004, addr, wallet='w')  # addAddressProposal(params, 2)
    a.rpc('generatetoaddress', 5, addr, 10_000_000)
    after = a.rpc('getdgpinfo')['maxblocksize']
    print('block size after', after)
    print('RESULT: one user changed the block size alone' if after == 600000 else 'RESULT: block size not changed by one admin')
finally:
    a.stop()
