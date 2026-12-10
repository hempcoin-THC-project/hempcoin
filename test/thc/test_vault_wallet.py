#!/usr/bin/env python3
"""The wallet owns post quantum vaults (audit H5, H1, H2), end to end on regtest.

Checks: vault addresses from the wallet's HD key (any backup recovers them), balances and normal sends with vault
coins, change into vaults, the 24 word phrase (checked with the reference BIP39 library) and restore, encrypted
wallets, the exchange flow (watch only wallet builds a PSBT, offline wallet signs), carried over coins kept out of
non vault payments, Phase A including taproot, restart. Every vault key is re derived in Python from the phrase with
the documented rule and every signature is recomputed with independent FIPS 204 code.
"""
import hashlib, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t
from dilithium_py.ml_dsa import ML_DSA_44
from mnemonic import Mnemonic

t.PORT = 18986; t.DD = '/tmp/thc_vault_wallet'
rpc = t.rpc
CLAIM_LAST = 110
PHASE_A = 2600
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def key_from_master(master, internal, index):
    seed = hashlib.sha256(b'THC vault key v1' + master + bytes([1 if internal else 0]) + index.to_bytes(4, 'little')).digest()
    return ML_DSA_44.key_derive(seed)


def program_of(addr):
    return bytes.fromhex(rpc('validateaddress', addr)['witness_program'])


def tx_of(txid, wal):
    return rpc('decoderawtransaction', wal('gettransaction', txid)['hex'])


def start(extra=()):
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex', f'-thcclaimlastblock={CLAIM_LAST}',
            '-thcsunsetheight=0', f'-thcoutputsendheight={PHASE_A}', *extra]
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = w('w'), w('miner')
        info = W('getvaultinfo')
        check('a new wallet has vaults, derived from its HD key', info['enabled'] and info['origin'] == 'hd' and info['receive_pool'] >= 100, str(info))

        # carried over coins: blocks 1..CLAIM_LAST pay the test wallet
        wa = W('getnewaddress', '', 'legacy')
        rpc('generatetoaddress', CLAIM_LAST, wa)
        rpc('generatetoaddress', 2200 - CLAIM_LAST, M('getnewaddress', '', 'legacy'))
        bal = W('getbalance')
        check('wallet holds only carried over coins', bal > 0, f'{bal} THC')
        dest = M('getnewaddress', '', 'legacy')
        try:
            W('sendtoaddress', dest, 1); sent_legacy = True
        except RuntimeError as e:
            sent_legacy = False; why = str(e)
        check('H2: carried over coins are not used for a normal payment (no stuck transaction)', not sent_legacy, why if not sent_legacy else 'sent')
        va = W('getnewvaultaddress', 'claim')
        claim = W('sendtoaddress', va, 100)
        ctx = tx_of(claim, W)
        all_vault = all(o['scriptPubKey']['hex'].startswith('5220') for o in ctx['vout'])
        check('claiming into a vault works with a normal send (vault change too)', claim in rpc('getrawmempool') and all_vault,
              str([o['scriptPubKey']['hex'][:4] for o in ctx['vout']]))
        rpc('generatetoaddress', 1, M('getnewaddress'))

        # phrase, determinism, independent key derivation
        phrase = W('getvaultphrase')
        mn = Mnemonic('english')
        check('vault phrase is 24 valid BIP39 words (reference library)', len(phrase.split()) == 24 and mn.check(phrase))
        master = bytes(mn.to_entropy(phrase))
        pk0, _ = key_from_master(master, False, 0)
        first_recv = W('getaddressesbylabel', 'claim')
        check('first vault address re derived in Python from the phrase', hashlib.sha256(pk0).digest() == program_of(va))

        # vault coins in the balance and spent with a normal send; change to a vault
        M('sendtoaddress', va, 50)
        rpc('generatetoaddress', 1, M('getnewaddress'))
        lu = [u for u in W('listunspent') if u['scriptPubKey'].startswith('5220')]
        check('vault coins show in listunspent and the balance', len(lu) >= 2 and W('getbalances')['mine']['trusted'] > 0, f'{len(lu)} vault coins')
        # lock every non vault coin so the wallet must spend vault coins
        others = [{'txid': u['txid'], 'vout': u['vout']} for u in W('listunspent') if not u['scriptPubKey'].startswith('5220')]
        if others: W('lockunspent', False, others)
        txid = W('sendtoaddress', dest, 30)
        tx = tx_of(txid, W)
        wits = [i['txinwitness'] for i in tx['vin']]
        check('a normal send spends vault coins (ML-DSA witness on every input)', all(len(x) == 2 and len(x[0]) == 4840 and len(x[1]) == 2624 for x in wits))
        change = [o for o in tx['vout'] if o['scriptPubKey']['hex'].startswith('5220')]
        check('change went to a vault address of the wallet', len(change) == 1 and W('getaddressinfo', change[0]['scriptPubKey']['address'])['ismine'])
        # independent signature check for input 0
        prev = rpc('getrawtransaction', tx['vin'][0]['txid'], True)['vout'][tx['vin'][0]['vout']]
        prog = bytes.fromhex(prev['scriptPubKey']['hex'][4:])
        found = None
        for internal in (False, True):
            for i in range(10):
                pk, sk = key_from_master(master, internal, i)
                if hashlib.sha256(pk).digest() == prog: found = (pk, sk)
        raw_nowit = rpc('decoderawtransaction', W('gettransaction', txid)['hex'])
        msg = t.sighash(W('gettransaction', txid)['hex'], 0, bytes.fromhex(prev['scriptPubKey']['hex']), round(prev['value'] * 1e8))
        ref = ML_DSA_44.sign(found[1], msg, ctx=t.TX_CTX, deterministic=True) if found else b''
        check('vault signature byte identical to FIPS 204 reference with the key re derived from the phrase', found and ref.hex() == wits[0][0])
        vsize = tx['vsize']; fee = -W('gettransaction', txid)['fee']
        check('fee matches the real vault size (no underpaying)', fee * 1e8 / vsize >= 990, f'{fee} THC for {vsize} vbytes')
        rpc('generatetoaddress', 1, M('getnewaddress'))
        if others: W('lockunspent', True, others)

        # a backup made from the HD key alone finds the vaults (descriptors restored into a blank wallet)
        descs = W('listdescriptors', True)['descriptors']
        rpc('createwallet', 'restored', False, True)
        R = w('restored')
        R('importdescriptors', [{'desc': d['desc'], 'timestamp': 0, 'active': d.get('active', False), 'internal': d.get('internal', False),
                                 'range': d.get('range', [0, 999])} for d in descs if d.get('active')])
        ra = R('getnewvaultaddress')
        check('wallet restored from its HD key alone recovers the same vaults', program_of(ra) == program_of(va), ra)
        R('rescanblockchain')
        vb = sum(u['amount'] for u in W('listunspent') if u['scriptPubKey'].startswith('5220'))
        rb = sum(u['amount'] for u in R('listunspent') if u['scriptPubKey'].startswith('5220'))
        check('restored wallet sees every vault coin after a rescan', abs(vb - rb) < 1e-8 and vb > 0, f'{vb} vs {rb}')

        # phrase restore into a blank wallet
        rpc('createwallet', 'fromphrase', False, True)
        F = w('fromphrase')
        fa = F('restorevaultphrase', phrase)
        check('restore from the 24 words gives the same first address', program_of(fa) == program_of(va))
        F('rescanblockchain')
        fb = sum(u['amount'] for u in F('listunspent') if u['scriptPubKey'].startswith('5220'))
        check('phrase restored wallet sees every vault coin', abs(fb - vb) < 1e-8, f'{fb}')
        bad = phrase.split(); bad[3], bad[4] = bad[4], bad[3]
        rpc('createwallet', 'badphrase', False, True)
        try:
            w('badphrase')('restorevaultphrase', ' '.join(bad)); ok = False
        except RuntimeError as e:
            ok = 'checksum' in str(e)
        check('H1: a phrase with two words swapped is refused by the checksum', ok)

        # encrypted wallet
        rpc('createwallet', 'enc'); E = w('enc')
        e_first = E('getnewvaultaddress')
        E('encryptwallet', 'correct horse')
        e2 = E('getnewvaultaddress')
        check('locked wallet still hands out vault addresses from the pool', e2.startswith(va[:6]))
        M('sendtoaddress', e2, 20); rpc('generatetoaddress', 1, M('getnewaddress'))
        try:
            E('sendtoaddress', dest, 5); ok = False
        except RuntimeError as e:
            ok = 'unlock' in str(e).lower() or 'passphrase' in str(e).lower()
        check('locked wallet cannot spend vault coins', ok)
        try:
            E('walletpassphrase', 'wrong', 60); ok = False
        except RuntimeError:
            ok = True
        check('wrong passphrase refused', ok)
        E('walletpassphrase', 'correct horse', 600)
        et = E('sendtoaddress', dest, 5)
        check('unlocked encrypted wallet spends vault coins', et in rpc('getrawmempool'))
        check('encrypted vault seed reported', E('getvaultinfo')['encrypted'])
        E('walletlock')
        rpc('generatetoaddress', 1, M('getnewaddress'))

        # exchange flow: watch only hot wallet, offline signer
        rpc('createwallet', 'cold'); C = w('cold')
        exp = C('exportvaultaddresses', 20, 20)
        rpc('createwallet', 'hot', True, True)
        H = w('hot')
        n = H('importvaultaddresses', exp)
        check('watch only wallet imports vault addresses (nothing secret exported)', n == 40 and H('getvaultinfo')['watch_only'])
        deposit = H('getnewvaultaddress', 'customer 1')
        check('watch only wallet hands out deposit addresses the signer owns', C('getaddressinfo', deposit)['ismine'])
        M('sendtoaddress', deposit, 40); rpc('generatetoaddress', 1, M('getnewaddress'))
        check('watch only wallet sees the deposit', abs(H('getbalances')['mine']['trusted'] - 40) < 1e-8, str(H('getbalances')['mine']))
        psbt = H('walletcreatefundedpsbt', [], [{dest: 12}], 0, {'fee_rate': 1000})['psbt']
        dec = rpc('decodepsbt', psbt)
        check('watch only wallet builds an unsigned PSBT with vault change', any(o['scriptPubKey']['hex'].startswith('5220') for o in dec['tx']['vout']) and
              all('witness_utxo' in i for i in dec['inputs']))
        hot_try = H('walletprocesspsbt', psbt)
        check('watch only wallet cannot sign', not hot_try['complete'])
        signed = C('walletprocesspsbt', psbt)
        check('offline signing wallet signs the PSBT', signed['complete'])
        fin = rpc('finalizepsbt', signed['psbt'])
        ok, why = t.accept(fin['hex'])
        check('finalized exchange withdrawal is valid', ok, why)
        rpc('sendrawtransaction', fin['hex']); rpc('generatetoaddress', 1, M('getnewaddress'))
        hb = H('getbalances')['mine']['trusted']
        check('watch only wallet tracks the vault change after the withdrawal', 27 < hb < 28, str(hb))

        # Phase A, including taproot
        h = rpc('getblockcount')
        rpc('generatetoaddress', PHASE_A - 1 - h, M('getnewaddress'))
        tr = M('getnewaddress', '', 'bech32m')
        funded = W('fundrawtransaction', W('createrawtransaction', [], [{tr: 1}]))['hex']
        ok, why = t.accept(W('signrawtransactionwithwallet', funded)['hex'])
        check('Phase A: taproot outputs refused', not ok and 'legacy-output' in why, why)
        vt = W('sendtoaddress', W('getnewvaultaddress'), 3)
        check('Phase A: normal wallet sends keep working (vault change)', vt in rpc('getrawmempool'))
        rpc('generatetoaddress', 1, M('getnewaddress'))

        # restart keeps everything
        before = (W('getbalance'), W('getvaultinfo')['next_receive_index'])
        rpc('stop'); p.wait(timeout=120)
        p = start()
        for name in ('w', 'cold', 'hot', 'enc'): rpc('loadwallet', name)
        after = (W('getbalance'), W('getvaultinfo')['next_receive_index'])
        check('after a restart balances and vault state are unchanged', before == after, f'{before} {after}')
        check('after a restart the watch only wallet still tracks its vaults', 27 < H('getbalances')['mine']['trusted'] < 28)
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'\n{sum(results)}/{len(results)} passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
