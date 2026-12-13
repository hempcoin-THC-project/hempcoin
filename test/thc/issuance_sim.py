import random
random.seed(7)
ROOM = 300_000_000 - 274_142_817.77391741
BLOCKS_PER_YEAR = 985_500; HALVING = 7_884_000
def year_block_stats(capped=True, years=40):
    minted = 0.0; h = 0; out = []
    mega_used = {}; wild_used = {}
    for y in range(years):
        yr_mint = 0.0
        for _ in range(BLOCKS_PER_YEAR // 50):          # sample every 50th block, weight x50
            hv = h // HALVING; base = 0.9 / 2**hv
            # expected value of one block with caps, by simulation on a sampled block
            r = random.random()
            k = 'normal'
            if r < 1/27000: k = 'mega'
            elif r < 1/27000 + 1/2700: k = 'wild'
            elif r < 1/27000 + 1/2700 + 1/200: k = 'lucky'
            pay = base
            if k == 'lucky': pay = base * 3
            if k in ('wild', 'mega'):
                pay = base + (1000 if k == 'wild' else 9000) / 2**hv
            amount = pay * 50
            minted += amount; yr_mint += amount; h += 50
        out.append((y + 1, yr_mint, minted))
    return out
# exact expected values with caps: Poisson thinning
import math
def capped_mean(rate, cap):     # expected number paid per period when hits ~ Poisson(rate) and at most cap paid
    return sum(min(k, cap) * math.exp(-rate) * rate**k / math.factorial(k) for k in range(0, 60))
mega_per_period = capped_mean(27000/27000, 3)     # 1 expected mega per 27,000 blocks
wild_per_period = capped_mean(2700/2700, 3)       # 1 expected wild per 2,700 blocks
print(f"megas paid per 27,000 blocks: {mega_per_period:.3f} (uncapped 1.000)")
print(f"wilds paid per 2,700 blocks: {wild_per_period:.3f} (uncapped 1.000)")
lucky_per_period = capped_mean(2700/200, 30)
print(f"lucky paid per 2,700 blocks: {lucky_per_period:.3f} (uncapped {2700/200:.3f})")
worst = 0.9 + 30*1.8/2700 + 3*1000/2700 + 3*9000/27000
print(f"worst case if every cap were hit every period: {worst:.3f} THC per block, room fills in {25_857_182/(worst*985_500):.1f} years")
def per_block(hv):
    base = 0.9 / 2**hv
    return base + base*2/200 + (1000/2**hv)*wild_per_period/2700 + (9000/2**hv)*mega_per_period/27000
minted = 0; yrs = 0
for y in range(1, 101):
    hv = ((y - 1) * BLOCKS_PER_YEAR) // HALVING
    minted += per_block(hv) * BLOCKS_PER_YEAR
    if y in (1, 5, 8, 10, 16, 20, 30, 40, 60, 100) or (minted >= ROOM and not yrs):
        print(f"year {y:3d}: minted {min(minted, ROOM):>14,.0f} of {ROOM:,.0f} room ({min(minted,ROOM)/ROOM:.1%}), total supply {274_142_817.77 + min(minted,ROOM):,.0f}")
    if minted >= ROOM and not yrs: yrs = y
print("cap reached in year", yrs or "never within 100 years")
print(f"average per block, first 8 years: {per_block(0):.4f} THC (old design without caps 1.613)")
