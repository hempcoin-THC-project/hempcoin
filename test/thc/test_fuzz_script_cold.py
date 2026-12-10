#!/usr/bin/env python3
"""Fuzz the script vault (thc1y) and cold staking vault (thc19) spend paths: random corruptions of valid spends.
The node must never crash, and nothing but the original valid spend may be accepted."""
import os, random, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18985; t.DD = '/tmp/thc_fuzz_sc'
rpc = t.rpc
random.seed(20261205)


def mutate(witness, rng):
    w = [bytearray(x) for x in witness]
    kind = rng.randrange(8)
    i = rng.randrange(len(w))
    if kind == 0 and w[i]: w[i][rng.randrange(len(w[i]))] ^= 1 << rng.randrange(8)
    elif kind == 1 and w[i]: del w[i][rng.randrange(len(w[i])):]
    elif kind == 2: w[i] += os.urandom(rng.randrange(1, 64))
    elif kind == 3: w.pop(i)
    elif kind == 4: w.insert(i, bytearray(os.urandom(rng.choice([0, 1, 32, 1312, 2420, 3000]))))
    elif kind == 5: w[i] = bytearray()
    elif kind == 6 and len(w) > 1: j = rng.randrange(len(w)); w[i], w[j] = w[j], w[i]
    else:
        # corrupt the script itself with random opcodes, including the quantum ones
        s = bytearray(w[-1])
        if s: s[rng.randrange(len(s))] = rng.choice([0x6e, 0x69, 0x87, 0xac, 0xad, 0xae, 0xb1, 0xb2, 0xba, 0xbb, 0xbc, 0x63, 0x67, 0x68, 0x00, 0x51, 0x4e])
        w[-1] = s
    return [bytes(x) for x in w]


def with_witness(tx_hex, witness):
    tx = bytes.fromhex(tx_hex)
    assert tx[4:6] == b'\x00\x01'
    body = tx[6:-4]
    # strip the old single input witness: parse vin/vout
    i = 0
    n, i = t.read_cs(body, i)
    for _ in range(n):
        i += 36; l, i = t.read_cs(body, i); i += l + 4
    n, i = t.read_cs(body, i)
    for _ in range(n):
        i += 8; l, i = t.read_cs(body, i); i += l
    wit = t.cs(len(witness)) + b''.join(t.cs(len(x)) + x for x in witness)
    return (tx[:6] + body[:i] + wit + tx[-4:]).hex()


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = subprocess.Popen([t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server',
                          '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex'])
    res = []
    try:
        for _ in range(60):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w'); mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        rpc('generatetoaddress', 2100, mine)
        A, B, C = [rpc('createquantumvault') for _ in range(3)]
        ms = rpc('createscriptvault', 'multisig', {'required': 2, 'keys': [A['pubkey_hash'], B['pubkey_hash'], C['pubkey_hash']]})
        txid, n = t.fund(ms['address'], 10, mine)
        raw = rpc('createrawtransaction', [{'txid': txid, 'vout': n}], [{mine: 9.99}])
        sigs = [rpc('signscriptvault', raw, txid, n, 10, ms['script'], k['seed']) for k in (A, C)]
        good = rpc('finalizescriptvault', raw, txid, n, ms['script'], sigs)['hex']
        S, P = rpc('createquantumvault'), rpc('createquantumvault')
        cold = rpc('createcoldstakingvault', S['pubkey_hash'], P['pubkey_hash'])
        ctx, cn = t.fund(cold['address'], 10, mine)
        craw = rpc('createrawtransaction', [{'txid': ctx, 'vout': cn}], [{mine: 9.99}])
        cgood = rpc('signquantumtransaction', craw, [{'txid': ctx, 'vout': cn, 'amount': 10, 'seed': P['seed'], 'type': 'cold', 'stake_key_hash': S['pubkey_hash']}])['hex']
        for name, valid, count in (('script vault', good, 1500), ('cold vault', cgood, 500)):
            base = [bytes.fromhex(x) for x in rpc('decoderawtransaction', valid)['vin'][0]['txinwitness']]
            ok = rpc('testmempoolaccept', [valid])[0]['allowed']
            res.append(ok); print(('PASS' if ok else 'FAIL'), f'{name}: the clean spend is valid', flush=True)
            slipped, crashed = 0, False
            rng = random.Random(name)
            for k in range(count):
                w = mutate(base, rng)
                if w == base: continue
                try:
                    r = rpc('testmempoolaccept', [with_witness(valid, w)])[0]
                except Exception as e:
                    if 'Connection refused' in str(e) or 'Remote end closed' in str(e): crashed = True; break
                    continue
                if r['allowed']: slipped += 1; print('  accepted mutation', k, [len(x) for x in w])
            res.append(not crashed and slipped == 0)
            print(('PASS' if res[-1] else 'FAIL'), f'{name}: {count} random corruptions, {slipped} accepted, node {"CRASHED" if crashed else "alive"}', flush=True)
        alive = rpc('getblockcount') > 0
        res.append(alive); print(('PASS' if alive else 'FAIL'), 'node healthy after fuzzing')
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'\n{sum(res)}/{len(res)} passed')
    sys.exit(0 if all(res) else 1)


if __name__ == '__main__':
    main()
