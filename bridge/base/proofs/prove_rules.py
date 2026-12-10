"""Formal proof of the HempCoinBase rules with the Z3 solver.

Each public function of contracts/HempCoinBase.sol is written below as a state change, line for line with the
Solidity. For every function the solver is asked: starting from ANY state where the rules hold, with ANY caller,
ANY arguments and ANY amount of time passing, can this one call end in a state where a rule is broken?
"unsat" means no such case exists at all: the rule is proven by induction for every possible sequence of calls.
Numbers are unbounded integers limited to the uint256 range; a call that would overflow reverts in Solidity 0.8
and so is modelled as not happening.

Run:  python3 proofs/prove_rules.py          (add --broken to see the solver catch a planted bug)
"""
import sys
from z3 import Int, Ints, If, And, Or, Not, Implies, Solver, unsat, sat

U = 2**256
DAY, DELAY, MIN, MAX = 86400, 2 * 86400, 10**8, 300_000_000 * 10**8
BROKEN = "--broken" in sys.argv

FIELDS = ["supply", "cap", "limit", "last", "now", "plimit", "plimitAt", "bridge", "attester", "pbridge", "pattester", "pkeysAt"]
def state(tag):
    return {f: Int(f"{f}_{tag}") for f in FIELDS}
G = Int("guardian")  # immutable

def u(x): return And(x >= 0, x < U)
def well_formed(s): return And(*[u(v) for v in s.values()], u(G))

def available(s):
    refill = (s["limit"] * (s["now"] - s["last"])) / DAY
    avail = s["cap"] + refill
    return If(avail > s["limit"], s["limit"], avail)

def keys_ok(b, a): return And(G != 0, b != 0, a != 0, b != a, b != G, a != G)

def rules(s):
    return And(
        s["supply"] <= MAX,                                   # never above the 300M cap
        s["cap"] <= s["limit"],                               # stored capacity never above the daily limit
        available(s) <= s["limit"],                           # what can be minted never above the daily limit
        s["last"] <= s["now"],                                # time only moves forward
        keys_ok(s["bridge"], s["attester"]),                  # bridge, attester and guardian always separate and set
        Implies(s["pkeysAt"] != 0, keys_ok(s["pbridge"], s["pattester"])),  # a pending key change is valid too
    )

def same(s, t, *keep):
    return And(*[t[f] == s[f] for f in FIELDS if f not in keep])

def settle(s, t):  # _settleCapacity: capacity = availableToMint(); lastRefill = now
    return And(t["cap"] == available(s), t["last"] == s["now"])

def transitions(s, t, caller, a1, a2, x):
    T = {}
    # time passes (any amount, also zero), nothing else changes
    T["time"] = And(t["now"] >= s["now"], same(s, t, "now"))
    # approveMint: attester only, amount <= available, supply + amount <= MAX
    avail = available(s)
    newcap = avail if BROKEN else avail - x      # --broken: forget to subtract what was minted
    T["approveMint"] = And(caller == s["attester"], x >= 0, x <= avail, s["supply"] + x <= MAX,
                           t["supply"] == s["supply"] + x, t["cap"] == newcap, t["last"] == s["now"],
                           same(s, t, "supply", "cap", "last"))
    # requestMint and transfers never touch supply or limits
    T["requestMint_or_transfer"] = same(s, t)
    # redeem: burns, at least MIN, at most the daily limit
    T["redeem"] = And(x >= MIN, x <= s["limit"], x <= s["supply"], t["supply"] == s["supply"] - x, same(s, t, "supply"))
    # setDailyMintLimit(x): lowering (or equal) is instant and clamps capacity; raising only schedules
    lower = And(x <= s["limit"], t["limit"] == x,
                t["cap"] == If(available(s) > x, x, available(s)), t["last"] == s["now"], t["plimitAt"] == 0,
                same(s, t, "limit", "cap", "last", "plimitAt"))
    raise_ = And(x > s["limit"], s["now"] + DELAY < U, t["plimit"] == x, t["plimitAt"] == s["now"] + DELAY,
                 same(s, t, "plimit", "plimitAt"))
    T["setDailyMintLimit"] = And(caller == G, Or(lower, raise_))
    # executeLimit: after the wait; settles with the old limit first
    T["executeLimit"] = And(caller == G, s["plimitAt"] != 0, s["now"] >= s["plimitAt"], settle(s, t),
                            t["limit"] == s["plimit"], t["plimitAt"] == 0, same(s, t, "cap", "last", "limit", "plimitAt"))
    # proposeKeys(a1, a2): must pass _checkKeys
    T["proposeKeys"] = And(caller == G, keys_ok(a1, a2), s["now"] + DELAY < U, t["pbridge"] == a1, t["pattester"] == a2,
                           t["pkeysAt"] == s["now"] + DELAY, same(s, t, "pbridge", "pattester", "pkeysAt"))
    # executeKeys: after the wait
    T["executeKeys"] = And(caller == G, s["pkeysAt"] != 0, s["now"] >= s["pkeysAt"], t["bridge"] == s["pbridge"],
                           t["attester"] == s["pattester"], t["pbridge"] == 0, t["pattester"] == 0, t["pkeysAt"] == 0,
                           same(s, t, "bridge", "attester", "pbridge", "pattester", "pkeysAt"))
    # cancelProposals
    T["cancelProposals"] = And(caller == G, t["pbridge"] == 0, t["pattester"] == 0, t["pkeysAt"] == 0, t["plimitAt"] == 0,
                               same(s, t, "pbridge", "pattester", "pkeysAt", "plimitAt"))
    # pause and unpause change no supply, key or limit state
    T["pause_unpause"] = same(s, t)
    return T

def main():
    s, t = state("before"), state("after")
    caller, a1, a2, x = Ints("caller a1 a2 x")
    ok = True
    # The constructor establishes the rules.
    sv = Solver()
    sv.add(well_formed(s), keys_ok(s["bridge"], s["attester"]), s["supply"] == 0, s["cap"] == s["limit"], s["last"] == s["now"],
           s["pkeysAt"] == 0, s["plimitAt"] == 0, Not(rules(s)))
    r = sv.check(); print(f"{'PROVEN' if r == unsat else 'BROKEN'}  constructor starts in a state where every rule holds"); ok &= r == unsat
    for name, T in transitions(s, t, caller, a1, a2, x).items():
        sv = Solver()
        sv.set("timeout", 600000)
        # a pending limit is always a raise: true at start (none pending) and kept by every function, so assumed here
        sv.add(well_formed(s), well_formed(t), rules(s), Implies(s["plimitAt"] != 0, s["plimit"] > s["limit"]), u(caller), u(a1), u(a2), u(x), T)
        sv.add(Not(And(rules(t), Implies(t["plimitAt"] != 0, t["plimit"] > t["limit"]))))
        r = sv.check()
        ok &= r == unsat
        print(f"{'PROVEN' if r == unsat else 'BROKEN' if r == sat else 'UNKNOWN'}  {name}: no call breaks any rule")
        if r == sat:
            m = sv.model()
            print("   counterexample:", {k: m.eval(v) for k, v in {**{f + '_before': s[f] for f in FIELDS}, 'x': x}.items() if k in ('cap_before', 'limit_before', 'supply_before', 'x')})
    # The mint rate: minting uses up exactly what it mints, waiting adds at most the daily rate, and no other call
    # ever adds to what can be minted. Together: over any stretch of time, at most one day's limit per day.
    T = transitions(s, t, caller, a1, a2, x)
    rate = {
        "approveMint": available(t) == available(s) - x,
        "time": available(t) <= available(s) + (s["limit"] * (t["now"] - s["now"])) / DAY + 1,
    }
    for name in T:
        post = rate.get(name, available(t) <= available(s))
        sv = Solver(); sv.set("timeout", 600000)
        sv.add(well_formed(s), well_formed(t), rules(s), Implies(s["plimitAt"] != 0, s["plimit"] > s["limit"]), u(caller), u(a1), u(a2), u(x), T[name], Not(post))
        r = sv.check(); ok &= r == unsat
        print(f"{'PROVEN' if r == unsat else 'BROKEN' if r == sat else 'UNKNOWN'}  mint rate kept by {name}")
    print("\nALL RULES PROVEN for every possible sequence of calls" if ok else "\nA RULE CAN BE BROKEN")
    sys.exit(0 if ok else 1)

main()
