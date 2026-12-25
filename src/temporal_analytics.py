import streamlit as st
import pandas as pd
import plotly.express as px


def render_temporal_analytics(df):

    st.header("Temporal Analytics")

    st.caption(
        "Analysis of service request demand across "
        "months, dates, weekdays and hours."
    )

    # --------------------------------------------------
    # TASK 05 - MONTHLY REQUEST TREND
    # --------------------------------------------------

    st.subheader("Monthly Request Trend")

    monthly_trend = (
        df.groupby(
            df["created_date"].dt.to_period("M")
        )
        .size()
        .reset_index(name="total_requests")
        .rename(columns={"created_date": "request_month"})
    )

    monthly_trend["request_month"] = (
        monthly_trend["request_month"].astype(str)
    )

    fig_monthly = px.bar(
        monthly_trend,
        x="request_month",
        y="total_requests",
        text="total_requests",
        labels={
            "request_month": "Month",
            "total_requests": "Number of Requests"
        },
        color_discrete_sequence=["#2563EB"]
    )

    st.plotly_chart(fig_monthly, theme=None)

    st.dataframe(
        monthly_trend,
        hide_index=True
    )

    if len(monthly_trend) == 1:

        st.info(
            "The selected dataset contains only one month. "
            "Month-on-month trends and seasonality "
            "cannot be evaluated."
        )

    st.divider()


    # --------------------------------------------------
    # TASK 05 - DAILY REQUEST TREND
    # --------------------------------------------------

    st.subheader("Daily Request Trend")

    daily_trend = (
        df.groupby(
            df["created_date"].dt.normalize()
        )
        .size()
        .reset_index(name="total_requests")
        .rename(columns={"created_date": "request_date"})
        .sort_values("request_date")
    )

    fig_daily = px.line(
        daily_trend,
        x="request_date",
        y="total_requests",
        markers=True,
        labels={
            "request_date": "Date",
            "total_requests": "Number of Requests"
        },
        color_discrete_sequence=["#2563EB"]
    )

    st.plotly_chart(fig_daily, theme=None)

    st.caption(
        "November 16 and November 25 are partial-day "
        "boundaries of the original extraction window. "
        "They should not be directly compared with "
        "full-day volumes."
    )

    st.divider()


    # --------------------------------------------------
    # TASK 06.1 - WEEKDAY DISTRIBUTION
    # --------------------------------------------------

    st.subheader("Weekday Request Distribution")

    weekday_order = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday"
    ]

    weekday_distribution = (
        df["created_date"]
        .dt.day_name()
        .value_counts()
        .reindex(weekday_order, fill_value=0)
        .rename_axis("weekday")
        .reset_index(name="total_requests")
    )

    fig_weekday = px.bar(
        weekday_distribution,
        x="weekday",
        y="total_requests",
        text="total_requests",
        category_orders={
            "weekday": weekday_order
        },
        labels={
            "weekday": "Day of the Week",
            "total_requests": "Number of Requests"
        },
        color_discrete_sequence=["#0D9488"]
    )

    st.plotly_chart(fig_weekday, theme=None)

    st.caption(
        "Weekday totals reflect unequal numbers of observed "
        "calendar days in the extraction window. They do not "
        "establish a recurring weekly demand pattern."
    )

    st.divider()


    # --------------------------------------------------
    # TASK 06.2 - HOURLY DISTRIBUTION
    # --------------------------------------------------

    st.subheader("Hourly Request Distribution")

    created_hour = pd.to_numeric(
        df["created_hour"],
        errors="coerce"
    )

    hourly_distribution = (
        created_hour
        .value_counts()
        .reindex(range(24), fill_value=0)
        .rename_axis("hour")
        .reset_index(name="total_requests")
    )

    fig_hourly = px.bar(
        hourly_distribution,
        x="hour",
        y="total_requests",
        labels={
            "hour": "Hour of the Day",
            "total_requests": "Number of Requests"
        },
        color_discrete_sequence=["#7C3AED"]
    )

    fig_hourly.update_xaxes(
        tickmode="linear",
        dtick=1
    )

    st.plotly_chart(fig_hourly, theme=None)

    st.caption(
        "Hourly demand represents recorded request "
        "creation times, not necessarily incident "
        "occurrence times."
    )


    # --------------------------------------------------
    # DETAILED ANALYSIS TABLES
    # --------------------------------------------------

    with st.expander("View Detailed Temporal Analysis"):

        st.write("Daily Request Counts")

        st.dataframe(
            daily_trend,
            hide_index=True
        )

        st.write("Weekday Request Counts")

        st.dataframe(
            weekday_distribution,
            hide_index=True
        )

        st.write("Hourly Request Counts")

        st.dataframe(
            hourly_distribution,
            hide_index=True
        )