"""How many confirmations should an exchange wait for? Nakamoto's catch up formula (Bitcoin whitepaper section 11),
applied to staking weight instead of hash power: an attacker with share q of all staking weight, z blocks behind.
HempCoin blocks are 32 seconds apart. No chain switch deeper than 2,000 blocks is ever accepted (checkpoint span)."""
import math, json
def p_catch(q, z):
    p = 1 - q; lam = z * q / p; s = 1.0
    for k in range(z + 1):
        poisson = math.exp(-lam)
        for i in range(1, k + 1): poisson *= lam / i
        s -= poisson * (1 - (q / p) ** (z - k))
    return max(s, 0.0)
rows = []
for q in (0.10, 0.20, 0.30, 0.40, 0.45):
    for target in (1e-3, 1e-6):
        z = next(z for z in range(0, 5000) if p_catch(q, z) < target)
        rows.append({'attacker_share': q, 'risk_below': target, 'confirmations': z, 'minutes': round(z * 32 / 60, 1)})
for r in rows: print(r)
json.dump(rows, open('results.json', 'w'), indent=1)
print('hard limit: 2000 blocks =', round(2000 * 32 / 3600, 1), 'hours')
