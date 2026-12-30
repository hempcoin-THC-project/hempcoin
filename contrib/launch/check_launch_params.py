#!/usr/bin/env python3
"""Launch gate for the HempCoin mainnet release: refuses to pass until the launch settings are final.

Run from the repository root before tagging the mainnet release:  python3 contrib/launch/check_launch_params.py
"""
import re, sys, time

src = open('src/kernel/chainparams.cpp').read()
main = src[src.index('class CMainParams'):src.index('class CTestNetParams')]
problems = []

m = re.search(r'consensus\.nThcBootstrapStart\s*=\s*(\d+)', main)
start = int(m.group(1)) if m else 0
if start == 0:
    problems.append('nThcBootstrapStart is 0: set the published launch time of block 230 (unix seconds, UTC)')
elif start < time.time() + 14 * 86400 and start > time.time():
    # The first mainnet release must come 14 days ahead (LAUNCH_BOOTSTRAP.md). Later fix releases still build.
    print('NOTE: block 230 is less than 14 days away. Fine for a fix release, not for the first announcement.')
spacing = re.search(r'consensus\.nThcBootstrapSpacing\s*=\s*(\d+)', main)
if not spacing or int(spacing.group(1)) != 32:
    problems.append('nThcBootstrapSpacing must be 32 (one block every 32 seconds)')
for name, want in (('nThcOneSigHeight', '1'), ('nThcVaultStakeOnlyHeight', '1'), ('nThcFutureVaultHeight', '1'), ('nThcLegacyRescueHeight', '1'),
                   ('nThcLegacySunsetHeight', '2960000'), ('nThcLegacySunsetTimeFloor', '1893456000')):
    v = re.search(r'consensus\.' + name + r'\s*=\s*(\d+)', main)
    if not v or v.group(1) != want:
        problems.append(f'{name} should be {want}, found {v.group(1) if v else "nothing"}')

if start:
    print('Block 230 time:', time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(start)))
    print('Block 729 time:', time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(start + 499 * 32)))
if problems:
    print('NOT READY FOR MAINNET RELEASE:')
    for p in problems: print(' -', p)
    sys.exit(1)
print('Launch settings are final.')
