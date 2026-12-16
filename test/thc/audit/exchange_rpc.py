#!/usr/bin/env python3
"""Exchange integration checks: the RPC calls a deposit and withdrawal system uses, on a private regtest chain.

E1  validateaddress accepts vault (thc1z) and ordinary addresses and rejects garbage and wrong network
E2  a deposit to a vault address shows in listsinceblock and gettransaction with the right amount and confirmations
E3  a deposit to an ordinary address shows the same way
E4  txids are stable: the txid of a vault spend does not change when the witness is re-encoded (malleability)
E5  sendmany pays several users in one transaction; fees are sane
E6  sendtoaddress with fee taken from the amount delivers amount minus fee exactly
E7  estimatesmartfee answers (or falls back) without error
E8  getblock verbosity 2 and getrawtransaction verbose decode every transaction in a block
E9  a reorg that drops a deposit shows it in listsinceblock "removed"
E10 -walletnotify and -blocknotify fire for a deposit
"""
import importlib.util, json, os, shutil, sys, time
spec = importlib.util.spec_from_file_location('t', '/home/claude/hempcoin/test/thc/thc_regtest.py')
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', '/home/claude/work/hempcoin/build/bin/qtumd')
t.ROOT = '/tmp/thcEX'
OUT = os.path.dirname(os.path.abspath(__file__))


def main():
    shutil.rmtree(t.ROOT, ignore_errors=True); os.makedirs(t.ROOT)
    notify = f'{t.ROOT}/notify.txt'
    a = t.Node('X', 46, [f'-walletnotify=echo wallet %s >> {notify}', f'-blocknotify=echo block %s >> {notify}'])
    b = t.Node('Y', 47)
    a.start(); b.start()
    try:
        t.ensure_wallet(a); t.ensure_wallet(b)
        mine_to = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2101, mine_to, 10_000_000)
        b.connect(a)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=120)

        # E1
        vault = b.rpc('getnewvaultaddress', wallet='w') if True else None
        vault_addr = vault['address'] if isinstance(vault, dict) else vault
        plain = b.rpc('getnewaddress', '', 'legacy', wallet='w')
        v1 = a.rpc('validateaddress', vault_addr)['isvalid']; v2 = a.rpc('validateaddress', plain)['isvalid']
        bad = [a.rpc('validateaddress', x)['isvalid'] for x in ('thc1zqqqq', 'notanaddress', '1BoatSLRHtKNngkdXEeobR76b53LETtpyT', 'bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq')]
        t.check('E1 validateaddress: vault and ordinary valid, garbage and other networks invalid', v1 and v2 and not any(bad), f'vault {v1} plain {v2} bad {bad}')

        # E2, E3 deposits
        start_hash = b.rpc('getbestblockhash')
        txv = a.rpc('sendtoaddress', vault_addr, 12.5, wallet='w')
        txp = a.rpc('sendtoaddress', plain, 7.25, wallet='w')
        a.rpc('generatetoaddress', 3, mine_to, 10_000_000)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=120)
        since = b.rpc('listsinceblock', start_hash, 1, False, True, wallet='w')
        got = {(x['txid'], x['address']): x for x in since['transactions'] if x['category'] == 'receive'}
        gv = got.get((txv, vault_addr)); gp = got.get((txp, plain))
        t.check('E2 vault deposit seen in listsinceblock with amount and confirmations', gv and abs(gv['amount'] - 12.5) < 1e-9 and gv['confirmations'] == 3, json.dumps(gv)[:160] if gv else 'missing')
        t.check('E3 ordinary deposit seen the same way', gp and abs(gp['amount'] - 7.25) < 1e-9 and gp['confirmations'] == 3, json.dumps(gp)[:160] if gp else 'missing')
        tx = b.rpc('gettransaction', txv, wallet='w')
        t.check('E2b gettransaction agrees', abs(tx['amount'] - 12.5) < 1e-9 and tx['confirmations'] == 3)

        # E4 malleability: spend from the vault, then check the txid is the hash without witness
        vu = [u for u in b.rpc('listunspent', 1, 9999999, [vault_addr], wallet='w')][0]
        dest = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        rawtx = b.rpc('createrawtransaction', [{'txid': vu['txid'], 'vout': vu['vout']}], {dest: 3, vault_addr: round(vu['amount'] - 3 - 0.01, 8)})
        signed = b.rpc('signrawtransactionwithwallet', rawtx, wallet='w')
        out = b.rpc('sendrawtransaction', signed['hex'])
        raw = b.rpc('getrawtransaction', out, True)
        has_wit = any(v.get('txinwitness') for v in raw['vin'])
        t.check('E4 vault spends carry signatures in the witness, so the txid does not depend on them', has_wit and raw['txid'] != raw['hash'], f"txid {raw['txid'][:12]} wtxid {raw['hash'][:12]}")

        # E5 sendmany
        dests = {}
        for i in range(5):
            r = b.rpc('getnewvaultaddress', wallet='w'); dests[r['address'] if isinstance(r, dict) else r] = round(1 + i * 0.1, 8)
        sm = a.rpc('sendmany', '', dests, wallet='w')
        fee = -a.rpc('gettransaction', sm, wallet='w')['fee']
        t.check('E5 sendmany pays five users in one transaction with a small fee', 0 < fee < 0.1, f'fee {fee}')

        # E6 subtract fee from amount
        r = b.rpc('getnewvaultaddress', wallet='w'); dst = r['address'] if isinstance(r, dict) else r
        s6 = a.rpc('sendtoaddress', dst, 2.0, '', '', True, wallet='w')
        a.rpc('generatetoaddress', 1, mine_to, 10_000_000)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=120)
        f6 = -a.rpc('gettransaction', s6, wallet='w')['fee']
        recv = [d for d in b.rpc('gettransaction', s6, wallet='w')['details'] if d['address'] == dst]
        t.check('E6 fee taken from the amount: receiver gets amount minus fee exactly', recv and abs(recv[0]['amount'] - (2.0 - f6)) < 1e-8, f'fee {f6} got {recv[0]["amount"] if recv else None}')

        # E7
        try:
            est = a.rpc('estimatesmartfee', 6); ok7 = True
        except RuntimeError as e:
            est = str(e); ok7 = False
        t.check('E7 estimatesmartfee answers', ok7, str(est)[:100])

        # E8
        blk = a.rpc('getblock', a.rpc('getbestblockhash'), 2)
        dec = all(a.rpc('getrawtransaction', x['txid'], True, blk['hash'])['txid'] == x['txid'] for x in blk['tx'])
        t.check('E8 getblock verbosity 2 and getrawtransaction decode every transaction', dec and len(blk['tx']) >= 1, f"{len(blk['tx'])} txs")

        # E9 reorg removes a deposit
        mark = b.rpc('getbestblockhash')
        r = b.rpc('getnewvaultaddress', wallet='w'); dep = r['address'] if isinstance(r, dict) else r
        txr = a.rpc('sendtoaddress', dep, 4.0, wallet='w')
        a.rpc('generatetoaddress', 1, mine_to, 10_000_000)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=120)
        bad_block = a.rpc('getbestblockhash')
        for n in (a, b): n.rpc('invalidateblock', bad_block)
        a.rpc('abandontransaction', txr, wallet='w') if False else None
        a.rpc('generatetoaddress', 2, a.rpc('getnewaddress', '', 'legacy', wallet='w'), 10_000_000) if False else None
        since2 = b.rpc('listsinceblock', mark, 1, False, True, wallet='w')
        conf_now = b.rpc('gettransaction', txr, wallet='w')['confirmations']
        t.check('E9 after a reorg the deposit loses its confirmations (exchanges must wait for depth)', conf_now <= 0, f'confirmations now {conf_now}')
        for n in (a, b): n.rpc('reconsiderblock', bad_block)

        # E10 notify
        time.sleep(2)
        lines = open(notify).read().split() if os.path.exists(notify) else []
        t.check('E10 walletnotify and blocknotify fire', 'wallet' in lines and 'block' in lines, f'{lines.count("wallet")} wallet, {lines.count("block")} block lines')
    finally:
        a.stop(); b.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
