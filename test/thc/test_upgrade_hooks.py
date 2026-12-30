#!/usr/bin/env python3
"""Upgrade hooks: future vault types and staker signaling, on private regtest nodes.

Checks
  Future vault types (witness versions 6 to 15)
    Policy: an output to one is never relayed (it means nothing yet, so anyone could spend it). A malformed
    version 16 output is refused too; the 32 byte rescue commitment still relays.
    With the hook on: a migrated coin may be claimed into one, and after the freeze a coin held there can still
    move, so a later soft fork can give one of these versions its rules without a hard fork.
    With the hook off (the Seedling testnet today): the same claim and the same spend are refused.
  Staker signaling
    Vault staked blocks carry the version bit of a deployment the node knows, and one full period of staked
    blocks locks the deployment in, then activates it.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_hooks_test'
PORT = 18993
AUTH = base64.b64encode(b'u:p').decode()
CLAIM = 50
SUNSET = 2400
results = []


def rpc(method, *params, wallet=None):
    url = f'http://127.0.0.1:{PORT}' + (f'/wallet/{wallet}' if wallet else '')
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
    try:
        out = json.load(urllib.request.urlopen(req, timeout=600))
    except urllib.error.HTTPError as e:
        out = json.loads(e.read())
    if out.get('error'):
        raise RuntimeError(out['error']['message'])
    return out['result']


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def start(extra):
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    return launch(extra)


def launch(extra):
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p',
                          '-server', '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex'] + extra)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def stop(p):
    try: rpc('stop')
    except Exception: pass
    p.wait(timeout=180)


def coinbase_out(height):
    cb = rpc('getblock', rpc('getblockhash', height), 2)['tx'][0]
    n = [o['n'] for o in cb['vout'] if o['value'] > 0][0]
    return cb['txid'], n, cb['vout'][n]['value']


def pay_script(txid, n, amount, script_hex, wallet):
    """Signed transaction spending txid:n to an arbitrary output script (built by swapping a placeholder output)."""
    placeholder = rpc('getnewaddress', '', 'legacy', wallet=wallet)
    spk = rpc('getaddressinfo', placeholder, wallet=wallet)['scriptPubKey']
    raw = rpc('createrawtransaction', [{'txid': txid, 'vout': n}], [{placeholder: amount}])
    assert ('19' + spk) in raw
    raw = raw.replace('19' + spk, f'{len(script_hex) // 2:02x}' + script_hex)
    return rpc('signrawtransactionwithwallet', raw, wallet=wallet)['hex']


def try_block(addr, txhex):
    try:
        rpc('generateblock', addr, [txhex]); return None
    except RuntimeError as e:
        return str(e)


V6 = '5620' + '11' * 32      # OP_6 <32 bytes>: a future vault type
V9 = '5914' + '22' * 20      # OP_9 <20 bytes>
V16_BAD = '6014' + '33' * 20  # OP_16 with a 20 byte program
V16_OK = '6020' + '44' * 32   # OP_16 <32 bytes>: rescue commitment shape


def future_vault_run(hook):
    tag = 'hook on' if hook else 'hook off'
    p = start([f'-thcclaimlastblock={CLAIM}', f'-thcsunsetheight={SUNSET}', f'-thcfuturevaultheight={1 if hook else 0}'])
    try:
        rpc('createwallet', 'w')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        rpc('generatetoaddress', 2300, mine, 10_000_000)
        vault = rpc('createquantumvault')['address']

        if hook:
            for name, script in (('version 6', V6), ('version 9', V9), ('malformed version 16', V16_BAD)):
                txid, n, amt = coinbase_out(60)
                r = rpc('testmempoolaccept', [pay_script(txid, n, round(amt - 0.1, 8), script, 'w')])[0]
                check(f'policy: an output to {name} is never relayed', not r['allowed'] and 'scriptpubkey' in r.get('reject-reason', ''), r.get('reject-reason', ''))
            txid, n, amt = coinbase_out(61)
            r = rpc('testmempoolaccept', [pay_script(txid, n, round(amt - 0.1, 8), V16_OK, 'w')])[0]
            check('policy: the 32 byte rescue commitment shape still relays', r['allowed'], r.get('reject-reason', ''))

        # Claim rule: a migrated coin into a future vault type
        txid, n, amt = coinbase_out(1)
        r = try_block(mine, pay_script(txid, n, round(amt - 0.1, 8), V6, 'w'))
        if hook: check(f'{tag}: a migrated coin may be claimed into a future vault type', r is None, str(r))
        else: check(f'{tag}: a migrated coin cannot be claimed into a future vault type', r is not None and 'claim-not-vault' in r, str(r))

        # A newer coin into a future vault type (allowed either way before the freeze), to test the freeze below
        txid, n, amt = coinbase_out(62)
        v6_value = round(amt - 0.1, 8)
        tx = pay_script(txid, n, v6_value, V6, 'w')
        r = try_block(mine, tx)
        check(f'{tag}: a newer coin can be paid into a future vault type by a staker before the freeze', r is None, str(r))
        v6_txid = rpc('decoderawtransaction', tx)['txid']
        legacy = coinbase_out(63)

        rpc('generatetoaddress', SUNSET + 2 - rpc('getblockcount'), mine, 10_000_000)
        # After the freeze: spend the future vault coin (no witness: the version has no rules yet)
        raw = rpc('createrawtransaction', [{'txid': v6_txid, 'vout': 0}], [{vault: round(v6_value - 0.1, 8)}])
        r = rpc('testmempoolaccept', [raw])[0]
        check(f'{tag}: spending a future vault coin is never relayed', not r['allowed'], r.get('reject-reason', ''))
        r = try_block(mine, raw)
        if hook: check(f'{tag}: after the freeze a future vault coin can still move', r is None, str(r))
        else: check(f'{tag}: after the freeze a future vault coin is frozen', r is not None and 'legacy-sunset' in r, str(r))
        # Old style coins stay frozen either way
        txid, n, amt = legacy
        tx = pay_script(txid, n, round(amt - 0.1, 8), '5220' + '55' * 32, 'w')
        r = try_block(mine, tx)
        check(f'{tag}: old style coins stay frozen', r is not None and ('legacy-sunset' in r or 'rescue' in r), str(r))
    finally:
        stop(p)


def signaling_run():
    period = 144
    vault_blocks = 300
    p = start(['-blockversion=536870912', '-vbparams=testdummy:0:9999999999', '-stakesplittarget=0'])
    try:
        rpc('createwallet', 'w')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        v = rpc('createquantumvault')
        rpc('generatetoaddress', 2300, mine, 10_000_000)
        rpc('generatetoaddress', vault_blocks, v['address'], 10_000_000)
        rpc('generatetoaddress', 2005, mine, 10_000_000)
        st = rpc('getdeploymentinfo')['deployments']['testdummy']['bip9']['status']
        check('blocks built without the bit leave the deployment waiting', st == 'started', st)
    finally:
        stop(p)
    p = launch(['-vbparams=testdummy:0:9999999999', '-stakesplittarget=0'])
    try:
        h0 = rpc('getblockcount')
        rpc('startvaultstaking', [v['seed']])
        target = (h0 // period + 3) * period  # one period to lock in, one more to activate
        t = time.time()
        while time.time() - t < 1500 and rpc('getblockcount') < target:
            tip_time = rpc('getblockheader', rpc('getbestblockhash'))['time']
            rpc('setmocktime', tip_time + 20)
            time.sleep(0.5)
        info = rpc('getvaultstakinginfo')
        rpc('stopvaultstaking')
        check('the vault staker keeps up across two full periods', rpc('getblockcount') >= target,
              f"tip {rpc('getblockcount')} of {target}, error '{info['last_error']}'")
        staked = [rpc('getblock', rpc('getblockhash', h), 1) for h in range(h0 + 1, h0 + 11)]
        check('vault staked blocks are proof of stake', all(b.get('flags', '').find('proof-of-stake') >= 0 for b in staked),
              staked[0].get('flags', ''))
        check('vault staked blocks carry the deployment bit', all(b['version'] & (1 << 28) for b in staked), hex(staked[0]['version']))
        d = rpc('getdeploymentinfo')['deployments']['testdummy']
        check('one full period of staked blocks locked the deployment in and it is now active',
              d.get('active') is True and d['bip9']['status'] == 'active', json.dumps(d['bip9'])[:200])
    finally:
        stop(p)


def main():
    future_vault_run(True)
    future_vault_run(False)
    if not os.environ.get('SKIP_SIGNALING'): signaling_run()
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
