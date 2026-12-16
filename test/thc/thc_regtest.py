#!/usr/bin/env python3
"""HempCoin regtest harness plus sync, split and clock tests. Other test_*.py files here import it.
Set HEMPCOIND to the node binary (default: build/bin/qtumd in the repo).

Regtest runs with -reduceblocktimeheight=1000000 so the stake maturity and the reorg limit are 500 blocks,
the same numbers as THC testnet and mainnet. Mock time stands in for hours passing.

S1  node off, network moves 500+ blocks, staked by a coin made after the node stopped, node restarts
    while its last block is under 12 hours old  -> expected stuck (the bug Tim hit)
S1b same node restarted after 13 hours           -> expected catches up (the workaround)
S2  node off, network stakes with coins the node already knows (under 500 blocks behind) -> expected fine
S3  node stays running but loses its connection (computer asleep), 13 hours pass, network moves 500+
    blocks with a new coin, connection returns   -> tells us if the 12 hour workaround saves a sleeping wallet
S4a network split for 100 blocks, rejoin         -> expected one chain
S4b network split for 600 blocks (over the 500 limit), rejoin -> tells us if the halves heal
S5  node clock 10 and 60 seconds slow while blocks are staked -> does it follow the chain
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request, urllib.error

BIN = os.environ.get('HEMPCOIND', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'build', 'bin', 'qtumd'))
ROOT = os.environ.get('THC_ROOT', '/tmp/thcT')
RESULTS = []


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def check(name, ok, detail=''):
    RESULTS.append((name, ok, detail))
    log(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''))


class Node:
    def __init__(self, name, idx, extra=()):
        base = int(os.environ.get('THC_PORT_BASE', '19100')); self.name, self.rpcport, self.p2p = name, base + idx, base + 100 + idx
        self.dd = f'{ROOT}/{name}'
        self.extra = list(extra)
        self.proc = None
        self.auth = base64.b64encode(b'u:p').decode()

    def start(self, mock=None, more=()):
        os.makedirs(self.dd, exist_ok=True)
        args =[BIN, '-regtest', f'-datadir={self.dd}', f'-rpcport={self.rpcport}', f'-port={self.p2p}',
                '-bind=127.0.0.1', '-listen=1', '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0',
                '-fallbackfee=0.01', '-staking=0', '-rescuemine=0', '-dnsseed=0', '-fixedseeds=0', '-discover=0',
                '-reduceblocktimeheight=1000000', '-debug=net', '-debug=validation'] + self.extra + list(more)
        if mock: args.append(f'-mocktime={int(mock)}')
        self.proc = subprocess.Popen(args)
        for _ in range(180):
            try:
                self.rpc('getblockcount'); return
            except Exception:
                time.sleep(1)
        raise RuntimeError(f'{self.name} did not start')

    def stop(self):
        if not self.proc: return
        try: self.rpc('stop')
        except Exception: pass
        try: self.proc.wait(120)
        except Exception: self.proc.kill()
        self.proc = None

    def rpc(self, method, *params, wallet=None):
        url = f'http://127.0.0.1:{self.rpcport}' + (f'/wallet/{wallet}' if wallet else '')
        req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Basic ' + self.auth})
        try:
            out = json.load(urllib.request.urlopen(req, timeout=900))
        except urllib.error.HTTPError as e:
            out = json.loads(e.read())
        if out.get('error'): raise RuntimeError(f"{self.name} {method}: {out['error']['message']}")
        return out['result']

    def height(self): return self.rpc('getblockcount')
    def tip_time(self): return self.rpc('getblockheader', self.rpc('getbestblockhash'))['time']
    def ibd(self): return self.rpc('getblockchaininfo')['initialblockdownload']

    def connect(self, other):
        try: self.rpc('addnode', f'127.0.0.1:{other.p2p}', 'onetry')
        except Exception as e: log('connect', e)

    def disconnect_all(self):
        for p in self.rpc('getpeerinfo'):
            try: self.rpc('disconnectnode', '', p['id'])
            except Exception: pass

    def log_count(self, text):
        try:
            with open(f'{self.dd}/regtest/debug.log', errors='ignore') as f:
                return sum(1 for line in f if text in line)
        except FileNotFoundError:
            return 0


def set_mock(nodes, t):
    for n in nodes:
        if n.proc: n.rpc('setmocktime', int(t))


def walk(nodes, pred, timeout=300, step=1.0, lead=None, ahead=20):
    """Walk mock time forward from the leading node's tip until pred() is true."""
    lead = lead or nodes[0]
    t = time.time()
    mock = 0
    while time.time() - t < timeout:
        if pred(): return True
        mock = max(mock + 16, lead.tip_time() + ahead)   # keep time moving so stakers get new tries
        set_mock(nodes, mock)
        time.sleep(step)
    return pred()


def fresh(names):
    shutil.rmtree(ROOT, ignore_errors=True); os.makedirs(ROOT)
    return [Node(n, i) for i, n in enumerate(names)]


def ensure_wallet(n):
    if 'w' in n.rpc('listwallets'): return
    try: n.rpc('createwallet', 'w')
    except RuntimeError as e:
        if 'already exists' not in str(e): raise
        if 'w' not in n.rpc('listwallets'): n.rpc('loadwallet', 'w')


def base_chain(a, n_blocks=600):
    """Funded wallet on node a, n_blocks of proof of work."""
    ensure_wallet(a)
    addr = a.rpc('getnewaddress', '', 'legacy', wallet='w')
    a.rpc('generatetoaddress', n_blocks, addr, 10_000_000)
    return addr


def stake_blocks(a, seed, count, others=(), timeout=900):
    a.rpc('startvaultstaking', [seed])
    start = a.height()
    ok = walk([a, *others], lambda: a.rpc('getvaultstakinginfo')['blocks_staked'] >= count, timeout=timeout, lead=a)
    a.rpc('stopvaultstaking')
    return ok, a.height() - start


def fund_vault(a, addr, amount=5000):
    v = a.rpc('createquantumvault')
    for _ in range(8):                      # several coins, since a coin rests 500 blocks after it stakes
        a.rpc('sendtoaddress', v['address'], amount, wallet='w')
    a.rpc('generatetoaddress', 1, addr, 10_000_000)
    return v


# ---------------------------------------------------------------- S1, S1b, S2
def test_offline_restart():
    a, b = fresh(['A', 'B'])
    now = int(time.time())
    a.start(mock=now); b.start(mock=now)
    try:
        addr = base_chain(a, 600)
        # S2 setup: a vault funded while B is online, so B knows the coin
        v_known = fund_vault(a, addr)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        set_mock([a, b], a.tip_time() + 10)
        b.connect(a)
        ok = walk([a, b], lambda: b.height() == a.height(), timeout=300)
        check('setup: B synced with A', ok, f'A {a.height()} B {b.height()}')

        # ---- S2: B off, A stakes with a coin B already knows, B back within the 12 hour window
        b.stop()
        ok, n = stake_blocks(a, v_known['seed'], 3)
        log('S2 staked', n, 'blocks, A height', a.height())
        b.start(mock=a.tip_time() + 30); b.connect(a)
        ok = walk([a, b], lambda: b.height() == a.height(), timeout=180)
        check('S2 node off under 500 blocks, stakes by known coins: catches up after restart', ok, f'A {a.height()} B {b.height()}')

        # ---- S1: B off; A makes a new vault coin, 505 more blocks, then stakes with that new coin
        b.stop()
        b_tip = a.height()
        fails_before = b.log_count('Failed signature check')
        set_mock([a], a.tip_time() + 5 * 3600)      # real life: 500+ blocks take about 4.4 hours; space them out
        v_new = fund_vault(a, addr)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        ok, n = stake_blocks(a, v_new['seed'], 4)
        log('S1 staked', n, 'blocks with the new coin, A height', a.height(), 'B stopped at', b_tip)
        restart_mock = a.tip_time() + 60            # well under 12 hours since B's last block
        b.start(mock=restart_mock); b.connect(a)
        set_mock([a], restart_mock)
        walk([a, b], lambda: b.height() == a.height(), timeout=150)
        fails = b.log_count('Failed signature check') - fails_before
        stuck = b.height() < a.height()
        check('S1 node off 500+ blocks, restarted inside 12 hours: catches up', not stuck,
              f'A {a.height()} B {b.height()} headers {b.rpc("getblockchaininfo")["headers"]} IBD {b.ibd()} signature check failures {fails}')

        # ---- S1b: same node restarted with its last block more than 12 hours old
        b.stop()
        later = b_tip_time = None
        later = a.tip_time() + 13 * 3600
        b.start(mock=later); b.connect(a)
        set_mock([a], later)
        ok = walk([a, b], lambda: b.height() == a.height(), timeout=300, ahead=13 * 3600)
        check('S1b same node restarted after 13 hours: catches up (the workaround)', ok, f'A {a.height()} B {b.height()} IBD {b.ibd()}')
    finally:
        a.stop(); b.stop()


# ---------------------------------------------------------------- S3
def test_sleeping_wallet():
    a, b = fresh(['A', 'B'])
    now = int(time.time())
    a.start(mock=now); b.start(mock=now)
    try:
        addr = base_chain(a, 600)
        set_mock([a, b], a.tip_time() + 10)
        b.connect(a)
        walk([a, b], lambda: b.height() == a.height(), timeout=300)
        check('S3 setup: B synced and out of initial download', b.height() == a.height() and not b.ibd(), f'IBD {b.ibd()}')
        # computer goes to sleep: B loses the network, the rest of the world moves on
        b.rpc('setnetworkactive', False)
        v_new = fund_vault(a, addr)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        ok, n = stake_blocks(a, v_new['seed'], 4, others=())
        wake = a.tip_time() + 13 * 3600              # 13 hours later
        set_mock([a, b], wake)
        b.rpc('setnetworkactive', True); b.connect(a)
        walk([a, b], lambda: b.height() == a.height(), timeout=200, ahead=13 * 3600)
        fails = b.log_count('Failed signature check')
        check('S3 wallet left open while asleep 13 hours, then wakes: catches up', b.height() == a.height(),
              f'A {a.height()} B {b.height()} IBD {b.ibd()} signature check failures {fails}')
        # does a restart then fix it
        b.stop(); b.start(mock=wake + 60); b.connect(a); set_mock([a], wake + 60)
        ok = walk([a, b], lambda: b.height() == a.height(), timeout=300, ahead=13 * 3600)
        check('S3b same wallet after a restart: catches up', ok, f'A {a.height()} B {b.height()}')
    finally:
        a.stop(); b.stop()


# ---------------------------------------------------------------- S4
def split_test(length):
    a, b = fresh(['A', 'B'])
    now = int(time.time())
    a.start(mock=now); b.start(mock=now)
    try:
        addr = base_chain(a, 200)
        set_mock([a, b], a.tip_time() + 10)
        b.connect(a)
        walk([a, b], lambda: b.height() == a.height(), timeout=300)
        ensure_wallet(b); baddr = b.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.disconnect_all(); b.disconnect_all()
        a.rpc('setnetworkactive', False); b.rpc('setnetworkactive', False)
        fork = a.height()
        a.rpc('generatetoaddress', length, addr, 10_000_000)
        b.rpc('generatetoaddress', length + 10, baddr, 10_000_000)     # B's side is longer, so it should win
        set_mock([a, b], max(a.tip_time(), b.tip_time()) + 10)
        a.rpc('setnetworkactive', True); b.rpc('setnetworkactive', True)
        a.connect(b)
        ok = walk([a, b], lambda: a.rpc('getbestblockhash') == b.rpc('getbestblockhash'), timeout=300, lead=b)
        check(f'S4 network split for {length} blocks, then rejoined: both sides agree on one chain', ok,
              f'fork at {fork}, A {a.height()} B {b.height()}')
    finally:
        a.stop(); b.stop()


# ---------------------------------------------------------------- S5
def clock_test():
    a, b = fresh(['A', 'B'])
    now = int(time.time())
    a.start(mock=now); b.start(mock=now)
    try:
        addr = base_chain(a, 600)
        v = fund_vault(a, addr)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        set_mock([a, b], a.tip_time() + 10)
        b.connect(a)
        walk([a, b], lambda: b.height() == a.height(), timeout=300)
        for slow in (10, 60):
            a.rpc('startvaultstaking', [v['seed']])
            start_a = a.height()
            t0 = time.time()
            while time.time() - t0 < 240 and a.height() < start_a + 3:
                t = a.tip_time() + 20
                a.rpc('setmocktime', t); b.rpc('setmocktime', t - slow)
                time.sleep(1)
            a.rpc('stopvaultstaking')
            time.sleep(5)
            behind = a.height() - b.height()
            too_new = b.log_count('time-too-new')
            check(f'S5 node clock {slow} seconds slow: keeps up with staked blocks', behind == 0,
                  f'A {a.height()} B {b.height()} time-too-new rejections so far {too_new}')
            # clock fixed: does it recover by itself
            t = a.tip_time() + 20
            set_mock([a, b], t)
            ok = walk([a, b], lambda: b.height() == a.height(), timeout=90, lead=a)
            check(f'S5 after the {slow} second clock error is fixed: catches up without a new block', ok, f'A {a.height()} B {b.height()}')
    finally:
        a.stop(); b.stop()


if __name__ == '__main__':
    which = sys.argv[1:] or ['offline', 'sleep', 'split', 'clock']
    t0 = time.time()
    try:
        if 'offline' in which: test_offline_restart()
        if 'sleep' in which: test_sleeping_wallet()
        if 'split' in which: split_test(100); split_test(600)
        if 'clock' in which: clock_test()
    finally:
        log(f'{sum(1 for r in RESULTS if r[1])} passed, {sum(1 for r in RESULTS if not r[1])} failed, {int(time.time()-t0)} s')
        with open('/tmp/thc_regtest_results.json', 'a') as f:
            f.write(json.dumps({'which': which, 'results': RESULTS}) + '\n')
