from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


REQUIRED_COLUMNS = (
    "order_id",
    "order_date",
    "product",
    "category",
    "region",
    "salesperson",
    "net_sales",
    "line_cost",
)
TEXT_COLUMNS = ("order_id", "product", "category", "region", "salesperson")
MONEY_COLUMNS = ("net_sales", "line_cost")

HR_REQUIRED_COLUMNS = (
    "employee_id",
    "employee_name",
    "department",
    "role",
    "location",
    "hire_date",
    "status",
    "employment_type",
    "salary",
    "performance_rating",
)
HR_TEXT_COLUMNS = (
    "employee_id",
    "employee_name",
    "department",
    "role",
    "location",
    "status",
    "employment_type",
)


def validate_sales_data(data: pd.DataFrame) -> tuple[pd.DataFrame | None, list[str]]:
    """Normalize a CSV-shaped sales table and return actionable validation errors."""
    normalized = data.copy()
    normalized.columns = [str(column).strip().lower() for column in normalized.columns]

    duplicate_columns = normalized.columns[normalized.columns.duplicated()].unique().tolist()
    if duplicate_columns:
        return None, [f"Duplicate column names after normalization: {', '.join(duplicate_columns)}."]

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in normalized.columns]
    if missing_columns:
        return None, [f"Missing required columns: {', '.join(missing_columns)}."]

    if normalized.empty:
        return None, ["The CSV has headers but no sales rows."]

    errors: list[str] = []
    for column in TEXT_COLUMNS:
        normalized[column] = normalized[column].astype("string").str.strip()

    missing_ids = normalized["order_id"].isna() | normalized["order_id"].eq("")
    if missing_ids.any():
        errors.append(_row_error("order_id is missing", missing_ids))

    normalized["order_date"] = pd.to_datetime(normalized["order_date"], errors="coerce")
    invalid_dates = normalized["order_date"].isna()
    if invalid_dates.any():
        errors.append(_row_error("order_date is missing or invalid", invalid_dates))

    for column in MONEY_COLUMNS:
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce")
        invalid_values = normalized[column].isna() | ~normalized[column].map(_is_finite)
        if invalid_values.any():
            errors.append(_row_error(f"{column} is missing or not numeric", invalid_values))
        elif normalized[column].lt(0).any():
            errors.append(f"{column} cannot be negative; include completed sales only.")

    if errors:
        return None, errors

    for column in ("product", "category", "region", "salesperson"):
        normalized[column] = normalized[column].fillna("Unspecified").replace("", "Unspecified")

    return normalized, []


def _is_finite(value: object) -> bool:
    return pd.notna(value) and value not in (float("inf"), float("-inf"))


def _row_error(message: str, invalid_rows: pd.Series) -> str:
    row_numbers = (invalid_rows[invalid_rows].index + 2).tolist()
    shown_rows = ", ".join(str(row) for row in row_numbers[:8])
    remainder = " and more" if len(row_numbers) > 8 else ""
    return f"{message} on CSV row(s) {shown_rows}{remainder}."


def calculate_metrics(data: pd.DataFrame) -> dict[str, float | int | None]:
    """Calculate dashboard totals from an already validated and filtered table."""
    sales = float(data["net_sales"].sum())
    profit = float((data["net_sales"] - data["line_cost"]).sum())
    return {
        "net_sales": sales,
        "orders": int(data["order_id"].nunique()),
        "profit": profit,
        "margin": profit / sales if sales else None,
    }


def _aggregate(data: pd.DataFrame, column: str) -> pd.DataFrame:
    return (
        data.groupby(column, as_index=False, observed=True)["net_sales"]
        .sum()
        .sort_values("net_sales", ascending=False)
    )


def _load_csv(source: BytesIO) -> tuple[pd.DataFrame | None, list[str]]:
    try:
        return validate_sales_data(pd.read_csv(source))
    except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as error:
        return None, [f"Could not read this CSV: {error}"]


def validate_hr_data(data: pd.DataFrame) -> tuple[pd.DataFrame | None, list[str]]:
    """Normalize a CSV-shaped employee table and return actionable validation errors."""
    normalized = data.copy()
    normalized.columns = [str(column).strip().lower() for column in normalized.columns]

    duplicate_columns = normalized.columns[normalized.columns.duplicated()].unique().tolist()
    if duplicate_columns:
        return None, [f"Duplicate column names after normalization: {', '.join(duplicate_columns)}."]

    missing_columns = [column for column in HR_REQUIRED_COLUMNS if column not in normalized.columns]
    if missing_columns:
        return None, [f"Missing required columns: {', '.join(missing_columns)}."]

    if normalized.empty:
        return None, ["The CSV has headers but no employee rows."]

    errors: list[str] = []
    for column in HR_TEXT_COLUMNS:
        normalized[column] = normalized[column].astype("string").str.strip()

    missing_ids = normalized["employee_id"].isna() | normalized["employee_id"].eq("")
    if missing_ids.any():
        errors.append(_row_error("employee_id is missing", missing_ids))

    normalized["hire_date"] = pd.to_datetime(normalized["hire_date"], errors="coerce")
    invalid_dates = normalized["hire_date"].isna()
    if invalid_dates.any():
        errors.append(_row_error("hire_date is missing or invalid", invalid_dates))

    normalized["salary"] = pd.to_numeric(normalized["salary"], errors="coerce")
    invalid_salaries = normalized["salary"].isna() | ~normalized["salary"].map(_is_finite)
    if invalid_salaries.any():
        errors.append(_row_error("salary is missing or not numeric", invalid_salaries))
    elif normalized["salary"].lt(0).any():
        errors.append("salary cannot be negative.")

    normalized["performance_rating"] = pd.to_numeric(
        normalized["performance_rating"], errors="coerce"
    )
    invalid_ratings = (
        normalized["performance_rating"].isna()
        | ~normalized["performance_rating"].map(_is_finite)
        | normalized["performance_rating"].lt(1)
        | normalized["performance_rating"].gt(5)
    )
    if invalid_ratings.any():
        errors.append(_row_error("performance_rating must be numeric from 1 to 5", invalid_ratings))

    normalized["status"] = normalized["status"].str.lower()
    invalid_statuses = ~normalized["status"].isin(("active", "inactive"))
    if invalid_statuses.any():
        errors.append(_row_error("status must be Active or Inactive", invalid_statuses))

    if errors:
        return None, errors

    for column in HR_TEXT_COLUMNS:
        normalized[column] = normalized[column].fillna("Unspecified").replace("", "Unspecified")

    normalized["status"] = normalized["status"].str.capitalize()
    normalized["employment_type"] = normalized["employment_type"].str.title()
    normalized["performance_rating"] = normalized["performance_rating"].astype(float)
    return normalized, []


def calculate_hr_metrics(
    data: pd.DataFrame, as_of: pd.Timestamp | None = None
) -> dict[str, float | int | None]:
    """Calculate workforce metrics from an already validated and filtered table."""
    active = data.loc[data["status"].eq("Active")]
    inactive = data.loc[data["status"].eq("Inactive")]
    reference_date = as_of or pd.Timestamp.today().normalize()
    tenure = (reference_date - active["hire_date"]).dt.days / 365.25

    return {
        "headcount": int(len(active)),
        "departures": int(len(inactive)),
        "attrition_rate": (
            len(inactive) / len(data) if len(data) else None
        ),
        "avg_tenure": float(tenure.mean()) if not tenure.empty else None,
        "avg_salary": float(active["salary"].mean()) if not active.empty else None,
    }


def _load_hr_csv(source: BytesIO) -> tuple[pd.DataFrame | None, list[str]]:
    try:
        return validate_hr_data(pd.read_csv(source))
    except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as error:
        return None, [f"Could not read this CSV: {error}"]


def _render_hr_dashboard(data: pd.DataFrame) -> None:
    st.title("HR team overview")
    st.caption("A clear view of headcount, workforce mix, tenure, and performance.")

    with st.sidebar:
        st.subheader("Filters")
        earliest = data["hire_date"].min().date()
        latest = data["hire_date"].max().date()
        selected_dates = st.date_input(
            "Hire date",
            value=(earliest, latest),
            min_value=earliest,
            max_value=latest,
        )
        departments = st.multiselect(
            "Department",
            sorted(data["department"].unique()),
            default=sorted(data["department"].unique()),
        )
        locations = st.multiselect(
            "Location",
            sorted(data["location"].unique()),
            default=sorted(data["location"].unique()),
        )
        employment_types = st.multiselect(
            "Employment type",
            sorted(data["employment_type"].unique()),
            default=sorted(data["employment_type"].unique()),
        )
        statuses = st.multiselect(
            "Status",
            sorted(data["status"].unique()),
            default=sorted(data["status"].unique()),
        )

    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
    else:
        start_date = end_date = selected_dates

    filtered = data.loc[
        data["hire_date"].dt.date.between(start_date, end_date)
        & data["department"].isin(departments)
        & data["location"].isin(locations)
        & data["employment_type"].isin(employment_types)
        & data["status"].isin(statuses)
    ]

    if filtered.empty:
        st.info("No employees match these filters. Adjust the selections in the sidebar.")
        return

    metrics = calculate_hr_metrics(filtered)
    columns = st.columns(5)
    columns[0].metric("Active headcount", f"{metrics['headcount']:,}")
    columns[1].metric("Departures", f"{metrics['departures']:,}")
    attrition = metrics["attrition_rate"]
    columns[2].metric("Attrition", f"{attrition:.1%}" if attrition is not None else "N/A")
    tenure = metrics["avg_tenure"]
    columns[3].metric("Avg tenure", f"{tenure:.1f} yrs" if tenure is not None else "N/A")
    salary = metrics["avg_salary"]
    columns[4].metric("Avg active salary", f"{salary:,.0f}" if salary is not None else "N/A")

    left, right = st.columns(2)
    with left:
        department_counts = (
            filtered.loc[filtered["status"].eq("Active")]
            .groupby("department", as_index=False)
            .size()
            .sort_values("size", ascending=False)
        )
        department_chart = px.bar(
            department_counts,
            x="department",
            y="size",
            title="Active headcount by department",
            labels={"department": "Department", "size": "Employees"},
            color="size",
            color_continuous_scale=["#c7ded8", "#16745b"],
        )
        department_chart.update_layout(
            coloraxis_showscale=False,
            margin=dict(t=55, b=10, l=10, r=10),
        )
        st.plotly_chart(department_chart, width="stretch")

    with right:
        hires = (
            filtered.assign(hire_month=filtered["hire_date"].dt.to_period("M").dt.to_timestamp())
            .groupby("hire_month", as_index=False)
            .size()
        )
        hiring_chart = px.line(
            hires,
            x="hire_month",
            y="size",
            markers=True,
            title="Hiring trend",
            labels={"hire_month": "Hire month", "size": "Employees hired"},
        )
        hiring_chart.update_layout(
            hovermode="x unified",
            margin=dict(t=55, b=10, l=10, r=10),
        )
        st.plotly_chart(hiring_chart, width="stretch")

    lower_left, lower_right = st.columns(2)
    with lower_left:
        salaries = (
            filtered.loc[filtered["status"].eq("Active")]
            .groupby("department", as_index=False)["salary"]
            .mean()
            .sort_values("salary", ascending=False)
        )
        salary_chart = px.bar(
            salaries,
            x="salary",
            y="department",
            orientation="h",
            title="Average active salary by department",
            labels={"salary": "Average salary", "department": "Department"},
            color="salary",
            color_continuous_scale=["#c7ded8", "#16745b"],
        )
        salary_chart.update_layout(
            coloraxis_showscale=False,
            margin=dict(t=55, b=10, l=10, r=10),
            yaxis_title=None,
        )
        st.plotly_chart(salary_chart, width="stretch")

    with lower_right:
        ratings = (
            filtered.groupby("performance_rating", as_index=False)
            .size()
            .sort_values("performance_rating")
        )
        rating_chart = px.bar(
            ratings,
            x="performance_rating",
            y="size",
            title="Performance rating distribution",
            labels={"performance_rating": "Rating (1-5)", "size": "Employees"},
            color="size",
            color_continuous_scale=["#c7ded8", "#16745b"],
        )
        rating_chart.update_layout(
            coloraxis_showscale=False,
            margin=dict(t=55, b=10, l=10, r=10),
        )
        st.plotly_chart(rating_chart, width="stretch")


def _render_dashboard(data: pd.DataFrame) -> None:
    st.title("Sales overview")
    st.caption("A clear view of revenue, profitability, and sales mix.")

    with st.sidebar:
        st.subheader("Filters")
        earliest = data["order_date"].min().date()
        latest = data["order_date"].max().date()
        selected_dates = st.date_input(
            "Order date",
            value=(earliest, latest),
            min_value=earliest,
            max_value=latest,
        )
        categories = st.multiselect("Category", sorted(data["category"].unique()), default=sorted(data["category"].unique()))
        regions = st.multiselect("Region", sorted(data["region"].unique()), default=sorted(data["region"].unique()))
        salespeople = st.multiselect(
            "Salesperson", sorted(data["salesperson"].unique()), default=sorted(data["salesperson"].unique())
        )

    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
    else:
        start_date = end_date = selected_dates

    filtered = data.loc[
        data["order_date"].dt.date.between(start_date, end_date)
        & data["category"].isin(categories)
        & data["region"].isin(regions)
        & data["salesperson"].isin(salespeople)
    ]

    if filtered.empty:
        st.info("No sales match these filters. Adjust the selections in the sidebar.")
        return

    metrics = calculate_metrics(filtered)
    columns = st.columns(4)
    columns[0].metric("Net sales", f"{metrics['net_sales']:,.2f}", help="In the currency units used by the uploaded file.")
    columns[1].metric("Orders", f"{metrics['orders']:,}")
    columns[2].metric("Profit", f"{metrics['profit']:,.2f}", help="Net sales minus line cost.")
    margin = metrics["margin"]
    columns[3].metric("Margin", f"{margin:.1%}" if margin is not None else "N/A")

    day_span = (filtered["order_date"].max() - filtered["order_date"].min()).days
    period = filtered["order_date"].dt.to_period("D" if day_span <= 60 else "M").dt.to_timestamp()
    trend = filtered.assign(period=period).groupby("period", as_index=False)["net_sales"].sum()

    left, right = st.columns(2)
    with left:
        line_chart = px.line(
            trend,
            x="period",
            y="net_sales",
            markers=True,
            title="Net sales over time",
            labels={"period": "Date", "net_sales": "Net sales (file currency units)"},
        )
        line_chart.update_layout(hovermode="x unified", margin=dict(t=55, b=10, l=10, r=10))
        st.plotly_chart(line_chart, width="stretch")
    with right:
        category_chart = px.pie(
            _aggregate(filtered, "category"),
            names="category",
            values="net_sales",
            hole=0.42,
            title="Sales mix by category",
        )
        category_chart.update_traces(textposition="inside", textinfo="percent")
        category_chart.update_layout(margin=dict(t=55, b=10, l=10, r=10), legend_title_text="Category")
        st.plotly_chart(category_chart, width="stretch")

    lower_left, lower_right = st.columns(2)
    with lower_left:
        region_chart = px.pie(
            _aggregate(filtered, "region"),
            names="region",
            values="net_sales",
            hole=0.42,
            title="Sales mix by region",
        )
        region_chart.update_traces(textposition="inside", textinfo="percent")
        region_chart.update_layout(margin=dict(t=55, b=10, l=10, r=10), legend_title_text="Region")
        st.plotly_chart(region_chart, width="stretch")
    with lower_right:
        people = _aggregate(filtered, "salesperson").sort_values("net_sales")
        salesperson_chart = px.bar(
            people,
            x="net_sales",
            y="salesperson",
            orientation="h",
            title="Net sales by salesperson",
            labels={"net_sales": "Net sales (file currency units)", "salesperson": "Salesperson"},
            color="net_sales",
            color_continuous_scale=["#b7d9c9", "#16745b"],
        )
        salesperson_chart.update_layout(
            coloraxis_showscale=False,
            margin=dict(t=55, b=10, l=10, r=10),
            yaxis_title=None,
        )
        st.plotly_chart(salesperson_chart, width="stretch")


def main() -> None:
    st.set_page_config(page_title="HR Team Overview", page_icon="👥", layout="wide")
    st.markdown(
        """
        <style>
        .stApp { background: #f3f6f2; }
        h1, h2, h3 { color: #173c32; font-family: Georgia, serif; }
        [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #dce5dc;
            border-left: 4px solid #16745b;
            border-radius: 4px;
            padding: 14px 16px;
        }
        [data-testid="stSidebar"] { background: #e7eee8; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.title("HR team dashboard")
    source_choice = st.sidebar.radio("Data source", ("Example data", "Upload CSV"), horizontal=True)
    if source_choice == "Example data":
        sample_path = Path(__file__).with_name("hr_template.csv")
        raw_data = pd.read_csv(sample_path)
        data, errors = validate_hr_data(raw_data)
    else:
        uploaded_file = st.sidebar.file_uploader("Upload employee CSV", type=("csv",))
        st.sidebar.download_button(
            "Download CSV template",
            data=(Path(__file__).with_name("hr_template.csv")).read_bytes(),
            file_name="hr_template.csv",
            mime="text/csv",
            width="stretch",
        )
        if uploaded_file is None:
            st.title("HR team overview")
            st.caption("Upload an employee export to explore workforce health.")
            st.info("Your CSV must include the columns shown in the downloadable template.")
            return
        data, errors = _load_hr_csv(uploaded_file)

    if errors:
        st.error("The employee data could not be loaded.")
        for error in errors:
            st.write(f"- {error}")
        return

    assert data is not None
    _render_hr_dashboard(data)


if __name__ == "__main__":
    main()