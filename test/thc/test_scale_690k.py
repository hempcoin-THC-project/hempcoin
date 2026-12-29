#!/usr/bin/env python3
"""Scale test (build 22, Dec 28 2026): a chain with 690,127 old style coins, one per address, like the snapshot.

Mainnet starts with 690,127 carried over addresses. This builds that many on regtest (each a distinct P2PKH
address, paid in transactions of 2,500 outputs), then measures what a node and wallet do with them:

Z1 the coin set holds at least 690,127 coins
Z2 the node restarts with that coin set (time, memory)
Z3 the vault staker's full scan with that coin set (time); it now runs once at start, not every 20 blocks
Z4 looking up one address (scantxoutset) stays usable
Z5 a restore from 24 words rescans the whole chain (reads every block for recovery records): time
Z6 the wallet's vault coins among them are all found by the restore
Limits are generous on purpose: they catch something going badly wrong on a 2 core test machine, and the
times are printed for the record.
Usage: HEMPCOIND=/path/to/qtumd python3 test_scale_690k.py   (N=690127 by default; set N for a quicker run)
"""
import hashlib, os, sys, time, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
N = int(os.environ.get('N', '690127'))
PER_TX = 2500
A58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def b58check(payload):
    data = payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(data, 'big')
    s = ''
    while n: n, r = divmod(n, 58); s = A58[r] + s
    return '1' * (len(data) - len(data.lstrip(b'\0'))) + s


def b58decode(s):
    n = 0
    for c in s: n = n * 58 + A58.index(c)
    return n.to_bytes(25, 'big')


def rss_mb(pid):
    try:
        for line in open(f'/proc/{pid}/status'):
            if line.startswith('VmRSS:'): return int(line.split()[1]) // 1024
    except Exception:
        return -1


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-dbcache=300', '-maxmempool=1000']
    a.start()
    times = {}
    try:
        t.ensure_wallet(a)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        prefix = b58decode(mine)[0:1]
        ntx = (N + PER_TX - 1) // PER_TX
        a.rpc('generatetoaddress', ntx + 600, mine, 10_000_000)

        # A vault coin hidden among them (from the 24 words of the wallet)
        vault = a.rpc('getnewvaultaddress', '', wallet='w')
        a.rpc('sendtoaddress', vault, 777, wallet='w')
        words = a.rpc('getvaultphrase', wallet='w')

        t0 = time.time()
        coinbases = [u for u in a.rpc('listunspent', 1, 9999999, [mine], wallet='w') if u['amount'] >= PER_TX + 10]
        coinbases.sort(key=lambda u: -u['amount'])
        made = 0
        for i in range(ntx):
            k = min(PER_TX, N - made)
            outs = {}
            for j in range(k):
                h = hashlib.new('ripemd160', hashlib.sha256(f'snapshot address {made + j}'.encode()).digest()).digest()
                outs[b58check(prefix + h)] = 1
            u = coinbases[i]
            outs[mine] = round(u['amount'] - k - 1, 8)   # 1 THC fee is plenty
            raw = a.rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], outs)
            signed = a.rpc('signrawtransactionwithwallet', raw, wallet='w')['hex']
            a.rpc('sendrawtransaction', signed, 0)
            made += k
            if a.rpc('getmempoolinfo')['size'] >= 40:
                a.rpc('generatetoaddress', 1, mine, 10_000_000)
        while a.rpc('getmempoolinfo')['size'] > 0:
            a.rpc('generatetoaddress', 1, mine, 10_000_000)
        times['build'] = time.time() - t0
        t.log(f'built {made} coins in {times["build"]:.0f} s, height {a.rpc("getblockcount")}')

        t0 = time.time()
        info = a.rpc('gettxoutsetinfo', 'none')
        times['txoutsetinfo'] = time.time() - t0
        t.check('Z1 the coin set holds the snapshot sized coins', info['txouts'] >= N, f"{info['txouts']} coins, {info['disk_size'] // 2**20} MB on disk, {times['txoutsetinfo']:.1f} s to count")

        a.stop()
        t0 = time.time()
        a.start()
        times['restart'] = time.time() - t0
        t.ensure_wallet(a)
        t.check('Z2 the node restarts with that coin set', times['restart'] < 300, f"{times['restart']:.1f} s, memory {rss_mb(a.proc.pid)} MB")

        seed = None
        for s in a.rpc('getvaultstakingseeds', wallet='w'):
            seed = s
        t0 = time.time()
        a.rpc('startvaultstaking', a.rpc('getvaultstakingseeds', wallet='w'))
        end = time.time() + 900
        while time.time() < end and a.rpc('getvaultstakinginfo')['full_scans'] < 1:
            time.sleep(0.5)
        while time.time() < end and a.rpc('getvaultstakinginfo')['coins'] < 1:
            time.sleep(0.5)
        times['staker_scan'] = time.time() - t0
        st = a.rpc('getvaultstakinginfo')
        t.check('Z3 the staker full scan with that coin set', st['coins'] >= 1 and times['staker_scan'] < 600,
                f"{times['staker_scan']:.1f} s, found {st['coins']} vault coin(s)")
        a.rpc('stopvaultstaking')

        t0 = time.time()
        h = hashlib.new('ripemd160', hashlib.sha256(b'snapshot address 12345').digest()).digest()
        found = a.rpc('scantxoutset', 'start', [f'addr({b58check(prefix + h)})'])
        times['scan_one'] = time.time() - t0
        t.check('Z4 looking up one address', len(found['unspents']) == 1 and times['scan_one'] < 300, f"{times['scan_one']:.1f} s")

        a.rpc('createwallet', 'r', False, True)
        a.rpc('restorevaultphrase', words, wallet='r')
        t0 = time.time()
        a.rpc('rescanblockchain', wallet='r')
        times['restore_rescan'] = time.time() - t0
        bal = a.rpc('getbalance', wallet='r')
        want = sum(u['amount'] for u in a.rpc('listunspent', 0, wallet='w') if u['scriptPubKey'].startswith('5220'))
        t.check('Z5 restore from words rescans the whole chain', times['restore_rescan'] < 900, f"{times['restore_rescan']:.1f} s over {a.rpc('getblockcount')} blocks")
        t.check('Z6 the vault coins among them are found by the restore', abs(bal - want) < 1e-8 and want >= 777, f'balance {bal}, vault coins {want}')
        t.log('times: ' + ', '.join(f'{k} {v:.1f} s' for k, v in times.items()) + f', memory {rss_mb(a.proc.pid)} MB')
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
