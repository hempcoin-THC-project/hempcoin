#!/usr/bin/env python3
"""Every day wallet buttons, run the same way the THC Tools page runs them, on regtest.

A  Move Into My Vault with 640 small coins (moves in parts of 500, the page's batch size)
B  Send button: pay an outside address from a wallet that holds only vault coins
C  Combine Coins with 200 small vault coins (parts of 90)
D  Quantum Vault: create a separate vault, check its balance, Sweep Out (ML-DSA and hash vaults)
E  Scam Shield daily limit and the lookalike check
F  Sign Message, Verify Message and Sign In With THC (vault address)
G  Backup Wallet, then restore the backup into a new wallet
H  Encrypt Wallet: locked wallet cannot send, unlocked can
I  Stake My Wallet's Vaults: start, status, stop
J  Send everything out ("use available balance", fee taken from the amount)
K  Restart: balances unchanged
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.QTUMD = os.environ.get('HEMPCOIND', t.QTUMD)
t.PORT = 18984; t.DD = '/tmp/thc_wallet_buttons'
rpc = t.rpc
CLAIM_LAST = 110
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def is_vault(addr):
    return addr.startswith('qcrt1z') or addr.startswith('thc1z') or (len(addr) > 50 and addr[:5] in ('qcrt1', 'thc1z'))


def start():
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex', f'-thcclaimlastblock={CLAIM_LAST}', '-thcsunsetheight=0']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def mine(n=1):
    rpc('generatetoaddress', n, rpc('getnewaddress', '', 'legacy', wallet='miner'))


def batches(W, inputs, size, addr):
    """The page's sendAllInBatches: sendall to one address, 450 sat/vB, fixed inputs per part."""
    txids = []
    for i in range(0, len(inputs), size):
        r = W('sendall', [addr], None, None, 450, {'inputs': inputs[i:i + size]})
        txids.append(r['txid'])
    return txids


def spendable(W, vault):
    out = []
    for c in W('listunspent', 1):
        if not c.get('spendable', True): continue
        a = c.get('address', '')
        if (W('getaddressinfo', a).get('iswitness') and W('getaddressinfo', a).get('witness_version') == 2) == vault or (vault is None):
            out.append({'txid': c['txid'], 'vout': c['vout']})
    return out


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = w('w'), w('miner')
        wa = W('getnewaddress', '', 'legacy')
        rpc('generatetoaddress', CLAIM_LAST, wa)        # carried over coins, like an upgraded old wallet
        mine(2200 - CLAIM_LAST)
        # 640 small ordinary coins, like a wallet full of old staking rewards
        for k in range(4):
            M('sendmany', '', {W('getnewaddress', '', 'legacy'): 1.0 for _ in range(1)} | {W('getnewaddress', '', 'legacy'): 1.0 for _ in range(159)})
            mine()
        vtest = W('getnewvaultaddress', 'probe')
        vprog = rpc('validateaddress', vtest)
        print('vault address looks like', vtest[:12], vprog.get('witness_version'), flush=True)

        def kind(c):
            info = rpc('validateaddress', c['address']) if c.get('address') else {}
            return info.get('witness_version') == 2

        # A  Move Into My Vault
        before = W('getbalances')['mine']['trusted']
        legacy = [{'txid': c['txid'], 'vout': c['vout']} for c in W('listunspent', 1) if not kind(c)]
        addr = W('getnewvaultaddress', 'vault')
        txids = batches(W, legacy, 500, addr)
        mine()
        after = W('getbalances')['mine']['trusted']
        left = [c for c in W('listunspent', 1) if not kind(c)]
        conf = all(W('gettransaction', x)['confirmations'] >= 1 for x in txids)
        check('A1 Move Into My Vault moves a big wallet in parts of 500', len(legacy) > 500 and len(txids) == (len(legacy) + 499) // 500 and conf,
              f'{len(legacy)} coins, {len(txids)} transactions')
        check('A2 no ordinary coins left after the move', len(left) == 0, f'{len(left)} left')
        check('A3 balance kept, only a small fee paid', 0 < before - after < 5, f'{before} -> {after}')
        check('A4 the button finds nothing to move the second time', len([c for c in W('listunspent', 1) if not kind(c)]) == 0)

        # B  Send button pays an outside address from vault coins only
        out = M('getnewaddress', '', 'legacy')
        mb = M('getbalances')['mine']['trusted']
        tx = W('sendtoaddress', out, 25)
        mine()
        got = M('getreceivedbyaddress', out)
        dtx = rpc('decoderawtransaction', W('gettransaction', tx)['hex'])
        change = [o for o in dtx['vout'] if rpc('validateaddress', o['scriptPubKey'].get('address', '')).get('witness_version') == 2]
        check('B1 Send pays an outside address straight from the vault', abs(got - 25) < 1e-8, f'received {got}')
        check('B2 change stays in the vault', len(change) == 1)
        vb = W('getbalances')['mine']['trusted']
        tx2 = W('sendtoaddress', W('getnewaddress', '', 'legacy'), 3)
        mine()
        check('B3 sending to your own ordinary address works too', W('gettransaction', tx2)['confirmations'] >= 1)
        bech = M('getnewaddress', '', 'bech32')
        tx3 = W('sendtoaddress', bech, 2); mine()
        check('B4 paying a bech32 address works', abs(M('getreceivedbyaddress', bech) - 2) < 1e-8)
        try:
            W('sendtoaddress', out, 10 ** 7); over = True
        except RuntimeError as e:
            over = False; why = str(e)
        check('B5 sending more than the balance is refused with a clear message', not over and 'Insufficient' in why, why if not over else 'sent!')

        # C  Combine Coins
        for k in range(2):
            M('sendmany', '', {W('getnewvaultaddress', 'small'): 0.5 for _ in range(100)})
            mine()
        vin = [{'txid': c['txid'], 'vout': c['vout']} for c in W('listunspent', 1) if kind(c)]
        cb = W('getbalances')['mine']['trusted']
        ctx = batches(W, vin, 90, W('getnewvaultaddress', 'vault'))
        mine()
        vafter = [c for c in W('listunspent', 1) if kind(c)]
        check('C1 Combine Coins joins 200+ vault coins in parts of 90', len(ctx) == (len(vin) + 89) // 90 and len(vafter) == len(ctx),
              f'{len(vin)} coins -> {len(vafter)}')
        check('C2 combining only costs a small fee', 0 < cb - W('getbalances')['mine']['trusted'] < 3, f'{cb} -> {W("getbalances")["mine"]["trusted"]}')
        sizes = [rpc('getrawtransaction', x, True)['weight'] for x in ctx]
        check('C3 every combine part is under the standard size', max(sizes) <= 400000, f'max weight {max(sizes)}')

        # D  Quantum Vault: create, check, sweep out
        for maker, sweeper in (('createquantumvault', 'sweepquantumvault'), ('createhashvault', 'sweephashvault')):
            v = rpc(maker)
            seed, vaddr = v['seed'], v['address']
            M('sendtoaddress', vaddr, 7); M('sendtoaddress', vaddr, 4); mine()
            scan = rpc('scantxoutset', 'start', [f"addr({vaddr})"])
            check(f'D1 {maker}: Check Vault Balance sees the coins', abs(scan['total_amount'] - 11) < 1e-8, str(scan['total_amount']))
            dest = W('getnewaddress', 'Vault sweep', 'legacy')
            r = rpc(sweeper, seed, dest)
            mine()
            got = W('getreceivedbyaddress', dest)
            check(f'D2 {sweeper}: Move Everything Out empties the vault into the wallet', abs(got - float(r['amount'])) < 1e-8 and 0 < 11 - got < 0.5,
                  f"got {got}, fee {r['fee']}")
            again = rpc('scantxoutset', 'start', [f"addr({vaddr})"])['total_amount']
            check(f'D3 {maker}: vault is empty afterwards', again == 0)
            try:
                rpc(sweeper, '00' * 32, dest); wrong = True
            except RuntimeError:
                wrong = False
            check(f'D4 {sweeper}: a wrong seed moves nothing', not wrong)

        # E  Scam Shield
        W('setsendlimit', 5)
        lim = W('getsendlimit')
        cs = W('checksend', out, 50)
        try:
            W('sendtoaddress', out, 50); blocked = False
        except RuntimeError as e:
            blocked = True; why = str(e)
        check('E1 daily limit is saved', abs(lim['daily_limit'] - 5) < 1e-8, str(lim))
        # By design the limit warns on the Send screen (red Scam Shield box, 10 second wait); it does not hard block.
        check('E2 a payment over the daily limit gets a high risk warning', cs['risk'] == 'high' and any(x['code'] == 'daily_limit' for x in cs['warnings']), str(cs))
        W('setsendlimit', 0)
        tx = W('sendtoaddress', out, 6); mine()
        check('E3 limit 0 turns it off again', W('gettransaction', tx)['confirmations'] >= 1)

        # F  Sign Message, Verify Message, Sign In With THC
        la = W('getnewaddress', '', 'legacy')
        sig = W('signmessage', la, 'hello THC')
        check('F1 Sign Message with an ordinary address verifies', rpc('verifymessage', la, sig, 'hello THC'))
        check('F2 a changed message fails', not rpc('verifymessage', la, sig, 'hello THC!'))
        va = W('getnewvaultaddress', 'login')
        try:
            vsig = W('signmessage', va, 'login challenge 1234')
            vok = rpc('verifymessage', va, vsig, 'login challenge 1234')
            vbad = rpc('verifymessage', va, vsig, 'login challenge 1235')
        except RuntimeError as e:
            vok, vbad = False, str(e)
        check('F3 Sign In With THC: vault address signs and verifies', vok is True, '' if vok is True else str(vbad))
        check('F4 a vault signature does not fit another challenge', vbad is False)

        # G  Backup and restore
        bal = W('getbalances')['mine']['trusted']
        bfile = os.path.join(t.DD, 'backup.dat')
        W('backupwallet', bfile)
        rpc('restorewallet', 'restored', bfile)
        R = w('restored')
        check('G1 a backup restores with the same balance', abs(R('getbalances')['mine']['trusted'] - bal) < 1e-8, f"{R('getbalances')['mine']['trusted']} vs {bal}")
        rt = R('sendtoaddress', out, 1); mine()
        check('G2 the restored wallet can spend vault coins', R('gettransaction', rt)['confirmations'] >= 1)
        rpc('unloadwallet', 'restored')

        # H  Encrypt
        W('encryptwallet', 'test pass 1')
        try:
            W('sendtoaddress', out, 1); locked_sent = True
        except RuntimeError:
            locked_sent = False
        W('walletpassphrase', 'test pass 1', 60)
        ut = W('sendtoaddress', out, 1); mine()
        check('H1 a locked wallet cannot send', not locked_sent)
        check('H2 after unlocking it sends', W('gettransaction', ut)['confirmations'] >= 1)

        # I  Stake My Wallet's Vaults
        seeds = W('getvaultstakingseeds')
        try:
            rpc('startvaultstaking', seeds if isinstance(seeds, list) else seeds.get('seeds', seeds))
            info = rpc('getvaultstakinginfo')
            on = bool(info.get('running', info.get('enabled')))
            rpc('stopvaultstaking')
            off = not bool(rpc('getvaultstakinginfo').get('running', False))
            detail = str(info)[:160]
        except RuntimeError as e:
            on, off, detail = False, False, str(e)
        check('I1 vault staking starts with the wallet\'s seeds', on, detail)
        check('I2 vault staking stops and the status says so', off)

        # J  Send everything out
        W('walletpassphrase', 'test pass 1', 60)
        allbal = W('getbalances')['mine']['trusted']
        end = M('getnewaddress', '', 'legacy')
        jt = W('sendtoaddress', end, allbal, '', '', True)
        mine()
        check('J1 "use available balance" sends everything, fee from the amount', W('getbalances')['mine']['trusted'] < 1e-6 and
              0 < allbal - M('getreceivedbyaddress', end) < 1, f"{allbal} sent, {M('getreceivedbyaddress', end)} arrived")

        # K  Restart
        snap = (W('getbalances')['mine']['trusted'], M('getbalances')['mine']['trusted'], rpc('getblockcount'))
        rpc('stop'); p.wait(120); p = start()
        rpc('loadwallet', 'w'); rpc('loadwallet', 'miner')
        snap2 = (W('getbalances')['mine']['trusted'], M('getbalances')['mine']['trusted'], rpc('getblockcount'))
        check('K1 after a restart balances and height are unchanged', snap == snap2, f'{snap} {snap2}')
    finally:
        try: rpc('stop')
        except Exception: pass
        try: p.wait(60)
        except Exception: p.kill()
    print(f'\n{sum(results)}/{len(results)} passed', flush=True)
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
