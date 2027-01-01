#!/usr/bin/env python3
"""Contract transactions go into blocks made by the vault staker.

Found Jan 1 2027 on Seedling: a HempTRAC contract creation (7 KB of code, gas 5,000,000, gas price 0.0000004) sat in
every mempool while vault staked blocks kept coming with no transactions in them.

Runs twice: with the old 15 second stake time mask (as other regtest tests) and with the real network timing
(-reduceblocktimeheight=0: 3 second mask, coins mature after 2,000 blocks). The bug only shows in the second.

Checks
  A plain payment goes into a vault staked block (the staker takes mempool transactions at all).
  A HempTRAC size contract creation goes into a vault staked block, and the contract exists after.
  A call to that contract goes into a vault staked block.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import thc_regtest as T

ART = os.environ.get('HEMPTRAC_ART', '/home/claude/ht/srv/hemptrac/contract/HempTRAC.json')


def mine_in_staked(a, seed, txid, count=4):
    ok, n = T.stake_blocks(a, seed, count)
    info = a.rpc('gettransaction', txid, wallet='w')
    return info.get('confirmations', 0) > 0, n


def run(label, more, mature):
    T.log('==', label)
    a, = T.fresh(['A'])
    a.start(mock=int(time.time()), more=('-debug=all',) + more)
    try:
        addr = T.base_chain(a, mature + 100)
        v = T.fund_vault(a, addr)
        a.rpc('generatetoaddress', mature + 5, addr, 10_000_000)
        T.set_mock([a], a.tip_time() + 10)

        pay = a.rpc('sendtoaddress', a.rpc('getnewaddress', wallet='w'), 1, wallet='w')
        ok, n = mine_in_staked(a, v['seed'], pay, 2)
        T.check(label + ': a payment goes into a vault staked block', ok, f'{n} blocks staked')

        code = json.load(open(ART))['bytecode']
        c = a.rpc('createcontract', code, 5000000, 0.0000004, addr, wallet='w')
        ok, n = mine_in_staked(a, v['seed'], c['txid'], 4)
        exists = False
        try: exists = bool(a.rpc('getaccountinfo', c['address']).get('code'))
        except RuntimeError: pass
        T.check(label + ': a HempTRAC size contract creation goes into a vault staked block', ok and exists,
                f'{n} blocks staked, in mempool: {c["txid"] in a.rpc("getrawmempool")}')
        if not ok:
            lines = [l for l in open(f'{a.dd}/regtest/debug.log', errors='ignore') if 'AttemptToAddContract' in l or c['txid'][:16] in l]
            T.log('log lines:', *lines[-6:])
        else:
            a.rpc('generatetoaddress', mature + 5, addr, 10_000_000)   # staked coins rest before staking again
            T.set_mock([a], a.tip_time() + 10)
            call = a.rpc('sendtocontract', c['address'], '00', 0, 200000, 0.0000004, addr, wallet='w')
            ok, n = mine_in_staked(a, v['seed'], call['txid'], 3)
            T.check(label + ': a contract call goes into a vault staked block', ok, f'{n} blocks staked')
    finally:
        a.stop()


def main():
    run('old 15 s mask', (), 500)
    run('real network timing', ('-reduceblocktimeheight=0',), 2000)
    fails = [r for r in T.RESULTS if not r[1]]
    T.log(f'{len(T.RESULTS) - len(fails)} passed, {len(fails)} failed')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
