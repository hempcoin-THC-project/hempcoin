#!/usr/bin/env python3
"""Deploy THCBadges on a private regtest node and test claim, soulbound, proofs and metadata."""
import base64, json, os, shutil, subprocess, sys, time, urllib.request
sys.path.insert(0, '/home/claude/thc/badges')
import badge_tree as bt

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_badge_test'
PORT = 18998
AUTH = base64.b64encode(b'u:p').decode()
results = []


def rpc(method, *params, wallet='w'):
    url = f'http://127.0.0.1:{PORT}' + (f'/wallet/{wallet}' if wallet else '')
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
    try: out = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e: out = json.loads(e.read())
    if out.get('error'): raise RuntimeError(out['error']['message'])
    return out['result']


def check(name, ok, detail=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''))


sel = lambda sig: bt.k256(sig.encode())[:4].hex()
w32 = lambda b: b.rjust(32, b'\0').hex()
u256 = lambda n: n.to_bytes(32, 'big').hex()


def enc_claim(tier, proof):
    head = u256(tier) + u256(64)
    return sel('claim(uint8,bytes32[])') + head + u256(len(proof)) + ''.join(p.hex() for p in proof)


def call(contract, data, sender=None):
    r = rpc('callcontract', contract, data, *( [sender] if sender else []), wallet=None)
    return r['executionResult']


def dec_string(hexout):
    b = bytes.fromhex(hexout); off = int.from_bytes(b[:32], 'big'); n = int.from_bytes(b[off:off + 32], 'big')
    return b[off + 32: off + 32 + n].decode()


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p', '-server',
                          '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-logevents'])
    try:
        for _ in range(120):
            try: rpc('getblockcount', wallet=None); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w', wallet=None)
        alice = rpc('getnewaddress', '', 'legacy'); bob = rpc('getnewaddress', '', 'legacy'); eve = rpc('getnewaddress', '', 'legacy')
        rpc('generatetoaddress', 2200, alice, 10_000_000, wallet=None)
        for a in (bob, eve):
            rpc('sendtoaddress', a, 100)
        rpc('generatetoaddress', 1, alice, wallet=None)

        ha, hb, he = bt.h160_of(alice), bt.h160_of(bob), bt.h160_of(eve)
        leaves = [bt.leaf(ha, 1), bt.leaf(ha, 2), bt.leaf(hb, 1)] + [bt.leaf(os.urandom(20), 1) for _ in range(997)]
        levels = bt.build(leaves); bt.save(levels, '/tmp/tb.bin'); tree = bt.Tree('/tmp/tb.bin')

        art = json.load(open('/home/claude/thc/badges/THCBadges.json'))
        height = rpc('getblockcount', wallet=None)
        day_one_end = height + 3
        code = art['bytecode'] + tree.root.hex() + u256(day_one_end)
        dep = rpc('createcontract', code, 4_000_000, 0.0000004, alice)
        rpc('generatetoaddress', 1, alice, wallet=None)
        c = dep['address']
        check('contract deployed', rpc('getaccountinfo', c, wallet=None)['code'] != '', c)
        check('merkle root stored', call(c, sel('merkleRoot()'))['output'] == tree.root.hex())

        def send(sender, data):
            r = rpc('sendtocontract', c, data, 0, 500_000, 0.0000004, sender)
            rpc('generatetoaddress', 1, alice, wallet=None)
            receipt = rpc('gettransactionreceipt', r['txid'], wallet=None)
            return receipt[0]['excepted'] if receipt else 'none'

        ex = send(alice, enc_claim(1, tree.proof(ha, 1)))
        check('genesis holder claims tier 1', ex == 'None', ex)
        ex = send(alice, enc_claim(2, tree.proof(ha, 2)))
        check('old guard claims tier 2', ex == 'None', ex)
        check('balance is 2', int(call(c, sel('balanceOf(address)') + w32(ha))['output'], 16) == 2)
        ex = send(alice, enc_claim(1, tree.proof(ha, 1)))
        check('second claim of same tier reverts', ex == 'Revert', ex)
        ex = send(bob, enc_claim(2, tree.proof(ha, 2)))
        check('someone else using a proof reverts', ex == 'Revert', ex)
        ex = send(eve, enc_claim(1, tree.proof(hb, 1)))
        check('ineligible address reverts', ex == 'Revert', ex)
        ex = send(alice, sel('transferFrom(address,address,uint256)') + w32(ha) + w32(hb) + u256(1))
        check('transfer blocked (soulbound)', ex == 'Revert', ex)
        rpc('generatetoaddress', 3, alice, wallet=None)
        ex = send(bob, enc_claim(1, tree.proof(hb, 1)))
        check('late claim still works', ex == 'None', ex)

        owner = call(c, sel('ownerOf(uint256)') + u256(1))['output']
        check('ownerOf token 1 is the claimer', owner[-40:] == ha.hex())
        uri = dec_string(call(c, sel('tokenURI(uint256)') + u256(2))['output'])
        meta = json.loads(base64.b64decode(uri.split(',', 1)[1]))
        svg = base64.b64decode(meta['image'].split(',', 1)[1]).decode()
        check('token 2 metadata is Old Guard, Day One', meta['name'] == 'HempCoin Old Guard #2' and 'DAY ONE' in svg, meta['name'])
        uri3 = json.loads(base64.b64decode(dec_string(call(c, sel('tokenURI(uint256)') + u256(3))['output']).split(',', 1)[1]))
        check('late claim is not Day One', {'trait_type': 'Day One', 'value': 'No'} in uri3['attributes'])
        check('locked() true (ERC-5192)', int(call(c, sel('locked(uint256)') + u256(1))['output'], 16) == 1)
        check('supports ERC-721 interface', int(call(c, sel('supportsInterface(bytes4)') + '80ac58cd'.ljust(64, '0'))['output'], 16) == 1)
        check('totalSupply 3', int(call(c, sel('totalSupply()'))['output'], 16) == 3)
        open('/tmp/badge2.svg', 'w').write(svg)
    finally:
        try: rpc('stop', wallet=None)
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)} of {len(results)} passed')
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
