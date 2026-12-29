#!/usr/bin/env python3
"""THC names in the wallet (build 22, Dec 28 2026): the calls the THC Tools "Get a name" window and the Send box make.

W1 Check: Tim.THC reserved for the creator vault of this wallet; a normal name is free
W2 Register the reserved name from the vault it is held for, at the normal price
W5a The owner vault may be empty after normal sends: the window tops it up with 1 THC first
W3 The window sees "this wallet owns it" (findvaultbyid on the owner)
W4 Send box: pay Tim.THC; the coins arrive at the name's vault
W5 Change where it pays, sent from the owner vault
W6 Renew with no sender given
W7 Give it away to another wallet's vault; this wallet no longer owns it, the other one does
Usage: HEMPCOIND=/path/to/qtumd python3 test_thc_names_wallet.py
"""
import os, sys, json, importlib.util
from eth_abi import encode, decode
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
ART = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'contracts', 'names', 'THCNames.json')))
M = ART['methods']
P3, P4, P5 = 100 * 10**8, 25 * 10**8, 5 * 10**8


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-txindex', '-logevents']
    a.start()
    try:
        t.ensure_wallet(a)
        a.rpc('createwallet', 'other')
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        big = a.rpc('getnewvaultaddress', 'main', wallet='w')
        small = a.rpc('getnewvaultaddress', 'small', wallet='w')
        a.rpc('sendtoaddress', big, 1000, wallet='w')
        a.rpc('sendtoaddress', small, 50, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)

        code = ART['bytecode'] + encode(['uint256', 'uint256', 'uint256', 'uint256', 'uint256', 'string[]'], [P3, P4, P5, 3_000_000 * 10**8, 10_000 * 10**8, ['tim']]).hex()
        C = a.rpc('createcontract', code, 4_000_000, 0.0000004, small, wallet='w')['address']
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        a.stop()
        a.extra = a.extra + [f'-thcnamesregistry={C}']
        a.start()
        for w in ('w', 'other'):
            try: a.rpc('loadwallet', w)
            except Exception: pass

        r = a.rpc('resolvename', 'tim.thc')
        out = a.rpc('callcontract', C, M['price(string,uint256)'] + encode(['string', 'uint256'], ['tim', 2]).hex())['executionResult']['output']
        held = a.rpc('findvaultbyid', r.get('reserved_for', ''), wallet='w') if r.get('reserved_for') else ''
        t.check('W1 check: Tim.THC is reserved for this wallet (the creator vault), price shown',
                r['status'] == 'reserved' and held == small and a.rpc('findvaultbyid', r['reserved_for'], wallet='other') == ''
                and decode(['uint256'], bytes.fromhex(out))[0] == 2 * P3, str(r))
        r2 = a.rpc('resolvename', 'free1.thc')
        t.check('W1b a normal free name shows free', r2['status'] == 'free', str(r2))

        target = a.rpc('getaddressinfo', a.rpc('getnewvaultaddress', 'name tim.thc', wallet='w'), wallet='w')
        data = M['register(string,bytes,uint256)'] + encode(['string', 'bytes', 'uint256'], ['tim', bytes.fromhex(target['scriptPubKey']), 2]).hex()
        a.rpc('sendtocontract', C, data, '200.00000000', 300000, None, held, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        r = a.rpc('resolvename', 'Tim.THC')
        owner_vault = a.rpc('findvaultbyid', r['owner'], wallet='w')
        t.check('W2 register the reserved name from the vault it is held for (paid); payments go to the new name vault',
                r['status'] == 'registered' and owner_vault == small and r['address'] == target['address'], str(r))
        t.check('W3 the window sees this wallet owns it (and the other wallet does not)',
                a.rpc('findvaultbyid', r['owner'], wallet='other') == '', owner_vault)

        before = a.rpc('getreceivedbyaddress', target['address'], 0, wallet='w')
        a.rpc('sendtoaddress', a.rpc('resolvename', 'Tim.THC')['address'], 7, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        after = a.rpc('getreceivedbyaddress', target['address'], 0, wallet='w')
        t.check('W4 Send box: paying Tim.THC lands in the name vault', round(after - before, 8) == 7, f'{before} -> {after}')

        # What the window does before an owner action: top up the owner vault if it has no confirmed coin.
        if not a.rpc('listunspent', 1, 9999999, [owner_vault], wallet='w'):
            a.rpc('sendtoaddress', owner_vault, 1, wallet='w')
            a.rpc('generatetoaddress', 1, mine, 10_000_000)
            t.check('W5a empty owner vault topped up with 1 THC', len(a.rpc('listunspent', 1, 9999999, [owner_vault], wallet='w')) == 1, '')
        other_vault = a.rpc('getnewvaultaddress', '', wallet='other')
        ospk = a.rpc('getaddressinfo', other_vault, wallet='other')['scriptPubKey']
        data = M['setTarget(string,bytes)'] + encode(['string', 'bytes'], ['tim', bytes.fromhex(ospk)]).hex()
        a.rpc('sendtocontract', C, data, '0', 300000, None, owner_vault, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        r = a.rpc('resolvename', 'tim.thc')
        t.check('W5 change where it pays, from the owner vault', r['address'] == other_vault, str(r))

        exp0 = r['expires']
        data = M['renew(string,uint256)'] + encode(['string', 'uint256'], ['tim', 1]).hex()
        a.rpc('sendtocontract', C, data, '100.00000000', 300000, None, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        r = a.rpc('resolvename', 'tim.thc')
        t.check('W6 renew with no sender given', r['expires'] - exp0 == 365 * 86400, f"{exp0} -> {r['expires']}")

        data = M['transfer(string,address)'] + encode(['string', 'address'], ['tim', '0x' + ospk[4:44]]).hex()
        a.rpc('sendtocontract', C, data, '0', 300000, None, owner_vault, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        r = a.rpc('resolvename', 'tim.thc')
        t.check('W7 give it away: the other wallet owns it now',
                a.rpc('findvaultbyid', r['owner'], wallet='w') == '' and a.rpc('findvaultbyid', r['owner'], wallet='other') == other_vault, str(r))
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
