import socket, struct, hashlib, time
MAGIC = bytes([0xfd, 0xdd, 0xc6, 0xe1])
def msg(cmd, payload):
    h = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return MAGIC + cmd.encode().ljust(12, b'\0') + struct.pack('<I', len(payload)) + h + payload
def varint(n):
    if n < 0xfd: return bytes([n])
    if n <= 0xffff: return b'\xfd' + struct.pack('<H', n)
    return b'\xfe' + struct.pack('<I', n)
def version_payload():
    addr = struct.pack('<Q', 0) + b'\0'*10 + b'\xff\xff' + bytes([127,0,0,1]) + struct.pack('>H', 0)
    return struct.pack('<iQq', 70023, 0, int(time.time())) + addr + addr + struct.pack('<Q', 1) + varint(0) + struct.pack('<i', 0) + b'\x01'
def connect(port):
    s = socket.create_connection(('127.0.0.1', port))
    s.sendall(msg('version', version_payload()))
    time.sleep(1)
    s.sendall(msg('verack', b''))
    time.sleep(1)
    s.setblocking(False)
    try:
        while s.recv(1 << 20): pass
    except Exception: pass
    s.setblocking(True)
    return s
