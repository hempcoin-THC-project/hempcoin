#!/usr/bin/env python3
"""THC rescue path for frozen old style coins (commit and reveal).

After the freeze, an old style coin (P2PKH or P2WPKH) can still move, but only into quantum vaults, and only by
commit and reveal: a rescue commitment output OP_16 <SHA256("THC rescue v1" || pubkey || SHA256(outputs))> is made
first, and after the wait the coin is spent together with it, paying exactly the committed outputs.

Regtest: freeze at block 2,300, rescue on from block 1 with a 20 block wait. A miner wallet holds the mined coins;
wallet w gets one P2PKH coin, one P2WPKH coin and vault coins for fees; wallet x (an attacker) gets its own old coin.

R1  before the freeze old coins move normally; after it, a plain send from an old coin is refused
R2  step 1 publishes one commitment per old key and gives the amount
R3  a commitment can not be spent on its own (it only belongs to its rescue)
R4  the correct reveal is refused while the commitment is younger than the wait
R5  a reveal that pays anything other than the committed outputs is refused
R6  a reveal that pays a non vault output is refused
R7  the wallet refuses step 2 before the wait, with the blocks to go
R8  step 2 after the wait moves both old coins into the vault, the exact amount lands there
R9  an attacker can not add someone else's commitment to its own rescue
R10 the attacker's own rescue still works without it
R11 a wallet with no old coins left is told so (nothing is taken from vaults)
"""
import importlib.util, os, sys

spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)

SUNSET = 2300
WAIT = 20


def mine(a, n, addr):
    return a.rpc('generatetoaddress', n, addr, 10_000_000)


def main():
    (a,) = t.fresh(['A'])
    a.extra = [f'-thcsunsetheight={SUNSET}', '-thcclaimlastblock=0', '-thcoutputsendheight=0', '-thccanaryheight=0',
               f'-thclegacyrescue=1:{WAIT}', '-txindex']
    a.start()
    try:
        for w in ('m', 'w', 'x', 'y'):
            a.rpc('createwallet', w)
        mine_addr = a.rpc('getnewaddress', '', 'legacy', wallet='m')
        mine(a, 2120, mine_addr)
        pkh = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        wpkh = a.rpc('getnewaddress', '', 'bech32', wallet='w')
        fee_vault = a.rpc('getnewvaultaddress', 'fees', wallet='w')
        save = a.rpc('getnewvaultaddress', 'rescued', wallet='w')
        x_old = a.rpc('getnewaddress', '', 'legacy', wallet='x')
        x_vault = a.rpc('getnewvaultaddress', 'fees', wallet='x')
        x_save = a.rpc('getnewvaultaddress', 'x rescued', wallet='x')
        y1 = a.rpc('getnewaddress', '', 'legacy', wallet='y')
        y2 = a.rpc('getnewaddress', '', 'bech32', wallet='y')
        y_fee = a.rpc('getnewvaultaddress', 'fees', wallet='y')
        for addr, amt in ((pkh, 100), (wpkh, 50), (fee_vault, 20), (x_old, 30), (x_vault, 20), (y1, 40), (y2, 25), (y_fee, 20)):
            a.rpc('sendtoaddress', addr, amt, wallet='m')
        mine(a, 1, mine_addr)

        # R1: before the freeze an old coin moves; after it, a plain send is refused.
        h = a.rpc('getblockcount')
        mine(a, SUNSET - h - 1, mine_addr)
        try:
            a.rpc('sendtoaddress', a.rpc('getnewvaultaddress', '', wallet='m'), 1, wallet='m')
            pre_ok = True
        except RuntimeError as e:
            pre_ok = False
        mine(a, 2, mine_addr)
        # Make sure the plain send really tried an old coin: spend the P2PKH coin explicitly.
        coins = {u['address']: u for u in a.rpc('listunspent', 1, 9999999, [pkh, wpkh], wallet='w')}
        raw = a.rpc('createrawtransaction', [{'txid': coins[pkh]['txid'], 'vout': coins[pkh]['vout']}], [{fee_vault: 99}])
        signed = a.rpc('signrawtransactionwithwallet', raw, wallet='w')
        acc = a.rpc('testmempoolaccept', [signed['hex']])[0]
        t.check('R1 old coins move before the freeze, and a plain spend of an old coin is refused after it',
                pre_ok and not acc['allowed'] and acc.get('reject-reason', '') in ('bad-txns-legacy-sunset', 'bad-txns-rescue-no-commitment'), f"{acc}")

        # R2: step 1.
        r = a.rpc('rescuelegacycoins', save, wallet='w')
        commit_tx = a.rpc('getrawtransaction', r['txid'], True)
        commit_outs = [o for o in commit_tx['vout'] if o['scriptPubKey']['hex'].startswith('6020')]
        t.check('R2 step 1 publishes one commitment per old key and gives the amount',
                r['step'] == 'commit' and r['keys'] == 2 and r['coins'] == 2 and len(commit_outs) == 2 and 149 < float(r['amount']) < 150.1, str(r))
        mine(a, 1, mine_addr)

        # R3: a commitment on its own.
        c0 = commit_outs[0]
        raw = a.rpc('createrawtransaction', [{'txid': r['txid'], 'vout': c0['n']}], [{fee_vault: float(c0['value']) / 2}])
        acc = a.rpc('testmempoolaccept', [raw])[0]
        t.check('R3 a rescue commitment can not be spent on its own', not acc['allowed'] and 'rescue-commit-unused' in acc.get('reject-reason', ''), str(acc))

        # The correct reveal, built by hand: both old coins plus both commitments, paying exactly the amount.
        def reveal(outputs):
            ins = [{'txid': coins[pkh]['txid'], 'vout': coins[pkh]['vout']}, {'txid': coins[wpkh]['txid'], 'vout': coins[wpkh]['vout']}]
            ins += [{'txid': r['txid'], 'vout': o['n']} for o in commit_outs]
            raw = a.rpc('createrawtransaction', ins, outputs)
            return a.rpc('signrawtransactionwithwallet', raw, wallet='w')['hex']

        good = reveal([{save: r['amount']}])
        acc = a.rpc('testmempoolaccept', [good])[0]
        t.check('R4 the correct reveal is refused while the commitment is younger than the wait', not acc['allowed'] and 'rescue-too-early' in acc.get('reject-reason', ''), str(acc))

        mine(a, WAIT, mine_addr)
        other = reveal([{x_save: r['amount']}])
        acc = a.rpc('testmempoolaccept', [other])[0]
        t.check('R5 a reveal paying other outputs than the committed ones is refused', not acc['allowed'] and acc.get('reject-reason', '') in ('bad-txns-rescue-no-commitment', 'bad-txns-rescue-commit-unused'), str(acc))
        legacy_out = reveal([{save: float(r['amount']) - 1}, {mine_addr: 0.5}])
        acc = a.rpc('testmempoolaccept', [legacy_out])[0]
        t.check('R6 a reveal with a non vault output is refused', not acc['allowed'] and 'rescue-not-vault' in acc.get('reject-reason', ''), str(acc))

        # R7: the wallet refuses step 2 too early (fresh commitment by x).
        rx = a.rpc('rescuelegacycoins', x_save, wallet='x')
        mine(a, 1, mine_addr)
        try:
            a.rpc('rescuelegacycoins', x_save, rx['txid'], rx['amount'], wallet='x')
            early = ''
        except RuntimeError as e:
            early = str(e)
        t.check('R7 the wallet refuses step 2 before the wait and says how many blocks are left', 'Too early' in early and 'blocks to go' in early, early[:160])

        # R8: step 2.
        before = a.rpc('getreceivedbyaddress', save, 0, wallet='w')
        r2 = a.rpc('rescuelegacycoins', save, r['txid'], r['amount'], wallet='w')
        mine(a, 1, mine_addr)
        got = a.rpc('getreceivedbyaddress', save, 1, wallet='w')
        left = a.rpc('listunspent', 1, 9999999, [pkh, wpkh], wallet='w')
        t.check('R8 step 2 moves both old coins into the vault and the exact amount lands there',
                r2['step'] == 'reveal' and r2['coins'] == 2 and float(got) - float(before) == float(r['amount']) and not left, f"{r2} got {got} left {len(left)}")

        # R9 and R10: x adds w's... (w's are spent now) so x builds its rescue with a stranger commitment from w.
        mine(a, WAIT, mine_addr)
        xcoins = a.rpc('listunspent', 1, 9999999, [x_old], wallet='x')
        xtx = a.rpc('getrawtransaction', rx['txid'], True)
        xcommit = [o for o in xtx['vout'] if o['scriptPubKey']['hex'].startswith('6020')]
        # A stranger commitment: one more commitment made by m for some other key, spendable only with that key.
        stranger = a.rpc('rescuelegacycoins', a.rpc('getnewvaultaddress', '', wallet='m'), wallet='m')
        mine(a, WAIT + 1, mine_addr)
        stx = a.rpc('getrawtransaction', stranger['txid'], True)
        scommit = [o for o in stx['vout'] if o['scriptPubKey']['hex'].startswith('6020')][0]
        ins = [{'txid': u['txid'], 'vout': u['vout']} for u in xcoins] + [{'txid': rx['txid'], 'vout': o['n']} for o in xcommit]
        steal = a.rpc('createrawtransaction', ins + [{'txid': stranger['txid'], 'vout': scommit['n']}], [{x_save: rx['amount']}])
        steal = a.rpc('signrawtransactionwithwallet', steal, wallet='x')['hex']
        acc = a.rpc('testmempoolaccept', [steal])[0]
        t.check("R9 an attacker can not add someone else's commitment to its own rescue", not acc['allowed'] and 'rescue-commit-unused' in acc.get('reject-reason', ''), str(acc))
        r3 = a.rpc('rescuelegacycoins', x_save, rx['txid'], rx['amount'], wallet='x')
        mine(a, 1, mine_addr)
        t.check("R10 the attacker's own rescue still works without it", r3['step'] == 'reveal' and float(a.rpc('getreceivedbyaddress', x_save, 1, wallet='x')) == float(rx['amount']), str(r3))

        # R12: one old address to one vault address (what the wallet app does): from_address limits a rescue to one key.
        yv1 = a.rpc('getnewvaultaddress', 'from y1', wallet='y')
        yv2 = a.rpc('getnewvaultaddress', 'from y2', wallet='y')
        s1 = a.rpc('rescuelegacycoins', yv1, None, None, y1, wallet='y')
        mine(a, 1, mine_addr)
        s2 = a.rpc('rescuelegacycoins', yv2, None, None, y2, wallet='y')
        t.check('R12 step 1 with from_address commits only that old address',
                s1['keys'] == 1 and s1['coins'] == 1 and 39.9 < float(s1['amount']) < 40.1 and s2['keys'] == 1 and 24.9 < float(s2['amount']) < 25.1, f'{s1} {s2}')
        mine(a, WAIT + 1, mine_addr)
        e1 = a.rpc('rescuelegacycoins', yv1, s1['txid'], s1['amount'], y1, wallet='y')
        e2 = a.rpc('rescuelegacycoins', yv2, s2['txid'], s2['amount'], y2, wallet='y')
        mine(a, 1, mine_addr)
        g1 = float(a.rpc('getreceivedbyaddress', yv1, 1, wallet='y'))
        g2 = float(a.rpc('getreceivedbyaddress', yv2, 1, wallet='y'))
        t.check('R13 each old address lands in its own vault address, nothing combined',
                e1['coins'] == 1 and e2['coins'] == 1 and g1 == float(s1['amount']) and g2 == float(s2['amount']), f'{g1} {g2}')

        # R11: once its old coins are rescued, the wallet has nothing left to offer.
        try:
            a.rpc('rescuelegacycoins', x_save, wallet='x')
            acc_p2pk = False
        except RuntimeError as e:
            acc_p2pk = 'no old style coins' in str(e)
        t.check('R11 a wallet with no old coins left is told so', acc_p2pk)
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
