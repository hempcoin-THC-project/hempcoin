import sys, time
sys.argv = [sys.argv[0]]
import importlib.util
import importlib.util, os as _os
spec = importlib.util.spec_from_file_location('t', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)

class RNode(t.Node):
    def start(self, mock=None, more=()):
        super().start(mock, more)
# use the real THC timing (4 second stake steps, 3 second future limit): drop the regtest override
orig = t.Node.start
def start(self, mock=None, more=()):
    import os, subprocess
    os.makedirs(self.dd, exist_ok=True)
    args = [t.BIN, '-regtest', f'-datadir={self.dd}', f'-rpcport={self.rpcport}', f'-port={self.p2p}', '-bind=127.0.0.1', '-listen=1',
            '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0', '-fallbackfee=0.01', '-staking=0', '-rescuemine=0',
            '-dnsseed=0', '-fixedseeds=0', '-discover=0', '-reduceblocktimeheight=0', '-debug=net', '-debug=validation']
    if mock: args.append(f'-mocktime={int(mock)}')
    self.proc = subprocess.Popen(args)
    for _ in range(180):
        try: self.rpc('getblockcount'); return
        except Exception: time.sleep(1)
t.Node.start = start

a, b = t.fresh(['A', 'B'])
now = int(time.time()); a.start(mock=now); b.start(mock=now)
try:
    addr = t.base_chain(a, 2100)
    v = t.fund_vault(a, addr)
    for _ in range(3):                      # this scenario stakes over 20 blocks; a winning coin rests 2,000 blocks on regtest
        a.rpc('sendtoaddress', v['address'], 5000, wallet='w')
        for _ in range(7): a.rpc('sendtoaddress', v['address'], 5000, wallet='w')
    a.rpc('generatetoaddress', 1, addr, 10_000_000)
    a.rpc('generatetoaddress', 2005, addr, 10_000_000)       # maturity is 2000 on regtest with 32 second timing
    t.set_mock([a, b], a.tip_time() + 10); b.connect(a)
    t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
    a.rpc('startvaultstaking', [v['seed']])
    for slow in (2, 5, 10, 30):
        start_a = a.height(); t0 = time.time(); mock = a.tip_time() + 4
        while time.time() - t0 < 240 and a.height() < start_a + 3:
            mock = max(mock + 4, a.tip_time() + 4)
            a.rpc('setmocktime', mock); b.rpc('setmocktime', mock - slow); time.sleep(0.5)
        time.sleep(4)
        # Design: a staked block may be at most 3 seconds ahead of a node's clock. Up to that, a slow node keeps up;
        # beyond it, it refuses new blocks until its clock is right (run nodes with NTP time sync).
        if slow <= 3:
            t.check(f'S5 real timing, node clock {slow} s slow: keeps up', b.height() == a.height(),
                    f'A {a.height()} B {b.height()} time-too-new {b.log_count("time-too-new")}')
        else:
            t.check(f'S5 real timing, node clock {slow} s slow: refuses blocks more than 3 s ahead (by design)', b.height() < a.height() and b.log_count('time-too-new') > 0,
                    f'A {a.height()} B {b.height()} time-too-new {b.log_count("time-too-new")}')
        if b.height() != a.height():
            # clock fixed, one more block arrives: does it catch up then
            start_a = a.height(); t0 = time.time()
            while time.time() - t0 < 180 and a.height() < start_a + 1:
                mock = max(mock + 4, a.tip_time() + 4); t.set_mock([a, b], mock); time.sleep(0.5)
            t0 = time.time()
            while time.time() - t0 < 60 and b.height() != a.height():
                t.set_mock([a, b], mock); time.sleep(1)
            t.check(f'S5 real timing, after the {slow} s error is fixed and a new block arrives: catches up', b.height() == a.height(), f'A {a.height()} B {b.height()}')
    a.rpc('stopvaultstaking')
finally:
    a.stop(); b.stop()
    t.log(f'{sum(1 for r in t.RESULTS if r[1])} passed, {sum(1 for r in t.RESULTS if not r[1])} failed')
