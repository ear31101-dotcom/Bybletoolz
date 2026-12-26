"""
Checks the Hebrew words, grammar and definitions in bible.db.

Usage:
    python setup/test_hebrew.py
"""
import os
import re
import sqlite3
import sys
import unicodedata
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)

from modules.grammar import decode  # noqa: E402
from setup import load_verse_words as lvw  # noqa: E402


def consonants(text):
    """Hebrew words without vowels, accents or prefix marks."""
    text = unicodedata.normalize("NFD", text).replace("\u2060", "").replace("/", "")
    text = re.sub(r"[\u0591-\u05bd\u05bf-\u05c7]", "", text)
    return re.findall(r"[\u05d0-\u05ea]+", text)


class Hebrew(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = sqlite3.connect(f"file:{ROOT}/bible.db?mode=ro", uri=True)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def numbers(self, book, ch, v):
        return [r[0] for r in self.con.execute(
            "SELECT strongs_number FROM verse_words WHERE book=? AND chapter=? AND verse=? "
            "ORDER BY word_position", (book, ch, v))]

    def test_known_verses(self):
        for ref, first in {
            ("Isaiah", 9, 6): ["H3588", "H3206", "H3205", "H1121"],     # for a child is born, a son
            ("Joel", 2, 28): ["H1961", "H310"],                         # it shall come to pass afterward
            ("Malachi", 4, 5): ["H2009", "H595", "H7971"],              # behold, I will send
            ("Psalms", 51, 2): ["H7235", "H7235", "H3526"],             # wash me thoroughly
            ("Isaiah", 64, 1): ["H3863", "H7167"],                      # oh that thou wouldest rend
            ("1 Kings", 22, 22): ["H559", "H3068"],                      # and the LORD said unto him, Wherewith?
            ("Genesis", 1, 1): ["H7225", "H1254"],
        }.items():
            self.assertEqual(self.numbers(*ref)[:len(first)], first, ref)

    def test_psalm_title_is_in_verse_1(self):
        words = self.numbers("Psalms", 51, 1)
        self.assertLess(words.index("H1732"), words.index("H2603"))  # David … have mercy

    def test_same_verses_as_kjv(self):
        q = "SELECT DISTINCT book, chapter, verse FROM "
        ot = {b for _, b in lvw.HEBREW_BOOKS}
        kjv = {r for r in self.con.execute(q + "verses WHERE translation='KJV'") if r[0] in ot}
        heb = {r for r in self.con.execute(q + "verse_words") if r[0] in ot}
        self.assertEqual(heb - kjv, set())
        self.assertEqual(kjv - heb, {("Nehemiah", 7, 68)})  # not in this Hebrew text

    def test_against_translation_notes(self):
        """The notes quote the Hebrew under English verse numbers: a second source."""
        verses = {}
        for code, book in lvw.HEBREW_BOOKS:
            with open(os.path.join(lvw.MORPH_DIR, f"{code}.xml"), encoding="utf-8") as f:
                # keep each word's text next to its row by putting it in the morph slot
                text = re.sub(r'<w\b[^>]*lemma="([^"]+)"[^>]*>([^<]*)</w>',
                              lambda m: f'<w lemma="1" morph="{m[2]}">', f.read())
            for b, ch, v, _, _, word in lvw._hebrew_book_rows(text, book):
                verses.setdefault((b, ch, v), set()).update(consonants(word))
        good = total = 0
        for b, ch, v, quote in self.con.execute("SELECT book, chapter, verse, quote FROM translation_notes"):
            words = consonants(quote or "")
            if (b, ch, v) in verses and len(words) >= 2:
                total += 1
                good += all(w in verses[b, ch, v] for w in words)
        print(f"\n  notes whose Hebrew is in their verse: {good:,} of {total:,}", file=sys.stderr)
        self.assertGreater(total, 10000)
        self.assertGreater(good / total, 0.97)

    def test_grammar(self):
        # codes: https://hb.openscriptures.org/parsing/HebrewMorphologyCodes.html
        for tag, want in {
            "HVPp3ms": "Verb · Pual · Pf · 3rd · Masc · Sg",
            "HVpp3ms": "Verb · Piel · Pf · 3rd · Masc · Sg",
            "HVhp3ms": "Verb · Hiphil · Pf · 3rd · Masc · Sg",
            "HVHp3ms": "Verb · Hophal · Pf · 3rd · Masc · Sg",
            "HR/Vhc": "Verb · Hiphil · Inf cs",
            "HVqa": "Verb · Qal · Inf abs",
            "HVqv2ms": "Verb · Qal · Imp · 2nd · Masc · Sg",
            "HVqh1cs": "Verb · Qal · Cohort · 1st · Com · Sg",
            "HVqrmsa": "Verb · Qal · Ptcp · Masc · Sg · Abs",
            "HC/Vqw3fs": "Verb · Qal · wayyiqtol · 3rd · Fem · Sg",
            "HTd/Aamsa": "Adj · Masc · Sg · Abs",
            "HAcfsa": "Num · Fem · Sg · Abs",
            "HPp3ms": "Pron · 3rd · Masc · Sg",
            "HNp": "Proper",
            "HNcmsc/Sp3ms": "Noun · Masc · Sg · Cs",
            "AVqp3ms": "Verb · Peal · Pf · 3rd · Masc · Sg",
            "ANcmsd": "Noun · Masc · Sg · Det",
            "HTo": "Particle",
            "": "",
        }.items():
            self.assertEqual(decode(tag, "Hebrew"), want, tag)

    def test_every_verb_code_is_known(self):
        for (tag,) in self.con.execute(
                "SELECT DISTINCT grammar FROM verse_words WHERE strongs_number LIKE 'H%' AND grammar LIKE '%V%'"):
            parts = decode(tag, "Hebrew").split(" · ")
            if parts[0] == "Verb":
                self.assertTrue(all(len(p) > 1 for p in parts[1:]), f"{tag} → {parts}")

    def test_definitions(self):
        self.assertEqual(self.con.execute(
            "SELECT COUNT(*) FROM strongs WHERE COALESCE(rich_definition,'')='' OR COALESCE(rich_gloss,'')=''"
        ).fetchone()[0], 0)
        gloss = dict(self.con.execute("SELECT number, rich_gloss FROM strongs"))
        for n, want in {"H1": "father", "H1121": "son", "H430": "God", "H7965": "peace", "H5892": "city",
                        "H1004": "house", "H935": "to come (in)", "H6213": "to make", "H6030": "to answer",
                        "H4057": "wilderness", "H3526": "to wash", "H6963": "voice"}.items():
            self.assertEqual(gloss[n], want, n)


if __name__ == "__main__":
    unittest.main(verbosity=2)
