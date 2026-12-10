#!/usr/bin/env python3
"""HempCoin (THC) announcement bot. Watches the explorer and posts to Telegram and X.

Posts: mega and wildcard jackpot blocks, dormant wallets waking up, quantum vault
milestones, claim milestones and a daily recap. It never posts prices, market
caps or anything about returns.

No dependencies beyond Python 3.9+.

Settings (environment variables or a .env style file passed with --env):
  THC_EXPLORER          default https://explorer.hempcoin.org
  TELEGRAM_TOKEN        bot token from @BotFather
  TELEGRAM_CHAT         channel or group id, e.g. @hempcoin_alerts
  X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_SECRET   for posting to X (optional)
  WAKEUP_MIN_THC        smallest wake up to announce (default 10000)
  POST_LUCKY            1 to also post lucky blocks (default off, there are many)
  DRY_RUN               1 to print instead of posting

Run:  python3 thc_bot.py --env bot.env          (loops forever, checks every 60 s)
      python3 thc_bot.py --env bot.env --once   (one pass, good for cron)
"""
import argparse, base64, hashlib, hmac, json, os, secrets, sys, time, urllib.parse, urllib.request

STATE_FILE = 'thc_bot_state.json'


def env(k, d=''):
    return os.environ.get(k, d)


def load_env(path):
    for line in open(path):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


def api(path):
    base = env('THC_EXPLORER', 'https://explorer.hempcoin.org').rstrip('/')
    with urllib.request.urlopen(urllib.request.Request(base + '/api/' + path, headers={'User-Agent': 'thc-bot'}), timeout=30) as r:
        return json.load(r)


def n(x, d=0):
    return f'{x:,.{d}f}'


def short(a):
    return a[:8] + '...' + a[-4:] if a and len(a) > 16 else (a or '')


def link(path):
    return env('THC_EXPLORER', 'https://explorer.hempcoin.org').rstrip('/') + '/#/' + path


# Posting

def post_telegram(text):
    tok, chat = env('TELEGRAM_TOKEN'), env('TELEGRAM_CHAT')
    if not tok or not chat:
        return
    data = urllib.parse.urlencode({'chat_id': chat, 'text': text, 'disable_web_page_preview': 'true'}).encode()
    urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data, timeout=30).read()


def post_x(text):
    ck, cs, at, ats = env('X_API_KEY'), env('X_API_SECRET'), env('X_ACCESS_TOKEN'), env('X_ACCESS_SECRET')
    if not all((ck, cs, at, ats)):
        return
    url = 'https://api.twitter.com/2/tweets'
    q = lambda s: urllib.parse.quote(str(s), safe='~-._')
    o = {'oauth_consumer_key': ck, 'oauth_nonce': secrets.token_hex(16), 'oauth_signature_method': 'HMAC-SHA1',
         'oauth_timestamp': str(int(time.time())), 'oauth_token': at, 'oauth_version': '1.0'}
    base = '&'.join(['POST', q(url), q('&'.join(f'{q(k)}={q(v)}' for k, v in sorted(o.items())))])
    o['oauth_signature'] = base64.b64encode(hmac.new(f'{q(cs)}&{q(ats)}'.encode(), base.encode(), hashlib.sha1).digest()).decode()
    auth = 'OAuth ' + ', '.join(f'{q(k)}="{q(v)}"' for k, v in sorted(o.items()))
    req = urllib.request.Request(url, json.dumps({'text': text[:280]}).encode(), {'Authorization': auth, 'Content-Type': 'application/json'})
    urllib.request.urlopen(req, timeout=30).read()


def post(text, x_text=None):
    if env('DRY_RUN') == '1':
        print('---\n' + text); return
    for fn, t in ((post_telegram, text), (post_x, x_text or text)):
        try:
            fn(t)
        except Exception as e:
            print(f'{fn.__name__} failed: {e}', file=sys.stderr)


# Events

def jackpots(st):
    kinds = ['mega', 'wildcard'] + (['lucky'] if env('POST_LUCKY') == '1' else [])
    rows = []
    for k in kinds:
        rows += api(f'jackpots?kind={k}&limit=20')
    last = st.get('jackpot_height', None)
    if last is None:  # first run: start from now, do not replay history
        st['jackpot_height'] = max([r['height'] for r in rows] + [0]); return
    for r in sorted(rows, key=lambda r: r['height']):
        if r['height'] <= last:
            continue
        if r['kind'] == 'mega':
            t = f"MEGA BLOCK! Block {n(r['height'])} paid {n(r['reward'], 2)} THC to staker {short(r['staker'])}.\nAbout one every 10 days, at random, and nobody can pick it.\n{link('block/' + str(r['height']))}"
        elif r['kind'] == 'wildcard':
            t = f"Wildcard block {n(r['height'])}: {n(r['reward'], 2)} THC to {short(r['staker'])}.\n{link('block/' + str(r['height']))}"
        else:
            t = f"Lucky block {n(r['height'])}: 3x reward to {short(r['staker'])}."
        post(t)
        st['jackpot_height'] = max(st['jackpot_height'], r['height'])


def wakeups(st):
    w = api('wakeups?limit=100&sort=recent')
    seen = set(st.get('woke', []))
    first_run = 'woke' not in st
    minimum = float(env('WAKEUP_MIN_THC', '10000'))
    for x in reversed(w['wakeups']):
        if x['address'] in seen:
            continue
        seen.add(x['address'])
        if first_run or x['thc'] < minimum:
            continue
        post(f"A wallet asleep since 2019 just woke up on THC: {n(x['thc'])} THC at {short(x['address'])}.\n"
             f"{n(w['still_sleeping'])} dormant wallets holding {n(w['still_sleeping_thc'])} THC are still waiting. Got an old wallet.dat? Check it.\n{link('wakeups')}")
    st['woke'] = sorted(seen)


MILESTONES = [1_000, 10_000, 100_000, 1_000_000, 5_000_000, 10_000_000, 25_000_000, 50_000_000, 100_000_000]


def quantum(st):
    q = api('quantum')
    done = st.get('quantum_m', None)
    hit = [m for m in MILESTONES if q['thc'] >= m]
    if done is None:
        st['quantum_m'] = max(hit + [0]); return
    for m in hit:
        if m > done:
            post(f"{n(m)} THC now sits in quantum vaults, protected by ML-DSA-44 (NIST FIPS 204) signatures that every node enforces.\n"
                 f"{n(q['vaults'])} vault{'s' if q['vaults'] != 1 else ''} so far. Make one with createquantumvault.\n{link('quantum')}")
            st['quantum_m'] = m


def claims(st):
    s = api('swap')
    done = st.get('claim_pct', None)
    marks = [m for m in (1, 5, 10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90) if s['claimed_percent'] >= m]
    if done is None:
        st['claim_pct'] = max(marks + [0]); return
    for m in marks:
        if m > done:
            post(f"{m}% of migrated THC has now been claimed by {n(s['claimed_addresses'])} wallets.\nOld keys still work. Check yours: {link('check')}")
            st['claim_pct'] = m


def daily(st):
    today = time.strftime('%Y-%m-%d', time.gmtime())
    if st.get('daily') == today or time.gmtime().tm_hour < 16:
        return
    s, w, q = api('stats'), api('wakeups?limit=1'), api('quantum')
    post(f"THC daily: block {n(s['height'])}. {n(s['claimed_percent'], 2)}% of migrated coins claimed. "
         f"{n(w['woken'])} sleeping wallets woken. {n(q['thc'])} THC in quantum vaults.\n"
         f"Hard cap 300M. No vote, key or person can ever raise it.\n{link('')}")
    st['daily'] = today


def run_once():
    st = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    for fn in (jackpots, wakeups, quantum, claims, daily):
        try:
            fn(st)
        except Exception as e:
            print(f'{fn.__name__}: {e}', file=sys.stderr)
    tmp = STATE_FILE + '.tmp'
    json.dump(st, open(tmp, 'w')); os.replace(tmp, STATE_FILE)


def main():
    global STATE_FILE
    ap = argparse.ArgumentParser()
    ap.add_argument('--env'); ap.add_argument('--once', action='store_true'); ap.add_argument('--state', default=STATE_FILE)
    a = ap.parse_args()
    STATE_FILE = a.state
    if a.env:
        load_env(a.env)
    while True:
        run_once()
        if a.once:
            break
        time.sleep(60)


if __name__ == '__main__':
    main()
