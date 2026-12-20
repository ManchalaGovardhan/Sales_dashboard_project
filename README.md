# HR Team Overview

A local, interactive HR dashboard for exploring headcount, attrition, tenure, salary, and performance. It uses Streamlit for the app, pandas for data validation and calculations, and Plotly for interactive charts.

## Run locally

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

The dashboard opens with example employee data so you can explore it immediately. Select **Upload CSV** in the sidebar to use a company export. Download `hr_template.csv` from the sidebar for the expected column names and example rows.

## CSV format

The file must have one row per employee and these columns:

| Column | Meaning |
| --- | --- |
| `employee_id` | Unique employee identifier |
| `employee_name` | Employee name |
| `department` | Department |
| `role` | Job title or role |
| `location` | Work location |
| `hire_date` | Date the employee was hired |
| `status` | `Active` or `Inactive` |
| `employment_type` | For example, `Full-time` or `Contract` |
| `salary` | Annual salary in the file's currency units |
| `performance_rating` | Numeric rating from 1 to 5 |

Column names are case-insensitive and surrounding spaces are ignored. Dates must be parseable, salary must be numeric and nonnegative, and performance ratings must be from 1 to 5. Missing text values are grouped as **Unspecified**. Rows with missing employee IDs, invalid dates, invalid salary or rating values, or unsupported statuses are rejected with their CSV row numbers.

## Metric assumptions

- Active headcount counts rows whose status is `Active`.
- Departures counts rows whose status is `Inactive`.
- Attrition is departures divided by all employees in the filtered table.
- Average tenure is calculated for active employees using the current date.
- Average salary is calculated for active employees and shown in the uploaded file's currency units without conversion.
- The dashboard does not infer employee exits, leave reasons, or compensation changes from the source data.

Confirm these assumptions against your company's HR reporting rules before using the dashboard for workforce reporting.