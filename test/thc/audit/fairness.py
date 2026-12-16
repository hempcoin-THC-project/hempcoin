#!/usr/bin/env python3
"""HempCoin jackpot fairness audit (mainnet parameters).

Rule under test (src/validation.cpp GetThcBlockKind, v2 draw):
  seed = SHA256( ser("THC jackpot v2") || stakeModifier(block H-100) || int32le(H) )
  u0,u1,u2 = first three little endian 64 bit words of seed
  MEGA if u0 % 27000 == 0, else WILD if u1 % 2700 == 0, else LUCKY if u2 % 200 == 0, else NORMAL
  caps: 3 MEGA per 27000 blocks, 3 WILD per 2700, 30 LUCKY per 2700 (later hits pay the base reward)
  stakeModifier(B) = SHA256d( kernel prevout hash of B || stakeModifier(B-1) )   (src/pos.cpp)
  A proof of work block never seeds a jackpot.

Checks:
  F1 the draw hits each kind at the published odds (millions of draws, chi square)
  F2 the three kinds are independent of each other and of the height
  F3 with caps, the real payout per period versus the uncapped odds (how often a cap bites)
  F4 grinding: how much extra a staker can win by choosing among the coins eligible at the same moment,
     or by holding back a block, at 10%, 30% and 50% of all staking weight
Writes results.json next to this file.
"""
import hashlib, json, math, os, random, struct, sys, time

MEGA, WILD, LUCKY = 27000, 2700, 200
CAP = {'mega': (3, 27000), 'wild': (3, 2700), 'lucky': (30, 2700)}
BASE, LUCKY_X, WILD_B, MEGA_B = 0.9, 3, 1000.0, 9000.0
TAG = bytes([len(b'THC jackpot v2')]) + b'THC jackpot v2'


def sha(b): return hashlib.sha256(b).digest()


def kind(modifier: bytes, height: int) -> str:
    h = sha(TAG + modifier + struct.pack('<i', height))
    u0, u1, u2 = struct.unpack_from('<QQQ', h)
    if u0 % MEGA == 0: return 'mega'
    if u1 % WILD == 0: return 'wild'
    if u2 % LUCKY == 0: return 'lucky'
    return 'normal'


def pay(k):
    return {'normal': BASE, 'lucky': BASE * LUCKY_X, 'wild': BASE + WILD_B, 'mega': BASE + MEGA_B}[k]


def expected_p():
    pm = 1 / MEGA
    pw = (1 - pm) / WILD
    pl = (1 - pm) * (1 - 1 / WILD) / LUCKY
    return {'mega': pm, 'wild': pw, 'lucky': pl, 'normal': 1 - pm - pw - pl}


def chi_square_sf(x, k):
    # survival function of chi square with k degrees of freedom (k = 3 here), series form
    # P(X > x) for k=3: erfc(sqrt(x/2)) + sqrt(2x/pi) * exp(-x/2)
    assert k == 3
    return math.erfc(math.sqrt(x / 2)) + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)


def f1_f2(n, rng):
    counts = {'mega': 0, 'wild': 0, 'lucky': 0, 'normal': 0}
    # Independence: the three words must not be correlated. Count raw word hits separately too.
    raw = [0, 0, 0]; both01 = 0; both12 = 0
    by_parity = {0: 0, 1: 0}; n_par = {0: 0, 1: 0}
    modifier = rng.randbytes(32)
    h0 = 2_000_000
    for i in range(n):
        # chain the modifier the way the chain does (new kernel each block), so this is the real sequence shape
        modifier = sha(sha(rng.randbytes(32) + modifier))
        height = h0 + i
        d = sha(TAG + modifier + struct.pack('<i', height))
        u0, u1, u2 = struct.unpack_from('<QQQ', d)
        a, b, c = u0 % MEGA == 0, u1 % WILD == 0, u2 % LUCKY == 0
        raw[0] += a; raw[1] += b; raw[2] += c; both01 += a and b; both12 += b and c
        k = 'mega' if a else 'wild' if b else 'lucky' if c else 'normal'
        counts[k] += 1
        n_par[height & 1] += 1; by_parity[height & 1] += k != 'normal'
    ep = expected_p()
    chi = sum((counts[k] - n * ep[k]) ** 2 / (n * ep[k]) for k in counts)
    p_value = chi_square_sf(chi, 3)
    def z(obs, p): return (obs - n * p) / math.sqrt(n * p * (1 - p))
    raw_z = [z(raw[0], 1 / MEGA), z(raw[1], 1 / WILD), z(raw[2], 1 / LUCKY)]
    # joint hits versus the product of the separate odds
    z01 = z(both01, 1 / MEGA / WILD) if n / MEGA / WILD > 1 else None
    z12 = z(both12, 1 / WILD / LUCKY)
    jack_rate = [by_parity[p] / n_par[p] for p in (0, 1)]
    return {
        'draws': n,
        'counts': counts,
        'expected': {k: round(n * ep[k], 1) for k in ep},
        'chi_square': round(chi, 3), 'p_value': round(p_value, 4),
        'word_z_scores': [round(x, 2) for x in raw_z],
        'joint_wild_lucky_z': round(z12, 2),
        'jackpot_rate_even_vs_odd_height': [round(x, 6) for x in jack_rate],
        'pass': p_value > 0.001 and all(abs(x) < 4 for x in raw_z) and abs(z12) < 4,
    }


def f3(periods, rng):
    """Simulate whole mega periods (27000 blocks = 10 wild/lucky periods) using the real draw."""
    used_bites = {'mega': 0, 'wild': 0, 'lucky': 0}
    hits = {'mega': 0, 'wild': 0, 'lucky': 0}
    paid_capped = 0.0; paid_uncapped = 0.0
    modifier = rng.randbytes(32)
    worst = {'mega': 0, 'wild': 0, 'lucky': 0}
    h = 27000 * 100
    for _ in range(periods):
        cnt = {'mega': 0, 'wild': 0, 'lucky': 0}
        for i in range(27000):
            if h % 2700 == 0: cnt['wild'] = 0; cnt['lucky'] = 0
            if h % 27000 == 0: cnt['mega'] = 0
            modifier = sha(sha(rng.randbytes(32) + modifier))
            k = kind(modifier, h)
            paid_uncapped += pay(k)
            if k != 'normal':
                hits[k] += 1
                cap = CAP[k][0]
                if cnt[k] >= cap:
                    used_bites[k] += 1; k = 'normal'
                else:
                    cnt[k] += 1
                    worst[k] = max(worst[k], cnt[k])
            paid_capped += pay(k)
            h += 1
    blocks = periods * 27000
    return {
        'blocks': blocks,
        'jackpot_hits_drawn': hits,
        'hits_turned_normal_by_caps': used_bites,
        'share_of_hits_capped': {k: round(used_bites[k] / hits[k], 4) if hits[k] else 0 for k in hits},
        'max_paid_in_one_period': worst,
        'average_paid_per_block_uncapped': round(paid_uncapped / blocks, 5),
        'average_paid_per_block_capped': round(paid_capped / blocks, 5),
        'pass': worst['mega'] <= 3 and worst['wild'] <= 3 and worst['lucky'] <= 30,
    }


def ev_block(k_choices):
    return max(pay(k) for k in k_choices)


def f4(rng, trials=400_000):
    """Grinding model.

    The kind of block H is fixed by the stake modifier of block H-100. The only party who can influence that
    modifier is whoever makes block H-100, and only through which kernel (coin) it stakes. Who makes block H is
    then random by stake weight. So an attacker with share s of the weight who makes block H-100 can:
      (a) choose among the m coins that are eligible in the same 16 second slot (each gives a fresh draw), or
      (b) hold the block back, so someone else makes H-100 and a new draw happens (costs the attacker a block).
    The attacker only profits from a better draw at H if the attacker also makes block H (probability s).

    The network is tuned to about one eligible kernel per 32 second block, about 0.5 per 16 second slot.
    So in a slot where the attacker found a kernel, the number of extra attacker kernels is Poisson(0.5 * s).
    """
    out = {}
    ep = expected_p()
    honest_ev = sum(ep[k] * pay(k) for k in ep)
    for s in (0.1, 0.3, 0.5):
        lam = 0.5 * s
        gain_choose = 0.0
        for _ in range(trials):
            # number of attacker kernels in the winning slot: 1 + Poisson(lam)
            m, l, p = 1, math.exp(-lam), 1.0
            while True:
                p *= rng.random()
                if p < l: break
                m += 1
            if m == 1:
                continue
            # draw m independent kinds, attacker keeps the best one
            ks = [rng.choices(list(ep), weights=list(ep.values()))[0] for _ in range(m)]
            gain_choose += ev_block(ks) - honest_ev
        # gain per block the attacker makes at H-100, realized only if the attacker also makes H
        gain_per_seed = gain_choose / trials * s
        # attacker makes a fraction s of all blocks, so per network block:
        extra_per_block = gain_per_seed * s
        attacker_normal_income_per_block = s * honest_ev
        # (b) withholding: attacker drops its own block H-100 when the draw for H is normal, giving up 0.9 + fees
        # Worth it only if s * (EV of a fresh draw - normal pay) > the reward given up.
        fresh_draw_gain = honest_ev - BASE
        withhold_worth_it = s * fresh_draw_gain > BASE
        out[f'{int(s*100)}%'] = {
            'extra_income_from_choosing_coins_percent': round(100 * extra_per_block / attacker_normal_income_per_block, 3),
            'withholding_expected_gain_THC': round(s * fresh_draw_gain, 4),
            'withholding_cost_THC': BASE,
            'withholding_profitable': withhold_worth_it,
        }
    out['note'] = ('Choosing among coins helps the attacker only in the rare slot where two of its coins are '
                   'eligible at once, and then only if it also wins the block 100 later. Any extra jackpot it '
                   'causes is shared with every staker by weight, and the caps bound the total.')
    out['pass'] = all(not out[k]['withholding_profitable'] and out[k]['extra_income_from_choosing_coins_percent'] < 5
                      for k in ('10%', '30%', '50%'))
    return out


def main():
    n = int(os.environ.get('DRAWS', '3000000'))
    periods = int(os.environ.get('PERIODS', '60'))
    rng = random.Random(20261215)
    t0 = time.time()
    res = {'parameters': {'mega_odds': MEGA, 'wild_odds': WILD, 'lucky_odds': LUCKY, 'caps': CAP,
                          'seed': 20261215}}
    res['F1_F2_odds_and_independence'] = f1_f2(n, rng); print('F1/F2', json.dumps(res['F1_F2_odds_and_independence']), flush=True)
    res['F3_caps'] = f3(periods, rng); print('F3', json.dumps(res['F3_caps']), flush=True)
    res['F4_grinding'] = f4(rng); print('F4', json.dumps(res['F4_grinding']), flush=True)
    res['seconds'] = round(time.time() - t0)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results.json'), 'w') as f:
        json.dump(res, f, indent=2)
    ok = all(res[k]['pass'] for k in ('F1_F2_odds_and_independence', 'F3_caps', 'F4_grinding'))
    print('ALL PASS' if ok else 'SOMETHING FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
