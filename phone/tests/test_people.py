import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

class T(unittest.TestCase):
    def test_merge_shared_number(self):
        cs = [{"name": "Test A", "numbers": ["+91 11111 11111"]}, {"name": "Test A Longer", "numbers": ["0011111 11111", "22222 22222"]},
              {"name": "Other", "numbers": ["33333 33333"]}, {"name": "Chain", "numbers": ["22222-22222", "44444 44444"]}]
        m = core.merge_contacts(cs)
        self.assertEqual(len(m), 2); big = [c for c in m if c["name"] != "Other"][0]
        self.assertEqual(big["name"], "Test A Longer"); self.assertEqual(len(big["numbers"]), 3)
    def test_no_numbers_and_empty(self):
        self.assertEqual(core.merge_contacts([]), [])
        self.assertEqual(len(core.merge_contacts([{"name": "x", "numbers": []}, {"name": "y", "numbers": []}])), 2)
    def test_book_uses_merge(self):
        b = core.Book.__new__(core.Book); b.set([{"name": "A", "numbers": ["5555555555"]}, {"name": "Ab", "numbers": ["5555555555"]}])
        self.assertEqual(len(b.contacts), 1); self.assertEqual(b.name("5555555555"), "Ab")
    def test_sections(self):
        self.assertEqual([core.section_letter(n) for n in ("alice", " Bob", "9lives", "", "Élan")], ["A", "B", "#", "#", "#"])
        cs = [{"name": "Ann"}, {"name": "Abe"}, {"name": "Bo"}, {"name": "7x"}]
        self.assertEqual(core.sectioned(cs), [("hdr", "A"), ("row", 0), ("row", 1), ("hdr", "B"), ("row", 2), ("hdr", "#"), ("row", 3)])
if __name__ == "__main__": unittest.main()
