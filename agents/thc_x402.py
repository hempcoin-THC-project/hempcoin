#!/usr/bin/env python3
"""Accept THC with x402 (HTTP 402 Payment Required) on your own site or API.

Pure Python 3.9+, no dependencies. Needs your own THC node (for checking and broadcasting payments).

How it works:
  1. A visitor (usually an AI agent) asks for a paid page and gets 402 with an offer:
     {"x402Version":1,"accepts":[{"scheme":"exact","network":"thc","maxAmountRequired":"<sats>","payTo":"thc1...",...}]}
  2. It asks again with an X-PAYMENT header: base64 JSON {"x402Version":1,"scheme":"exact","network":"thc",
     "payload":{"transaction":"<signed raw transaction hex>"}}
  3. This kit checks that the transaction pays your address at least the price, that your node would accept it,
     and that it was never used before, then broadcasts it and serves the page with an X-PAYMENT-RESPONSE header.

Use it in your own server with check_payment(), or run this file for a demo shop:
  THC_RPC_URL=http://127.0.0.1:36778 THC_RPC_USER=u THC_RPC_PASS=p THC_PAY_TO=thc1z... python3 thc_x402.py --port 8402
"""
import argparse, base64, json, os, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NETWORK = 'thc'
_used_lock = threading.Lock()


class Node:
    def __init__(self, url=None, user=None, password=None):
        self.url = url or os.environ.get('THC_RPC_URL', 'http://127.0.0.1:36778')
        self.auth = base64.b64encode(f"{user or os.environ.get('THC_RPC_USER', '')}:{password or os.environ.get('THC_RPC_PASS', '')}".encode()).decode()

    def __call__(self, method, *params):
        req = urllib.request.Request(self.url, json.dumps({'jsonrpc': '1.0', 'id': 'x402', 'method': method, 'params': list(params)}).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Basic ' + self.auth})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.load(r)
        except urllib.error.HTTPError as e:
            out = json.loads(e.read().decode() or '{}')
        if out.get('error'):
            raise RuntimeError(out['error'].get('message', str(out['error'])))
        return out['result']


def offer(resource, price_sats, pay_to, description=''):
    """Body of the 402 answer."""
    return {'x402Version': 1, 'error': 'X-PAYMENT header is required',
            'accepts': [{'scheme': 'exact', 'network': NETWORK, 'maxAmountRequired': str(int(price_sats)), 'resource': resource,
                         'description': description, 'mimeType': 'application/json', 'payTo': pay_to, 'maxTimeoutSeconds': 120,
                         'asset': 'THC', 'extra': {'decimals': 8}}]}


def check_payment(header, price_sats, pay_to, node, used_file='x402_used.json'):
    """Verify and settle an X-PAYMENT header. Returns (ok, receipt_or_reason)."""
    try:
        p = json.loads(base64.b64decode(header))
        hexs = p['payload']['transaction']
        if p.get('network') != NETWORK or p.get('scheme') != 'exact':
            return False, 'wrong network or scheme'
    except Exception:
        return False, 'unreadable X-PAYMENT header'
    try:
        tx = node('decoderawtransaction', hexs)
    except Exception as e:
        return False, f'bad transaction: {e}'
    paid = sum(round(o['value'] * 1e8) for o in tx['vout'] if o.get('scriptPubKey', {}).get('address') == pay_to)
    if paid < price_sats:
        return False, f'pays {paid} of {price_sats} sats to {pay_to}'
    with _used_lock:
        try:
            used = set(json.load(open(used_file)))
        except (OSError, ValueError):
            used = set()
        if tx['txid'] in used:
            return False, 'payment already used'
        test = node('testmempoolaccept', [hexs])[0]
        if not test.get('allowed'):
            return False, 'node refuses it: ' + test.get('reject-reason', 'unknown')
        txid = node('sendrawtransaction', hexs)
        used.add(txid)
        json.dump(sorted(used), open(used_file, 'w'))
    return True, {'success': True, 'transaction': txid, 'network': NETWORK, 'payer': None}


def demo(port, price_sats, pay_to, node):
    class Shop(BaseHTTPRequestHandler):
        def send_json(self, code, obj, extra=None):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != '/premium':
                return self.send_json(200, {'hello': 'free content', 'paid': '/premium'})
            header = self.headers.get('X-PAYMENT')
            if not header:
                return self.send_json(402, offer(f'http://{self.headers.get("Host")}/premium', price_sats, pay_to, 'Premium hemp market data'))
            ok, res = check_payment(header, price_sats, pay_to, node)
            if not ok:
                return self.send_json(402, {**offer(f'http://{self.headers.get("Host")}/premium', price_sats, pay_to), 'error': res})
            receipt = base64.b64encode(json.dumps(res).encode()).decode()
            self.send_json(200, {'data': 'CBG flower, Batch 42, lab tested', 'thanks': 'paid in THC'}, {'X-PAYMENT-RESPONSE': receipt})

        def log_message(self, *a):
            pass

    ThreadingHTTPServer(('127.0.0.1', port), Shop).serve_forever()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', type=int, default=8402)
    ap.add_argument('--price', type=float, default=0.1, help='THC per request')
    a = ap.parse_args()
    demo(a.port, round(a.price * 1e8), os.environ['THC_PAY_TO'], Node())
