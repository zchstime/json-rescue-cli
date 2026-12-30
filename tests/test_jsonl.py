import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from json_rescue_cli.__main__ import main


class JsonLinesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "records.jsonl"
        self.output = Path(tmp.name) / "fixed.jsonl"
        self.audit = Path(tmp.name) / "audit.md"

    def test_repairs_are_line_local_and_audited(self):
        self.source.write_text('{name: "café",}\nfalse\n{"message": ",]"}\n', encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            main([str(self.source), "--jsonl", "--audit", str(self.audit)])
        self.assertEqual(stdout.getvalue(), '{"name": "café"}\nfalse\n{"message": ",]"}\n')
        audit = self.audit.read_text(encoding="utf-8")
        self.assertIn("Line 1: removed trailing comma", audit)
        self.assertIn("Line 1: quoted unquoted object key", audit)
        self.assertNotIn("Line 3:", audit)

    def test_valid_decimals_keep_their_precision(self):
        record = '{"value": 0.1234567890123456789012345}'
        self.source.write_text(record, encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            main([str(self.source), "--jsonl"])
        self.assertEqual(stdout.getvalue(), record + "\n")

    def test_writes_one_record_per_line(self):
        self.source.write_text("[1, 2,]\r\nnull", encoding="utf-8")
        main([str(self.source), "--jsonl", "-o", str(self.output)])
        self.assertEqual(self.output.read_text(encoding="utf-8"), "[1, 2]\nnull\n")

    def test_bad_records_report_all_line_numbers_without_partial_output(self):
        self.source.write_text('1\n{"broken":\n{"ok": true}\n\nNaN\n', encoding="utf-8")
        self.output.write_text("unchanged", encoding="utf-8")
        self.audit.write_text("previous audit", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as error:
                main([str(self.source), "--jsonl", "-o", str(self.output), "--audit", str(self.audit)])
        self.assertNotEqual(error.exception.code, 0)
        self.assertIn("lines 2, 4, 5", stderr.getvalue())
        self.assertNotIn("broken", stderr.getvalue())
        self.assertEqual(self.output.read_text(encoding="utf-8"), "unchanged")
        self.assertEqual(self.audit.read_text(encoding="utf-8"), "previous audit")

    def test_default_still_accepts_multiline_json(self):
        self.source.write_text('{\n  "value": 2\n}', encoding="utf-8")
        main([str(self.source), "-o", str(self.output)])
        self.assertEqual(self.output.read_text(encoding="utf-8"), '{\n  "value": 2\n}\n')
