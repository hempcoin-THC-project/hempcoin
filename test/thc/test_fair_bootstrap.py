#!/usr/bin/env python3
"""Fair bootstrap (audit L-5, B24-3) on a private regtest node.

Bootstrap block h may not be timestamped before start + (h - first) * spacing, nor ahead of the clock. So nobody can
make the bootstrap before the published start, or faster than the published pace, and a chain made early is refused.

Checks
  The node refuses to make a bootstrap block before its time and says how long to wait.
  Blocks made on time carry their scheduled timestamps, and the bootstrap takes the published pace.
  Attacks (hand built, valid proof of work): a block timestamped before its slot is refused for good
  (bootstrap-too-early); a block timestamped ahead of the clock is refused (time-too-new).
"""
import base64, hashlib, json, os, shutil, struct, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_fairboot_test'
PORT = 18991
AUTH = base64.b64encode(b'u:p').decode()
SPACING = 6
LASTPOW = 10
results = []


def rpc(method, *params):
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}', json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
    try:
        out = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e:
        out = json.loads(e.read())
    if out.get('error'): raise RuntimeError(out['error']['message'])
    return out['result']


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def sha256d(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


HEADER_FIXED = 4 + 32 + 32 + 4 + 4 + 4 + 32 + 32 + 36


def retime(raw, new_time):
    """Same block with another timestamp and a fresh valid proof of work (regtest target)."""
    hdr = bytearray(raw[:HEADER_FIXED])
    assert raw[HEADER_FIXED] == 0  # proof of work blocks carry no signature
    struct.pack_into('<I', hdr, 68, new_time)
    bits = struct.unpack_from('<I', hdr, 72)[0]
    target = (bits & 0xffffff) << (8 * ((bits >> 24) - 3))
    for nonce in range(1 << 24):
        struct.pack_into('<I', hdr, 76, nonce)
        if int.from_bytes(sha256d(bytes(hdr) + b'\x00')[::-1], 'big') <= target:
            return bytes(hdr) + raw[HEADER_FIXED:]
    raise RuntimeError('no nonce found')


def mine_one(addr, timeout=60):
    t = time.time()
    while time.time() - t < timeout:
        try:
            return rpc('generatetoaddress', 1, addr, 10_000_000)[0]
        except RuntimeError as e:
            if 'can not be made yet' not in str(e): raise
            time.sleep(0.5)
    raise RuntimeError('bootstrap block not made in time')


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    start = int(time.time()) + 15
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p', '-server',
                          '-listen=0', '-printtoconsole=0', '-staking=0', '-rescuemine=0', f'-thclastpowblock={LASTPOW}',
                          f'-thcbootstrapstart={start}', f'-thcbootstrapspacing={SPACING}'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w')
        addr = rpc('getnewaddress', '', 'legacy')
        try:
            rpc('generatetoaddress', 1, addr, 10_000_000)
            early = 'made'
        except RuntimeError as e:
            early = str(e)
        check('the node will not make a bootstrap block before the published start, and says how long to wait',
              'can not be made yet' in early and 'seconds' in early and rpc('getblockcount') == 0, early[:100])

        t0 = time.time()
        for _ in range(4):
            mine_one(addr)
        times = [rpc('getblockheader', rpc('getblockhash', h))['time'] for h in range(1, 5)]
        check('bootstrap blocks carry their scheduled timestamps', times == [start + (h - 1) * SPACING for h in range(1, 5)], f'{times} start {start}')
        check('the bootstrap keeps the published pace', time.time() - t0 >= 3 * SPACING - 1, f'{time.time() - t0:.1f} s for 4 blocks')

        # Attack: a block before its slot. Take block 4, move its time one second before its slot, re-mine it.
        h4 = rpc('getblockhash', 4)
        raw4 = bytes.fromhex(rpc('getblock', h4, 0))
        rpc('invalidateblock', h4)
        bad = retime(raw4, start + 3 * SPACING - 1)
        r = rpc('submitblock', bad.hex())
        check('attack: a bootstrap block timestamped before its slot is refused', r is not None and 'bootstrap-too-early' in str(r) and rpc('getblockcount') == 3, str(r))
        # Attack: a block ahead of the clock (its slot is satisfied, but the time is in the future).
        fut = retime(raw4, int(time.time()) + 600)
        r = rpc('submitblock', fut.hex())
        check('attack: a bootstrap block timestamped ahead of the clock is refused', r is not None and 'time-too-new' in str(r) and rpc('getblockcount') == 3, str(r))
        rpc('reconsiderblock', h4)
        check('the honest block 4 is still good', rpc('getbestblockhash') == h4)

        while rpc('getblockcount') < LASTPOW:
            mine_one(addr)
        times = [rpc('getblockheader', rpc('getblockhash', h))['time'] for h in range(1, LASTPOW + 1)]
        check('every bootstrap block is at or after its slot', all(t >= start + i * SPACING for i, t in enumerate(times)), str(times))
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
