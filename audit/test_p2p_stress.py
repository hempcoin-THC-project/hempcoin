#!/usr/bin/env python3
"""Audit round 3 (December 30, 2026): peer network stress. Two regtest nodes on one machine: H (honest, makes blocks)
and V (the target, which connects out to H). Attackers connect to V and send junk. Checks:

P1  bad magic, bad checksum, a header claiming a 33 MB payload, unknown commands, messages before version:
    V stays up and answers RPC quickly
P2  200 inbound connections at once (more than V allows): V stays up, keeps its outbound peer H
P3  2,000 invalid block headers from a peer: that peer is dropped or banned, V stays up
P4  addr flood (200 messages of 1,000 addresses) and inv flood (100 messages of 50,000 unknown items) and
    getdata for 50,000 unknown items: V stays up, never stalls half a second or more
P5  after all of it, H makes 10 blocks and V has them within 60 seconds; V's memory stays under 1.5 GB
Every attack runs while a checker asks V for its block count every 50 ms and records the worst wait.
Run: HEMPCOIND=<node> python3 test_p2p_stress.py. Exit 0 only if every check passes.
"""
import base64, json, os, random, shutil, socket, struct, subprocess, sys, threading, time, urllib.request, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2p_raw as p

QTUMD = os.environ['HEMPCOIND']
NODES = {'H': (19101, 19102, '/tmp/thc_p2p_H'), 'V': (19111, 19112, '/tmp/thc_p2p_V')}
results = []

def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)

def rpc(node, method, *params, wallet=None, timeout=60):
    port = NODES[node][0]
    url = f'http://127.0.0.1:{port}/' + (f'wallet/{wallet}' if wallet else '')
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Authorization': 'Basic ' + base64.b64encode(b'u:p').decode(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: res = json.loads(r.read())
    except urllib.error.HTTPError as e: res = json.loads(e.read())
    if res.get('error'): raise RuntimeError(res['error'])
    return res['result']

def start(node, extra=()):
    rp, pp, dd = NODES[node]
    shutil.rmtree(dd, ignore_errors=True); os.makedirs(dd)
    args = [QTUMD, '-regtest', f'-datadir={dd}', f'-rpcport={rp}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=1',
            f'-port={pp}', '-bind=127.0.0.1', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-thcclaimlastblock=110',
            '-thcsunsetheight=0', '-thcoutputsendheight=2600', '-debug=net', *extra]
    proc = subprocess.Popen(args)
    for _ in range(120):
        try: rpc(node, 'getblockcount'); return proc
        except Exception: time.sleep(1)
    raise RuntimeError(f'node {node} did not start')

class Watch:
    """Asks V for its block count every 50 ms and records the worst wait."""
    def __init__(self): self.worst = 0.0; self.fail = 0; self.stop = False; self.t = threading.Thread(target=self.run, daemon=True)
    def run(self):
        while not self.stop:
            a = time.time()
            try: rpc('V', 'getblockcount', timeout=10)
            except Exception: self.fail += 1
            self.worst = max(self.worst, time.time() - a); time.sleep(0.05)
    def __enter__(self): self.t.start(); return self
    def __exit__(self, *a): self.stop = True; self.t.join()

VP = NODES['V'][1]

def raw(data, hold=0.5):
    try:
        s = socket.create_connection(('127.0.0.1', VP), timeout=5); s.sendall(data); time.sleep(hold); s.close()
    except Exception: pass

def p1():
    good = p.msg('ping', struct.pack('<Q', 1))
    junk = [b'\x00' * 24 + b'hello', bytes(4) + good[4:],                                  # bad magic
            good[:20] + b'\0\0\0\0' + good[24:],                                         # bad checksum
            p.MAGIC + b'block'.ljust(12, b'\0') + struct.pack('<I', 33_000_000) + b'\0' * 4 + os.urandom(4096),  # huge
            p.msg('xyzzy', os.urandom(100)), p.msg('getdata', os.urandom(500)),          # unknown, before version
            os.urandom(10_000)]
    with Watch() as w:
        for _ in range(20):
            for j in junk: raw(j, 0.05)
    up = rpc('V', 'getblockcount') >= 0
    check('P1 junk messages: V stays up and answers quickly', up and w.worst < 0.5 and w.fail == 0, f'worst wait {w.worst:.3f} s, failed calls {w.fail}')

def p2():
    socks = []
    with Watch() as w:
        for _ in range(200):
            try:
                s = socket.create_connection(('127.0.0.1', VP), timeout=5); s.sendall(p.msg('version', p.version_payload())); socks.append(s)
            except Exception: pass
        time.sleep(5)
    peers = rpc('V', 'getpeerinfo')
    outbound_h = any((not x['inbound']) and x['addr'].endswith(f':{NODES["H"][1]}') for x in peers)
    check('P2 200 inbound connections: V stays up and keeps its outbound peer H', outbound_h and w.fail == 0 and w.worst < 0.5,
          f'opened {len(socks)}, V has {len(peers)} peers, worst wait {w.worst:.3f} s')
    for s in socks:
        try: s.close()
        except Exception: pass
    time.sleep(3)

def p3():
    s = p.connect(VP)
    hdrs = b''.join(struct.pack('<i', 0x20000000) + os.urandom(32) + os.urandom(32) + struct.pack('<III', int(time.time()), 0x207fffff, 0)
                    + os.urandom(64 + 1) + b'\0' for _ in range(2000))  # header fields plus filler; any parse result is invalid
    with Watch() as w:
        try:
            s.sendall(p.msg('headers', p.varint(2000) + hdrs)); time.sleep(3); s.sendall(p.msg('ping', struct.pack('<Q', 7))); time.sleep(2)
            s.setblocking(False); alive = True
            try:
                d = s.recv(1 << 16); alive = bool(d)
            except BlockingIOError: alive = True
            except Exception: alive = False
        except Exception: alive = False
    banned = rpc('V', 'listbanned')
    peers_from_attacker = [x for x in rpc('V', 'getpeerinfo') if x['inbound']]
    check('P3 2,000 invalid headers: attacker dropped or banned, V stays up', (not alive) or banned or not peers_from_attacker,
          f'attacker connection alive {alive}, bans {len(banned)}, worst wait {w.worst:.3f} s')
    check('P3 V answered quickly during the header spam', w.worst < 0.5 and w.fail == 0, f'{w.worst:.3f} s')
    try: rpc('V', 'clearbanned')
    except Exception: pass

def p4():
    s = p.connect(VP)
    def addr_msg():
        e = b''.join(struct.pack('<IQ', int(time.time()), 1) + b'\0' * 10 + b'\xff\xff' + os.urandom(4) + struct.pack('>H', 36777) for _ in range(1000))
        return p.msg('addr', p.varint(1000) + e)
    def inv_msg(cmd):
        return p.msg(cmd, p.varint(50000) + b''.join(struct.pack('<I', random.choice((1, 2, 5))) + os.urandom(32) for _ in range(50000)))
    with Watch() as w:
        try:
            for _ in range(200): s.sendall(addr_msg())
            m = inv_msg('inv')
            for _ in range(100): s.sendall(m)
            s.sendall(inv_msg('getdata'))
            time.sleep(10)
        except Exception as e: print('  (attacker connection closed by V during flood:', type(e).__name__, ')')
    check('P4 addr, inv and getdata floods: V stays up and never waits half a second', w.fail == 0 and w.worst < 0.5, f'worst wait {w.worst:.3f} s')
    try: s.close()
    except Exception: pass

def rss_mb(pid):
    try:
        for line in open(f'/proc/{pid}/status'):
            if line.startswith('VmRSS:'): return int(line.split()[1]) // 1024
    except Exception: return -1

def main():
    ph = start('H')
    pv = None
    try:
        rpc('H', 'createwallet', 'w'); addr = rpc('H', 'getnewaddress', '', 'legacy', wallet='w')
        rpc('H', 'generatetoaddress', 120, addr, wallet='w')
        pv = start('V', (f'-addnode=127.0.0.1:{NODES["H"][1]}', '-maxconnections=40'))
        for _ in range(120):
            if rpc('V', 'getblockcount') == rpc('H', 'getblockcount'): break
            time.sleep(1)
        check('setup: V synced with H through its outbound connection', rpc('V', 'getblockcount') == rpc('H', 'getblockcount'), str(rpc('V', 'getblockcount')))
        p1(); p2(); p3(); p4()
        alive = pv.poll() is None
        h0 = rpc('H', 'getblockcount'); rpc('H', 'generatetoaddress', 10, addr, wallet='w')
        ok = False
        for _ in range(60):
            if alive and rpc('V', 'getblockcount') == h0 + 10: ok = True; break
            time.sleep(1)
        check('P5 V still follows H afterwards (10 new blocks within 60 s)', ok, f'V at {rpc("V", "getblockcount") if alive else "dead"}, H at {h0 + 10}')
        m = rss_mb(pv.pid)
        check('P5 V memory under 1.5 GB after the floods', 0 < m < 1536, f'{m} MB')
        check('V never crashed', pv.poll() is None)
    finally:
        for pr in (pv, ph):
            if pr and pr.poll() is None:
                pr.terminate()
                try: pr.wait(30)
                except Exception: pr.kill()
    print(f'P2P STRESS: {sum(results)} of {len(results)} checks passed')
    sys.exit(0 if all(results) else 1)

if __name__ == '__main__':
    main()
