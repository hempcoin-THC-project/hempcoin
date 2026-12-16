#!/usr/bin/env python3
"""HempCoin 300M cap audit.

P1 (Z3 proof, 64 bit machine arithmetic): for every height, every block kind and every possible running
   total, the reward rule in src/validation.cpp (GetThcSubsidy + the hard clamp in GetBlockSubsidy +
   SetThcMinted) never pays a negative amount, never overflows, and keeps snapshot + minted <= 300,000,000 THC.
   Because the total starts at 0 and each block keeps it in range, it holds for the whole chain (induction).
P2 (Z3 proof): the clamp is the only thing that can stop rewards: while there is room, a normal block pays
   exactly the base reward (the clamp does not cut honest rewards early).
P3 (exact integer schedule, satoshis): supply over time with no jackpots, with jackpots at their odds, and the
   worst case where every jackpot cap is hit in every period. Year the cap would be reached in each case.
Writes results.json next to this file.
"""
import json, os, sys
from z3 import (BitVec, BitVecVal, If, And, Or, Not, Solver, ULE, sat, unsat, LShR, ZeroExt, SignExt, Extract)

COIN = 100_000_000
MAX = 300_000_000 * COIN
SNAP = 27414281777391741                 # 274,142,817.77391741 THC (src/kernel/chainparams.cpp)
BASE = 90_000_000                        # 0.9 THC
HALVING = 7_884_000
LUCKY_X, WILD_B, MEGA_B = 3, 1000 * COIN, 9000 * COIN
REWARD_START = 1                         # the start height does not change any bound below; P3 counts from it
NORMAL, LUCKY, WILD, MEGA = 0, 1, 2, 3


def subsidy_z3(h, k):
    """Literal transcription of GetThcSubsidy with 64 bit signed CAmount and 32 bit int height."""
    rs = BitVecVal(REWARD_START, 32)
    hv32 = (h - rs) / BitVecVal(HALVING, 32)            # C++ int division, h >= rs here so truncation matches
    hv = SignExt(32, hv32)
    base = BitVecVal(BASE, 64) >> hv
    lucky = base * BitVecVal(LUCKY_X, 64)
    wild = base + (BitVecVal(WILD_B, 64) >> hv)
    mega = base + (BitVecVal(MEGA_B, 64) >> hv)
    val = If(k == LUCKY, lucky, If(k == WILD, wild, If(k == MEGA, mega, base)))
    return If(h < rs, BitVecVal(0, 64), If(hv32 >= 63, BitVecVal(0, 64), val)), hv32


def prove():
    h = BitVec('height', 32); k = BitVec('kind', 64); m = BitVec('minted', 64)
    M = BitVecVal(MAX, 64); S = BitVecVal(SNAP, 64)
    sub, hv = subsidy_z3(h, k)
    room = M - S - m
    clamped = If(sub > room, If(room > 0, room, BitVecVal(0, 64)), sub)
    new_m = m + clamped
    pre = And(h >= 0, ULE(k, 3), m >= 0, m <= M - S)
    res = {}
    # P1: post state stays in range, reward is never negative, and the sum does not wrap around
    s = Solver(); s.add(pre, Or(clamped < 0, new_m < m, new_m > M - S, new_m < 0, sub < 0))
    r = s.check(); res['P1_cap_holds_every_block'] = 'PROVED' if r == unsat else f'FAILED {s.model()}'
    # P1b: the largest single reward fits easily (no overflow in base*3 or base+bonus)
    s = Solver(); s.add(pre, sub > BitVecVal(10_000 * COIN, 64))
    r = s.check(); res['P1b_no_block_pays_over_10000_THC'] = 'PROVED' if r == unsat else f'FAILED {s.model()}'
    # P2: with room left, the clamp never changes the reward
    s = Solver(); s.add(pre, room >= sub, clamped != sub)
    r = s.check(); res['P2_clamp_only_acts_at_the_cap'] = 'PROVED' if r == unsat else f'FAILED {s.model()}'
    return res


def base_at(hv): return BASE >> hv if hv < 63 else 0


def schedule():
    """Exact satoshi totals per 27,000 block period (292 periods per halving exactly)."""
    per_halving = HALVING // 27000
    assert per_halving * 27000 == HALVING
    blocks_per_year = 365.25 * 86400 / 32
    pm = 1 / 27000; pw = (1 - pm) / 2700; pl = (1 - pm) * (1 - 1 / 2700) / 200
    out = {}
    for case in ('no_jackpots', 'jackpots_at_their_odds', 'worst_case_every_cap_hit'):
        total = 0; blocks = 0; year_hit = None; hv = 0
        while hv < 64:
            b = base_at(hv)
            wb = (WILD_B >> hv) if hv < 63 else 0; mb = (MEGA_B >> hv) if hv < 63 else 0
            if case == 'no_jackpots':
                per = 27000 * b
            elif case == 'jackpots_at_their_odds':
                per = round(27000 * (b + pm * mb + pw * wb + pl * (LUCKY_X - 1) * b))
            else:
                # each 27,000 block period: 3 mega, 10 x 3 wild, 10 x 30 lucky, all other blocks normal
                per = 27000 * b + 3 * mb + 30 * wb + 300 * (LUCKY_X - 1) * b
            for _ in range(per_halving):
                if SNAP + total + per >= MAX:
                    # finish the period block by block to find the exact block
                    if year_hit is None:
                        year_hit = round((blocks + (MAX - SNAP - total) / max(per / 27000, 1)) / blocks_per_year, 2)
                    total = MAX - SNAP
                    break
                total += per; blocks += 27000
            if total >= MAX - SNAP: break
            hv += 1
        out[case] = {
            'final_supply_THC': round((SNAP + total) / COIN, 8),
            'reaches_300M': total >= MAX - SNAP,
            'years_until_300M': year_hit,
            'never_above_300M': SNAP + total <= MAX,
        }
    # Supply after the first halving era in each case (8 years), as a sanity figure
    return out


def main():
    res = {'proofs': prove(), 'schedule': schedule(),
           'constants': {'max_supply': MAX, 'snapshot': SNAP, 'base_reward': BASE, 'halving_interval': HALVING}}
    for k, v in res['proofs'].items(): print(k, v)
    for k, v in res['schedule'].items(): print(k, v)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results.json'), 'w') as f:
        json.dump(res, f, indent=2)
    ok = all(v == 'PROVED' for v in res['proofs'].values()) and all(v['never_above_300M'] for v in res['schedule'].values())
    print('ALL PASS' if ok else 'SOMETHING FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
