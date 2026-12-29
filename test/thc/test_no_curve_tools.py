#!/usr/bin/env python3
"""THC contract rule (Dec 29, 2026): contracts that guard value on the HempCoin chain identify people by vault only.

They must never rely on the elliptic curve tools inherited from Ethereum, which a quantum computer could break:
ecrecover (precompile 0x01), the alt_bn128 add, multiply and pairing precompiles (0x06, 0x07, 0x08), KZG point
evaluation (0x0a), or signature libraries built on them (OpenZeppelin ECDSA, SignatureChecker, EIP712 permits).

This test reads every Solidity file of a HempCoin chain contract in the repository and fails if one of these shows
up. A control check first proves the scanner catches each pattern. Contracts that run on Base (bridge/base) are
outside the rule: they use Base's normal keys, which the bridge page discloses. They are scanned for information only.
No node is needed."""
import os
import re
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
THC_CHAIN_DIRS = ['contracts', 'tools']        # contracts that run on the HempCoin chain
BASE_DIRS = ['bridge/base/contracts']          # contracts that run on Base (outside the rule)
SKIP_PARTS = {'node_modules', 'lib', 'out', 'cache', 'artifacts'}

FORBIDDEN = [
    ('ecrecover', re.compile(r'\becrecover\s*\(')),
    ('OpenZeppelin ECDSA library', re.compile(r'\bECDSA\s*\.|import[^;]*ECDSA')),
    ('SignatureChecker', re.compile(r'\bSignatureChecker\b')),
    ('EIP712 or permit signatures', re.compile(r'\bEIP712\b|\bpermit\s*\(')),
    ('precompile address 0x01 to 0x08 or 0x0a', re.compile(r'address\s*\(\s*(0x0*(?:[1-8]|a)|[1-8]|10)\s*\)', re.I)),
    ('call to a curve precompile in assembly', re.compile(r'(?:static)?call\s*\([^,]*,\s*(0x0*(?:[1-8]|a)|[1-8]|10)\s*,', re.I)),
    ('alt_bn128, pairing or BLS', re.compile(r'alt_?bn128|\bbn256\b|\bpairing\s*\(|\bBLS\b', re.I)),
]

RESULTS = []


def log(msg):
    print(time.strftime('%H:%M:%S') + ' ' + msg, flush=True)


def check(name, ok, detail=''):
    RESULTS.append((name, ok))
    log(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''))


def strip_comments(src):
    src = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), src, flags=re.S)
    return re.sub(r'//[^\n]*', '', src)


def scan_text(src):
    """Returns (pattern name, line number) for each forbidden use outside comments."""
    hits = []
    for i, line in enumerate(strip_comments(src).split('\n'), 1):
        for name, rx in FORBIDDEN:
            if rx.search(line):
                hits.append((name, i))
    return hits


def sol_files(dirs):
    out = []
    for d in dirs:
        base = os.path.join(ROOT, d)
        for dirpath, dirnames, files in os.walk(base):
            dirnames[:] = [x for x in dirnames if x not in SKIP_PARTS]
            out += [os.path.join(dirpath, f) for f in files if f.endswith('.sol')]
    return sorted(out)


def main():
    # C1: control. Each pattern is caught in a sample, and comments do not count.
    samples = {
        'ecrecover': 'address s = ecrecover(h, v, r, s2);',
        'OpenZeppelin ECDSA library': 'address s = ECDSA.recover(h, sig);',
        'SignatureChecker': 'bool ok = SignatureChecker.isValidSignatureNow(a, h, sig);',
        'EIP712 or permit signatures': 'contract T is ERC20, EIP712 {',
        'precompile address 0x01 to 0x08 or 0x0a': 'address p = address(0x08);',
        'call to a curve precompile in assembly': 'let ok := staticcall(gas(), 0x07, p, 96, o, 64)',
        'alt_bn128, pairing or BLS': 'bool ok = pairing(a, b);',
    }
    missed = [n for n, s in samples.items() if n not in {h[0] for h in scan_text(s)}]
    comment_only = scan_text('// ecrecover(h, v, r, s) is not post quantum\n/* address(0x01) */\nuint x = 1;')
    check('C1 control: the scanner catches every forbidden pattern and ignores comments',
          not missed and not comment_only, f'missed {missed} comment hits {comment_only}')

    # R1: every HempCoin chain contract is clean.
    files = sol_files(THC_CHAIN_DIRS)
    bad = []
    for f in files:
        for name, line in scan_text(open(f, encoding='utf-8').read()):
            bad.append(f'{os.path.relpath(f, ROOT)}:{line} {name}')
    check('R1 HempCoin chain contracts use no elliptic curve signature or pairing tools (vault identity only)',
          files and not bad, f'{len(files)} files: ' + (', '.join(bad) if bad else ', '.join(os.path.relpath(x, ROOT) for x in files)))

    # R2: the names contract still identifies people by msg.sender (the vault), so R1 is not passing on an empty file.
    names = os.path.join(ROOT, 'contracts', 'names', 'THCNames.sol')
    src = strip_comments(open(names, encoding='utf-8').read())
    check('R2 the names contract identifies owners by msg.sender (the calling vault)', 'msg.sender' in src and len(src) > 2000)

    # I1: information only. Base side contracts (outside the rule).
    base = sol_files(BASE_DIRS)
    binfo = [f'{os.path.relpath(f, ROOT)}:{l} {n}' for f in base for n, l in scan_text(open(f, encoding='utf-8').read())]
    log(f'INFO Base side contracts ({len(base)} files, outside the rule): ' + (', '.join(binfo) if binfo else 'no curve tools used either'))

    bad_results = [r for r in RESULTS if not r[1]]
    log(f'{len(RESULTS) - len(bad_results)} passed, {len(bad_results)} failed')
    return 1 if bad_results else 0


if __name__ == '__main__':
    sys.exit(main())
