import unittest
import sys
import os

# Append active base directory to import clean.py
sys.path.append('/content/drive/MyDrive/Techabout /Part_A_Data_Cleaning')
from clean import normalize_domain, parse_money, normalize_cycle, normalize_status

class TestCleaningPipeline(unittest.TestCase):

    def test_normalize_domain(self):
        self.assertEqual(normalize_domain("HTTPS://WWW.Karimfoods.example/"), "karimfoods.example")
        self.assertEqual(normalize_domain("http://margallatravels.example/home"), "margallatravels.example")
        self.assertEqual(normalize_domain("www.punjabtex.example"), "punjabtex.example")
        self.assertIsNone(normalize_domain(""))

    def test_parse_money(self):
        self.assertEqual(parse_money("PKR 12,500")[0], "12500.00")
        self.assertEqual(parse_money("Rs. 3200")[0], "3200.00")
        self.assertEqual(parse_money("(Rs. 4500)")[0], "-4500.00")
        self.assertIn("USD", parse_money("USD 150")[1])

    def test_normalize_cycle(self):
        self.assertEqual(normalize_cycle("12 months"), 12)
        self.assertEqual(normalize_cycle("yearly"), 12)
        self.assertEqual(normalize_cycle("monthly"), 1)
        self.assertEqual(normalize_cycle("quarterly"), 3)

    def test_normalize_status(self):
        self.assertEqual(normalize_status("active"), "Active")
        self.assertEqual(normalize_status("ACTIVE"), "Active")
        self.assertEqual(normalize_status("suspended"), "Suspended")
        self.assertEqual(normalize_status("xyz"), "Unknown")

if __name__ == '__main__':
    unittest.main()
