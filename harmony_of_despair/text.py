"""Makes the chest popup read "AP Item" (or "Empty") as the item's name, by editing the game's text table in memory.

The game keeps its text file (textres_xx.txrc) in memory exactly as it is on disk and decodes a string only when it is
asked for. The file is a header, a table of (length, offset) pairs and the strings themselves. Every string byte is
XORed with a stream built from the header: ((position // 3) * salt + key[position % 3]) & 0xFF, where key is header
bytes 4-6 and salt is byte 7. The names of the weapons, armor, consumables and sub-weapons are four runs in the table.

To show our own name the client (1) writes the new text, encrypted, over the 7-byte string "NO_DATA" (a placeholder
the game never shows), and (2) points every item name in the table at it. Both are put back when the popup is gone.
The popup is built from the name at the moment the chest opens, so it is "AP Item" from its first frame and its
box is the right size."""
import struct

from .pine import PineError

# static pointer chain to the game's text file list: *(*(CHAIN+0)+0x104)+4 is the start of a list of file entries,
# +8 its end; entry+4 is the file's buffer in memory
CHAIN = 0xB6FA40
HEADER_WORDS = (1, 0x20, 0x30, 0x80, 0x2800)       # version, then four section offsets, at file offsets 8..0x1B
CAT_TABLE = 0x30                                    # (count, first index) per category, 4 bytes each
ENTRIES = 0x80                                      # (length << 6, offset) per string, 4 bytes each
TEXT_BASE = 0x2800
NAME_CATS = (0, 2, 4, 13)                           # weapons, armor, consumables, sub-weapons
SLOT_CAT, SLOT_IDX, SLOT_TEXT = 15, 2, b"NO_DATA"   # the placeholder string we borrow
SLOT_LEN = len(SLOT_TEXT)


def keystream(key: bytes, salt: int, i: int) -> int:
    return ((i // 3) * salt + key[i % 3]) & 0xFF


class TextSwap:
    def __init__(self, log=print):
        self.log = log
        self.buf = 0
        self.key = b""
        self.salt = 0
        self.slot = 0              # absolute file offset of the borrowed string
        self.slot_orig = b""
        self.ranges = []           # (first entry index, count, original 32-bit words)
        self.applied = False
        self.now = ""
        self.failed = 0

    # ---- finding the file ----------------------------------------------------------------------------
    def _candidates(self, p):
        g = p.read32(CHAIN)
        if not g:
            return []
        obj = p.read32(g + 0x104)
        if not obj:
            return []
        begin, end = p.read32(obj + 4), p.read32(obj + 8)
        if not begin or end < begin or (end - begin) // 4 > 32:
            return []
        out = []
        for i in range((end - begin) // 4):
            ent = p.read32(begin + 4 * i)
            buf = p.read32(ent + 4) if ent else 0
            if buf and buf % 4 == 0:
                out.append(buf)
        return out

    def _attach(self, p, buf):
        """True if buf is a text file we know how to edit; fills in the state."""
        head = p.read_bytes_fast(buf, 0x38)
        if head[:4] != b"TXRC" or struct.unpack(">5I", head[8:28]) != HEADER_WORDS:
            return False
        key, salt = head[4:7], head[7]
        cats = p.read_bytes_fast(buf + CAT_TABLE, 18 * 4)
        cat = lambda n: struct.unpack(">HH", cats[4 * n:4 * n + 4])           # (count, first index)
        # the borrowed string must still read NO_DATA once decoded
        count, first = cat(SLOT_CAT)
        if count <= SLOT_IDX:
            return False
        length6, off = struct.unpack(">HH", p.read_bytes_fast(buf + ENTRIES + 4 * (first + SLOT_IDX), 4))
        if length6 >> 6 != SLOT_LEN:
            return False
        slot = TEXT_BASE + off
        raw = bytes(p.read8(buf + slot + i) for i in range(SLOT_LEN))
        if bytes(b ^ keystream(key, salt, slot + i) for i, b in enumerate(raw)) != SLOT_TEXT:
            return False
        ranges = []
        for n in NAME_CATS:
            count, first = cat(n)
            words = struct.unpack(">%dI" % count, p.read_bytes_fast(buf + ENTRIES + 4 * first, 4 * count))
            ranges.append((first, count, list(words)))
        self.buf, self.key, self.salt, self.slot, self.slot_orig, self.ranges = buf, key, salt, slot, raw, ranges
        return True

    def find(self, p) -> bool:
        try:
            cands = self._candidates(p)
            if self.buf:
                # the file must still be one of the game's loaded text files: after a chapter change (the DLC chapters
                # load their own files) the old buffer can still read TXRC while the game uses a new one
                if self.buf in cands and p.read_bytes_fast(self.buf, 4) == b"TXRC":
                    return True
                if self.applied:
                    self.restore(p, force=True)
                self.buf = 0
            for buf in cands:
                if self._attach(p, buf):
                    return True
        except PineError:
            pass
        return False

    # ---- the swap ------------------------------------------------------------------------------------
    def apply(self, p, text: str) -> bool:
        """Every item name now reads `text` (at most 7 characters)."""
        if self.applied and text == self.now:
            return True
        data = text.encode("ascii")
        if not 0 < len(data) <= SLOT_LEN or not self.find(p):
            if not self.failed:
                self.log("Could not find the game's text table; the chest popup shows the game's own item name.")
            self.failed += 1
            return False
        try:
            enc = [b ^ keystream(self.key, self.salt, self.slot + i) for i, b in enumerate(data)]
            p.write8_many([(self.buf + self.slot + i, v) for i, v in enumerate(enc)])
            word = ((len(data) << 6) << 16) | (self.slot - TEXT_BASE)
            p.write32_many([(self.buf + ENTRIES + 4 * (first + i), word) for first, count, _ in self.ranges for i in range(count)])
        except PineError:
            self.restore(p, force=True)
            return False
        self.applied, self.now = True, text
        return True

    def restore(self, p, force=False):
        if not self.applied and not force:
            return
        try:
            p.write32_many([(self.buf + ENTRIES + 4 * (first + i), w) for first, count, words in self.ranges
                            for i, w in enumerate(words)])
            p.write8_many([(self.buf + self.slot + i, b) for i, b in enumerate(self.slot_orig)])
        except PineError:
            self.failed += 1
            if self.failed <= 2:
                self.log("Could not put the item names back; restart the game if they still read AP Item.")
            return
        self.applied = False

    def reset(self):
        self.buf, self.applied = 0, False


SOUL_CAT = 9                                        # enemy and boss soul names
SOUL_BORROW = (2, 4)                                # two long help strings in category 17 (the Grimoire pages), borrowed for our text
BORROW_CAT = 17
SOUL_TEXT_AP, SOUL_TEXT_NONE = "AP Check", "No Check"


class SoulText:
    """Soul Sanity: while in a chapter, the name of a soul that has not been checked yet reads "AP Check", and one whose check
    is already done reads "No Check". Same table as TextSwap, but each soul's name entry is pointed at its own borrowed string."""

    def __init__(self, log=print):
        self.log = log
        self.reset()
        self.failed = 0

    def reset(self):
        self.buf = 0
        self.key, self.salt = b"", 0
        self.slots = []            # (absolute file offset, original bytes) for AP and None strings
        self.first, self.count = 0, 0
        self.orig = []             # original entry words of the soul names
        self.names = []
        self.cur = {}              # index -> word currently written
        self.applied = False

    def _attach(self, p, buf):
        head = p.read_bytes_fast(buf, 0x38)
        if head[:4] != b"TXRC" or struct.unpack(">5I", head[8:28]) != HEADER_WORDS:
            return False
        key, salt = head[4:7], head[7]
        cats = p.read_bytes_fast(buf + CAT_TABLE, 18 * 4)
        cat = lambda n: struct.unpack(">HH", cats[4 * n:4 * n + 4])
        bcount, bfirst = cat(BORROW_CAT)
        slots = []
        for i, text in zip(SOUL_BORROW, (SOUL_TEXT_AP, SOUL_TEXT_NONE)):
            if bcount <= i:
                return False
            length6, off = struct.unpack(">HH", p.read_bytes_fast(buf + ENTRIES + 4 * (bfirst + i), 4))
            if (length6 >> 6) < len(text):
                return False
            pos = TEXT_BASE + off
            slots.append((pos, bytes(p.read8(buf + pos + k) for k in range(len(text)))))
        count, first = cat(SOUL_CAT)
        if count < 10:
            return False
        words = struct.unpack(">%dI" % count, p.read_bytes_fast(buf + ENTRIES + 4 * first, 4 * count))
        names = []
        for w in words:
            length6, off = w >> 16, w & 0xFFFF
            pos = TEXT_BASE + off
            raw = bytes(p.read8(buf + pos + k) for k in range(length6 >> 6))
            names.append(bytes(b ^ keystream(key, salt, pos + k) for k, b in enumerate(raw)).decode("latin-1"))
        self.buf, self.key, self.salt, self.slots = buf, key, salt, slots
        self.first, self.count, self.orig, self.names = first, count, list(words), names
        return True

    def find(self, p) -> bool:
        try:
            cands = TextSwap._candidates(self, p)
            if self.buf:
                if self.buf in cands and p.read_bytes_fast(self.buf, 4) == b"TXRC":
                    return True
                self.reset()           # the game loaded a new text file; the old edits went with the old one
            for buf in cands:
                if self._attach(p, buf):
                    return True
        except PineError:
            pass
        return False

    def sync(self, p, state: dict):
        """state: soul name -> True if its check is done. Souls not in state keep their own name."""
        if not self.find(p):
            if not self.failed:
                self.log("Could not find the game's text table; absorbed souls show their own names.")
            self.failed += 1
            return
        try:
            if not self.applied:
                for (pos, _), text in zip(self.slots, (SOUL_TEXT_AP, SOUL_TEXT_NONE)):
                    data = text.encode("ascii")
                    p.write8_many([(self.buf + pos + i, b ^ keystream(self.key, self.salt, pos + i)) for i, b in enumerate(data)])
                self.applied = True
            writes = []
            for i, name in enumerate(self.names):
                if name not in state:
                    continue
                pos, text = self.slots[1 if state[name] else 0][0], (SOUL_TEXT_NONE if state[name] else SOUL_TEXT_AP)
                word = ((len(text) << 6) << 16) | (pos - TEXT_BASE)
                if self.cur.get(i) != word:
                    writes.append((self.buf + ENTRIES + 4 * (self.first + i), word))
                    self.cur[i] = word
            if writes:
                p.write32_many(writes)
        except PineError:
            self.failed += 1

    def restore(self, p):
        if not self.applied:
            return
        try:
            p.write32_many([(self.buf + ENTRIES + 4 * (self.first + i), w) for i, w in enumerate(self.orig)])
            for pos, raw in self.slots:
                p.write8_many([(self.buf + pos + i, b) for i, b in enumerate(raw)])
        except PineError:
            self.failed += 1
            return
        self.cur = {}
        self.applied = False
