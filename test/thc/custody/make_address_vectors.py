#!/usr/bin/env python3
"""Address test vectors for exchanges: valid mainnet addresses of every type made by the node, plus corrupted
versions, each checked with the node's own validateaddress. Writes address_vectors.json next to this file.

Runs a mainnet node offline (no network, empty data folder): HEMPCOIND=<node> python3 make_address_vectors.py
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
NODE = os.environ.get('HEMPCOIND', 'hempcoind'); DD = '/tmp/thc_addr_vectors'; PORT = 19601
AUTH = 'Basic ' + base64.b64encode(b'u:p').decode()


def rpc(m, *p, wallet=None):
    url = f'http://127.0.0.1:{PORT}/' + (f'wallet/{wallet}' if wallet else '')
    r = urllib.request.Request(url, json.dumps({'id': 1, 'method': m, 'params': list(p)}).encode(), {'Authorization': AUTH})
    try: return json.load(urllib.request.urlopen(r, timeout=60))['result']
    except urllib.error.HTTPError as e: raise RuntimeError(json.load(e)['error']['message'])


CH = 'qpzry9x8gf2tvdw0s3jn54khce6mua7l'
B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def flip_char(a, i, alphabet):
    c = a[i]; n = alphabet[(alphabet.index(c) + 1) % len(alphabet)]
    return a[:i] + n + a[i + 1:]


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([NODE, f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-connect=0', '-listen=0',
                          '-dnsseed=0', '-printtoconsole=0'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'v')
        valid = {}
        valid['vault (thc1z, ML-DSA-44)'] = rpc('getnewvaultaddress', 'x', wallet='v')
        for name, call in [('hash vault (thc1r, SLH-DSA)', lambda: rpc('createhashvault')['address']),
                           ('cold staking vault (thc19)', lambda: rpc('createcoldstakingvault', rpc('createquantumvault')['pubkey_hash'], rpc('createquantumvault')['pubkey_hash'])['address']),
                           ('legacy P2PKH (T...)', lambda: rpc('getnewaddress', '', 'legacy', wallet='v')),
                           ('P2SH wrapped segwit', lambda: rpc('getnewaddress', '', 'p2sh-segwit', wallet='v')),
                           ('native segwit v0', lambda: rpc('getnewaddress', '', 'bech32', wallet='v'))]:
            try: valid[name] = call()
            except Exception as e: print('skip', name, e)
        vectors = []
        for name, a in valid.items():
            vectors.append({'type': name, 'address': a, 'case': 'valid as made by the node'})
            if a.startswith('thc1'):
                vectors.append({'type': name, 'address': flip_char(a, len(a) - 1, CH), 'case': 'last checksum character changed'})
                vectors.append({'type': name, 'address': flip_char(a, 10, CH), 'case': 'one data character changed'})
                vectors.append({'type': name, 'address': 't' + a, 'case': 'testnet prefix (tthc) on a mainnet address'})
                vectors.append({'type': name, 'address': a[:-8] + a[-7:], 'case': 'one character missing'})
                vectors.append({'type': name, 'address': a.upper(), 'case': 'all upper case (allowed by bech32m)'})
                vectors.append({'type': name, 'address': a[:6] + a[6:].upper(), 'case': 'mixed case'})
                vectors.append({'type': name, 'address': 'bc' + a[3:], 'case': 'Bitcoin prefix'})
            else:
                vectors.append({'type': name, 'address': flip_char(a, len(a) - 1, B58), 'case': 'last character changed'})
                vectors.append({'type': name, 'address': a[:-1], 'case': 'one character missing'})
        for v in vectors:
            r = rpc('validateaddress', v['address'])
            v['node_says_valid'] = r.get('isvalid'); v['node_error'] = r.get('error', '')
            if r.get('isvalid'): v['scriptPubKey'] = r.get('scriptPubKey'); v['witness_version'] = r.get('witness_version')
        json.dump({'chain': 'main', 'node': subprocess.run([NODE, '-version'], capture_output=True, text=True).stdout.split('\n')[0],
                   'vectors': vectors}, open(os.path.join(HERE, 'address_vectors.json'), 'w'), indent=1)
        for v in vectors: print(f"{str(v['node_says_valid']):5} {v['type'][:28]:28} {v['case'][:44]:44} {v['address'][:40]}")
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)


if __name__ == '__main__':
    main()
