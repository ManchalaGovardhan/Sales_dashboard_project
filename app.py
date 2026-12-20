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
    st.set_page_config(page_title="Sales Overview", page_icon="📊", layout="wide")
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

    st.sidebar.title("Sales dashboard")
    source_choice = st.sidebar.radio("Data source", ("Example data", "Upload CSV"), horizontal=True)
    if source_choice == "Example data":
        sample_path = Path(__file__).with_name("sales_template.csv")
        raw_data = pd.read_csv(sample_path)
        data, errors = validate_sales_data(raw_data)
    else:
        uploaded_file = st.sidebar.file_uploader("Upload sales CSV", type=("csv",))
        st.sidebar.download_button(
            "Download CSV template",
            data=(Path(__file__).with_name("sales_template.csv")).read_bytes(),
            file_name="sales_template.csv",
            mime="text/csv",
            width="stretch",
        )
        if uploaded_file is None:
            st.title("Sales overview")
            st.caption("Upload a sales export to explore performance.")
            st.info("Your CSV must include the columns shown in the downloadable template.")
            return
        data, errors = _load_csv(uploaded_file)

    if errors:
        st.error("The sales data could not be loaded.")
        for error in errors:
            st.write(f"- {error}")
        return

    assert data is not None
    _render_dashboard(data)


if __name__ == "__main__":
    main()