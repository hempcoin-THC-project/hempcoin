#!/usr/bin/env python3
"""Launch simulation on a private network of four regtest nodes with the mainnet rules on.

A is the seed (makes the paced bootstrap blocks, rescue miner on), B and C are holders who claim their migrated coins
into vaults during the bootstrap and then stake, D joins late and syncs from zero. Time is driven by mock time on every
node, 32 seconds per bootstrap slot like mainnet.

Checks
  Fair bootstrap: no block before the start, blocks keep their slots, all nodes follow.
  Claims during the bootstrap land in vaults; old style payouts of migrated coins are refused.
  Staking starts right after the last bootstrap block with one signature blocks from two independent stakers.
  Network split: both halves keep making blocks; on reconnect every node settles on one chain and no coins are lost.
  Crash: a staker killed hard restarts, catches up and stakes again.
  Late node: syncs every block from zero and agrees on the coin set.
  Wallet backup restored on another node shows the same balance.
  Stall: with nobody staking, a zero reward rescue block keeps the chain moving.
"""
import base64, json, os, shutil, signal, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
ROOT = '/tmp/thc_sim_net'
AUTH = base64.b64encode(b'u:p').decode()
CLAIM = 40            # coins from blocks 1..40 are "migrated" and may only move into vaults
MAT = 2000            # regtest coinbase and stake maturity
LASTPOW = CLAIM + 2 * MAT + 60
SPACING = 32
GAP = 300
results = []


class Node:
    def __init__(self, name, idx, extra=()):
        self.name, self.port, self.rpcport = name, 19400 + idx * 2, 19401 + idx * 2
        self.dd = f'{ROOT}/{name}'
        self.extra = list(extra)
        self.p = None

    def start(self, start_time, wipe=True):
        if wipe:
            shutil.rmtree(self.dd, ignore_errors=True)
        os.makedirs(self.dd, exist_ok=True)
        self.p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={self.dd}', f'-port={self.port}', f'-rpcport={self.rpcport}',
                                   '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0', '-listen=1', '-bind=127.0.0.1',
                                   '-fallbackfee=0.01', '-staking=0', '-txindex', '-stakesplittarget=0',
                                   f'-thcclaimlastblock={CLAIM}', f'-thclastpowblock={LASTPOW}', f'-thcrescueheight={LASTPOW + 1}',
                                   f'-thcrescuegap={GAP}', '-thcsunsetheight=1000000',
                                   f'-thcbootstrapstart={start_time}', f'-thcbootstrapspacing={SPACING}', '-thcvaultstakeonly=1'] + self.extra)
        for _ in range(120):
            try:
                self.rpc('getblockcount'); return
            except Exception:
                time.sleep(0.5)
        raise RuntimeError(self.name + ' did not start')

    def rpc(self, method, *params, wallet=None, timeout=600):
        url = f'http://127.0.0.1:{self.rpcport}' + (f'/wallet/{wallet}' if wallet else '')
        req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
        try:
            out = json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            out = json.loads(e.read())
        if out.get('error'): raise RuntimeError(out['error']['message'])
        return out['result']

    def stop(self):
        if not self.p: return
        try: self.rpc('stop', timeout=30)
        except Exception: pass
        try: self.p.wait(timeout=120)
        except Exception: self.p.kill()
        self.p = None

    def kill(self):
        self.p.send_signal(signal.SIGKILL); self.p.wait(); self.p = None

    def connect(self, other):
        try: self.rpc('addnode', f'127.0.0.1:{other.port}', 'add')
        except RuntimeError: pass
        try: self.rpc('addnode', f'127.0.0.1:{other.port}', 'onetry')
        except RuntimeError: pass


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(time.strftime('%H:%M:%S'), ('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def set_time(nodes, t):
    for n in nodes:
        if n.p: n.rpc('setmocktime', t)


CLOCK = {'now': None}


def wait_same_tip(nodes, timeout=120):
    t = time.time()
    while time.time() - t < timeout:
        tips = {n.rpc('getbestblockhash') for n in nodes if n.p}
        if len(tips) == 1: return True
        if CLOCK['now'] is not None:     # after the bootstrap: let node time move so relay and retry timers run
            CLOCK['now'] += 2
            set_time([n for n in nodes if n.p], CLOCK['now'])
        time.sleep(0.3)
    return False


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    T0 = int(time.time())
    START = T0 + 100
    A, B, C, D = Node('A', 0, ['-rescuemine=1']), Node('B', 1, ['-rescuemine=0']), Node('C', 2, ['-rescuemine=0']), Node('D', 3, ['-rescuemine=0'])
    live = [A, B, C]
    try:
        for n in live: n.start(START)
        set_time(live, T0)
        B.connect(A); C.connect(A); C.connect(B)
        for _ in range(40):
            if all(n.rpc('getconnectioncount') >= 2 for n in live): break
            time.sleep(0.5)
        check('three nodes connected', all(n.rpc('getconnectioncount') >= 2 for n in live), str([n.rpc('getconnectioncount') for n in live]))
        for n, w in ((A, 'seed'), (B, 'holder'), (C, 'holder')):
            n.rpc('createwallet', w)
        seed_addr = A.rpc('getnewaddress', '', 'legacy', wallet='seed')
        old_b = B.rpc('getnewaddress', '', 'legacy', wallet='holder')
        old_c = C.rpc('getnewaddress', '', 'legacy', wallet='holder')

        try:
            A.rpc('generatetoaddress', 1, seed_addr, 10_000_000); early = 'made'
        except RuntimeError as e:
            early = str(e)
        check('nobody can make a block before the published start', 'can not be made yet' in early and A.rpc('getblockcount') == 0, early[:80])

        def mine_to(height, addr_for):
            # One block per 32 second slot, and every node holds the block before time moves on (as in real life).
            while A.rpc('getblockcount') < height:
                h = A.rpc('getblockcount') + 1
                set_time(live, START + (h - 1) * SPACING + 1)
                A.rpc('generatetoaddress', 1, addr_for(h), 10_000_000)
                tip = A.rpc('getbestblockhash')
                for _ in range(200):
                    if all(n.rpc('getbestblockhash') == tip for n in live): break
                    time.sleep(0.02)

        t = time.time()
        mine_to(CLAIM, lambda h: old_b if h % 2 else old_c)        # the "snapshot": migrated coins of two holders
        mine_to(CLAIM + MAT + 2, lambda h: seed_addr)
        check('bootstrap to claim time follows the paced slots on every node', wait_same_tip(live),
              f"height {A.rpc('getblockcount')} in {time.time() - t:.0f} s")
        times = [A.rpc('getblockheader', A.rpc('getblockhash', h))['time'] for h in (1, 2, CLAIM, CLAIM + MAT)]
        check('block times are at or after their slots', all(tm >= START + (h - 1) * SPACING for tm, h in zip(times, (1, 2, CLAIM, CLAIM + MAT))))

        # Claims. A migrated coin paid to an old style address is refused; into a vault it goes through.
        bal_b = B.rpc('getbalance', wallet='holder')
        bad = None
        try:
            B.rpc('sendtoaddress', B.rpc('getnewaddress', '', 'legacy', wallet='holder'), 1, wallet='holder')
        except RuntimeError as e:
            bad = str(e)
        check('a migrated coin can not go to an old style address', bad is not None, (bad or 'sent')[:90])
        # Claims in pieces, like the wallet's claim (pieces of about 10,000 THC), so a win rests only one piece.
        PIECES = 150
        vbs = [B.rpc('createquantumvault') for _ in range(PIECES)]; vcs = [C.rpc('createquantumvault') for _ in range(PIECES)]
        vb, vc = vbs[0], vcs[0]

        def claim(node, vaults):
            bal = node.rpc('getbalance', wallet='holder')
            each = round(float(bal) / len(vaults) - 0.001, 8)
            return node.rpc('sendmany', '', {v['address']: each for v in vaults}, 1, '', [vaults[0]['address']], wallet='holder')
        txb = claim(B, vbs); txc = claim(C, vcs)
        relayed = False
        tnow = START + A.rpc('getblockcount') * SPACING
        for i in range(60):
            set_time(live, tnow + i)   # relay timers run on node time, so let it move
            mp = A.rpc('getrawmempool')
            if txb in mp and txc in mp: relayed = True; break
            time.sleep(0.5)
        if not relayed:
            for tx, node in ((txb, B), (txc, C)):
                raw = node.rpc('getrawtransaction', tx)
                print('A on', tx[:12], A.rpc('testmempoolaccept', [raw]), flush=True)
        check('claims reach the seed node', relayed)
        h = A.rpc('getblockcount') + 1
        set_time(live, max(START + (h - 1) * SPACING + 1, tnow + 61))
        A.rpc('generatetoaddress', 1, seed_addr, 10_000_000)
        wait_same_tip(live)
        inb = A.rpc('getrawtransaction', txb, True).get('blockhash'); inc = A.rpc('getrawtransaction', txc, True).get('blockhash')
        check('both claims confirmed in a bootstrap block, into vaults', inb and inc, f'B {bal_b} THC')
        claim_h = A.rpc('getblock', inb)['height']

        mine_to(LASTPOW, lambda h: seed_addr)
        check('bootstrap ends at the last proof of work block on every node', wait_same_tip(live) and A.rpc('getblockcount') == LASTPOW)
        try:
            set_time(live, START + LASTPOW * SPACING + 1)
            A.rpc('generatetoaddress', 1, seed_addr, 10_000_000); pow_after = True
        except RuntimeError:
            pow_after = False
        check('no ordinary proof of work block after the bootstrap', not pow_after)

        # Staking from the first block after the bootstrap
        B.rpc('startvaultstaking', [v['seed'] for v in vbs]); C.rpc('startvaultstaking', [v['seed'] for v in vcs])
        now = START + LASTPOW * SPACING + 2
        CLOCK['now'] = now

        def run(nodes, blocks, timeout=900, step=16):
            nonlocal now
            target = max(n.rpc('getblockcount') for n in nodes if n.p) + blocks
            t = time.time()
            now = max(now, CLOCK['now'])
            while time.time() - t < timeout and max(n.rpc('getblockcount') for n in nodes if n.p) < target:
                now += step
                CLOCK['now'] = now
                set_time([n for n in (A, B, C, D) if n.p], now)
                time.sleep(0.25)
            return max(n.rpc('getblockcount') for n in nodes if n.p) >= target

        ok = run(live, 40)
        check('staking starts right after the bootstrap and keeps going', ok and wait_same_tip(live), f"height {A.rpc('getblockcount')}")
        stakers = set(); one_sig = True; rescue_used = 0
        for hh in range(LASTPOW + 1, A.rpc('getblockcount') + 1):
            b = A.rpc('getblock', A.rpc('getblockhash', hh), 2)
            if len(b['tx']) > 1 and b['tx'][1]['vin'] and b['tx'][1]['vout'][0].get('value', 1) == 0:
                a_ = b['tx'][1]['vout'][1]['scriptPubKey'].get('address')
                stakers.add('B' if a_ in {v['address'] for v in vbs} else 'C' if a_ in {v['address'] for v in vcs} else a_)
                one_sig &= b['tx'][1]['vin'][0].get('txinwitness', []) == []
            else:
                rescue_used += 1
        check('staked blocks right after the bootstrap are one signature blocks', len(stakers) >= 1 and one_sig, f'{sorted(stakers)}, rescue blocks {rescue_used}')

        # Network split: C alone, A+B together
        C.rpc('setnetworkactive', False)
        time.sleep(1)
        h_split = A.rpc('getblockcount')
        run([A, B], 12); run([C], 6)
        check('both halves keep making blocks while split', A.rpc('getblockcount') > h_split and C.rpc('getblockcount') > h_split,
              f"A/B {A.rpc('getblockcount')}, C {C.rpc('getblockcount')}")
        C.rpc('setnetworkactive', True); C.connect(A); C.connect(B)
        run(live, 3)
        check('after the split heals every node settles on one chain', wait_same_tip(live, 180),
              str([n.rpc('getblockcount') for n in live]))
        vcb = C.rpc('scantxoutset', 'start', [f"addr({v['address']})" for v in vcs])['total_amount']
        check("C's vault coins survive the reorg", float(vcb) > 0, str(vcb))

        # Crash: B killed hard, restarted, catches up and stakes again
        B.kill()
        run([A, C], 6)
        now = max(now, CLOCK['now']); B.extra.append(f'-mocktime={now}')
        B.start(START, wipe=False); B.connect(A); B.connect(C)
        set_time([A, B, C], now)
        check('a staker killed hard restarts and catches up', wait_same_tip(live, 180), f"B {B.rpc('getblockcount')} A {A.rpc('getblockcount')}")
        B.rpc('startvaultstaking', [v['seed'] for v in vbs])
        hb = B.rpc('getblockcount')
        run(live, 20)
        mine_b = 0
        for hh in range(hb + 1, A.rpc('getblockcount') + 1):
            b = A.rpc('getblock', A.rpc('getblockhash', hh), 2)
            if len(b['tx']) > 1 and b['tx'][1]['vout'][1]['scriptPubKey'].get('address') in {v['address'] for v in vbs}: mine_b += 1
        check('the restarted staker stakes again', mine_b > 0, f'{mine_b} of 20 blocks')

        # Late node syncs from zero
        now = max(now, CLOCK['now']); D.extra.append(f'-mocktime={now}')
        D.start(START); D.connect(A); D.connect(B)
        set_time([A, B, C, D], now)
        t = time.time()
        ok = wait_same_tip([A, B, C, D], 600)
        check('a new node syncs every block from zero', ok, f"D at {D.rpc('getblockcount')} in {time.time() - t:.0f} s")
        ua, ud = A.rpc('gettxoutsetinfo'), D.rpc('gettxoutsetinfo')
        check('the new node has exactly the same coin set', ua.get('hash_serialized_3') == ud.get('hash_serialized_3') and ua['total_amount'] == ud['total_amount'])

        # Wallet backup restored on another node
        bk = f'{ROOT}/holder_c.bak'
        C.rpc('backupwallet', bk, wallet='holder')
        D.rpc('restorewallet', 'restored', bk)
        check('a wallet backup restored on another node shows the same balance',
              D.rpc('getbalance', wallet='restored') == C.rpc('getbalance', wallet='holder'))

        # Stall: nobody stakes, the rescue miner keeps the chain moving with a zero reward block
        B.rpc('stopvaultstaking'); C.rpc('stopvaultstaking')
        h0 = A.rpc('getblockcount')
        tip_t = A.rpc('getblockheader', A.rpc('getbestblockhash'))['time']
        now = max(now, tip_t) + GAP + 40   # the rescue miner adds up to 30 s of random wait per tip
        set_time([A, B, C, D], now)
        t = time.time()
        while time.time() - t < 120 and A.rpc('getblockcount') == h0: time.sleep(1)
        ok = A.rpc('getblockcount') == h0 + 1
        reward = sum(o['value'] for o in A.rpc('getblock', A.rpc('getbestblockhash'), 2)['tx'][0]['vout']) if ok else None
        check('with nobody staking a zero reward rescue block keeps the chain moving', ok and reward == 0, f'reward {reward}')
        check('all four nodes agree at the end', wait_same_tip([A, B, C, D], 120))
        owners = set()
        for hh in range(LASTPOW + 1, A.rpc('getblockcount') + 1):
            b = A.rpc('getblock', A.rpc('getblockhash', hh), 2)
            if len(b['tx']) > 1 and b['tx'][1]['vin']:
                a_ = b['tx'][1]['vout'][1]['scriptPubKey'].get('address')
                owners.add('B' if a_ in {v['address'] for v in vbs} else 'C' if a_ in {v['address'] for v in vcs} else '?')
        check('both independent holders have staked blocks on the final chain', {'B', 'C'} <= owners, str(sorted(owners)))
    finally:
        for n in (D, C, B, A): n.stop()
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
