#!/usr/bin/env python3
"""HempCoin (THC) MCP server. Lets AI agents (Claude, ChatGPT, Cursor and any
MCP client) read the THC chain and, if you allow it, send THC from your own node.

No dependencies beyond Python 3.9+. Speaks MCP over stdio.

Settings (environment variables):
  THC_EXPLORER   explorer base URL         default https://explorer.hempcoin.org
  THC_RPC_URL    your node, for sending    e.g. http://127.0.0.1:36778/wallet/mywallet
  THC_RPC_USER   node RPC user
  THC_RPC_PASS   node RPC password
  THC_ALLOW_SEND set to 1 to enable the send tool (off by default)
  THC_MAX_SEND   largest single send or x402 payment in THC (default 100)
  THC_DAILY_MAX  most THC the agent may spend in 24 hours, sends and x402 together (default 500)
  THC_X402_SITES comma separated sites the agent may pay with x402, e.g. api.example.com,data.farm.io
                 (empty = x402 paying off). Use a separate wallet with pocket money for the agent.
  THC_LEDGER     file that records what the agent spent (default ~/.thc_agent_ledger.json)

Claude Desktop config example (claude_desktop_config.json):
  {"mcpServers": {"hempcoin": {"command": "python3", "args": ["/path/to/thc_mcp_server.py"]}}}
"""
import base64, json, os, re, sys, time, urllib.parse, urllib.request

VERSION = '1.1.0'
PROTOCOL = '2025-06-18'
EXPLORER = os.environ.get('THC_EXPLORER', 'https://explorer.hempcoin.org').rstrip('/')
RPC_URL = os.environ.get('THC_RPC_URL', '')
ALLOW_SEND = os.environ.get('THC_ALLOW_SEND') == '1'
MAX_SEND = float(os.environ.get('THC_MAX_SEND', '100'))
DAILY_MAX = float(os.environ.get('THC_DAILY_MAX', '500'))
X402_SITES = {h.strip().lower() for h in os.environ.get('THC_X402_SITES', '').split(',') if h.strip()}
LEDGER = os.path.expanduser(os.environ.get('THC_LEDGER', '~/.thc_agent_ledger.json'))
X402_NETWORK = 'thc'
ADDR = re.compile(r'^(T[1-9A-HJ-NP-Za-km-z]{25,40}|R[1-9A-HJ-NP-Za-km-z]{25,40}|[a-z]{2,6}1[02-9ac-hj-np-z]{8,87})$')
HEX64 = re.compile(r'^[0-9a-fA-F]{64}$')


def get(path):
    req = urllib.request.Request(EXPLORER + '/api/' + path, headers={'User-Agent': 'thc-mcp/' + VERSION})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode()
    try:
        return json.loads(body)
    except ValueError:
        return body.strip()


def rpc(method, params):
    if not RPC_URL:
        raise RuntimeError('THC_RPC_URL is not set, so this server cannot reach a node')
    req = urllib.request.Request(RPC_URL, json.dumps({'jsonrpc': '1.0', 'id': 'mcp', 'method': method, 'params': params}).encode(),
                                 {'Content-Type': 'application/json'})
    auth = f"{os.environ.get('THC_RPC_USER', '')}:{os.environ.get('THC_RPC_PASS', '')}"
    req.add_header('Authorization', 'Basic ' + base64.b64encode(auth.encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.load(r)
    except urllib.error.HTTPError as e:
        out = json.loads(e.read().decode() or '{}')
    if out.get('error'):
        raise RuntimeError(out['error'].get('message', str(out['error'])))
    return out['result']


def need_addr(a):
    a = (a or '').strip()
    if not ADDR.match(a):
        raise ValueError('That is not a THC address (T..., thc1...) or an old R address')
    return a


def ledger_load():
    try:
        with open(LEDGER) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def ledger_add(entry):
    rows = [r for r in ledger_load() if r.get('time', 0) > time.time() - 30 * 86400]
    rows.append(entry)
    with open(LEDGER, 'w') as f:
        json.dump(rows, f, indent=1)


def spent_24h():
    return sum(r['amount'] for r in ledger_load() if r.get('time', 0) > time.time() - 86400)


def check_limits(amount):
    if not 0 < amount <= MAX_SEND:
        raise ValueError(f'Amount must be above 0 and at most {MAX_SEND} THC (THC_MAX_SEND)')
    if spent_24h() + amount > DAILY_MAX:
        raise ValueError(f'That would pass the daily limit of {DAILY_MAX} THC (THC_DAILY_MAX); {spent_24h():.8f} already spent in 24 hours')


def tool_send(args):
    if not ALLOW_SEND:
        raise RuntimeError('Sending is turned off. The node owner can set THC_ALLOW_SEND=1 to allow it.')
    to = need_addr(args.get('address'))
    if to.startswith('R'):
        raise ValueError('Send to a THC address (T or thc1), not an old R address')
    amount = float(args.get('amount', 0))
    check_limits(amount)
    txid = rpc('sendtoaddress', [to, amount, args.get('comment', '')])
    ledger_add({'time': time.time(), 'kind': 'send', 'to': to, 'amount': amount, 'txid': txid})
    return {'txid': txid, 'explorer': f'{EXPLORER}/#/tx/{txid}'}


def http(url, headers=None, data=None, method=None):
    req = urllib.request.Request(url, data=data, method=method, headers={'User-Agent': 'thc-mcp/' + VERSION, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def tool_pay_url(args):
    """Fetch a URL; if it answers 402 Payment Required with a THC x402 offer, pay it within limits and fetch again."""
    url = (args.get('url') or '').strip()
    if not url.startswith(('https://', 'http://')):
        raise ValueError('Give a full http(s) URL')
    status, headers, body = http(url)
    if status != 402:
        return {'status': status, 'paid': False, 'body': body.decode('utf-8', 'replace')[:20000]}
    host = urllib.parse.urlparse(url).hostname.lower()
    if not ALLOW_SEND:
        raise RuntimeError('This site wants payment, but paying is turned off (THC_ALLOW_SEND).')
    if host not in X402_SITES:
        raise RuntimeError(f'This site wants payment, but {host} is not in THC_X402_SITES, so the agent may not pay it.')
    try:
        offer = json.loads(body)
    except ValueError:
        raise RuntimeError('The site sent 402 without a readable x402 offer')
    accepts = [a for a in offer.get('accepts', []) if a.get('network') == X402_NETWORK and a.get('scheme') == 'exact']
    if not accepts:
        raise RuntimeError('The site wants payment but does not accept THC')
    a = accepts[0]
    amount = int(a['maxAmountRequired']) / 1e8
    limit = float(args.get('max_amount', MAX_SEND))
    if amount > limit:
        raise ValueError(f'The site asks {amount} THC, more than the {limit} THC you allowed for this call')
    check_limits(amount)
    pay_to = need_addr(a['payTo'])
    # Build and sign, but let the seller broadcast: no payment leaves unless they accept it.
    signed = rpc('send', [{pay_to: f'{amount:.8f}'}, None, 'unset', None, {'add_to_wallet': False}])
    payment = {'x402Version': 1, 'scheme': 'exact', 'network': X402_NETWORK, 'payload': {'transaction': signed['hex']}}
    status, headers, body = http(url, {'X-PAYMENT': base64.b64encode(json.dumps(payment).encode()).decode()})
    receipt = headers.get('X-PAYMENT-RESPONSE') or headers.get('x-payment-response')
    settled = json.loads(base64.b64decode(receipt)) if receipt else {}
    if status == 200 and settled.get('success'):
        ledger_add({'time': time.time(), 'kind': 'x402', 'to': pay_to, 'site': host, 'amount': amount, 'txid': settled.get('transaction')})
    return {'status': status, 'paid': bool(settled.get('success')), 'amount': amount, 'pay_to': pay_to,
            'transaction': settled.get('transaction'), 'body': body.decode('utf-8', 'replace')[:20000]}


def tool_spending(args):
    rows = ledger_load()
    return {'sending_enabled': ALLOW_SEND, 'per_payment_max': MAX_SEND, 'daily_max': DAILY_MAX,
            'spent_last_24h': round(spent_24h(), 8), 'x402_sites': sorted(X402_SITES), 'recent': rows[-20:]}


TOOLS = [
    ('thc_chain_stats', 'Current THC chain stats: height, supply, 300M hard cap, staking, next block type, claimed migration coins.',
     {}, lambda a: get('stats')),
    ('thc_network', 'Network details: staking weight, inflation, halving schedule, jackpot totals, distribution.',
     {}, lambda a: get('network')),
    ('thc_get_balance', 'Balance and recent history for a THC address. Old R addresses from the Komodo era are mapped to their THC address.',
     {'address': {'type': 'string', 'description': 'T..., thc1... or old R... address'}},
     lambda a: get('address/' + urllib.parse.quote(need_addr(a.get('address'))))),
    ('thc_check_migration', 'For an old R address from the previous THC chain: its old balance, migration bonus and THC balance at launch.',
     {'address': {'type': 'string', 'description': 'Old R... address'}},
     lambda a: get('check/' + urllib.parse.quote(need_addr(a.get('address'))))),
    ('thc_get_transaction', 'Decoded THC transaction by txid.',
     {'txid': {'type': 'string'}},
     lambda a: get('tx/' + (a.get('txid') if HEX64.match(a.get('txid', '')) else '_'))),
    ('thc_get_block', 'A THC block by height or hash, including whether it was a lucky, wildcard or mega jackpot block.',
     {'block': {'type': 'string', 'description': 'Height or block hash'}},
     lambda a: get('block/' + urllib.parse.quote(str(a.get('block', ''))))),
    ('thc_jackpots', 'Recent jackpot blocks (lucky 3x, wildcard +1,000 THC, mega +9,000 THC) and who won them.',
     {'kind': {'type': 'string', 'enum': ['', 'lucky', 'wildcard', 'mega']}, 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 200}},
     lambda a: get(f"jackpots?limit={int(a.get('limit', 20))}" + (f"&kind={a['kind']}" if a.get('kind') else ''))),
    ('thc_quantum_vaults', 'How much THC sits in post quantum ML-DSA-44 vaults (thc1z addresses), enforced by consensus since block 0.',
     {}, lambda a: get('quantum')),
    ('thc_wakeups', 'Wallets dormant since 2019 that have woken up on THC, and how much still sleeps.',
     {'sort': {'type': 'string', 'enum': ['recent', 'size']}},
     lambda a: get(f"wakeups?limit=25&sort={a.get('sort', 'recent')}")),
    ('thc_swap_stats', 'Migration stats: claimed and unclaimed coins and wallets, by size, pool split and lock refunds.',
     {}, lambda a: get('swap')),
    ('thc_supply', 'Circulating and total THC supply as plain numbers.',
     {}, lambda a: {'circulating': get('supply/circulating'), 'total': get('supply/total'), 'hard_cap': 300000000}),
    ('thc_send', 'Send THC from the connected node wallet. Off unless the node owner enabled it, and capped by THC_MAX_SEND and THC_DAILY_MAX.',
     {'address': {'type': 'string'}, 'amount': {'type': 'number'}, 'comment': {'type': 'string'}},
     tool_send),
    ('thc_pay_url', 'Fetch a URL. If it answers HTTP 402 Payment Required with an x402 offer in THC, pay it (only sites the owner allowed, '
     'within per payment and daily limits) and return the paid content.',
     {'url': {'type': 'string'}, 'max_amount': {'type': 'number', 'description': 'Most THC to pay for this one call'}},
     tool_pay_url),
    ('thc_spending', 'The agent spending limits, allowed x402 sites and what it spent recently.',
     {}, tool_spending),
]
BY_NAME = {t[0]: t for t in TOOLS}


def schema(props):
    req = [k for k in props if k in ('address', 'txid', 'block', 'amount', 'url')]
    return {'type': 'object', 'properties': props, 'required': req, 'additionalProperties': False}


def handle(msg):
    m, mid = msg.get('method'), msg.get('id')
    if m == 'initialize':
        res = {'protocolVersion': msg.get('params', {}).get('protocolVersion', PROTOCOL), 'capabilities': {'tools': {}},
               'serverInfo': {'name': 'hempcoin', 'title': 'HempCoin (THC)', 'version': VERSION},
               'instructions': 'Tools for the HempCoin (THC) blockchain. Read only unless the node owner enabled sending. Never ask a user for private keys, seeds or wallet files.'}
    elif m == 'tools/list':
        res = {'tools': [{'name': n, 'description': d, 'inputSchema': schema(p),
                          'annotations': {'readOnlyHint': n not in ('thc_send', 'thc_pay_url'), 'openWorldHint': True}} for n, d, p, _ in TOOLS]}
    elif m == 'tools/call':
        p = msg.get('params', {})
        t = BY_NAME.get(p.get('name'))
        if not t:
            return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32602, 'message': 'Unknown tool'}}
        try:
            out = t[3](p.get('arguments') or {})
            res = {'content': [{'type': 'text', 'text': json.dumps(out, indent=1) if not isinstance(out, str) else out}], 'isError': False}
        except Exception as e:
            res = {'content': [{'type': 'text', 'text': f'Error: {e}'}], 'isError': True}
    elif m == 'ping':
        res = {}
    elif mid is None:
        return None  # notification
    else:
        return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'Method not found'}}
    return {'jsonrpc': '2.0', 'id': mid, 'result': res}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        out = handle(msg)
        if out is not None:
            sys.stdout.write(json.dumps(out) + '\n')
            sys.stdout.flush()


if __name__ == '__main__':
    main()
