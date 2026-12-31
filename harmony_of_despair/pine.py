"""Minimal PINE client for RPCS3 (standard library only). Guest addresses, big-endian PS3 values."""
import re
import socket
import struct

HOST = "127.0.0.1"
DEFAULT_PORT = 28012
OP_READ8, OP_READ32, OP_WRITE8, OP_WRITE32 = 0, 2, 4, 6
BATCH = 512


class PineError(Exception):
    pass


class Pine:
    def __init__(self, port=DEFAULT_PORT, timeout=5.0):
        try:
            self.sock = socket.create_connection((HOST, port), timeout=timeout)
        except OSError as e:
            raise PineError(f"Can't connect to RPCS3 on port {port}: {e}")

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise PineError("Connection closed by RPCS3")
            buf += chunk
        return buf

    def _transact(self, payload):
        try:
            self.sock.sendall(struct.pack("<I", len(payload) + 4) + payload)
            size = struct.unpack("<I", self._recv_exact(4))[0]
            if size < 5:
                raise PineError("Malformed reply")
            body = self._recv_exact(size - 4)
        except socket.timeout:
            raise PineError("RPCS3 did not answer (is another tool connected to it?)")
        except OSError as e:
            raise PineError(str(e))
        if body[0] != 0:
            raise PineError("RPCS3 refused the request (unmapped address or no game loaded)")
        return body[1:]

    def read8(self, addr):
        return self._transact(struct.pack("<BI", OP_READ8, addr))[0]

    def read32(self, addr):
        return int.from_bytes(self._transact(struct.pack("<BI", OP_READ32, addr))[:4], "little")

    def write8(self, addr, val):
        self._transact(struct.pack("<BIB", OP_WRITE8, addr, val & 0xFF))

    def write32(self, addr, val):
        self._transact(struct.pack("<BI", OP_WRITE32, addr) + (val & 0xFFFFFFFF).to_bytes(4, "little"))

    def read32_many(self, addrs):
        """Values of many 32-bit words (4-aligned addresses) in as few round trips as possible."""
        out = []
        for off in range(0, len(addrs), 1024):
            part = addrs[off:off + 1024]
            payload = b"".join(struct.pack("<BI", OP_READ32, a) for a in part)
            data = self._transact(payload)
            if len(data) != len(part) * 4:
                raise PineError("Batch reply size mismatch")
            out += [int.from_bytes(data[i * 4:i * 4 + 4], "little") for i in range(len(part))]
        return out

    def write8_many(self, pairs):
        """pairs = [(addr, value)]. One round trip per 1000 bytes; falls back to single writes if the batch is refused."""
        for off in range(0, len(pairs), 1000):
            part = pairs[off:off + 1000]
            try:
                self._transact(b"".join(struct.pack("<BIB", OP_WRITE8, a, v & 0xFF) for a, v in part))
            except PineError:
                for a, v in part:
                    self.write8(a, v)

    def write32_many(self, pairs):
        """pairs = [(addr, value)], 4-aligned addresses; values are stored the way write32 stores them."""
        for off in range(0, len(pairs), 1000):
            part = pairs[off:off + 1000]
            try:
                self._transact(b"".join(struct.pack("<BI", OP_WRITE32, a) + (v & 0xFFFFFFFF).to_bytes(4, "little") for a, v in part))
            except PineError:
                for a, v in part:
                    self.write32(a, v)

    def read_bytes_fast(self, addr, n):
        """Bulk read (guest byte order). addr and n must be multiples of 4."""
        if addr % 4 or n % 4:
            raise PineError("unaligned bulk read")
        words = n // 4
        out = bytearray()
        for off in range(0, words, 1024):
            cnt = min(1024, words - off)
            payload = b"".join(struct.pack("<BI", OP_READ32, addr + (off + i) * 4) for i in range(cnt))
            data = self._transact(payload)
            if len(data) != cnt * 4:
                raise PineError("Batch reply size mismatch")
            for i in range(cnt):
                out += data[i * 4:i * 4 + 4][::-1]
        return bytes(out)


def f32(v: int) -> float:
    return struct.unpack(">f", (v & 0xFFFFFFFF).to_bytes(4, "big"))[0]


def scan_range(p, lo, hi, vt, chunk=0x10000):
    """Addresses in [lo, hi) holding the 4-byte value vt (4-aligned). Unreadable pieces are skipped."""
    pat = struct.pack(">I", vt)
    found = []
    for base in range(lo & ~3, hi, chunk):
        n = min(chunk, hi - base)
        try:
            data = p.read_bytes_fast(base, n)
        except PineError:
            continue
        i = 0
        while True:
            i = data.find(pat, i)
            if i < 0:
                break
            if i % 4 == 0:
                found.append(base + i)
            i += 1
    return sorted(found)


def scan_pages(p, pages, vt):
    """Scan 1 MB pages, then widen to neighbouring pages of anything found."""
    scanned, found, queue = set(), set(), list(pages)
    while queue:
        pg = queue.pop(0)
        if pg in scanned or not 0x20000000 <= pg < 0x40000000:
            continue
        scanned.add(pg)
        hits = scan_range(p, pg, pg + 0x100000, vt)
        if hits:
            found.update(hits)
            for h in hits:
                base = h & ~0xFFFFF
                for d in (-0x200000, -0x100000, 0x100000, 0x200000):
                    if base + d not in scanned:
                        queue.append(base + d)
    return sorted(found)


SPEED_OFFSET = 0x184
# The speed object (one per playable character) starts with a pointer 02Axxxxx, has 100.0 at +0x08 and +0x14 and 90.0
# at +0x13C; the float at +0x184 is the total movement bonus of the equipped gear in percent (Winged Boots = 50.0).
_SPEED_RE = re.compile(rb"(?=\x02[\xa0-\xaf])", re.S)


def speed_object_ok(data: bytes, i: int) -> bool:
    """The three fixed values of the speed object (100.0 at +8 and +0x14, 90.0 at +0x13C); some gear, such as the Sonic Boots,
    changes one of them, so two of the three are enough (the 02Axxxxx pointer at +0 is checked by the caller)."""
    n = (data[i + 8:i + 12] == b"\x42\xc8\x00\x00") + (data[i + 0x14:i + 0x18] == b"\x42\xc8\x00\x00") \
        + (data[i + 0x13C:i + 0x140] == b"\x42\xb4\x00\x00")
    return n >= 2


def scan_speed_objects(p, lo, hi, chunk=0x10000):
    """Addresses of speed objects in [lo, hi)."""
    found = []
    for base in range(lo & ~3, hi, chunk):
        span = min(chunk, hi - base)
        n = (span + 0x200) & ~3
        try:
            data = p.read_bytes_fast(base, n)
        except PineError:
            continue
        for m in _SPEED_RE.finditer(data):
            i = m.start()
            if i % 4 == 0 and i < span and i + 0x140 <= len(data) and speed_object_ok(data, i):
                found.append(base + i)
    return sorted(found)


_PLAYER_RE = re.compile(rb"(?=\x02[\x90-\xcf])", re.S)


def scan_player_objects(p, lo, hi, chunk=0x10000):
    """Addresses of player objects standing on the ground in [lo, hi): they start with a pointer into a character module
    (02[90-CF]xxxxx), have 1 at +0x3F and +0x43 (on the ground) and 0 at +0x137 and +0x256 (no air jump used)."""
    found = []
    for base in range(lo & ~3, hi, chunk):
        span = min(chunk, hi - base)
        n = (span + 0x300) & ~3
        try:
            data = p.read_bytes_fast(base, n)
        except PineError:
            continue
        for m in _PLAYER_RE.finditer(data):
            i = m.start()
            if i % 4 == 0 and i < span and i + 0x260 <= len(data) and data[i + 0x3F] == 1 and data[i + 0x43] == 1 \
                    and data[i + 0x137] == 0 and data[i + 0x256] == 0:
                found.append(base + i)
    return sorted(found)


def scan_hp_objects(p, lo, hi, chunk=0x10000):
    """Addresses of the player's HP object in [lo, hi): a word pointing into a character module, then current HP, MP, zero,
    max HP and max MP as floats (0 < HP <= max HP <= 99999, 0 <= MP <= max MP <= 99999)."""
    found = []
    for base in range(lo & ~3, hi, chunk):
        span = min(chunk, hi - base)
        n = (span + 0x18) & ~3
        try:
            data = p.read_bytes_fast(base, n)
        except PineError:
            continue
        for m in _PLAYER_RE.finditer(data):
            i = m.start()
            if i % 4 or i >= span or i + 0x18 > len(data):
                continue
            _vt, hp, mp, zero, mx, mmx = struct.unpack_from(">IffIff", data, i)
            if zero == 0 and 0 < hp <= mx <= 99999 and 0 <= mp <= mmx <= 99999 and mx == int(mx):
                found.append(base + i)
    return sorted(found)


def hp_object_ok(p, addr):
    """True while the object at addr still looks like the HP object."""
    try:
        data = p.read_bytes_fast(addr, 0x18)
    except PineError:
        return False
    vt, hp, mp, zero, mx, mmx = struct.unpack(">IffIff", data)
    return (vt >> 24) == 0x02 and zero == 0 and 0 <= hp <= mx <= 99999 and 0 <= mp <= mmx <= 99999 and mx >= 1
