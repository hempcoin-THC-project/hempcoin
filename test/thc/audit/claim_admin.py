"""Can any user make themselves governance admin of the inherited Qtum DGP contract, and then change chain
parameters alone? Fresh regtest chain, one ordinary wallet."""
import importlib.util, os, shutil, time
spec = importlib.util.spec_from_file_location('t', '/home/claude/hempcoin/test/thc/thc_regtest.py'); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', '/home/claude/work/hempcoin/build/bin/qtumd'); t.ROOT = '/tmp/thcGOV'
shutil.rmtree(t.ROOT, ignore_errors=True); os.makedirs(t.ROOT)
DGP = '%040x' % 0x80
a = t.Node('G', 45); a.start()
try:
    t.ensure_wallet(a)
    addr = a.rpc('getnewaddress', '', 'legacy', wallet='w'); a.rpc('generatetoaddress', 2100, addr, 10_000_000)
    hexaddr = a.rpc('gethexaddress', addr)
    pad = lambda h: h.rjust(64, '0')
    isadmin = lambda: a.rpc('callcontract', DGP, '6b102c49' + pad(hexaddr))['executionResult']['output']
    print('before: isAdminKey =', isadmin())
    r = a.rpc('sendtocontract', DGP, '6fb81cbb', 0, 250000, 0.0000004, addr, wallet='w')   # setInitialAdmin()
    a.rpc('generatetoaddress', 1, addr, 10_000_000)
    print('setInitialAdmin tx', r['txid'][:16], 'confirmations', a.rpc('gettransaction', r['txid'], wallet='w')['confirmations'])
    print('after: isAdminKey =', isadmin())
    print('admin list', a.rpc('callcontract', DGP, '850d9758' + pad('0'))['executionResult']['output'][:200])
finally:
    a.stop()
