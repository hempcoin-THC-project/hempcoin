#!/usr/bin/env python3
"""Make throwaway test wallet.dat files in the old Bitcoin family format:
plain keys, Komodo style encryption (sha512) and 2014 HempCoin style encryption (scrypt then sha512).
Writes expected results to expected.json so the browser test can compare."""
import os, json, hashlib, subprocess, base58, coincurve
from Crypto.Cipher import AES

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_wallets')
os.makedirs(OUT, exist_ok=True)

def cs(n): return bytes([n]) if n < 253 else b'\xfd' + n.to_bytes(2, 'little')
def vec(b): return cs(len(b)) + b
def sha256d(b): return hashlib.sha256(hashlib.sha256(b).digest()).digest()
def h160(b): return hashlib.new('ripemd160', hashlib.sha256(b).digest()).digest()
def pad(b): n = 16 - len(b) % 16; return b + bytes([n]) * n
def der(priv): return bytes.fromhex('308201130201010420') + priv + b'\xa0\x81\xa5' + b'\x00' * 165  # shape only, keys read after 02 01 01 04 20

def bytes_to_key(data, salt, rounds):
    d = hashlib.sha512(data + salt).digest()
    for _ in range(rounds - 1): d = hashlib.sha512(d).digest()
    return d[:32], d[32:48]

def scrypt_multi(pw, salt, rounds):
    h = hashlib.scrypt(pw, salt=salt, n=1024, r=1, p=1, dklen=32); t = h
    for _ in range(1, rounds): h = hashlib.scrypt(pw, salt=t, n=1024, r=1, p=1, dklen=32); t = h
    return h

def make(name, n_keys, password=None, method=0, rounds=25000):
    keys = []
    for i in range(n_keys):
        sk = coincurve.PrivateKey(hashlib.sha256(f'{name} key {i}'.encode()).digest())
        comp = i % 3 != 2  # every third key uncompressed, like very old wallets
        keys.append((sk.secret, sk.public_key.format(compressed=comp), comp))
    recs = [(vec(b'version'), (10500).to_bytes(4, 'little')), (vec(b'name') + vec(b'RTest'), vec(b'label'))]
    if password is None:
        for priv, pub, comp in keys: recs.append((vec(b'key') + vec(pub), vec(der(priv)) + sha256d(pub + der(priv))))
    else:
        master = hashlib.sha256(name.encode() + b'master').digest(); salt = hashlib.sha256(name.encode()).digest()[:8]
        data = password.encode() if method == 0 else scrypt_multi(password.encode(), salt, rounds)
        k, iv = bytes_to_key(data, salt, rounds)
        crypted = AES.new(k, AES.MODE_CBC, iv).encrypt(pad(master))
        recs.append((vec(b'mkey') + (1).to_bytes(4, 'little'), vec(crypted) + vec(salt) + method.to_bytes(4, 'little') + rounds.to_bytes(4, 'little') + vec(b'')))
        for priv, pub, comp in keys:
            enc = AES.new(master, AES.MODE_CBC, sha256d(pub)[:16]).encrypt(pad(priv))
            recs.append((vec(b'ckey') + vec(pub), vec(enc)))
    dump = 'VERSION=3\nformat=bytevalue\ndatabase=main\ntype=btree\nHEADER=END\n' + ''.join(f' {k.hex()}\n {v.hex()}\n' for k, v in sorted(recs)) + 'DATA=END\n'
    path = os.path.join(OUT, name + '.dat')
    if os.path.exists(path): os.remove(path)
    subprocess.run(['db_load', '-f', '/dev/stdin', path], input=dump.encode(), check=True)
    exp = []
    for priv, pub, comp in keys:
        hh = h160(pub)
        exp.append({'old': base58.b58encode_check(bytes([60]) + hh).decode(), 'new': base58.b58encode_check(bytes([65]) + hh).decode(),
                    'wif': base58.b58encode_check(bytes([193]) + priv + (b'\x01' if comp else b'')).decode()})
    return {'file': path, 'password': password, 'method': method, 'rounds': rounds, 'keys': exp}

cases = {
    'plain': make('plain_wallet', 12),
    'komodo_encrypted': make('komodo_encrypted_wallet', 300, password='test pass 123', method=0, rounds=50000),
    'hempcoin2014_encrypted': make('hempcoin2014_encrypted_wallet', 10, password='old2014pass!', method=1, rounds=10000),
    'big': make('big_wallet', 3000, password='big wallet pass', method=0, rounds=50000),   # a long used wallet: speed check
}
json.dump(cases, open(os.path.join(OUT, 'expected.json'), 'w'), indent=1)
for k, v in cases.items(): print(k, len(v['keys']), 'keys', os.path.getsize(v['file']), 'bytes')
