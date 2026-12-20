import unittest

import pandas as pd

from app import calculate_metrics, validate_sales_data


class ValidateSalesDataTests(unittest.TestCase):
    def test_normalizes_columns_and_allows_order_line_items(self) -> None:
        source = pd.DataFrame(
            {
                " Order_ID ": ["A-1", "A-1"],
                "ORDER_DATE": ["2026-01-01", "2026-01-01"],
                "Product": ["One", "Two"],
                "Category": ["Tools", "Tools"],
                "Region": ["North", "North"],
                "Salesperson": ["Rae", "Rae"],
                "Net_Sales": [100, 25],
                "Line_Cost": [60, 10],
            }
        )

        data, errors = validate_sales_data(source)

        self.assertEqual(errors, [])
        self.assertIsNotNone(data)
        self.assertEqual(data["order_id"].nunique(), 1)
        self.assertEqual(data["order_date"].dtype, "datetime64[ns]")

    def test_rejects_missing_columns(self) -> None:
        data, errors = validate_sales_data(pd.DataFrame({"order_id": ["A-1"]}))

        self.assertIsNone(data)
        self.assertIn("Missing required columns", errors[0])

    def test_reports_invalid_date_and_amount_rows(self) -> None:
        source = pd.DataFrame(
            {
                "order_id": ["A-1"],
                "order_date": ["not-a-date"],
                "product": ["One"],
                "category": ["Tools"],
                "region": ["North"],
                "salesperson": ["Rae"],
                "net_sales": ["unknown"],
                "line_cost": [10],
            }
        )

        data, errors = validate_sales_data(source)

        self.assertIsNone(data)
        self.assertTrue(any("order_date" in error and "row(s) 2" in error for error in errors))
        self.assertTrue(any("net_sales" in error and "row(s) 2" in error for error in errors))


class CalculateMetricsTests(unittest.TestCase):
    def test_counts_orders_once_and_calculates_profit_and_margin(self) -> None:
        source = pd.DataFrame(
            {
                "order_id": ["A-1", "A-1", "B-2"],
                "net_sales": [100.0, 25.0, 75.0],
                "line_cost": [60.0, 10.0, 45.0],
            }
        )

        metrics = calculate_metrics(source)

        self.assertEqual(metrics["net_sales"], 200.0)
        self.assertEqual(metrics["orders"], 2)
        self.assertEqual(metrics["profit"], 85.0)
        self.assertEqual(metrics["margin"], 0.425)

    def test_zero_sales_has_no_margin(self) -> None:
        source = pd.DataFrame(
            {"order_id": ["A-1"], "net_sales": [0.0], "line_cost": [0.0]}
        )

        self.assertIsNone(calculate_metrics(source)["margin"])


if __name__ == "__main__":
    unittest.main()