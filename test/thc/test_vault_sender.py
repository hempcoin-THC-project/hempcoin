#!/usr/bin/env python3
"""Contracts called from quantum vault coins (audit M-3).

Before: a contract call paid from a vault coin was not standard, and if a block maker included one, msg.sender was the
zero address for every vault user, and unused gas went to a P2PKH nobody holds the key for. After the vault sender
switch (testnet block 20,000, mainnet from the start, regtest from 0):

V1 a vault coin can pay for a contract call (accepted to the memory pool and mined)
V2 msg.sender is the first 20 bytes of the paying vault's program
V3 a second vault gets a different msg.sender (vault users do not share one identity)
V4 unused gas comes back into the paying vault
Usage: HEMPCOIND=/path/to/qtumd python3 test_vault_sender.py
"""
import os, sys, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)

# init code copies a 5 byte runtime: CALLER PUSH1 0 SSTORE STOP (stores msg.sender in slot 0)
CODE = '6005600c60003960056000f3' + '3360005500'


def vault(a):
    r = a.rpc('getnewvaultaddress', wallet='w')
    addr = r['address'] if isinstance(r, dict) else r
    spk = a.rpc('getaddressinfo', addr, wallet='w')['scriptPubKey']
    return addr, spk


def call_from_vault(a, mine, contract, vaddr, vspk):
    txid = a.rpc('sendtoaddress', vaddr, 10, wallet='w')
    a.rpc('generatetoaddress', 1, mine, 10_000_000)
    n = [o['n'] for o in a.rpc('getrawtransaction', txid, True)['vout'] if o['scriptPubKey']['hex'] == vspk][0]
    outs = [{'contract': {'contractAddress': contract, 'data': '00', 'amount': 0, 'gasLimit': 100000, 'gasPrice': '0.00000040'}},
            {vaddr: 9.9}]
    raw = a.rpc('createrawtransaction', [{'txid': txid, 'vout': n}], outs)
    signed = a.rpc('signrawtransactionwithwallet', raw, wallet='w')
    call = a.rpc('sendrawtransaction', signed['hex'])
    blk = a.rpc('generatetoaddress', 1, mine, 10_000_000)[0]
    return call, blk


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-txindex']
    a.start()
    try:
        t.ensure_wallet(a)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        dep = a.rpc('createcontract', CODE, 250000, 0.0000004, mine, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        contract = dep['address']

        v1, spk1 = vault(a)
        try:
            call, blk = call_from_vault(a, mine, contract, v1, spk1)
            ok = a.rpc('getrawtransaction', call, True).get('confirmations', 0) >= 1
        except RuntimeError as e:
            ok, call, blk = False, None, None
            t.log('vault call refused:', str(e)[:160])
        t.check('V1 a vault coin can pay for a contract call', ok)
        if ok:
            slot = list(a.rpc('getstorage', contract).values())[0]
            stored = list(slot.values())[0][-40:]
            program = spk1[4:]
            t.check('V2 msg.sender is the first 20 bytes of the vault program', stored == program[:40], f'stored {stored} program {program[:40]}')
            cb = a.rpc('getblock', blk, 2)['tx'][0]
            refund = [o['value'] for o in cb['vout'] if o['scriptPubKey']['hex'] == spk1]
            t.check('V4 unused gas comes back into the paying vault', len(refund) == 1 and refund[0] > 0, f'refund outputs to the vault: {refund}')
            v2, spk2 = vault(a)
            call_from_vault(a, mine, contract, v2, spk2)
            stored2 = list(list(a.rpc('getstorage', contract).values())[0].values())[0][-40:]
            t.check('V3 a second vault has a different msg.sender', stored2 == spk2[4:44] and stored2 != stored, f'{stored2} vs {stored}')
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
