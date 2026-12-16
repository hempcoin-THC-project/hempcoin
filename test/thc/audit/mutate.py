#!/usr/bin/env python3
"""Planted bug (mutation) testing of HempCoin consensus rules.

For each mutant: change one rule in the source, build qtumd, keep the binary, restore the source. Then run the
test that should catch that bug against the broken node. A mutant is KILLED when the test fails (good: the tests
notice the bug) and SURVIVED when the tests still pass (a gap in the tests).
"""
import os, shutil, subprocess, sys, time, json

WORK = '/home/claude/work/hempcoin'
OUT = '/home/claude/audit/mutation'
TESTS = '/home/claude/hempcoin/test/thc'

MUTANTS = [
    ('M1_caps_off_by_one', 'src/validation.cpp', [('used >= p.nThcMegaCap', 'used > p.nThcMegaCap'),
                                                 ('used >= p.nThcWildCap', 'used > p.nThcWildCap'),
                                                 ('used >= p.nThcLuckyCap', 'used > p.nThcLuckyCap')],
     'test_jackpot_draw.py', 'jackpot caps let one extra jackpot through per period'),
    ('M2_draw_wrong_word', 'src/validation.cpp', [('h.GetUint64(0) % (uint64_t)p.nThcMegaOdds', 'h.GetUint64(3) % (uint64_t)p.nThcMegaOdds')],
     'test_jackpot_draw.py', 'mega draw reads the wrong part of the seed'),
    ('M3_quantum_sig_ignored', 'src/script/interpreter.cpp', [('if (!checker.CheckQuantumSignature(stack[0], stack[1], script_code)) {', 'if (false && !checker.CheckQuantumSignature(stack[0], stack[1], script_code)) {')],
     'test_quantum_vault.py', 'vault spends accepted without a valid post quantum signature'),
    ('M4_no_rewrite_limit', 'src/node/blockstorage.cpp', [('    if(nHeight && nHeight <= pindexSync->nHeight)\n        return false;', '    if(false && nHeight && nHeight <= pindexSync->nHeight)\n        return false;')],
     'test_long_range.py', 'deep chain rewrites accepted (no 2,000 block limit)'),
    ('M5_cap_clamp_removed', 'src/validation.cpp', [('if (subsidy > room) subsidy = std::max<CAmount>(0, room);', '(void)room;')],
     'test_rescue_cap.py', 'rewards keep paying past the 300M cap'),
    ('M6_stake_overpay_allowed', 'src/validation.cpp', [('if (nActualStakeReward > blockReward)', 'if (nActualStakeReward > blockReward + COIN)')],
     'test_vault_staking.py', 'a staker may pay itself 1 THC more than the reward'),
    ('M7_cold_rule_weakened', 'src/script/interpreter.cpp', [('if (amount < 0 || txTo->vout[1].nValue < amount) return false;', 'if (amount < 0) return false;')],
     'test_script_cold_canary.py', 'cold stake key may take coins out of a cold vault'),
]


def build_all():
    for name, path, edits, _, _ in MUTANTS:
        binpath = f'{OUT}/qtumd_{name}'
        if os.path.exists(binpath): continue
        src = f'{WORK}/{path}'; backup = src + '.orig_audit'
        shutil.copy(src, backup)
        try:
            s = open(src).read()
            for old, new in edits:
                assert s.count(old) == 1, f'{name}: pattern not unique/found: {old[:60]}'
                s = s.replace(old, new)
            open(src, 'w').write(s)
            r = subprocess.run(['cmake', '--build', 'build', '-j1', '--target', 'qtumd'], cwd=WORK, capture_output=True, text=True)
            if r.returncode != 0:
                print(name, 'BUILD FAILED', r.stdout[-800:], r.stderr[-800:], flush=True); continue
            shutil.copy(f'{WORK}/build/bin/qtumd', binpath)
            print(name, 'built', flush=True)
        finally:
            shutil.copy(backup, src); os.remove(backup)
            os.utime(src, None)
    # rebuild the clean node so build/bin/qtumd is the real code again
    subprocess.run(['cmake', '--build', 'build', '-j1', '--target', 'qtumd'], cwd=WORK, capture_output=True)
    print('clean node rebuilt', flush=True)


def run_tests():
    results = []
    # Suites with their own fixed ports must wait until the true build 17 rerun has finished.
    while 'TRUE17DONE' not in open('/home/claude/audit/regression/true17/summary.txt').read() if os.path.exists('/home/claude/audit/regression/true17/summary.txt') else True:
        time.sleep(30)
    for name, path, edits, test, what in MUTANTS:
        binpath = f'{OUT}/qtumd_{name}'
        if not os.path.exists(binpath):
            results.append({'mutant': name, 'bug': what, 'result': 'NOT BUILT'}); continue
        env = dict(os.environ, HEMPCOIND=binpath, THC_ROOT=f'/tmp/thcMUT_{name}', THC_PORT_BASE='19500')
        log = f'{OUT}/{name}.log'
        with open(log, 'w') as f:
            r = subprocess.run(['timeout', '3600', 'python3', '-u', test], cwd=TESTS, env=env, stdout=f, stderr=subprocess.STDOUT)
        txt = open(log).read()
        fails = txt.count('FAIL'); passes = txt.count('PASS')
        killed = fails > 0 or r.returncode != 0
        results.append({'mutant': name, 'bug': what, 'test': test, 'result': 'KILLED' if killed else 'SURVIVED',
                        'fails': fails, 'passes': passes, 'exit': r.returncode})
        print(results[-1], flush=True)
        json.dump(results, open(f'{OUT}/results.json', 'w'), indent=1)
    print('MUTATIONDONE', flush=True)


if __name__ == '__main__':
    build_all()
    run_tests()
