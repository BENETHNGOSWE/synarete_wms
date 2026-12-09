import unittest

from synarete_wms.synarete_wms.utils.qty_rules import (
    validate_monthly_allocation,
    monthly_allocation_totals,
    annual_item_totals,
)


class TestMonthlyConsumableRules(unittest.TestCase):
    def test_initial_requires_one_per_engineer_month(self):
        self.assertIsNone(validate_monthly_allocation("Initial Monthly Allocation", "", 1, initial_exists=False))
        self.assertIn("already exists", validate_monthly_allocation("Initial Monthly Allocation", "", 1, initial_exists=True))

    def test_additional_requires_reason_and_positive_qty(self):
        self.assertIn("reason", validate_monthly_allocation("Additional Allocation", "", 2))
        self.assertIn("greater than zero", validate_monthly_allocation("Additional Allocation", "extra sites", 0))
        self.assertIsNone(validate_monthly_allocation("Additional Allocation", "extra sites", 2))

    def test_monthly_totals_keep_initial_additional_and_transaction_detail(self):
        result = monthly_allocation_totals([
            {"item_code":"OIL", "qty":10, "allocation_type":"Initial Monthly Allocation", "date":"2027-01-01", "reason":""},
            {"item_code":"OIL", "qty":5, "allocation_type":"Additional Allocation", "date":"2027-01-15", "reason":"Extra sites"},
        ])
        self.assertEqual(result["OIL"]["initial_qty"], 10)
        self.assertEqual(result["OIL"]["additional_qty"], 5)
        self.assertEqual(result["OIL"]["total_qty"], 15)
        self.assertIn("Extra sites", result["OIL"]["details"])

    def test_annual_month_buckets_and_total(self):
        result = annual_item_totals([
            {"month_no":1,"qty":10},{"month_no":12,"qty":4}
        ])
        self.assertEqual(result[1], 10)
        self.assertEqual(result[12], 4)
        self.assertEqual(result["total"], 14)


if __name__ == "__main__":
    unittest.main()
