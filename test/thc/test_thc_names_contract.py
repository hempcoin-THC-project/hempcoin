#!/usr/bin/env python3
"""THC names contract (build 22, Dec 28 2026): contracts/names/THCNames.sol on regtest, called from vault coins.

N1 reserved name: held for the creator, not usable, refused for others (coins back), creator registers it at the normal price
N2 price and availability
N3 register from a vault: the name resolves to its target, owner is the vault identity
N4 a wrong payment is refused and the coins come back to the paying vault (nothing lost)
N5 a taken name cannot be registered by someone else
N6 only the owner can change the target or hand the name on
N7 anyone can renew; the expiry moves a year
N8 bad names are refused (upper case, too short, hyphen at the edge, other characters)
N9 fees stay locked in the contract (its balance equals the fees paid)
N10 after the paid period and grace, the name resolves to nothing and is free again
N11 resolvename: both spellings resolve; free, invalid and no registry
N12 the -thcnamesregistry setting
N13 findvaultbyid
Usage: HEMPCOIND=/path/to/qtumd python3 test_thc_names_contract.py
"""
import os, sys, json, time, importlib.util
from eth_abi import encode, decode
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
ART = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'contracts', 'names', 'THCNames.json')))
M = ART['methods']
P3, P4, P5 = 100 * 10**8, 25 * 10**8, 5 * 10**8          # test prices in satoshis
GAS = 1_000_000
GP = 0.0000004


def sel(sig, types, args):
    return M[sig] + encode(types, args).hex()


def call(a, contract, sig, types, args, out_types, sender=None):
    r = a.rpc('callcontract', contract, sel(sig, types, args), *( [sender] if sender else [] ))
    ex = r['executionResult']
    if ex['excepted'] != 'None':
        return None, ex.get('exceptedMessage') or ex['excepted']
    return decode(out_types, bytes.fromhex(ex['output'])), None


def send(a, mine, contract, sig, types, args, value, sender):
    r = a.rpc('sendtocontract', contract, sel(sig, types, args), value / 1e8, GAS, GP, sender, wallet='w')
    blk = a.rpc('generatetoaddress', 1, mine, 10_000_000)[0]
    rc = a.rpc('gettransactionreceipt', r['txid'])
    return r['txid'], blk, (rc[0]['excepted'] if rc else 'no receipt')


def vault(a, amount, mine):
    v = a.rpc('getnewvaultaddress', '', wallet='w')
    spk = a.rpc('getaddressinfo', v, wallet='w')['scriptPubKey']
    a.rpc('sendtoaddress', v, amount, wallet='w')
    a.rpc('generatetoaddress', 1, mine, 10_000_000)
    return v, spk, bytes.fromhex(spk[4:44])


def vault_balance(a, spk):
    return sum(round(u['amount'] * 1e8) for u in a.rpc('listunspent', 0, wallet='w') if u['scriptPubKey'] == spk)


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-txindex', '-logevents']
    a.start()
    try:
        t.ensure_wallet(a)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        creator, cspk, cid = vault(a, 100, mine)
        tim, tspk, tid = vault(a, 500, mine)
        bob, bspk, bid = vault(a, 500, mine)

        code = ART['bytecode'] + encode(['uint256', 'uint256', 'uint256', 'uint256', 'uint256', 'string[]'],
                                        [P3, P4, P5, 3_000_000 * 10**8, 10_000 * 10**8, ['boss']]).hex()
        dep = a.rpc('createcontract', code, 4_000_000, GP, creator, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        C = dep['address']
        (tgt, owner, exp, reg), err = call(a, C, 'resolve(string)', ['string'], ['boss'], ['bytes', 'address', 'uint64', 'uint64'])
        (av,), _ = call(a, C, 'available(string)', ['string'], ['boss'], ['bool'])
        rn = a.rpc('resolvename', 'Boss.THC', C)
        before = vault_balance(a, bspk)
        _, _, exb = send(a, mine, C, 'register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['boss', bytes.fromhex(bspk), 1], P4, bob)
        lostb = before - vault_balance(a, bspk)
        _, _, exc = send(a, mine, C, 'register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['boss', bytes.fromhex(cspk), 1], P4, creator)
        (tgt2, owner2, _, _), _ = call(a, C, 'resolve(string)', ['string'], ['boss'], ['bytes', 'address', 'uint64', 'uint64'])
        (rb,), _ = call(a, C, 'reservedBy(string)', ['string'], ['boss'], ['address'])
        t.check('N1 reserved name: held for the creator, refused for others with coins back, creator pays the normal price',
                tgt == b'' and not av and rn['status'] == 'reserved' and rn['reserved_for'] == cid.hex()
                and exb != 'None' and lostb < 10**8 and exc == 'None' and tgt2.hex() == cspk
                and owner2.lower() == '0x' + cid.hex() and int(rb, 16) == 0,
                f"{rn} bob:{exb} lost {lostb / 1e8} creator:{exc}")

        (p,), _ = call(a, C, 'price(string,uint256)', ['string', 'uint256'], ['tim', 2], ['uint256'])
        (av,), _ = call(a, C, 'available(string)', ['string'], ['tim'], ['bool'])
        (p5,), _ = call(a, C, 'price(string,uint256)', ['string', 'uint256'], ['timothy', 1], ['uint256'])
        t.check('N2 price and availability', p == 2 * P3 and av and p5 == P5, f'{p} {av} {p5}')

        _, _, ex = send(a, mine, C, 'register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['tim', bytes.fromhex(tspk), 1], P3, tim)
        (tgt, owner, exp, reg), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        t.check('N3 register from a vault: name resolves to the vault, owner is the vault identity',
                ex == 'None' and tgt.hex() == tspk and owner.lower() == '0x' + tid.hex(), f'excepted {ex}')

        before = vault_balance(a, bspk)
        txid, blk, ex = send(a, mine, C, 'register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['bobby', bytes.fromhex(bspk), 1], P5 - 1, bob)
        after = vault_balance(a, bspk)
        lost = before - after
        t.check('N4 wrong payment refused and the coins come back to the paying vault', ex != 'None' and lost < 10**8,
                f'excepted {ex}, vault went {before / 1e8} -> {after / 1e8} (only gas and fee spent: {lost / 1e8})')

        _, _, ex = send(a, mine, C, 'register(string,bytes,uint256)', ['string', 'bytes', 'uint256'], ['tim', bytes.fromhex(bspk), 1], P3, bob)
        (tgt, owner, _, _), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        t.check('N5 a taken name cannot be registered by someone else', ex != 'None' and tgt.hex() == tspk, f'excepted {ex}')

        _, _, ex1 = send(a, mine, C, 'setTarget(string,bytes)', ['string', 'bytes'], ['tim', bytes.fromhex(bspk)], 0, bob)
        _, _, ex2 = send(a, mine, C, 'setTarget(string,bytes)', ['string', 'bytes'], ['tim', bytes.fromhex(cspk)], 0, tim)
        (tgt, _, _, _), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        _, _, ex3 = send(a, mine, C, 'transfer(string,address)', ['string', 'address'], ['tim', '0x' + bid.hex()], 0, bob)
        _, _, ex4 = send(a, mine, C, 'transfer(string,address)', ['string', 'address'], ['tim', '0x' + bid.hex()], 0, tim)
        (_, owner, _, _), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        t.check('N6 only the owner changes the target or hands the name on',
                ex1 != 'None' and ex2 == 'None' and tgt.hex() == cspk and ex3 != 'None' and ex4 == 'None' and owner.lower() == '0x' + bid.hex(),
                f'{ex1} {ex2} {ex3} {ex4}')

        (_, _, exp0, _), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        _, _, ex = send(a, mine, C, 'renew(string,uint256)', ['string', 'uint256'], ['tim', 1], P3, creator)
        (_, _, exp1, _), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        t.check('N7 anyone can renew; expiry moves a year', ex == 'None' and exp1 - exp0 == 365 * 86400, f'{exp0} -> {exp1}')

        bad = ['Tim', 'ti', '-tim', 'tim-', 't--m', 'tim.thc', 'tim_1']
        refused = [call(a, C, 'available(string)', ['string'], [n], ['bool'])[0] is None for n in bad]
        t.check('N8 bad names are refused', all(refused), str(dict(zip(bad, refused))))

        bal = a.rpc('getaccountinfo', C)['balance']
        t.check('N9 fees stay locked in the contract', bal == P3 + P3 + P4, f'{bal / 1e8} THC held, fees paid {(P3 + P3 + P4) / 1e8}')

        r1 = a.rpc('resolvename', 'Tim.THC', C)
        r2 = a.rpc('resolvename', 'tim@thc', C)
        r2b = a.rpc('resolvename', 'tim', C)
        r3 = a.rpc('resolvename', 'nobody', C)
        r4 = a.rpc('resolvename', 'ti', C)
        r5 = a.rpc('resolvename', 'tim.thc')
        t.check('N11 resolvename: Tim.THC and tim give the vault; tim@thc is not a name; free, invalid, no registry clear',
                r1['status'] == 'registered' and r1['address'] == creator and r2['status'] == 'invalid' and r2b['address'] == creator and r1['owner'] == bid.hex()
                and r1['age_days'] == 0 and r3['status'] == 'free' and r4['status'] == 'invalid' and r5['status'] == 'no_registry',
                f"{r1} | {r3['status']} {r4['status']} {r5['status']}")
        f1 = a.rpc('findvaultbyid', bid.hex(), wallet='w')
        f2 = a.rpc('findvaultbyid', '0x' + '11' * 20, wallet='w')
        t.check('N13 findvaultbyid maps a vault identity back to its thc1z address', f1 == bob and f2 == '', f'{f1} {f2!r}')
        a.stop()
        a.extra = a.extra + [f'-thcnamesregistry={C}']
        a.start()
        r6 = a.rpc('resolvename', 'boss.thc')
        t.check('N12 -thcnamesregistry setting is used', r6['status'] == 'registered' and r6['address'] == creator, str(r6))

        # N10: jump past expiry plus grace (mock time two years ahead)
        now = int(time.time())
        # N14: 60 days after the paid year ends the name is still held (grace is 90 days since Dec 29)
        a.rpc('setmocktime', now + 790 * 86400)   # tim is paid 2 years (N7 renewed it), so day 790 is 60 days into grace
        for _ in range(15):
            a.rpc('generatetoaddress', 1, mine, 10_000_000)
        (avg,), _ = call(a, C, 'available(string)', ['string'], ['tim'], ['bool'])
        (gr,), _ = call(a, C, 'GRACE()', [], [], ['uint256'])
        rg = a.rpc('resolvename', 'tim')
        t.check('N14 grace is 90 days: 60 days after expiry the name is not free, and resolvename says expired with the renew deadline',
                gr == 90 * 86400 and not avg and rg['status'] == 'expired' and rg['grace_until'] == rg['expires'] + 90 * 86400 and 'address' not in rg,
                f'grace {gr} available {avg} {rg}')
        for days in (900,):   # past 2 paid years plus 90 days grace
            a.rpc('setmocktime', now + days * 86400)
            for _ in range(15):
                a.rpc('generatetoaddress', 1, mine, 10_000_000)
        (tgt, owner, exp, _), _ = call(a, C, 'resolve(string)', ['string'], ['tim'], ['bytes', 'address', 'uint64', 'uint64'])
        (av,), _ = call(a, C, 'available(string)', ['string'], ['tim'], ['bool'])
        t.check('N10 after the paid period and grace the name resolves to nothing and is free', tgt == b'' and av, f'target {tgt.hex()} available {av}')
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
