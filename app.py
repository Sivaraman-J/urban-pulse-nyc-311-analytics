import streamlit as st
import pandas as pd
import plotly.express as px


from sqlalchemy import text
from src.db_connection import get_engine
from src.ui_theme import configure_plotly_theme
from src.complaint_analytics import render_complaint_analytics
from src.agency_analytics import render_agency_analytics
from src.temporal_analytics import render_temporal_analytics
from src.resolution_analytics import render_resolution_analytics
from src.geographic_analytics import render_geographic_analytics


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Urban Pulse | NYC 311 Analytics",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded"
)
configure_plotly_theme()

# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

@st.cache_resource
def database_engine():
    return get_engine()


@st.cache_data(ttl=300)
def load_data():

    query = """
        SELECT
            unique_key,
            created_date,
            closed_date,
            complaint_type,
            agency,
            agency_name,
            borough,
            status,
            is_closed,
            resolution_hours,
            created_weekday,
            created_hour,
            latitude,
            longitude
        FROM service_requests
    """

    df = pd.read_sql(
        text(query),
        database_engine()
    )

    df["created_date"] = pd.to_datetime(
        df["created_date"]
    )

    df["resolution_hours"] = pd.to_numeric(
        df["resolution_hours"],
        errors="coerce"
    )

    return df


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

try:

    df = load_data()

except Exception:

    st.error(
        "Unable to connect to MySQL. "
        "Please verify the database configuration."
    )

    st.stop()


if df.empty:

    st.warning("No service request records available.")
    st.stop()


# --------------------------------------------------
# DASHBOARD HEADER
# --------------------------------------------------

st.title("🏙️ URBAN PULSE")

st.caption(
    "Citizen Complaint Intelligence & Resolution Analytics"
)

st.divider()


# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------
# PAGE NAVIGATION

st.sidebar.header("Navigation")

selected_page = st.sidebar.radio(
    "Select Page",
    [
        "Dashboard Overview",
        "Complaint Analytics",
        "Agency Analytics",
        "Temporal Analytics",
        "Resolution Analytics",
        "Geographic Analytics"
    ]
)

st.sidebar.divider()
st.sidebar.header("Dashboard Filters")

min_date = df["created_date"].min().date()
max_date = df["created_date"].max().date()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

borough_options = sorted(
    df["borough"].dropna().unique().tolist()
)

selected_boroughs = st.sidebar.multiselect(
    "Select Borough",
    options=borough_options
)

complaint_options = sorted(
    df["complaint_type"].dropna().unique().tolist()
)

selected_complaints = st.sidebar.multiselect(
    "Select Complaint Type",
    options=complaint_options
)


# --------------------------------------------------
# APPLY FILTERS
# --------------------------------------------------

filtered_df = df.copy()

if isinstance(date_range, (tuple, list)):

    if len(date_range) != 2:

        st.info("Please select a start and end date.")
        st.stop()

    start_date = pd.Timestamp(date_range[0])

    end_date = (
        pd.Timestamp(date_range[1])
        + pd.Timedelta(days=1)
    )

    filtered_df = filtered_df[
        (filtered_df["created_date"] >= start_date)
        &
        (filtered_df["created_date"] < end_date)
    ]


if selected_boroughs:

    filtered_df = filtered_df[
        filtered_df["borough"].isin(selected_boroughs)
    ]


if selected_complaints:

    filtered_df = filtered_df[
        filtered_df["complaint_type"].isin(
            selected_complaints
        )
    ]


if filtered_df.empty:

    st.warning("No records match the selected filters.")
    st.stop()

st.caption(
    f"Showing {len(filtered_df):,} service requests | "
    f"Created dates: "
    f"{filtered_df['created_date'].min():%d %b %Y} – "
    f"{filtered_df['created_date'].max():%d %b %Y}"
)

# --------------------------------------------------
# PAGE ROUTING
# --------------------------------------------------

if selected_page == "Complaint Analytics":

    render_complaint_analytics(filtered_df)

    st.stop()

elif selected_page == "Agency Analytics":

    render_agency_analytics(filtered_df)

    st.stop()
    
elif selected_page == "Temporal Analytics":

    render_temporal_analytics(filtered_df)
    st.stop()

elif selected_page == "Resolution Analytics":

    render_resolution_analytics(filtered_df)
    st.stop()   

elif selected_page == "Geographic Analytics":

    render_geographic_analytics(filtered_df)
    st.stop() 
    
# --------------------------------------------------
# KPI CALCULATIONS
# --------------------------------------------------

total_requests = filtered_df["unique_key"].nunique()

closed_requests = (
    filtered_df["is_closed"] == 1
).sum()

open_requests = (
    filtered_df["is_closed"] == 0
).sum()

closure_rate = (
    closed_requests / len(filtered_df) * 100
)

valid_resolution = filtered_df.loc[
    filtered_df["resolution_hours"].notna()
    & (filtered_df["resolution_hours"] >= 0),
    "resolution_hours"
]

median_resolution = (
    valid_resolution.median()
    if not valid_resolution.empty
    else None
)

over_72_percentage = (
    (valid_resolution > 72).mean() * 100
    if not valid_resolution.empty
    else None
)


# --------------------------------------------------
# DISPLAY FIVE KPIs
# --------------------------------------------------

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric(
    "Total Requests",
    f"{total_requests:,}",
    border=True
)

col2.metric(
    "Recorded Closure Rate",
    f"{closure_rate:.2f}%",
    border=True
)

col3.metric(
    "Open Requests",
    f"{open_requests:,}",
    border=True
)

col4.metric(
    "Median Resolution",
    f"{median_resolution:.2f} hrs"
    if median_resolution is not None
    else "N/A",
    border=True
)

col5.metric(
    "Over 72 Hours",
    f"{over_72_percentage:.2f}%"
    if over_72_percentage is not None
    else "N/A",
    border=True
)

st.caption(
    "Closure is based on recorded closure dates. "
    "Resolution KPIs use valid recorded durations only."
)

st.divider()


# --------------------------------------------------
# DAILY REQUEST TREND
# --------------------------------------------------

daily_trend = (
    filtered_df
    .groupby(filtered_df["created_date"].dt.date)
    .size()
    .reset_index(name="total_requests")
)

fig_daily = px.line(
    daily_trend,
    x="created_date",
    y="total_requests",
    markers=True,
    title="Daily Service Request Trend",
    labels={
        "created_date": "Date",
        "total_requests": "Requests"
    }
)

st.plotly_chart(fig_daily, theme=None)

st.caption(
    "The first and last extraction dates contain "
    "partial-day records and should not be directly "
    "compared with full-day volumes."
)

# --------------------------------------------------
# TOP COMPLAINTS AND BOROUGH DISTRIBUTION
# --------------------------------------------------

left_col, right_col = st.columns(2)

top_complaints = (
    filtered_df["complaint_type"]
    .value_counts()
    .head(10)
    .rename_axis("complaint_type")
    .reset_index(name="total_requests")
    .sort_values("total_requests")
)

fig_complaints = px.bar(
    top_complaints,
    x="total_requests",
    y="complaint_type",
    orientation="h",
    title="Top 10 Complaint Categories",
    labels={
        "complaint_type": "Complaint Type",
        "total_requests": "Requests"
    }
)

left_col.plotly_chart(fig_complaints,
    theme=None)


borough_distribution = (
    filtered_df["borough"]
    .value_counts()
    .rename_axis("borough")
    .reset_index(name="total_requests")
    .sort_values("total_requests")
)

fig_borough = px.bar(
    borough_distribution,
    x="total_requests",
    y="borough",
    orientation="h",
    title="Requests by Borough",
    labels={
        "borough": "Borough",
        "total_requests": "Requests"
    }
)

right_col.plotly_chart(fig_borough,
    theme=None)


# --------------------------------------------------
# STATUS DISTRIBUTION
# --------------------------------------------------

status_distribution = (
    filtered_df["status"]
    .value_counts()
    .rename_axis("status")
    .reset_index(name="total_requests")
)

fig_status = px.pie(
    status_distribution,
    names="status",
    values="total_requests",
    hole=0.4,
    title="Service Request Status Distribution"
)

st.plotly_chart(fig_status,
    theme=None)


# --------------------------------------------------
# FILTERED DATA PREVIEW
# --------------------------------------------------

st.subheader("Filtered Service Request Records")

st.write(
    f"Total matching records: {len(filtered_df):,}"
)

st.dataframe(
    filtered_df.head(100)
)

st.download_button(
    label="Download Filtered Data (CSV)",
    data=filtered_df.to_csv(index=False).encode("utf-8"),
    file_name="urban_pulse_filtered_data.csv",
    mime="text/csv"
)