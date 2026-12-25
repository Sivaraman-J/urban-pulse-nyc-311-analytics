import streamlit as st
import plotly.express as px


def render_complaint_analytics(df):

    st.header("Complaint Analytics")

    st.caption(
        "Analysis of complaint volume, resolution duration "
        "and potential operational priorities."
    )

    # --------------------------------------------------
    # TASK 02 - TOP 10 COMPLAINT CATEGORIES
    # --------------------------------------------------

    st.subheader("Top 10 Complaint Categories")

    top_complaints = (
        df["complaint_type"]
        .dropna()
        .value_counts()
        .head(10)
        .rename_axis("complaint_type")
        .reset_index(name="total_requests")
    )

    fig_top = px.bar(
        top_complaints.sort_values("total_requests"),
        x="total_requests",
        y="complaint_type",
        orientation="h",
        text="total_requests",
        labels={
            "total_requests": "Number of Requests",
            "complaint_type": "Complaint Category"
        },
        color="total_requests",
        color_continuous_scale="Blues"
    )

    fig_top.update_layout(
        coloraxis_showscale=False
    )

    st.plotly_chart(fig_top, theme=None)

    st.dataframe(
        top_complaints,
        hide_index=True
    )

    st.divider()


    # --------------------------------------------------
    # TASK 09 - MEDIAN RESOLUTION DURATION
    # --------------------------------------------------

    st.subheader(
        "Top 15 Categories by Median Resolution Duration"
    )

    valid_df = df[
        df["resolution_hours"].notna()
        & (df["resolution_hours"] >= 0)
    ].copy()

    category_resolution = (
        valid_df.groupby("complaint_type")
        .agg(
            valid_resolution_records=(
                "resolution_hours", "count"
            ),
            mean_resolution_hours=(
                "resolution_hours", "mean"
            ),
            median_resolution_hours=(
                "resolution_hours", "median"
            )
        )
        .reset_index()
    )

    # Same minimum threshold as Notebook 04
    category_resolution = category_resolution[
        category_resolution["valid_resolution_records"] >= 10
    ]

    category_resolution = (
        category_resolution
        .sort_values(
            "median_resolution_hours",
            ascending=False
        )
        .head(15)
    )

    if category_resolution.empty:

        st.info(
            "No complaint categories meet the minimum "
            "requirement of 10 valid resolution records."
        )

    else:

        fig_resolution = px.bar(
            category_resolution.sort_values(
                "median_resolution_hours"
            ),
            x="median_resolution_hours",
            y="complaint_type",
            orientation="h",
            color="median_resolution_hours",
            color_continuous_scale="Oranges",
            hover_data=[
                "valid_resolution_records",
                "mean_resolution_hours"
            ],
            labels={
                "median_resolution_hours": "Median Duration (Hours)",
                "complaint_type": "Complaint Category"
            }
        )

        fig_resolution.update_layout(
            coloraxis_showscale=False,
            height=550
        )

        st.plotly_chart(fig_resolution, theme=None)

        st.dataframe(
            category_resolution.round(2),
            hide_index=True
        )

    st.caption(
        "Only categories with at least 10 valid resolution "
        "records are included."
    )

    st.divider()


    # --------------------------------------------------
    # TASK 15 - HIGH VOLUME AND LONG RESOLUTION TIME
    # --------------------------------------------------

    st.subheader("High-Volume Categories with Long Resolution Time")

    category_df = df[
        df["complaint_type"].notna()
        & df["complaint_type"].str.strip().ne("")
    ].copy()

    # Exclude invalid durations from duration calculations
    category_df.loc[
        category_df["resolution_hours"] < 0,
        "resolution_hours"
    ] = None

    priority_df = (
        category_df.groupby("complaint_type")
        .agg(
            total_requests=("unique_key", "size"),
            valid_resolution_records=(
                "resolution_hours", "count"
            ),
            mean_resolution_hours=(
                "resolution_hours", "mean"
            ),
            median_resolution_hours=(
                "resolution_hours", "median"
            )
        )
        .reset_index()
    )

    # Same thresholds as Notebook 04
    priority_df = priority_df[
        (priority_df["total_requests"] >= 100)
        &
        (priority_df["valid_resolution_records"] >= 10)
    ]

    priority_df = (
        priority_df.sort_values(
            [
                "median_resolution_hours",
                "total_requests"
            ],
            ascending=[False, False]
        )
        .head(20)
    )

    if priority_df.empty:

        st.info(
            "No complaint categories meet the selected "
            "volume and resolution sample thresholds."
        )

    else:

        fig_priority = px.scatter(
            priority_df,
            x="total_requests",
            y="median_resolution_hours",
            size="valid_resolution_records",
            color="median_resolution_hours",
            hover_name="complaint_type",
            hover_data=[
                "valid_resolution_records",
                "mean_resolution_hours"
            ],
            color_continuous_scale="Oranges",
            size_max=45,
            labels={
                "total_requests": "Total Requests",
                "median_resolution_hours": "Median Duration (Hours)",
                "valid_resolution_records": "Valid Resolution Records"
            }
        )

        st.plotly_chart(fig_priority, theme=None)

        st.dataframe(
            priority_df.round(2),
            hide_index=True
        )

    st.caption(
        "Minimum 100 requests and 10 valid resolution "
        "records per category. These are project-defined "
        "screening thresholds."
    )