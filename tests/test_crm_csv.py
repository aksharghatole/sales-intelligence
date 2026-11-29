import csv
import io
import unittest

from crm import records_to_csv


class RecordsToCsvTests(unittest.TestCase):
    def test_formula_like_cells_are_prefixed(self):
        records = [
            {"company": "=HYPERLINK(\"https://example.com\",\"open\")", "notes": "  +SUM(1,2)"},
            {"company": "@SUM(A1:A2)", "notes": "\t=1+1"},
            {"company": "-cmd|' /C calc'!A0", "notes": "ordinary note"},
        ]
        rows = list(csv.DictReader(io.StringIO(records_to_csv(records, ["company", "notes"]))))
        self.assertEqual(rows[0]["company"], "'=HYPERLINK(\"https://example.com\",\"open\")")
        self.assertEqual(rows[0]["notes"], "'  +SUM(1,2)")
        self.assertEqual(rows[1]["company"], "'@SUM(A1:A2)")
        self.assertEqual(rows[1]["notes"], "'\t=1+1")
        self.assertEqual(rows[2]["company"], "'-cmd|' /C calc'!A0")
        self.assertEqual(rows[2]["notes"], "ordinary note")

    def test_non_formula_values_and_headers_are_unchanged(self):
        content = records_to_csv([{"company": "BWC Labs", "sales_score": 42}], ["company", "sales_score"])
        self.assertEqual(content, "company,sales_score\\r\\nBWC Labs,42\\r\\n")


if __name__ == "__main__":
    unittest.main()
