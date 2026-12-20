import unittest

import pandas as pd

from app import (
    calculate_hr_metrics,
    calculate_metrics,
    validate_hr_data,
    validate_sales_data,
)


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


class ValidateHrDataTests(unittest.TestCase):
    def test_normalizes_hr_columns_and_status(self) -> None:
        source = pd.DataFrame(
            {
                " Employee_ID ": ["E-1"],
                "Employee_Name": ["Rae Jones"],
                "Department": ["Engineering"],
                "Role": ["Engineer"],
                "Location": ["Remote"],
                "Hire_Date": ["2024-01-15"],
                "Status": [" active "],
                "Employment_Type": ["full-time"],
                "Salary": [90000],
                "Performance_Rating": [4.5],
            }
        )

        data, errors = validate_hr_data(source)

        self.assertEqual(errors, [])
        self.assertIsNotNone(data)
        self.assertEqual(data["status"].iloc[0], "Active")
        self.assertEqual(data["employment_type"].iloc[0], "Full-Time")
        self.assertEqual(data["hire_date"].dtype, "datetime64[ns]")

    def test_rejects_invalid_status_and_rating_rows(self) -> None:
        source = pd.DataFrame(
            {
                "employee_id": ["E-1"],
                "employee_name": ["Rae Jones"],
                "department": ["Engineering"],
                "role": ["Engineer"],
                "location": ["Remote"],
                "hire_date": ["2024-01-15"],
                "status": ["Leave"],
                "employment_type": ["Full-time"],
                "salary": [90000],
                "performance_rating": [6],
            }
        )

        data, errors = validate_hr_data(source)

        self.assertIsNone(data)
        self.assertTrue(any("status" in error and "row(s) 2" in error for error in errors))
        self.assertTrue(
            any("performance_rating" in error and "row(s) 2" in error for error in errors)
        )


class CalculateHrMetricsTests(unittest.TestCase):
    def test_calculates_headcount_attrition_tenure_and_salary(self) -> None:
        source = pd.DataFrame(
            {
                "status": ["Active", "Active", "Inactive"],
                "hire_date": pd.to_datetime(["2024-01-01", "2023-01-01", "2022-01-01"]),
                "salary": [100000.0, 80000.0, 90000.0],
            }
        )

        metrics = calculate_hr_metrics(source, as_of=pd.Timestamp("2025-01-01"))

        self.assertEqual(metrics["headcount"], 2)
        self.assertEqual(metrics["departures"], 1)
        self.assertAlmostEqual(metrics["attrition_rate"], 1 / 3)
        expected_tenure = ((366 / 365.25) + (731 / 365.25)) / 2
        self.assertAlmostEqual(metrics["avg_tenure"], expected_tenure)
        self.assertEqual(metrics["avg_salary"], 90000.0)


if __name__ == "__main__":
    unittest.main()