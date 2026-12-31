#!/usr/bin/env python3
"""A contract call from a vault that needs more than one coin (audit R3-8), and the getquantumstatus help text (R3-7).

R3-8: the contract sender is read from the transaction's first input. The wallet put the sender's coin first and then
lost that order in a sorted set, so a call that needed more than one coin failed at random with "Sender could not be
set, transaction was not committed!" (nothing was sent). This test gives a vault only small coins, so every call needs
several, and repeats the call.

S1 getquantumstatus passes the node's own help text check (-rpcdoccheck), including backstop_not_before (R3-7)
S2 every one of 12 contract calls paid from a vault of small coins is accepted (the sender coin is first every time)
S3 each call's msg.sender is that vault (the first 20 bytes of its program)
Usage: HEMPCOIND=/path/to/qtumd python3 test_sender_many_inputs.py
"""
import os, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)

# init code copies a 5 byte runtime: CALLER PUSH1 0 SSTORE STOP (stores msg.sender in slot 0)
CODE = '6005600c60003960056000f3' + '3360005500'
CALLS = 12


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-rpcdoccheck=1', '-txindex']
    a.start()
    try:
        t.ensure_wallet(a)
        try:
            st = a.rpc('getquantumstatus')
            t.check('S1 getquantumstatus passes the help text check, backstop_not_before listed', 'backstop_not_before' in st)
        except RuntimeError as e:
            t.check('S1 getquantumstatus passes the help text check, backstop_not_before listed', False, str(e)[:120])

        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        dep = a.rpc('createcontract', CODE, 250000, 0.0000004, mine, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        contract = dep['address']

        r = a.rpc('getnewvaultaddress', wallet='w')
        vault = r['address'] if isinstance(r, dict) else r
        program = a.rpc('getaddressinfo', vault, wallet='w')['scriptPubKey'][4:44]
        # 60 coins of 0.03 THC: one call needs gas (100,000 x 0.0000004 = 0.04) plus the fee, so always 2 or more coins.
        for _ in range(60):
            a.rpc('sendtoaddress', vault, 0.03, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)

        ok, wrong_sender, errors = 0, 0, []
        for i in range(CALLS):
            try:
                # change goes to another address, so the vault keeps only small coins and every call needs several
                res = a.rpc('sendtocontract', contract, '00', 0, 100000, None, vault, True, False, wallet='w')
                a.rpc('generatetoaddress', 1, mine, 10_000_000)
                tx = a.rpc('getrawtransaction', res['txid'], True)
                ok += 1 if len(tx['vin']) >= 2 else 0
                stored = list(list(a.rpc('getstorage', contract).values())[0].values())[0][-40:]
                if stored != program:
                    wrong_sender += 1
                if len(tx['vin']) < 2:
                    errors.append(f'call {i} used only {len(tx["vin"])} input')
            except RuntimeError as e:
                errors.append(f'call {i}: {str(e)[:90]}')
        t.check(f'S2 all {CALLS} calls from a vault of small coins are accepted, each with 2+ inputs', ok == CALLS, '; '.join(errors[:3]))
        t.check('S3 msg.sender is the vault on every call', ok == CALLS and wrong_sender == 0, f'wrong sender {wrong_sender}')
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
