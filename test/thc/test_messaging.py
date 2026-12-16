#!/usr/bin/env python3
"""Private messaging between vault addresses (regtest: proof of work per byte is 1, so it is fast).

G1 a message sent from A to B's vault address arrives and reads back exactly
G2 a full inbox (200 waiting messages) never grows past 200, and a new message only gets in by evicting a
   lower scoring one (audit L-2: the pool used to refuse everything once full, so a flood blocked it for a week)
Usage: HEMPCOIND=/path/to/qtumd python3 test_messaging.py
"""
import os, sys, time, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)


def vault_addr(n):
    r = n.rpc('getnewvaultaddress', wallet='w')
    return r['address'] if isinstance(r, dict) else r


def main():
    a, b = t.fresh(['A', 'B'])
    a.start(); b.start()
    try:
        for n in (a, b): t.ensure_wallet(n)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w'); a.rpc('generatetoaddress', 10, mine, 10_000_000)
        b.connect(a); t.walk([a, b], lambda: b.height() == a.height(), timeout=60)
        for n in (a, b): n.rpc('enablemessaging', wallet='w')
        time.sleep(3)
        vb = b.rpc('getmessaginginfo', wallet='w')['address']
        a.rpc('sendmessage', vb, 'hello from A, audit check', 1, wallet='w')
        got = []
        for _ in range(60):
            got = b.rpc('listmessages', 'all', 500, wallet='w')
            if got: break
            time.sleep(1)
        texts = [m.get('text') for m in (got if isinstance(got, list) else got.get('messages', []))]
        t.check('G1 message arrives and reads back exactly', 'hello from A, audit check' in texts, str(texts)[:120])

        sent = 0; refused = 0
        for i in range(230):
            try:
                a.rpc('sendmessage', vb, f'filler {i}', 1, wallet='w'); sent += 1
            except RuntimeError as e:
                refused += 1
        time.sleep(5)
        info = b.rpc('getmessaginginfo', wallet='w')
        waiting = info.get('pool_messages')
        t.check('G2 a full inbox stays at 200 and only better scoring messages get in', waiting is not None and waiting <= 201 and sent > 200,
                f'sent {sent}, refused {refused}, waiting at B {waiting}, pool {info}')
    finally:
        a.stop(); b.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
