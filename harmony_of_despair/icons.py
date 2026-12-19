"""Swaps the item icons in the game's own data tables to the Archipelago logo (or a blank cell) while a chest popup is showing.

The game reads each item's icon index from its data table in memory (weaponset.dat, guardset.dat, useset.dat,
subweaponset.dat, plus small extra tables for the DLC items). Writing one icon cell index into every record makes
every item draw the same cell of the icon sheet, so the Archipelago logo painted into that cell shows for whatever
item the chest hands out. The real values are put back when the popup is gone."""
import struct
import time

from .pine import PineError

MANAGER_PTR = 0xB7275C                    # static pointer to the game's data manager
HEADER = 20                               # file header before the first record
SCAN_LO, SCAN_HI = 0x30000000, 0x36000000
CHUNK = 0x10000

# kind: (manager slot, file type, record size, icon field offset in the record, AP logo cell)
KINDS = {
    "weapon": (0x15C, b"WEPN", 150, 0x2C, 150),
    "armor": (0x158, b"GURD", 78, 0x40, 300),
    "item": (0x168, b"USEI", 58, 0x30, 100),
    "sub": (0x160, b"SWPN", 70, 0x16, 100),
}


class IconSwap:
    def __init__(self, log=print):
        self.log = log
        self.tables = []          # dicts: kind, buf, first, count, stride, off, cell, orig (list), head
        self.scan = None          # background heap search for the extra (DLC) tables
        self.scanned = False
        self.applied = False
        self.fail = 0
        self.announced = False    # "Locating item tables..." shown
        self.loaded_shown = False  # "Item tables loaded" shown
        self.scan_stage = None    # chapter during which the last search for the extra tables started

    # ---- finding the tables -------------------------------------------------------------------------
    def _main_tables(self, p):
        mgr = p.read32(MANAGER_PTR)
        if not mgr:
            return []
        found = []
        for kind, (slot, magic, stride, off, cell) in KINDS.items():
            obj = p.read32(mgr + slot)
            desc = p.read32(obj + 4) if obj else 0
            buf = p.read32(desc + 0x10) if desc else 0
            if not buf or buf % 4:
                return []
            head = p.read_bytes_fast(buf, 16)
            if head[:4] != magic:
                return []
            count = struct.unpack(">I", head[8:12])[0]
            first = struct.unpack(">I", head[12:16])[0]
            if not 0 < count <= 2000:
                return []
            found.append({"kind": kind, "buf": buf, "first": first, "count": count, "stride": stride, "off": off,
                          "cell": cell, "head": head[:8], "orig": None})
        return found

    def _read_icons(self, p, t):
        addrs = [t["buf"] + HEADER + i * t["stride"] + t["off"] for i in range(t["count"])]
        words = p.read32_many([a & ~3 for a in addrs])
        return [(w >> 16) & 0xFFFF if a % 4 == 0 else w & 0xFFFF for a, w in zip(addrs, words)]

    def _start_scan(self, p):
        heads = {t["kind"]: t["head"] for t in self.tables if t["first"] == 0}
        centre = self.tables[0]["buf"] if self.tables else 0x34000000
        bases = sorted(range(SCAN_LO, SCAN_HI, CHUNK), key=lambda b: abs(b - centre))
        self.scan = {"heads": heads, "chunks": iter(bases), "main": {t["kind"]: t["count"] for t in self.tables if t["first"] == 0}}
        if not self.announced:
            self.announced = True
            self.log("Locating item tables...")

    def _scan_step(self, p, seconds=0.08):
        sc = self.scan
        end = time.time() + seconds
        while time.time() < end:
            base = next(sc["chunks"], None)
            if base is None:
                self.scan, self.scanned = None, True
                if not self.loaded_shown:
                    self.loaded_shown = True
                    self.log("Item tables loaded")
                return
            try:
                data = p.read_bytes_fast(base, CHUNK + 8)
            except PineError:
                continue
            for kind, head in sc["heads"].items():
                i = data.find(head)
                while 0 <= i < CHUNK:
                    addr = base + i
                    if addr % 4 == 0:
                        self._maybe_add(p, kind, addr, sc["main"][kind])
                    i = data.find(head, i + 1)

    def _maybe_add(self, p, kind, addr, main_count):
        if any(t["buf"] == addr for t in self.tables):
            return
        h = p.read_bytes_fast(addr, 16)
        count, first = struct.unpack(">II", h[8:16])
        if not (0 < count <= 2000 and main_count <= first <= 20000):
            return
        slot, magic, stride, off, cell = KINDS[kind]
        t = {"kind": kind, "buf": addr, "first": first, "count": count, "stride": stride, "off": off, "cell": cell,
             "head": h[:8], "orig": None, "extra": True}
        t["orig"] = self._read_icons(p, t)
        self.tables.append(t)

    # ---- per-tick upkeep -----------------------------------------------------------------------------
    def step(self, p, stage=None):
        """Called every tick. Finds the tables once, then searches for the extra ones in the background. The DLC tables
        are not always loaded yet when the game starts, so the search is repeated (silently) on entering a chapter while
        none have been found."""
        if self.applied:
            return
        try:
            if (self.scanned and self.scan is None and self.tables and stage is not None and stage < 11
                    and stage != self.scan_stage and not any(t.get("extra") for t in self.tables)):
                self.scan_stage = stage
                self.scanned = False
                self._start_scan(p)
            if not self.tables:
                self.tables = self._main_tables(p)
                if not self.tables:
                    return
                for t in self.tables:
                    t["orig"] = self._read_icons(p, t)
                    if t["orig"] and all(v == t["cell"] for v in t["orig"]):
                        t["orig"] = None
                        self.log(f"The {t['kind']} icons already show the Archipelago logo (left over from an earlier run); "
                                 "restart the game to get the real icons back.")
                self._start_scan(p)
            elif self.scan is not None:
                self._scan_step(p)
        except PineError:
            pass

    # ---- the swap ------------------------------------------------------------------------------------
    def _valid(self, p):
        """Drops tables whose memory no longer holds the file header (reloaded or moved)."""
        words = p.read32_many([t["buf"] for t in self.tables]) if self.tables else []
        keep = []
        for t, w in zip(self.tables, words):
            if struct.pack(">I", w) == t["head"][:4]:
                keep.append(t)
        if len(keep) != len(self.tables):
            # the tables were reloaded (new chapter): take the new main tables at once, search for the extra ones again
            self.tables, self.scan, self.scanned = [], None, False
            self.tables = self._main_tables(p)
            for t in self.tables:
                t["orig"] = self._read_icons(p, t)
            if self.tables:
                self._start_scan(p)
            return bool(self.tables)
        return True

    def apply(self, p, blank=False):
        """Make every item draw the Archipelago logo cell (or, with blank, the empty cell next to it)."""
        if self.applied or not self.tables:
            return False
        try:
            if not self._valid(p):
                return False
            pairs = []
            for t in self.tables:
                cell = t["cell"] + (1 if blank else 0)
                for i in range(t["count"]):
                    a = t["buf"] + HEADER + i * t["stride"] + t["off"]
                    pairs += [(a, cell >> 8), (a + 1, cell & 0xFF)]
            p.write8_many(pairs)
            self.applied = True
            return True
        except PineError:
            return False

    def restore(self, p):
        """Put the real icons back."""
        if not self.applied:
            return
        try:
            pairs = []
            for t in self.tables:
                if not t["orig"]:
                    continue
                for i, v in enumerate(t["orig"]):
                    a = t["buf"] + HEADER + i * t["stride"] + t["off"]
                    pairs += [(a, v >> 8), (a + 1, v & 0xFF)]
            p.write8_many(pairs)
        except PineError:
            self.fail += 1
            if self.fail <= 2:
                self.log("Could not put the item icons back; restart the game if they still show the Archipelago logo.")
            return
        self.applied = False
