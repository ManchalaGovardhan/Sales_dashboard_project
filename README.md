# Sales Overview

A local, interactive sales dashboard for exploring revenue, order volume, profitability, and sales mix. It uses Streamlit for the app, pandas for data validation and calculations, and Plotly for interactive charts.

## Run locally

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

The dashboard opens with example data so you can explore it immediately. Select **Upload CSV** in the sidebar to use a company export. Download `sales_template.csv` from the sidebar for the expected column names and example rows.

## CSV format

The file must have one row per order line and these columns:

| Column | Meaning |
| --- | --- |
| `order_id` | Order identifier; repeated across an order's line items is expected |
| `order_date` | Date the order was recorded |
| `product` | Product name |
| `category` | Product category |
| `region` | Sales region |
| `salesperson` | Person responsible for the sale |
| `net_sales` | Sales amount for the line |
| `line_cost` | Cost for the line |

Column names are case-insensitive and surrounding spaces are ignored. Dates must be parseable, and `net_sales` and `line_cost` must be numeric and nonnegative. Missing category, product, region, or salesperson values are grouped as **Unspecified**. Rows with missing order IDs, invalid dates, or invalid amounts are rejected with their CSV row numbers.

## Metric assumptions

- Net sales is the sum of `net_sales`; it is shown in the uploaded file's currency units without conversion.
- Orders counts distinct `order_id` values, so multiple line items in one order count once.
- Profit is the sum of `net_sales - line_cost`; margin is profit divided by net sales. Margin displays as unavailable when net sales are zero.
- The first version assumes rows represent completed sales and `net_sales` already reflects discounts. Tax, shipping, refunds, and cancellations are not adjusted separately.

Confirm these assumptions against your company's reporting rules before using the dashboard for financial reporting.