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
