#!/usr/bin/env python3
"""THC explorer web server: JSON API plus the single page site.

python3 server.py --db thc.db --rpc http://user:pass@127.0.0.1:36778 --port 8080

API (all JSON unless noted):
  /api/stats                     chain stats, supply, claimed share, address counts, jackpot feed
  /api/blocks?before=H&limit=N   recent blocks
  /api/block/<height|hash>       one block and its transactions
  /api/tx/<txid>                 one transaction (decoded by the node)
  /api/address/<T or R address>  balance and history (R addresses are mapped to their T address)
  /api/check/<old R address>     migration checker: old balance, bonus, new balance
  /api/swap                      migration stats: claimed vs unclaimed coins and wallets, by size, dormant 2014 wallets, pool
  /api/network                   staking, inflation, jackpot totals, activity, distribution, halving
  /api/richlist?limit=N          top addresses
  /api/jackpots?kind=&limit=N    recent lucky, wildcard and mega blocks
  /api/quantum                   coins in post quantum vaults by type, vault staking share, canary, Phase A and backstop countdowns
  /api/anchors                   THC blocks anchored in Bitcoin
  /api/reserves                  THC locked in the THC on Base bridge vault (for hempcoin.org/reserves.html)
  /api/wakeups?sort=recent|size  dormant wallets from before 2019 that woke up, and what still sleeps
  /api/winners                   jackpot winners wall
  /api/badge/<address>           OG badge eligibility, Merkle proofs and the ready to send claim command
  /api/search?q=                 height, block hash, txid or address
  /api/utxos/<address>           unspent outputs, for light wallets
  /api/fee                       fee per kB
  POST /api/broadcast {hex}      send a signed transaction
  /api/supply/total              plain number, for CoinMarketCap and CoinGecko
  /api/supply/circulating        plain number, for CoinMarketCap and CoinGecko
"""
import argparse, json, os, re, sqlite3, csv, time
try:
    import badge_tree
except ImportError:  # pycryptodome missing
    badge_tree = None
from decimal import Decimal
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import indexer

HERE = os.path.dirname(os.path.abspath(__file__))
SATS = indexer.SATS
MAX_SUPPLY = 300_000_000


def coins(s): return float(Decimal(s) / SATS) if s is not None else 0.0


BECH32_CHARS = set('qpzry9x8gf2tvdw0s3jn54khce6mua7l')
HRP = 'thc'          # 'tthc' on the Seedling testnet (--network test)
TESTNET = False


def vp(label):
    """Vault type label (thc1z, thc1r, thc1y, thc19) to this network's address prefix."""
    return HRP + label[3:]


def is_bech32(a):
    n = len(HRP) + 1
    return isinstance(a, str) and a.startswith(HRP + '1') and 14 <= len(a) <= 90 and set(a[n:]) <= BECH32_CHARS


def page_html():
    html = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
    if not TESTNET:
        return html.encode()
    s = indexer.SNAPSHOT_LAST_BLOCK; last_pow = s + 500
    html = html.replace('h <= 229', f'h <= {s}').replace('h <= 729', f'h <= {last_pow}')
    html = html.replace('b.height <= 229', f'b.height <= {s}').replace('b.height <= 729', f'b.height <= {last_pow}')
    html = re.sub(r'(?<![.\w\'"])thc1', 'tthc1', html)
    html = html.replace('Block, transaction, T or', 'Block, transaction, t or')
    html = html.replace('<body>', '<body><div style="background:#7a5c00;color:#fff;text-align:center;padding:8px;font:600 14px system-ui">'
                        'Seedling testnet. Practice coins, worthless on purpose. Never send real THC here.</div>'
                        '<div style="max-width:1100px;margin:12px auto;padding:0 16px"><form onsubmit="return faucet(event)" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">'
                        '<b>Faucet:</b><input id="fa" placeholder="Your Seedling address (tthc1... or t...)" style="flex:1;min-width:260px;padding:8px">'
                        '<button>Get 100 test THC</button><span id="fr"></span></form></div>'
                        '<script>async function faucet(e){e.preventDefault();const o=document.getElementById("fr");o.textContent="Sending...";'
                        'try{const r=await fetch("/api/faucet",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({address:document.getElementById("fa").value})});'
                        'const j=await r.json();o.textContent=j.txid?("Sent "+j.amount+" test THC. Transaction "+j.txid.slice(0,16)+"..."):j.error}catch(x){o.textContent="Faucet unreachable"}return false}</script>', 1)
    html = html.replace('<title>', '<title>Seedling testnet · ', 1)
    return html.encode()


class App:
    def __init__(self, db_path, rpc_url, genesis_csv):
        self.db_path = db_path
        self.rpc = indexer.RPC(rpc_url)
        self.genesis = {}
        self.badges = None
        self.badge_contract = ''
        self.dormant = set()
        dp = os.path.join(HERE, 'dormant_since_2019.txt')
        if os.path.exists(dp): self.dormant = set(open(dp).read().split())
        # Staking stats need a wallet loaded in the node; an empty watch only wallet is enough.
        try:
            if 'explorer' not in self.rpc('listwallets'):
                try: self.rpc('loadwallet', 'explorer')
                except Exception: self.rpc('createwallet', 'explorer', True, True)
        except Exception: pass
        sp = os.path.join(HERE, 'snapshot_summary.json')
        self.summary = json.load(open(sp)) if os.path.exists(sp) else {}
        if genesis_csv and os.path.exists(genesis_csv):
            with open(genesis_csv) as f:
                for row in csv.DictReader(f):
                    self.genesis[row['old_address']] = row

    def db(self):
        d = sqlite3.connect(f'file:{self.db_path}?mode=ro', uri=True)
        d.row_factory = sqlite3.Row
        return d

    # API handlers ------------------------------------------------------
    def stats(self, q):
        d = self.db()
        tip = d.execute('SELECT * FROM blocks ORDER BY height DESC LIMIT 1').fetchone()
        supply = d.execute('SELECT SUM(minted) FROM blocks').fetchone()[0] or 0
        snap = d.execute('SELECT SUM(minted) FROM blocks WHERE height<=?', (indexer.SNAPSHOT_LAST_BLOCK,)).fetchone()[0] or 0
        claimed = d.execute('SELECT SUM(amount) FROM claims').fetchone()[0] or 0
        claimed_addr = d.execute('SELECT COUNT(DISTINCT addr) FROM claims').fetchone()[0]
        cnt = lambda w, *a: d.execute('SELECT COUNT(*) FROM addresses WHERE ' + w, a).fetchone()[0]
        last = {}
        for k in ('mega', 'wildcard'):
            r = d.execute('SELECT height, time, staker, reward FROM blocks WHERE kind=? ORDER BY height DESC LIMIT 1', (k,)).fetchone()
            last[k] = dict(r) | {'reward': coins(r['reward']), 'blocks_since': tip['height'] - r['height']} if r else None
        try: nxt = self.rpc('getthcblockinfo', tip['height'] + 1)
        except Exception: nxt = None
        return {
            'height': tip['height'], 'hash': tip['hash'], 'time': tip['time'],
            'supply': coins(supply), 'max_supply': MAX_SUPPLY,
            'snapshot_supply': coins(snap), 'claimed': coins(claimed),
            'claimed_percent': round(claimed / snap * 100, 4) if snap else 0, 'claimed_addresses': claimed_addr,
            'addresses_with_balance': cnt('balance>0'),
            'addresses_1_plus': cnt('balance>=?', SATS), 'addresses_100_plus': cnt('balance>=?', 100 * SATS),
            'snapshot_addresses': cnt('snapshot=1'),
            'last_mega': last['mega'], 'last_wildcard': last['wildcard'],
            'next_block': {k: str(v) if isinstance(v, Decimal) else v for k, v in nxt.items()} if nxt else None,
        }

    def swap(self, q):
        """Everything about the migration from the old chain."""
        d = self.db()
        snap_total = d.execute('SELECT SUM(genesis), COUNT(*) FROM addresses WHERE snapshot=1').fetchone()
        claimed = {r['addr']: r['amt'] for r in d.execute('SELECT addr, SUM(amount) amt FROM claims GROUP BY addr')}
        bands = [('Under 1 THC', 0, 1), ('1 to 100', 1, 100), ('100 to 10k', 100, 10_000), ('10k to 100k', 10_000, 100_000),
                 ('100k to 1M', 100_000, 1_000_000), ('Over 1M', 1_000_000, None)]
        out_bands = []
        for name, lo, hi in bands:
            sql = 'SELECT addr, genesis FROM addresses WHERE snapshot=1 AND genesis>=?' + (' AND genesis<?' if hi else '')
            args = (lo * SATS,) + ((hi * SATS,) if hi else ())
            n = c_n = 0; amt = c_amt = 0
            for r in d.execute(sql, args):
                n += 1; amt += r['genesis']
                if r['addr'] in claimed: c_n += 1; c_amt += claimed[r['addr']]
            out_bands.append({'band': name, 'addresses': n, 'thc': coins(amt), 'claimed_addresses': c_n, 'claimed_thc': coins(c_amt),
                              'claimed_percent': round(c_amt / amt * 100, 2) if amt else 0})
        dorm_claimed = [a for a in self.dormant if a in claimed]
        dorm_total = 0
        if self.dormant:
            for chunk in [list(self.dormant)[i:i + 900] for i in range(0, len(self.dormant), 900)]:
                dorm_total += d.execute(f'SELECT COALESCE(SUM(genesis),0) FROM addresses WHERE addr IN ({",".join("?" * len(chunk))})', chunk).fetchone()[0]
        per_day = [{'day': r[0], 'thc': coins(r[1]), 'addresses': r[2]} for r in d.execute(
            "SELECT date(b.time,'unixepoch') day, SUM(c.amount), COUNT(DISTINCT c.addr) FROM claims c JOIN blocks b ON b.height=c.height GROUP BY day ORDER BY day DESC LIMIT 60")]
        recent = [{'address': r['addr'], 'thc': coins(r['amount']), 'height': r['height'], 'dormant_since_2019': r['addr'] in self.dormant}
                  for r in d.execute('SELECT addr, amount, height FROM claims ORDER BY height DESC LIMIT 25')]
        total_claimed = sum(claimed.values())
        sm = self.summary
        return {
            'snapshot_height_old_chain': 3031022, 'snapshot_blocks': indexer.SNAPSHOT_LAST_BLOCK,
            'migrated_thc': coins(snap_total[0]), 'migrated_addresses': snap_total[1],
            'claimed_thc': coins(total_claimed), 'claimed_addresses': len(claimed),
            'unclaimed_thc': coins((snap_total[0] or 0) - total_claimed), 'unclaimed_addresses': snap_total[1] - len(claimed),
            'claimed_percent': round(total_claimed / snap_total[0] * 100, 4) if snap_total[0] else 0,
            'note': 'Claimed means coins from the migration have moved or staked. A wallet that imported its key but has not moved or staked yet does not show on chain.',
            'by_size': out_bands,
            'dormant_2014_wallets': {'addresses': len(self.dormant), 'thc': coins(dorm_total), 'woken_up': len(dorm_claimed),
                                     'woken_up_thc': coins(sum(claimed[a] for a in dorm_claimed))},
            'claims_per_day': per_day, 'recent_claims': recent,
            'pool': {'total_thc': sm.get('pool_total_thc'), 'bonus_multiplier': sm.get('bonus_multiplier'), 'sources': sm.get('pool_thc'),
                     'lock_refunds': [l | {'new_address': indexer.old_to_new(l['to'])} for l in sm.get('lock_refunds', [])], 'snapshot_file_sha256': sm.get('snapshot_file_sha256')},
        }

    def network(self, q):
        d = self.db()
        tip = d.execute('SELECT MAX(height), MAX(time) FROM blocks').fetchone()
        day = tip[1] - 86400
        b24 = d.execute('SELECT COUNT(*), COALESCE(SUM(minted),0), MIN(time), MAX(time) FROM blocks WHERE time>? AND pos=1', (day,)).fetchone()
        tx24 = d.execute("SELECT COUNT(*) FROM txs t JOIN blocks b ON b.height=t.height WHERE b.time>? AND t.kind='tx'", (day,)).fetchone()[0]
        txall = d.execute("SELECT COUNT(*) FROM txs WHERE kind='tx'").fetchone()[0]
        active24 = d.execute('SELECT COUNT(DISTINCT a.addr) FROM addr_tx a JOIN blocks b ON b.height=a.height WHERE b.time>? AND a.height>?', (day, indexer.SNAPSHOT_LAST_BLOCK)).fetchone()[0]
        new_addr = d.execute('SELECT COUNT(*) FROM addresses WHERE snapshot=0').fetchone()[0]
        supply = d.execute('SELECT SUM(minted) FROM blocks').fetchone()[0] or 1
        staked_minted = d.execute('SELECT COALESCE(SUM(minted),0) FROM blocks WHERE pos=1').fetchone()[0]
        jp = {r['kind']: {'count': r['n'], 'paid': coins(r['paid'])} for r in d.execute(
            'SELECT kind, COUNT(*) n, SUM(reward) paid FROM blocks WHERE pos=1 GROUP BY kind')}
        top = lambda n: d.execute('SELECT COALESCE(SUM(balance),0) FROM (SELECT balance FROM addresses ORDER BY balance DESC LIMIT ?)', (n,)).fetchone()[0]
        stakers24 = d.execute('SELECT COUNT(DISTINCT staker) FROM blocks WHERE time>? AND pos=1', (day,)).fetchone()[0]
        info = {}
        try:
            ni = self.rpc('getnetworkinfo')
            info.update({'connections': ni.get('connections'), 'node_version': ni.get('subversion')})
        except Exception: pass
        try:
            mi = self.rpc('getmininginfo')
            w = mi.get('netstakeweight') or (mi.get('stakeweight') or {}).get('combined') or 0
            info['net_stake_weight_thc'] = float(Decimal(w) / SATS)
            info['staking_percent'] = round(info['net_stake_weight_thc'] / (supply / SATS) * 100, 2)
        except Exception: pass
        reward_start = indexer.SNAPSHOT_LAST_BLOCK + 501; halving_interval = 7_884_000
        next_halving = reward_start + halving_interval * (max(0, tip[0] - reward_start) // halving_interval + 1)
        avg_time = (b24[3] - b24[2]) / (b24[0] - 1) if b24[0] and b24[0] > 1 else None
        return info | {
            'height': tip[0], 'blocks_24h': b24[0], 'avg_block_seconds_24h': round(avg_time, 1) if avg_time else None,
            'minted_24h': coins(b24[1]), 'inflation_annual_percent_from_24h': round(b24[1] * 365 / supply * 100, 3),
            'minted_by_staking_total': coins(staked_minted), 'transactions_24h': tx24, 'transactions_total': txall,
            'active_addresses_24h': active24, 'new_addresses_since_launch': new_addr, 'unique_stakers_24h': stakers24,
            'jackpots': jp, 'top10_percent': round(top(10) / supply * 100, 2), 'top100_percent': round(top(100) / supply * 100, 2),
            'next_halving_height': next_halving, 'blocks_to_halving': next_halving - tip[0],
            'days_to_halving': round((next_halving - tip[0]) * 32 / 86400, 1),
        }

    def blocks(self, q):
        lim = min(int(q.get('limit', ['25'])[0]), 100)
        before = int(q.get('before', ['999999999'])[0])
        rows = self.db().execute('SELECT * FROM blocks WHERE height<? ORDER BY height DESC LIMIT ?', (before, lim)).fetchall()
        return [dict(r) | {'reward': coins(r['reward']), 'minted': coins(r['minted'])} for r in rows]

    def block(self, key):
        d = self.db()
        r = d.execute('SELECT * FROM blocks WHERE height=? OR hash=?', (int(key) if key.isdigit() else -1, key)).fetchone()
        if not r: return None
        txs = [dict(t) | {'value_out': coins(t['value_out']), 'fee': coins(t['fee'])}
               for t in d.execute('SELECT * FROM txs WHERE height=? ORDER BY idx LIMIT 500', (r['height'],))]
        return dict(r) | {'reward': coins(r['reward']), 'minted': coins(r['minted']), 'txs': txs,
                          'txs_shown': len(txs)}

    def tx(self, txid):
        if not re.fullmatch(r'[0-9a-f]{64}', txid): return None
        row = self.db().execute('SELECT height FROM txs WHERE txid=?', (txid,)).fetchone()
        if not row: return None
        bh = self.rpc('getblockhash', row['height'])
        t = self.rpc('getrawtransaction', txid, 2, bh)
        if len(t.get('vout', [])) > 200:
            t['vout_total'] = len(t['vout']); t['vout'] = t['vout'][:200]
        t['height'] = row['height']
        return json.loads(json.dumps(t, default=str))

    def address(self, addr, q=None):
        try:
            if addr.startswith('R') or addr.startswith('b'): addr = indexer.old_to_new(addr)
            if not is_bech32(addr): indexer.b58decode_check(addr)
        except Exception:
            return None
        d = self.db()
        r = d.execute('SELECT * FROM addresses WHERE addr=?', (addr,)).fetchone()
        page = int((q or {}).get('page', ['0'])[0])
        hist = d.execute('SELECT txid, height, delta FROM addr_tx WHERE addr=? ORDER BY height DESC LIMIT 50 OFFSET ?', (addr, page * 50)).fetchall()
        claimed = d.execute('SELECT SUM(amount) FROM claims WHERE addr=?', (addr,)).fetchone()[0]
        base = {'address': addr, 'balance': 0.0, 'received': 0.0, 'sent': 0.0, 'ntx': 0}
        if r: base.update({'balance': coins(r['balance']), 'received': coins(r['received']), 'sent': coins(r['sent']),
                           'ntx': r['ntx'], 'first_height': r['first_h'], 'last_height': r['last_h'], 'migrated': bool(r['snapshot'])})
        base['claimed'] = coins(claimed) if claimed else 0.0
        base['history'] = [{'txid': h['txid'], 'height': h['height'], 'change': coins(h['delta'])} for h in hist]
        return base

    def check(self, old):
        try: new = indexer.old_to_new(old)
        except Exception: return {'error': 'That is not an old THC address. Old addresses start with R.'}
        g = self.genesis.get(old)
        a = self.address(new) or {}
        out = {'old_address': old, 'new_address': new, 'in_snapshot': bool(g), 'current_balance': a.get('balance', 0.0)}
        if g: out.update({'old_balance': float(g['old_balance']), 'migration_bonus': float(g['migration_bonus']), 'genesis_balance': float(g['new_balance'])})
        return out

    def richlist(self, q):
        lim = min(int(q.get('limit', ['100'])[0]), 500)
        d = self.db()
        supply = d.execute('SELECT SUM(minted) FROM blocks').fetchone()[0] or 1
        return [{'rank': i + 1, 'address': r['addr'], 'balance': coins(r['balance']), 'percent': round(r['balance'] / supply * 100, 4)}
                for i, r in enumerate(d.execute('SELECT addr, balance FROM addresses ORDER BY balance DESC LIMIT ?', (lim,)))]

    # Fallbacks only; the live values come from the node (getquantumstatus), so testnet and mainnet both read right.
    PHASE_A_HEIGHT = 1480000   # no new old style single key outputs (consensus nThcLegacyOutputsEndHeight, mainnet)
    BACKSTOP_HEIGHT = 2960000  # old style coins freeze here at the latest (consensus nThcLegacySunsetHeight, mainnet)
    _qs = (0, None)

    def qstatus(self):
        """getquantumstatus, cached for 60 seconds. None if the node can not be reached."""
        now = time.time()
        if self._qs[1] is not None and now - self._qs[0] < 60:
            return self._qs[1]
        try:
            st = self.rpc('getquantumstatus')
        except Exception:
            return self._qs[1]
        self._qs = (now, st)
        return st

    def heights(self):
        st = self.qstatus() or {}
        return (st.get('legacy_outputs_end_height') or self.PHASE_A_HEIGHT,
                st.get('backstop_freeze_height') or self.BACKSTOP_HEIGHT)
    BLOCK_SECONDS = 32
    VAULT_TYPES = {'thc1z': 'ML-DSA-44 vault (NIST FIPS 204)', 'thc1r': 'SLH-DSA-SHA2-128s hash vault (NIST FIPS 205)',
                   'thc1y': 'script vault: multisig, inheritance, swaps (ML-DSA-44)', 'thc19': 'cold staking vault (ML-DSA-44)'}

    def countdown(self, height, tip):
        left = max(0, height - tip - 1)
        return {'height': height, 'blocks_left': left, 'days_left': round(left * self.BLOCK_SECONDS / 86400, 1)}

    def quantum(self, q):
        """Coins protected by post quantum vaults, the canary and the sunset countdowns."""
        d = self.db()
        stats = {}
        for prefix in self.VAULT_TYPES:
            n, amt, outs = d.execute(f"SELECT COUNT(DISTINCT addr), COALESCE(SUM(value),0), COUNT(*) FROM utxos WHERE addr GLOB '{vp(prefix)}*' AND spent_height IS NULL").fetchone()
            stats[prefix] = (n, amt, outs)
        glob_any = ' OR '.join(f"addr GLOB '{vp(p)}*'" for p in self.VAULT_TYPES)
        txs = d.execute(f"SELECT COUNT(DISTINCT txid) FROM addr_tx WHERE {glob_any}").fetchone()[0]
        supply = d.execute('SELECT COALESCE(SUM(balance),0) FROM addresses').fetchone()[0] or 1
        top = [{'address': r[0], 'thc': coins(r[1])} for r in d.execute(
            f"SELECT addr, SUM(value) v FROM utxos WHERE ({glob_any}) AND spent_height IS NULL GROUP BY addr ORDER BY v DESC LIMIT 10")]
        tip = d.execute('SELECT MAX(height) FROM blocks').fetchone()[0] or 0
        sg = f"staker GLOB '{vp('thc1z')}*' OR staker GLOB '{vp('thc19')}*'"
        recent = d.execute(f"SELECT COUNT(*), SUM(CASE WHEN {sg} THEN 1 ELSE 0 END) FROM (SELECT staker FROM blocks WHERE pos=1 ORDER BY height DESC LIMIT 1000)").fetchone()
        vault_blocks = d.execute(f"SELECT COUNT(*) FROM blocks WHERE {sg}").fetchone()[0]
        total = sum(v[1] for v in stats.values())
        st = self.qstatus()
        if st:
            canary = {'state': st['canary_state'], 'outpoint': st.get('canary_outpoint'), 'script': st['canary_script'],
                      'old_style_frozen': st['legacy_frozen'], 'phase_a_active': st['legacy_outputs_ended']}
        else:
            canary = {'state': 'unknown'}
        phase_a_h, backstop_h = self.heights()
        backstop = self.countdown(backstop_h, tip)
        if st and st.get('backstop_not_before'):
            backstop['not_before_unix'] = st['backstop_not_before']
        return {'algorithms': self.VAULT_TYPES,
                'vaults': sum(v[0] for v in stats.values()), 'thc': coins(total), 'coins': sum(v[2] for v in stats.values()), 'transactions': txs,
                **{k: {'vaults': v[0], 'thc': coins(v[1])} for k, v in stats.items()},
                'percent_of_supply': round(total / supply * 100, 4),
                'still_on_old_style_addresses': coins(max(0, supply - total)),
                'vault_staked_blocks': vault_blocks,
                'vault_staked_share_last_1000': round((recent[1] or 0) / recent[0] * 100, 2) if recent[0] else 0,
                'canary': canary,
                'phase_a': self.countdown(phase_a_h, tip),
                'backstop': backstop,
                'largest': top,
                'note': 'Vault coins can only move with a post quantum signature, enforced by every node since block 0, and they can stake. '
                        'Coins carried over from the old chain move only into vaults. From the Phase A height no new old style single key '
                        'outputs can be made. Old style coins freeze the block after the canary is spent, or at the backstop height.'}

    bridge_vault = ''
    _reserves = (0, None)

    def reserves(self):
        """THC locked in the bridge vault, checked on the node's UTXO set at most once a minute."""
        import time
        if not self.bridge_vault:
            return {'live': False}
        if time.time() - self._reserves[0] > 60:
            scan = self.rpc('scantxoutset', 'start', [f'addr({self.bridge_vault})'])
            self._reserves = (time.time(), {'live': True, 'bridge_vault': self.bridge_vault, 'locked': scan['total_amount'],
                                            'outputs': len(scan['unspents']), 'height': scan['height']})
        return self._reserves[1]

    def anchors(self, q):
        """THC blocks written into Bitcoin, as enforced by this node."""
        try:
            return {'anchors': self.rpc('getanchors'),
                    'note': 'Each anchor is a THC block hash written into a Bitcoin transaction. Check them yourself with verify_anchors.py.'}
        except Exception as e:
            return {'anchors': [], 'error': str(e)}

    def wakeups(self, q):
        """Dormant wallets (no activity since 2019 on the old chain) that have moved or staked on THC."""
        d = self.db(); lim = min(int(q.get('limit', ['50'])[0]), 500)
        first = {r[0]: (r[1], r[2]) for r in d.execute('SELECT addr, MIN(height), SUM(amount) FROM claims GROUP BY addr')}
        woke = [a for a in self.dormant if a in first]
        gen = {}
        for chunk in [woke[i:i + 900] for i in range(0, len(woke), 900)]:
            for r in d.execute(f'SELECT addr, genesis FROM addresses WHERE addr IN ({",".join("?" * len(chunk))})', chunk): gen[r[0]] = r[1]
        times = {}
        hs = sorted({first[a][0] for a in woke})
        for chunk in [hs[i:i + 900] for i in range(0, len(hs), 900)]:
            for r in d.execute(f'SELECT height, time FROM blocks WHERE height IN ({",".join("?" * len(chunk))})', chunk): times[r[0]] = r[1]
        rows = [{'address': a, 'thc': coins(gen.get(a, 0)), 'woke_height': first[a][0], 'woke_time': times.get(first[a][0])} for a in woke]
        order = q.get('sort', ['recent'])[0]
        rows.sort(key=(lambda r: -r['thc']) if order == 'size' else (lambda r: -r['woke_height']))
        sleeping_bands = []
        sleeping = [a for a in self.dormant if a not in first]
        sl_gen = []
        for chunk in [sleeping[i:i + 900] for i in range(0, len(sleeping), 900)]:
            sl_gen += [r[0] for r in d.execute(f'SELECT genesis FROM addresses WHERE addr IN ({",".join("?" * len(chunk))})', chunk)]
        for name, lo, hi in [('Over 1M', 1_000_000, None), ('100k to 1M', 100_000, 1_000_000), ('10k to 100k', 10_000, 100_000), ('Under 10k', 0, 10_000)]:
            vals = [g for g in sl_gen if g >= lo * SATS and (hi is None or g < hi * SATS)]
            sleeping_bands.append({'band': name, 'wallets': len(vals), 'thc': coins(sum(vals))})
        return {'dormant_wallets': len(self.dormant), 'woken': len(woke), 'woken_thc': coins(sum(gen.get(a, 0) for a in woke)),
                'still_sleeping': len(sleeping), 'still_sleeping_thc': coins(sum(sl_gen)), 'sleeping_by_size': sleeping_bands, 'wakeups': rows[:lim]}

    def winners(self, q):
        """Jackpot winners wall."""
        d = self.db()
        top = [dict(r) | {'total': coins(r['total'])} for r in d.execute(
            "SELECT staker, COUNT(*) wins, SUM(kind='mega') megas, SUM(kind='wildcard') wildcards, SUM(kind='lucky') lucky, SUM(reward) total "
            "FROM blocks WHERE kind IN ('lucky','wildcard','mega') AND staker IS NOT NULL GROUP BY staker ORDER BY megas DESC, wildcards DESC, total DESC LIMIT 50")]
        counts = {r[0]: r[1] for r in d.execute("SELECT kind, COUNT(*) FROM blocks WHERE kind IN ('lucky','wildcard','mega') GROUP BY kind")}
        biggest = [dict(r) | {'reward': coins(r['reward'])} for r in d.execute(
            "SELECT height, time, kind, reward, staker FROM blocks WHERE kind='mega' ORDER BY height DESC LIMIT 20")]
        return {'totals': counts, 'winners': top, 'megas': biggest}

    def badge(self, addr):
        """OG badge eligibility with proofs, so anyone can claim from their own wallet."""
        if not self.badges: return {'error': 'badge tree not loaded'}
        try:
            if addr[:1] in ('R', 'b'): addr = indexer.old_to_new(addr)
            h = badge_tree.h160_of(addr)
        except Exception:
            return None
        names = {1: 'Genesis Holder', 2: 'Old Guard'}
        out = []
        for tier in (1, 2):
            p = self.badges.proof(h, tier)
            if p is None: continue
            sel = badge_tree.k256(b'claim(uint8,bytes32[])')[:4].hex()
            data = sel + tier.to_bytes(32, 'big').hex() + (64).to_bytes(32, 'big').hex() + len(p).to_bytes(32, 'big').hex() + ''.join(x.hex() for x in p)
            item = {'tier': tier, 'name': names[tier], 'proof': ['0x' + x.hex() for x in p], 'claim_data': data}
            if self.badge_contract:
                item['command'] = f'sendtocontract {self.badge_contract} {data} 0 250000 0.0000004 {addr}'
            out.append(item)
        return {'address': addr, 'hash160': h.hex(), 'merkle_root': '0x' + self.badges.root.hex(), 'contract': self.badge_contract, 'eligible': out}

    def jackpots(self, q):
        lim = min(int(q.get('limit', ['50'])[0]), 200)
        kind = q.get('kind', [''])[0]
        sql = 'SELECT height, hash, time, kind, reward, staker FROM blocks WHERE kind IN ({}) ORDER BY height DESC LIMIT ?'
        kinds = [kind] if kind in ('lucky', 'wildcard', 'mega') else ['wildcard', 'mega']
        rows = self.db().execute(sql.format(','.join('?' * len(kinds))), (*kinds, lim)).fetchall()
        return [dict(r) | {'reward': coins(r['reward'])} for r in rows]

    def search(self, q):
        s = q.get('q', [''])[0].strip()
        if s.isdigit(): return {'type': 'block', 'id': s}
        if re.fullmatch(r'[0-9a-fA-F]{64}', s):
            s = s.lower(); d = self.db()
            if d.execute('SELECT 1 FROM blocks WHERE hash=?', (s,)).fetchone(): return {'type': 'block', 'id': s}
            if d.execute('SELECT 1 FROM txs WHERE txid=?', (s,)).fetchone(): return {'type': 'tx', 'id': s}
        if s[:1] in ('R', 'b'):
            try: return {'type': 'check', 'id': s, 'new': indexer.old_to_new(s)}
            except Exception: pass
        if s[:1] == ('t' if TESTNET else 'T') or is_bech32(s.lower()): return {'type': 'address', 'id': s.lower() if is_bech32(s.lower()) else s}
        return {'type': 'none'}

    def utxos(self, addr):
        try:
            if addr[:1] in ('R', 'b'): addr = indexer.old_to_new(addr)
            if not is_bech32(addr): indexer.b58decode_check(addr)
        except Exception: return None
        d = self.db(); tip = d.execute('SELECT MAX(height) FROM blocks').fetchone()[0] or 0
        rows = d.execute('SELECT txid, vout, value, height, cb, script FROM utxos WHERE addr=? AND spent_height IS NULL', (addr,)).fetchall()
        return {'address': addr, 'tip': tip, 'utxos': [{'txid': r['txid'], 'vout': r['vout'], 'value': r['value'], 'height': r['height'],
                'script': r['script'], 'mature': (not r['cb']) or tip - r['height'] + 1 >= 500} for r in rows]}

    def utxos_batch(self, body):
        addrs = (body or {}).get('addresses') or []
        if not isinstance(addrs, list) or len(addrs) > 5000: return {'error': 'send up to 5000 addresses'}
        d = self.db(); tip = d.execute('SELECT MAX(height) FROM blocks').fetchone()[0] or 0; out = {}
        clean = [a for a in addrs if isinstance(a, str) and 25 <= len(a) <= 36]
        for i in range(0, len(clean), 900):
            chunk = clean[i:i + 900]
            for r in d.execute(f'SELECT addr, txid, vout, value, height, cb, script FROM utxos WHERE spent_height IS NULL AND addr IN ({",".join("?" * len(chunk))})', chunk):
                out.setdefault(r['addr'], []).append({'txid': r['txid'], 'vout': r['vout'], 'value': r['value'], 'height': r['height'],
                                                      'script': r['script'], 'mature': (not r['cb']) or tip - r['height'] + 1 >= 500})
        # Hide coins already spent by a transaction waiting in the mempool.
        flat = [(a, u) for a, us in out.items() for u in us]
        for i in range(0, len(flat), 1000):
            part = flat[i:i + 1000]
            try:
                res = self.rpc('gettxspendingprevout', [{'txid': u['txid'], 'vout': u['vout']} for a, u in part])
                gone = {(r['txid'], r['vout']) for r in res if r.get('spendingtxid')}
                for a, u in part:
                    if (u['txid'], u['vout']) in gone: u['pending_spend'] = True
            except Exception: break
        out = {a: [u for u in us if not u.get('pending_spend')] for a, us in out.items()}
        # Add incoming coins from transactions still in the mempool, as pending (not spendable yet).
        try:
            want = set(clean)
            for t in self.rpc('getrawmempool')[:500]:
                tx = self.rpc('getrawtransaction', t, 1)
                for v in tx['vout']:
                    a = indexer.spk_address(v['scriptPubKey'])
                    if a in want:
                        out.setdefault(a, []).append({'txid': t, 'vout': v['n'], 'value': indexer.sats(v['value']), 'height': 0,
                                                      'script': v['scriptPubKey']['hex'], 'mature': False, 'pending': True})
        except Exception: pass
        return {'tip': tip, 'utxos': {a: us for a, us in out.items() if us}}

    def fee(self):
        try: relay = float(self.rpc('getnetworkinfo')['relayfee'])
        except Exception: relay = 0.004
        return {'per_kb_thc': max(relay, 0.004)}

    def broadcast(self, body):
        hx = (body or {}).get('hex', '')
        if not re.fullmatch(r'[0-9a-fA-F]{20,400000}', hx): return {'error': 'bad transaction'}
        try: return {'txid': self.rpc('sendrawtransaction', hx)}
        except Exception as e: return {'error': str(e)}

    FAUCET_THC = 100
    faucet_rpc = None

    def faucet(self, body, ip):
        """Seedling testnet only: send practice coins, once a day per address and three times a day per IP."""
        if not (TESTNET and self.faucet_rpc): return {'error': 'faucet is off'}
        addr = str((body or {}).get('address', '')).strip()
        if not (is_bech32(addr.lower()) or (addr[:1] == 't' and 26 <= len(addr) <= 36)): return {'error': 'paste a Seedling address (tthc1... or t...)'}
        import time, threading
        now = int(time.time()); day = now - 86400
        with getattr(self, '_flock', None) or threading.Lock():
            d = sqlite3.connect(self.db_path + '.faucet', timeout=10)
            d.execute('CREATE TABLE IF NOT EXISTS f (addr TEXT, ip TEXT, ts INTEGER)')
            d.execute('DELETE FROM f WHERE ts<?', (int(time.time()) - 2 * 86400,))  # keep faucet records 2 days only (privacy page)
            if d.execute('SELECT COUNT(*) FROM f WHERE addr=? AND ts>?', (addr, day)).fetchone()[0]: return {'error': 'this address already got coins today'}
            if d.execute('SELECT COUNT(*) FROM f WHERE ip=? AND ts>?', (ip, day)).fetchone()[0] >= 3: return {'error': 'daily limit reached for your connection, try tomorrow'}
            try: txid = self.faucet_rpc('sendtoaddress', addr, self.FAUCET_THC)
            except Exception as e: return {'error': 'faucet could not send: ' + str(e)[:120]}
            d.execute('INSERT INTO f VALUES (?,?,?)', (addr, ip, now)); d.commit(); d.close()
        return {'txid': txid, 'amount': self.FAUCET_THC}

    def frozen_old_style(self):
        """Value of unspent old style (not vault) outputs, once the node says old style coins are frozen; else 0.
        Frozen coins can move again only through the rescue path, into vaults, and then count again."""
        st = self.qstatus()
        if not st or not st.get('legacy_frozen'):
            return 0
        vault = ' OR '.join(f"addr GLOB '{vp(p)}*'" for p in self.VAULT_TYPES)
        return self.db().execute(f"SELECT COALESCE(SUM(value),0) FROM utxos WHERE spent_height IS NULL AND NOT ({vault})").fetchone()[0] or 0

    def supply(self, which):
        """total: every coin ever minted. circulating: total minus frozen old style coins (method in README.md)."""
        total = self.db().execute('SELECT SUM(minted) FROM blocks').fetchone()[0] or 0
        if which == 'circulating':
            total = max(0, total - self.frozen_old_style())
        return f'{Decimal(total) / SATS:.8f}'


class Handler(BaseHTTPRequestHandler):
    app = None

    def send(self, code, body, ctype='application/json'):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-cache' if ctype == 'application/json' else 'max-age=60')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = parse_qs(u.query); a = self.app
        try:
            if p in ('/', '/index.html'):
                return self.send(200, page_html(), 'text/html')
            parts = p.strip('/').split('/')
            if parts[0] != 'api': return self.send(404, {'error': 'not found'})
            r = None
            if parts[1:] == ['stats']: r = a.stats(q)
            elif parts[1:] == ['blocks']: r = a.blocks(q)
            elif parts[1:] == ['swap']: r = a.swap(q)
            elif parts[1:] == ['network']: r = a.network(q)
            elif len(parts) == 3 and parts[1] == 'block': r = a.block(parts[2])
            elif len(parts) == 3 and parts[1] == 'tx': r = a.tx(parts[2])
            elif len(parts) == 3 and parts[1] == 'address': r = a.address(parts[2], q)
            elif len(parts) == 3 and parts[1] == 'check': r = a.check(parts[2])
            elif len(parts) == 3 and parts[1] == 'utxos': r = a.utxos(parts[2])
            elif parts[1:] == ['fee']: r = a.fee()
            elif parts[1:] == ['richlist']: r = a.richlist(q)
            elif parts[1:] == ['jackpots']: r = a.jackpots(q)
            elif parts[1:] == ['quantum']: r = a.quantum(q)
            elif parts[1:] == ['anchors']: r = a.anchors(q)
            elif parts[1:] == ['reserves']: r = a.reserves()
            elif parts[1:] == ['wakeups']: r = a.wakeups(q)
            elif parts[1:] == ['winners']: r = a.winners(q)
            elif len(parts) == 3 and parts[1] == 'badge': r = a.badge(parts[2])
            elif parts[1:] == ['search']: r = a.search(q)
            elif len(parts) == 3 and parts[1] == 'supply' and parts[2] in ('total', 'circulating'):
                return self.send(200, a.supply(parts[2]), 'text/plain')
            if r is None: return self.send(404, {'error': 'not found'})
            self.send(200, r)
        except Exception as e:
            self.send(500, {'error': str(e)})

    def do_OPTIONS(self):
        self.send_response(204); self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST'); self.send_header('Access-Control-Allow-Headers', 'Content-Type'); self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ('/api/broadcast', '/api/utxos', '/api/faucet'): return self.send(404, {'error': 'not found'})
        try:
            n = min(int(self.headers.get('Content-Length', 0)), 1_000_000)
            body = json.loads(self.rfile.read(n) or b'{}')
            if path == '/api/faucet':
                ip = self.headers.get('X-Real-IP') or self.client_address[0]
                r = self.app.faucet(body, ip); return self.send(200 if 'txid' in r else 400, r)
            if path == '/api/utxos':
                r = self.app.utxos_batch(body); return self.send(400 if 'error' in r else 200, r)
            r = self.app.broadcast(body)
            self.send(200 if 'txid' in r else 400, r)
        except Exception as e: self.send(500, {'error': str(e)})

    def log_message(self, *args): pass


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default='thc.db')
    ap.add_argument('--rpc', default='http://thc:thc@127.0.0.1:36778')
    ap.add_argument('--genesis', default=os.path.join(HERE, 'genesis_balances.csv'))
    ap.add_argument('--port', type=int, default=8080)
    ap.add_argument('--host', default='0.0.0.0')
    ap.add_argument('--snapshot-last', type=int, default=None, help='last snapshot block (default 229, or 2 on the testnet)')
    ap.add_argument('--network', choices=['main', 'test'], default='main', help='test = Seedling public testnet')
    ap.add_argument('--faucet-wallet', default='', help='testnet only: node wallet that pays the faucet')
    ap.add_argument('--badge-tree', default=os.path.join(HERE, 'badge_tree.bin'), help='OG badge Merkle tree from badge_tree.py build')
    ap.add_argument('--bridge-vault', default='', help='THC on Base bridge vault address (thc1y...)')
    ap.add_argument('--badge-contract', default='', help='deployed THCBadges contract address (hex)')
    a = ap.parse_args()
    if a.network == 'test':
        TESTNET = True; HRP = 'tthc'; indexer.PUBKEY_PREFIX = 127
        indexer.SNAPSHOT_LAST_BLOCK = 2
    if a.snapshot_last is not None:
        indexer.SNAPSHOT_LAST_BLOCK = a.snapshot_last
    Handler.app = App(a.db, a.rpc, a.genesis)
    Handler.app.bridge_vault = a.bridge_vault
    if TESTNET and a.faucet_wallet:
        import threading
        Handler.app._flock = threading.Lock()
        Handler.app.faucet_rpc = indexer.RPC(a.rpc.rstrip('/') + '/wallet/' + a.faucet_wallet)
    if a.badge_tree and os.path.exists(a.badge_tree) and badge_tree:
        Handler.app.badges = badge_tree.Tree(a.badge_tree)
        Handler.app.badge_contract = a.badge_contract
    print(f'THC explorer on http://{a.host}:{a.port}', flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
