#!/usr/bin/env python3
"""anchor.py and verify_anchors.py end to end. A second regtest node stands in for Bitcoin Core
(same RPC calls: createrawtransaction with data, fundrawtransaction, signrawtransactionwithwallet)."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, '/home/claude/thc/anchor')
from anchor import rpc

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
results = []
def check(n, ok, d=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + n + (f'  ({d})' if d else ''), flush=True)

procs = []
def start(dd, port):
    shutil.rmtree(dd, ignore_errors=True); os.makedirs(dd)
    procs.append(subprocess.Popen([QTUMD, '-regtest', f'-datadir={dd}', f'-rpcport={port}', '-rpcuser=u', '-rpcpassword=p',
                                   '-server', '-listen=0', '-staking=0', '-txindex', '-printtoconsole=0', '-fallbackfee=0.01']))
    url = f'http://u:p@127.0.0.1:{port}'
    for _ in range(60):
        try: rpc(url, 'getblockcount'); break
        except Exception: time.sleep(1)
    return url

THC = start('/tmp/anc_thc', 18981)
BTC = start('/tmp/anc_btc', 18982)
try:
    rpc(THC, 'createwallet', 'w'); a = rpc(THC + '/wallet/w', 'getnewaddress')
    rpc(THC, 'generatetoaddress', 1300, a)
    rpc(BTC, 'createwallet', 'anchor'); b = rpc(BTC + '/wallet/anchor', 'getnewaddress')
    rpc(BTC, 'generatetoaddress', 2100, b)
    os.chdir('/tmp'); open('/tmp/anchors.txt', 'w').close()
    r = subprocess.run([sys.executable, '/home/claude/thc/anchor/anchor.py', '--thc', THC, '--btc', BTC + '/wallet/anchor', '--out', '/tmp/anchors.txt', '--fee-rate', '500'], capture_output=True, text=True)
    check('anchor.py writes an anchor', r.returncode == 0 and 'anchored THC block 700' in r.stdout, (r.stdout + r.stderr).strip()[-120:])
    rpc(BTC, 'generatetoaddress', 6, b)
    v = subprocess.run([sys.executable, '/home/claude/thc/anchor/verify_anchors.py', '--thc', THC, '--btc', BTC, '--file', '/tmp/anchors.txt'], capture_output=True, text=True)
    check('verify_anchors.py confirms it on the Bitcoin stand in', v.returncode == 0 and 'VERIFIED 700' in v.stdout, v.stdout.strip()[:120])
    line = open('/tmp/anchors.txt').read().split()
    open('/tmp/anchors_bad.txt', 'w').write(f"{line[0]} {'ab'*32} {line[2]}\n")
    v = subprocess.run([sys.executable, '/home/claude/thc/anchor/verify_anchors.py', '--thc', THC, '--btc', BTC, '--file', '/tmp/anchors_bad.txt'], capture_output=True, text=True)
    check('a forged anchor line is caught', v.returncode == 1 and 'FAILED' in v.stdout)
    open('/tmp/anchors_young.txt', 'w').write(open('/tmp/anchors.txt').read())
    v = subprocess.run([sys.executable, '/home/claude/thc/anchor/verify_anchors.py', '--thc', THC, '--btc', BTC, '--file', '/tmp/anchors.txt', '--min-conf', '100'], capture_output=True, text=True)
    check('an anchor without enough Bitcoin confirmations is not trusted', v.returncode == 1)
finally:
    for u in (THC, BTC):
        try: rpc(u, 'stop')
        except Exception: pass
    for p in procs: p.wait(timeout=60)
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
