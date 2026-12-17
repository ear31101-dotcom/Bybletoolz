#!/usr/bin/env python3
"""
Check that the exported data matches what the CLI's queries return.

Usage:
    .venv/bin/python obsidian-plugin/test_export.py
"""
import gzip
import json
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)

import export  # noqa: E402
from modules.grammar import decode as decode_grammar  # noqa: E402

DB = os.path.join(REPO, "bible.db")

CHECKS = [("John", 3, 16), ("Genesis", 1, 1), ("Romans", 5, 18), ("Romans", 5, 19),
          ("Psalms", 119, 105), ("Revelation", 22, 21), ("1 John", 1, 9)]


class ExportMatchesDb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        export.export(DB, cls.tmp.name)
        cls.con = sqlite3.connect(DB)
        with open(os.path.join(cls.tmp.name, "meta.json")) as f:
            cls.meta = json.load(f)
        cls.books = [b["name"] for b in cls.meta["books"]]

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def load(self, book):
        with gzip.open(os.path.join(self.tmp.name, "books", f"{book}.json.gz")) as f:
            return json.load(f)

    def test_66_books(self):
        self.assertEqual(len(self.books), 66)
        self.assertEqual(self.books[0], "Genesis")
        self.assertEqual(self.books[-1], "Revelation")

    def test_passage_text(self):
        for book, ch, v in CHECKS:
            data = self.load(book)["chapters"][ch - 1][v - 1]
            for trans in export.TRANSLATIONS:
                names = [book] + [k for k, n in export.BOOK_NAME_FIXES.items() if n == book]
                row = self.con.execute(
                    f"SELECT text FROM verses WHERE book IN ({','.join('?' * len(names))}) "
                    "AND chapter=? AND verse=? AND translation=?",
                    (*names, ch, v, trans),
                ).fetchone()
                self.assertEqual(data["t"].get(trans), row[0], f"{book} {ch}:{v} {trans}")

    def test_words(self):
        for book, ch, v in CHECKS:
            data = self.load(book)["chapters"][ch - 1][v - 1]
            rows = self.con.execute(
                """SELECT vw.word_position, s.number, s.word, s.language, vw.grammar
                   FROM verse_words vw JOIN strongs s ON s.number = vw.strongs_number
                   WHERE vw.book=? AND vw.chapter=? AND vw.verse=?
                   ORDER BY vw.word_position""",
                (book, ch, v),
            ).fetchall()
            self.assertEqual(len(data["w"]), len(rows), f"{book} {ch}:{v}")
            for got, (pos, num, word, lang, gram) in zip(data["w"], rows):
                self.assertEqual(got[:3], [pos + 1, num, word])
                self.assertEqual(got[4], decode_grammar(gram, lang) or "")

    def test_xrefs(self):
        for book, ch, v in CHECKS:
            data = self.load(book)["chapters"][ch - 1][v - 1]
            rows = self.con.execute(
                "SELECT to_book, to_chapter, to_verse FROM xrefs "
                "WHERE from_book=? AND from_chapter=? AND from_verse=?",
                (book, ch, v),
            ).fetchall()
            got = sorted((self.books[b], c, vv) for b, c, vv in data["x"])
            self.assertEqual(got, sorted(rows), f"{book} {ch}:{v}")

    def test_notes(self):
        for book, ch, v in CHECKS:
            data = self.load(book)["chapters"][ch - 1][v - 1]
            n = self.con.execute(
                "SELECT COUNT(*) FROM translation_notes WHERE book=? AND chapter=? AND verse=?",
                (book, ch, v),
            ).fetchone()[0]
            self.assertEqual(len(data["n"]), n, f"{book} {ch}:{v}")
            for _, _, note in data["n"]:
                self.assertNotIn("[[rc://", note)
                self.assertNotIn("\\n", note)
                self.assertNotRegex(note, r"\]\([^)]*\.md\)")

    def test_verse_counts(self):
        for b in self.meta["books"]:
            for i, count in enumerate(b["verses"]):
                row = self.con.execute(
                    "SELECT MAX(verse) FROM verses WHERE book=? AND chapter=? AND translation='KJV'",
                    (b["name"], i + 1),
                ).fetchone()
                self.assertGreaterEqual(count, row[0] or 0, f"{b['name']} {i + 1}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
