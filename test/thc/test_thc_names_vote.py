#!/usr/bin/env python3
"""THC names price votes (build 22, Dec 28 2026): holders lock THC in the names contract to vote on yearly prices.

V1 a proposal more than 2x up or down is refused, and the coins come back to the vault
V2 a proposal within 2x opens a 30 day vote; the proposer's coins count as yes
V3 only one vote at a time
V4 voting from vaults, and a voter cannot switch sides
V5 nothing can be settled or withdrawn before the 30 days end
V6 a vote that wins inside 180 days of the last change does not change prices
V7 withdraw: the locked THC comes back into the voter's own vault (contract payout to the calling vault)
V8 a vote without the quorum does not change prices
V9 a vote with more yes, the quorum and the 180 day gap changes prices; new registrations pay the new price
V10 after all withdrawals the contract holds exactly the fees (votes never take fee money, fees never leave)
Usage: HEMPCOIND=/path/to/qtumd python3 test_thc_names_vote.py
"""
import os, sys, json, time, importlib.util
from eth_abi import encode, decode
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
ART = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'contracts', 'names', 'THCNames.json')))
M = ART['methods']
COIN = 10**8
P3, P4, P5 = 100 * COIN, 25 * COIN, 5 * COIN
QUORUM, MINPROP = 3000 * COIN, 100 * COIN
GP = 0.0000004
DAY = 86400


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-txindex', '-logevents']
    a.start()
    try:
        t.ensure_wallet(a)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        clock = [int(time.time())]

        def blocks(n=1):
            a.rpc('generatetoaddress', n, mine, 10_000_000)

        def advance(days):
            clock[0] += days * DAY
            a.rpc('setmocktime', clock[0])
            blocks(15)

        def vault(amount):
            v = a.rpc('getnewvaultaddress', '', wallet='w')
            a.rpc('sendtoaddress', v, amount, wallet='w')
            blocks()
            return v, a.rpc('getaddressinfo', v, wallet='w')['scriptPubKey']

        def bal(spk):
            return sum(round(u['amount'] * COIN) for u in a.rpc('listunspent', 0, wallet='w') if u['scriptPubKey'] == spk)

        def call(sig, types, args, out):
            r = a.rpc('callcontract', C, M[sig] + encode(types, args).hex())['executionResult']
            return decode(out, bytes.fromhex(r['output'])) if r['excepted'] == 'None' else None

        def send(sig, types, args, value, sender):
            txid = a.rpc('sendtocontract', C, M[sig] + encode(types, args).hex(), f'{value / COIN:.8f}', 300000, GP, sender, wallet='w')['txid']
            blocks()
            rc = a.rpc('gettransactionreceipt', txid)
            return rc[0]['excepted'] if rc else 'no receipt'

        def prices():
            return tuple(call(f'price{n}()', [], [], ['uint256'])[0] for n in (3, 4, 5))

        def prop(i):
            return call('proposals(uint256)', ['uint256'], [i], ['uint256', 'uint256', 'uint256', 'uint64', 'bool', 'bool', 'uint256', 'uint256'])

        creator, cspk = vault(100)
        v1, s1 = vault(10000)
        v2, s2 = vault(5000)
        code = ART['bytecode'] + encode(['uint256', 'uint256', 'uint256', 'uint256', 'uint256', 'string[]'], [P3, P4, P5, QUORUM, MINPROP, []]).hex()
        C = a.rpc('createcontract', code, 4_000_000, GP, creator, wallet='w')['address']
        blocks()
        # one paid name so the contract holds fees
        send('register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['abcde', bytes.fromhex(s1), 1], P5, v1)
        fees = P5

        b0 = bal(s1)
        ex = send('propose(uint256,uint256,uint256)', ['uint256', 'uint256', 'uint256'], [P3 * 3, P4, P5], MINPROP, v1)
        t.check('V1 more than 2x is refused and the coins come back', ex != 'None' and b0 - bal(s1) < COIN, f'{ex} lost {(b0 - bal(s1)) / COIN}')

        ex = send('propose(uint256,uint256,uint256)', ['uint256', 'uint256', 'uint256'], [P3 // 2, P4 * 2, P5], 3000 * COIN, v1)
        p = prop(0)
        t.check('V2 a proposal within 2x opens a vote, proposer counts as yes', ex == 'None' and p[6] == 3000 * COIN and not p[4], str(p))

        ex = send('propose(uint256,uint256,uint256)', ['uint256', 'uint256', 'uint256'], [P3, P4, P5 * 2], MINPROP, v2)
        t.check('V3 only one vote at a time', ex != 'None', ex)

        ex1 = send('vote(uint256,bool)', ['uint256', 'bool'], [0, False], 1000 * COIN, v2)
        ex2 = send('vote(uint256,bool)', ['uint256', 'bool'], [0, True], 10 * COIN, v2)
        p = prop(0)
        t.check('V4 vote from a vault; switching sides refused', ex1 == 'None' and ex2 != 'None' and p[7] == 1000 * COIN, f'{ex1} {ex2} {p}')

        ex1 = send('execute(uint256)', ['uint256'], [0], 0, v2)
        ex2 = send('withdraw(uint256)', ['uint256'], [0], 0, v2)
        t.check('V5 no settle or withdraw before the vote ends', ex1 != 'None' and ex2 != 'None', f'{ex1} {ex2}')

        advance(31)
        ex = send('execute(uint256)', ['uint256'], [0], 0, v2)
        p = prop(0)
        t.check('V6 a winning vote inside 180 days of the last change does not change prices',
                ex == 'None' and p[4] and not p[5] and prices() == (P3, P4, P5), f'{p} {prices()}')

        before1, before2 = bal(s1), bal(s2)
        e1 = send('withdraw(uint256)', ['uint256'], [0], 0, v1)
        e2 = send('withdraw(uint256)', ['uint256'], [0], 0, v2)
        got1, got2 = bal(s1) - before1, bal(s2) - before2
        t.check('V7 withdraw: locked THC comes back into the voter\'s own vault',
                e1 == 'None' and e2 == 'None' and 2999 * COIN < got1 <= 3000 * COIN and 999 * COIN < got2 <= 1000 * COIN,
                f'v1 +{got1 / COIN} v2 +{got2 / COIN}')

        advance(160)   # past 180 days since creation
        send('propose(uint256,uint256,uint256)', ['uint256', 'uint256', 'uint256'], [P3 // 2, P4 * 2, P5], MINPROP, v1)
        advance(31)
        send('execute(uint256)', ['uint256'], [1], 0, v2)
        p = prop(1)
        t.check('V8 without the quorum prices do not change', p[4] and not p[5] and prices() == (P3, P4, P5), f'{p}')
        send('withdraw(uint256)', ['uint256'], [1], 0, v1)

        send('propose(uint256,uint256,uint256)', ['uint256', 'uint256', 'uint256'], [P3 // 2, P4 * 2, P5], 2500 * COIN, v1)
        send('vote(uint256,bool)', ['uint256', 'bool'], [2, False], 1000 * COIN, v2)
        advance(31)
        send('execute(uint256)', ['uint256'], [2], 0, v2)
        p = prop(2)
        (newp,) = call('price(string,uint256)', ['string', 'uint256'], ['abc', 1], ['uint256'])
        ex = send('register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['abc', bytes.fromhex(s2), 1], P3 // 2, v2)
        fees += P3 // 2
        t.check('V9 yes wins with quorum after 180 days: prices change, new registrations pay the new price',
                p[5] and prices() == (P3 // 2, P4 * 2, P5) and newp == P3 // 2 and ex == 'None', f'{p} {prices()} {ex}')

        send('withdraw(uint256)', ['uint256'], [2], 0, v1)
        send('withdraw(uint256)', ['uint256'], [2], 0, v2)
        held = a.rpc('getaccountinfo', C)['balance']
        (locked,) = call('totalLocked()', [], [], ['uint256'])
        t.check('V10 after all withdrawals the contract holds exactly the fees', held == fees and locked == 0, f'{held / COIN} vs fees {fees / COIN}, locked {locked}')
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
