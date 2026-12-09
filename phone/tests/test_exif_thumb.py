"""EXIF thumbnail extraction (phone photos are never downloaded whole just to draw a thumbnail)."""
import os, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
import uphone_extras as X

THUMB = b"\xff\xd8\xff\xdb" + b"T" * 40 + b"\xff\xd9"

def jpeg_with_exif(big_endian=True):
    e = ">" if big_endian else "<"; bo = b"MM" if big_endian else b"II"
    ifd0 = struct.pack(e + "H", 0) + struct.pack(e + "I", 8 + 2 + 4)                      # no entries, next IFD right after
    thumb_off = 8 + len(ifd0) + 2 + 2 * 12 + 4
    ifd1 = struct.pack(e + "H", 2) + struct.pack(e + "HHII", 0x0201, 4, 1, thumb_off) + struct.pack(e + "HHII", 0x0202, 4, 1, len(THUMB)) + struct.pack(e + "I", 0)
    tiff = bo + struct.pack(e + "HI", 42, 8) + ifd0 + ifd1 + THUMB
    seg = b"Exif\x00\x00" + tiff
    return b"\xff\xd8" + b"\xff\xe1" + struct.pack(">H", len(seg) + 2) + seg + b"\xff\xda" + b"\x00" * 20

class T(unittest.TestCase):
    def test_both_byte_orders(self):
        for be in (True, False): self.assertEqual(X.exif_thumbnail(jpeg_with_exif(be)), THUMB, be)
    def test_no_exif_or_garbage(self):
        for b in (b"", b"not a jpeg", b"\xff\xd8\xff\xda" + b"\x00" * 10, b"\xff\xd8\xff\xe1\x00\x04"): self.assertIsNone(X.exif_thumbnail(b))
    def test_truncated_never_raises(self):
        full = jpeg_with_exif()
        for n in range(0, len(full), 7): X.exif_thumbnail(full[:n])
if __name__ == "__main__": unittest.main()
