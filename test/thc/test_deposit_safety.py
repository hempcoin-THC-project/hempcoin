#!/usr/bin/env python3
"""Deposit safety for exchanges (regtest): an unconfirmed deposit can be replaced, a confirmed one can not.

D1  a customer pays a deposit address; the exchange's wallet sees it unconfirmed
D2  the customer sends a second payment of the same coin, with a higher fee, back to himself: the node replaces the
    deposit (full replace by fee, the default since Bitcoin Core 28), and the deposit disappears
D3  the exchange's wallet no longer shows the deposit
D4  a deposit with one confirmation can no longer be replaced: a double spend of it is refused
Lesson: never credit a deposit before it confirms (the audit recommends 60 confirmations).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_one_to_one_claim as o
t = o.t
t.PORT = 18999; t.DD = '/tmp/thc_deposit_safety'
rpc = t.rpc
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def main():
    import shutil
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = o.start()
    try:
        rpc('createwallet', 'cust'); rpc('createwallet', 'exch')
        C, X = o.w('cust'), o.w('exch')
        rpc('generatetoaddress', 2200, C('getnewaddress', '', 'legacy'))
        dep = X('getnewvaultaddress', 'customer 1')
        coin = [u for u in C('listunspent', 1) if 2000 < u['confirmations'] < 2085][0]   # ordinary coins (not from the claim blocks)
        # D1: the deposit, low fee
        raw = rpc('createrawtransaction', [{'txid': coin['txid'], 'vout': coin['vout']}], {dep: 100, C('getnewaddress', '', 'legacy'): round(coin['amount'] - 100.001, 8)})
        tx1 = rpc('sendrawtransaction', C('signrawtransactionwithwallet', raw)['hex'])
        seen = [x for x in X('listtransactions', '*', 10) if x['txid'] == tx1]
        check('D1 the exchange wallet sees the unconfirmed deposit', len(seen) == 1 and seen[0]['confirmations'] == 0)
        # D2: the same coin again, everything back to the customer, higher fee
        raw2 = rpc('createrawtransaction', [{'txid': coin['txid'], 'vout': coin['vout']}], {C('getnewaddress', '', 'legacy'): round(coin['amount'] - 0.05, 8)})
        try:
            tx2 = rpc('sendrawtransaction', C('signrawtransactionwithwallet', raw2)['hex']); ok = True
        except Exception as e:
            tx2, ok = str(e), False
        mp = rpc('getrawmempool')
        check('D2 a higher fee payment of the same coin replaces the unconfirmed deposit', ok and tx2 in mp and tx1 not in mp)
        rpc('generatetoaddress', 1, C('getnewaddress', '', 'legacy'))
        bal = X('getbalances')['mine']
        check('D3 the deposit is gone from the exchange wallet', bal['trusted'] == 0 and bal['untrusted_pending'] == 0,
              f"trusted {bal['trusted']}, pending {bal['untrusted_pending']}")
        # D4: a confirmed deposit can not be replaced
        coin = [u for u in C('listunspent', 1) if 2000 < u['confirmations'] < 2085][0]   # ordinary coins (not from the claim blocks)
        raw3 = rpc('createrawtransaction', [{'txid': coin['txid'], 'vout': coin['vout']}], {dep: 100, C('getnewaddress', '', 'legacy'): round(coin['amount'] - 100.001, 8)})
        tx3 = rpc('sendrawtransaction', C('signrawtransactionwithwallet', raw3)['hex'])
        rpc('generatetoaddress', 1, C('getnewaddress', '', 'legacy'))
        raw4 = rpc('createrawtransaction', [{'txid': coin['txid'], 'vout': coin['vout']}], {C('getnewaddress', '', 'legacy'): round(coin['amount'] - 1, 8)})
        try:
            rpc('sendrawtransaction', C('signrawtransactionwithwallet', raw4)['hex']); refused = ''
        except Exception as e:
            refused = str(e)
        check('D4 once confirmed, a double spend of the deposit is refused', bool(refused), refused[:60])
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
