# Stand-in for the base58 package (b58encode_check / b58encode only).
import hashlib
A = b'123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def b58encode(b):
    n = int.from_bytes(b, 'big'); s = b''
    while n: n, r = divmod(n, 58); s = A[r:r+1] + s
    pad = len(b) - len(b.lstrip(b'\0'))
    return A[0:1] * pad + s
def b58encode_check(b):
    return b58encode(b + hashlib.sha256(hashlib.sha256(b).digest()).digest()[:4])

def b58decode_check(s):
    import hashlib
    A = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
    if isinstance(s, bytes): s = s.decode()
    n = 0
    for c in s: n = n * 58 + A.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, 'big')
    raw = b'\0' * (len(s) - len(s.lstrip('1'))) + raw
    body, chk = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] != chk: raise ValueError('bad checksum')
    return body
