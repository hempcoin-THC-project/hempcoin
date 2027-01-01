#!/usr/bin/env python3
"""THC names: each network's default registry (build 26).

Checks
  A fresh Seedling node uses the Seedling registry faba2453...838a by default.
  A fresh mainnet node has no registry yet (status no_registry, no registry field).
  -thcnamesregistry still overrides the default.
No network is needed: the nodes start empty and offline; resolvename reports the registry before it reads the chain.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'build', 'bin', 'qtumd'))
ROOT = '/tmp/thc_names_default'
AUTH = base64.b64encode(b'u:p').decode()
SEEDLING = 'faba24537c7368b44eb7af33cd99b8926645838a'
results = []


def check(name, ok, detail=''):
    results.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def node(tag, net, rpcport, extra=()):
    dd = f'{ROOT}/{tag}'; os.makedirs(dd, exist_ok=True)
    p = subprocess.Popen([QTUMD, f'-datadir={dd}', f'-rpcport={rpcport}', '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0',
                          '-listen=0', '-connect=0', '-dnsseed=0', '-fixedseeds=0', '-staking=0', '-rescuemine=0'] + net + list(extra))
    def rpc(m, *a):
        r = urllib.request.Request(f'http://127.0.0.1:{rpcport}', json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': m, 'params': list(a)}).encode(), {'Authorization': 'Basic ' + AUTH})
        try: out = json.load(urllib.request.urlopen(r, timeout=60))
        except urllib.error.HTTPError as x: out = json.loads(x.read())
        if out.get('error'): raise RuntimeError(out['error']['message'])
        return out['result']
    for _ in range(120):
        try: rpc('getblockcount'); break
        except Exception: time.sleep(0.5)
    return p, rpc


def stop(p, rpc):
    try: rpc('stop')
    except Exception: pass
    try: p.wait(timeout=60)
    except Exception: p.kill()


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    p, rpc = node('seedling', ['-testnet'], 19751)
    try:
        r = rpc('resolvename', 'tim')
        check('Seedling uses its registry by default', r.get('registry') == SEEDLING, json.dumps(r))
    finally: stop(p, rpc)
    p, rpc = node('main', [], 19752)
    try:
        r = rpc('resolvename', 'tim')
        check('mainnet has no registry yet', r.get('status') == 'no_registry' and 'registry' not in r, json.dumps(r))
    finally: stop(p, rpc)
    other = '11' * 20
    p, rpc = node('override', ['-testnet'], 19753, [f'-thcnamesregistry={other}'])
    try:
        r = rpc('resolvename', 'tim')
        check('-thcnamesregistry overrides the default', r.get('registry') == other, json.dumps(r))
    finally: stop(p, rpc)
    print(f'\n{sum(results)}/{len(results)} passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
