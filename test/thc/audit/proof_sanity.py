"""Sanity check: the same Z3 proof must FAIL when the clamp is removed or the mega bonus is made huge."""
import cap_proof as c
from z3 import *
h = BitVec('height', 32); k = BitVec('kind', 64); m = BitVec('minted', 64)
M = BitVecVal(c.MAX, 64); S = BitVecVal(c.SNAP, 64)
sub, hv = c.subsidy_z3(h, k)
pre = And(h >= 0, ULE(k, 3), m >= 0, m <= M - S)
s = Solver(); s.add(pre, m + sub > M - S)
print('without the clamp the cap can be broken:', 'YES (proof correctly fails)' if s.check() == sat else 'NO (proof is not testing anything!)')
c.MEGA_B = 2**63 - 10
sub2, _ = c.subsidy_z3(h, k)
s = Solver(); s.add(pre, sub2 < 0)
print('with a huge mega bonus, an overflow is found:', 'YES (proof correctly fails)' if s.check() == sat else 'NO')
