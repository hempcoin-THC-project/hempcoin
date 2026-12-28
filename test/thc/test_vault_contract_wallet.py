#!/usr/bin/env python3
"""Contract calls from vault coins in the wallet (build 22 step 4, Dec 28 2026).

The chain has accepted vault paid contract calls since build 18 (vault sender rule): the vault coin is the first input,
msg.sender is the first 20 bytes of the vault program and unused gas returns to the vault. This checks the wallet's own
commands now do it:

C1 createcontract with a vault as sender deploys, with no OP_SENDER output and the vault coin first
C2 sendtocontract with a vault as sender: msg.sender is the vault (first 20 bytes of its program)
C3 unused gas comes back into that vault
C4 a wallet holding only vault coins calls a contract with no sender given (the wallet picks a vault)
C5 callcontract (read only) accepts a vault as sender and runs as that vault (no internal error)
C6 a vault with no spendable coins is refused with a clear message
Usage: HEMPCOIND=/path/to/qtumd python3 test_vault_contract_wallet.py
"""
import os, sys, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)

# init code copies a 5 byte runtime: CALLER PUSH1 0 SSTORE STOP (stores msg.sender in slot 0)
CODE = '6005600c60003960056000f3' + '3360005500'
# runtime that returns msg.sender: CALLER PUSH1 0 MSTORE PUSH1 32 PUSH1 0 RETURN
RET_CODE = '600a600c600039600a6000f3' + '3360005260206000f3'


def has_op_sender(a, txid):
    return any(o['scriptPubKey']['hex'].find('c4') >= 0 and o['scriptPubKey'].get('type') in ('call_sender', 'create_sender')
               for o in a.rpc('getrawtransaction', txid, True)['vout'])


def stored_sender(a, contract):
    slot = list(a.rpc('getstorage', contract).values())[0]
    return list(slot.values())[0][-40:]


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-txindex']
    a.start()
    try:
        t.ensure_wallet(a)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        v1 = a.rpc('getnewvaultaddress', 'c', wallet='w')
        spk1 = a.rpc('getaddressinfo', v1, wallet='w')['scriptPubKey']
        a.rpc('sendtoaddress', v1, 20, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)

        # C1 deploy from a vault
        try:
            dep = a.rpc('createcontract', CODE, 250000, 0.0000004, v1, wallet='w')
            ok1 = True; err = ''
        except RuntimeError as e:
            ok1 = False; err = str(e)[:150]
        if ok1:
            a.rpc('generatetoaddress', 1, mine, 10_000_000)
            d = a.rpc('getrawtransaction', dep['txid'], True)
            first = a.rpc('getrawtransaction', d['vin'][0]['txid'], True)['vout'][d['vin'][0]['vout']]['scriptPubKey']['hex']
            ok1 = d.get('confirmations', 0) >= 1 and first == spk1 and not has_op_sender(a, dep['txid'])
            err = f'first input is the vault: {first == spk1}'
        t.check('C1 createcontract with a vault sender deploys (vault coin first, no OP_SENDER)', ok1, err)
        if not ok1:
            return 1
        contract = dep['address']

        # C2 / C3 call from the vault
        r = a.rpc('sendtocontract', contract, '00', 0, 100000, 0.0000004, v1, wallet='w')
        blk = a.rpc('generatetoaddress', 1, mine, 10_000_000)[0]
        t.check('C2 sendtocontract from a vault: msg.sender is the vault', stored_sender(a, contract) == spk1[4:44], f'{stored_sender(a, contract)} vs {spk1[4:44]}')
        cb = a.rpc('getblock', blk, 2)['tx'][0]
        refund = [o['value'] for o in cb['vout'] if o['scriptPubKey']['hex'] == spk1]
        t.check('C3 unused gas comes back into the paying vault', len(refund) == 1 and refund[0] > 0, f'{refund}')

        # C4 vault only wallet, no sender given
        a.rpc('createwallet', 'v')
        v2 = a.rpc('getnewvaultaddress', '', wallet='v')
        spk2 = a.rpc('getaddressinfo', v2, wallet='v')['scriptPubKey']
        fund = a.rpc('sendtoaddress', v2, 5, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        a.rpc('syncwithvalidationinterfacequeue')   # the new wallet must see the funding block before it spends
        t.log('vault only wallet balance', a.rpc('getbalances', wallet='v')['mine'], 'funding confirmations', a.rpc('getrawtransaction', fund, True).get('confirmations'))
        try:
            r4 = a.rpc('sendtocontract', contract, '00', 0, 100000, 0.0000004, wallet='v')
            a.rpc('generatetoaddress', 1, mine, 10_000_000)
            t.check('C4b the result reports the vault and its 20 byte identity', r4.get('sender') == v2 and r4.get('hash160') == spk2[4:44], f"{r4.get('sender')} {r4.get('hash160')}")
            ok4 = stored_sender(a, contract) == spk2[4:44]; e4 = stored_sender(a, contract)
        except RuntimeError as e:
            ok4 = False; e4 = str(e)[:150]
        t.check('C4 vault only wallet calls a contract with no sender given', ok4, e4)

        # C5 read only call as a vault
        dep2 = a.rpc('createcontract', RET_CODE, 250000, 0.0000004, v1, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        try:
            out = a.rpc('callcontract', dep2['address'], '00', v1)
            got = out['executionResult']['output'][-40:]
            ok5 = got == spk1[4:44]; e5 = got
        except RuntimeError as e:
            ok5 = False; e5 = str(e)[:150]
        t.check('C5 callcontract runs as the vault when given a vault sender', ok5, e5)

        # C6 empty vault refused clearly
        v3 = a.rpc('getnewvaultaddress', '', wallet='w')
        try:
            a.rpc('sendtocontract', contract, '00', 0, 100000, 0.0000004, v3, wallet='w'); e6 = 'accepted'
        except RuntimeError as e:
            e6 = str(e)
        t.check('C6 a vault with no coins is refused with a clear message', 'no spendable coins' in e6, e6[:100])
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
