#!/usr/bin/env python3
"""Tokens and NFTs held by quantum vaults, with the wallet's own templates (contracts/templates), on regtest.

T1 a vault creates a THCToken (fixed supply) and the whole supply is its balance (qrc20balanceof with a vault address)
T2 qrc20transfer from a vault to another vault moves the tokens; both balances are right
T3 gethexaddress gives a vault's contract ID (the first 20 bytes of its program), the same ID the token uses
T4 a vault creates a THCCollection, mints an item with a link to another vault, ownerOf and tokenURI are right
T5 the new owner (a vault) transfers the item on; the creator can not take it back
T6 a link longer than 256 bytes is refused, and minting by anyone but the creator is refused
"""
import json, os, sys, time, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
TPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'contracts', 'templates')
TOKEN = json.load(open(os.path.join(TPL, 'THCToken.json')))
COLL = json.load(open(os.path.join(TPL, 'THCCollection.json')))


def u256(n): return '%064x' % n


def enc_args(args):
    """ABI encode (str | int) arguments: strings are dynamic."""
    head, tail = '', ''
    base = 32 * len(args)
    for a in args:
        if isinstance(a, str):
            head += u256(base + len(tail) // 2)
            b = a.encode()
            tail += u256(len(b)) + b.hex() + '00' * ((32 - len(b) % 32) % 32)
        else:
            head += u256(a)
    return head + tail


def call_data(methods, sig, args):
    return methods[sig] + enc_args(args)


def addr_arg(hex20): return int(hex20, 16)


def main():
    a, = t.fresh(['A'])
    a.start()
    try:
        addr = t.base_chain(a, 600)
        v1 = a.rpc('getnewvaultaddress', wallet='w'); v1 = v1['address'] if isinstance(v1, dict) else v1
        v2 = a.rpc('getnewvaultaddress', wallet='w'); v2 = v2['address'] if isinstance(v2, dict) else v2
        for v in (v1, v2):
            a.rpc('sendtoaddress', v, 500, wallet='w')
        a.rpc('generatetoaddress', 1, addr)
        g = lambda: a.rpc('generatetoaddress', 1, addr)

        def mine_contract(res):
            g(); return res

        # T3 first: the vault's contract ID
        try:
            id1 = a.rpc('gethexaddress', v1); id2 = a.rpc('gethexaddress', v2); gh = 'ok'
        except RuntimeError as e:
            gh = str(e)
            p1 = a.rpc('getaddressinfo', v1, wallet='w')['witness_program']; p2 = a.rpc('getaddressinfo', v2, wallet='w')['witness_program']
            id1, id2 = p1[:40], p2[:40]
        prog1 = a.rpc('getaddressinfo', v1, wallet='w')['witness_program']
        t.check('T3 gethexaddress gives a vault its contract ID (first 20 bytes of its program)', gh == 'ok' and id1 == prog1[:40], gh[:70])

        supply = 21_000_000 * 10**8
        code = TOKEN['bytecode'] + enc_args(['Test Token', 'TTK', 8, supply])
        r = a.rpc('createcontract', code, 2_500_000, None, v1, wallet='w')
        g()
        tok = r['address']
        from decimal import Decimal
        bal = lambda who: int(Decimal(a.rpc('qrc20balanceof', tok, who)) * 10**8)
        try:
            b1 = bal(v1); t1 = 'ok'
        except RuntimeError as e:
            b1, t1 = None, str(e)
        name = a.rpc('qrc20name', tok)
        t.check('T1 a vault creates a token and holds the whole supply', b1 == supply and name == 'Test Token', f'{t1[:60]} name={name} bal={b1}')

        try:
            a.rpc('qrc20transfer', tok, v1, v2, '1000', wallet='w'); g()
            t.check('T2 qrc20transfer moves tokens from a vault to another vault', bal(v2) == 1000 * 10**8 and bal(v1) == supply - 1000 * 10**8,
                    f'{bal(v1)} {bal(v2)}')
        except RuntimeError as e:
            t.check('T2 qrc20transfer moves tokens from a vault to another vault', False, str(e)[:90])

        # NFTs
        code = COLL['bytecode'] + enc_args(['Test Art', 'TART', 100])
        r = a.rpc('createcontract', code, 3_000_000, None, v1, wallet='w'); g()
        nft = r['address']
        m = COLL['methods']
        link = 'ipfs://bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi/1.json'
        a.rpc('sendtocontract', nft, call_data(m, 'mint(address,string)', [addr_arg(id2), link]), 0, 600000, None, v1, wallet='w'); g()
        owner = a.rpc('callcontract', nft, call_data(m, 'ownerOf(uint256)', [1]))['executionResult']['output'][-40:]
        uri_hex = a.rpc('callcontract', nft, call_data(m, 'tokenURI(uint256)', [1]))['executionResult']['output']
        uri = bytes.fromhex(uri_hex[128:128 + 2 * int(uri_hex[64:128], 16)]).decode()
        t.check('T4 a vault creates a collection and mints item 1 with a link to another vault', owner == id2 and uri == link, f'owner {owner[:8]} uri {uri[:20]}')

        v3 = a.rpc('getnewvaultaddress', wallet='w'); v3 = v3['address'] if isinstance(v3, dict) else v3
        id3 = a.rpc('getaddressinfo', v3, wallet='w')['witness_program'][:40]
        a.rpc('sendtocontract', nft, call_data(m, 'transferFrom(address,address,uint256)', [addr_arg(id2), addr_arg(id3), 1]), 0, 300000, None, v2, wallet='w'); g()
        a.rpc('sendtocontract', nft, call_data(m, 'transferFrom(address,address,uint256)', [addr_arg(id3), addr_arg(id1), 1]), 0, 300000, None, v1, wallet='w'); g()
        owner = a.rpc('callcontract', nft, call_data(m, 'ownerOf(uint256)', [1]))['executionResult']['output'][-40:]
        t.check('T5 the new owner moves the item on, and the creator can not take it back', owner == id3, owner[:8])

        long_link = 'https://example.org/' + 'x' * 300
        ex1 = a.rpc('callcontract', nft, call_data(m, 'mint(address,string)', [addr_arg(id2), long_link]), id1)['executionResult']['excepted']
        ex2 = a.rpc('callcontract', nft, call_data(m, 'mint(address,string)', [addr_arg(id2), link]), id2)['executionResult']['excepted']
        t.check('T6 a link over 256 bytes and minting by someone else are refused', ex1 != 'None' and ex2 != 'None', f'{ex1} {ex2}')
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)}/{len(t.RESULTS)} passed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
