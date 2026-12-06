# Run directly: python3 addons/purchase_product_uom/test_integer_quantity.py
import unittest
from fractions import Fraction
from integer_quantity import normalize_purchase, mixed_receipt, whole_quantity


class IntegerQuantityTest(unittest.TestCase):
    def test_purchase(self):
        self.assertEqual(normalize_purchase(3, 500, 500000), (1500, Fraction(1000)))

    def test_partial(self):
        received = mixed_receipt([(None, 500), (3, 50), (7, 1)])
        self.assertEqual(received, 157)
        self.assertEqual(1500 - received, 1343)

    def test_odoo_blank_receipt(self):
        for blank in (False, None, ""):
            with self.subTest(blank=blank):
                self.assertEqual(mixed_receipt([("7", 1), ("3", 50), (blank, 500)]), 157)
                self.assertEqual(mixed_receipt([(blank, 500)]), 0)
        for invalid in (True, "False", "1.8", "-1"):
            with self.assertRaises(ValueError):
                mixed_receipt([(invalid, 500)])

    def test_exact_price(self):
        qty, price = normalize_purchase(1, 3, 10000)
        self.assertEqual(price * qty, 10000)

    def test_invalid(self):
        for value in ("1.8", -1, "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                whole_quantity(value)
        with self.assertRaises(ValueError):
            normalize_purchase(1, "0.5", 100)
        with self.assertRaises(ValueError):
            mixed_receipt([(1, "0.5")])
        with self.assertRaises(ValueError):
            normalize_purchase(1, 0, 100)


if __name__ == "__main__":
    unittest.main()
