import streamlit as st
import plotly.express as px


def render_agency_analytics(df):

    st.header("Agency Analytics")

    st.caption(
        "Analysis of agency workload and recorded "
        "service request resolution duration."
    )

    # --------------------------------------------------
    # TASK 03 - AGENCY WORKLOAD DISTRIBUTION
    # --------------------------------------------------

    st.subheader("Agency Workload Distribution")

    agency_workload = (
        df[df["agency"].notna()]
        .groupby(
            ["agency", "agency_name"],
            dropna=False
        )
        .agg(
            total_requests=("unique_key", "size")
        )
        .reset_index()
        .sort_values(
            "total_requests",
            ascending=False
        )
    )

    agency_workload["workload_percentage"] = (
        agency_workload["total_requests"]
        / len(df) * 100
    ).round(2)

    if agency_workload.empty:

        st.info("No agency records available.")

    else:

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Agencies",
            agency_workload["agency"].nunique()
        )

        col2.metric(
            "Highest Workload Agency",
            agency_workload.iloc[0]["agency"]
        )

        col3.metric(
            "Highest Request Volume",
            f'{agency_workload.iloc[0]["total_requests"]:,}'
        )

        fig_workload = px.bar(
            agency_workload.sort_values(
                "total_requests"
            ),
            x="total_requests",
            y="agency",
            orientation="h",
            text="total_requests",
            hover_data=[
                "agency_name",
                "workload_percentage"
            ],
            labels={
                "agency": "Agency",
                "total_requests": "Number of Requests"
            },
            color_discrete_sequence=["#2563EB"]
        )

        fig_workload.update_layout(height=500)

        st.plotly_chart(fig_workload, theme=None)

        st.dataframe(
            agency_workload,
            hide_index=True
        )

    st.caption(
        "Request volume represents recorded workload, "
        "not agency productivity or service quality."
    )

    st.divider()


    # --------------------------------------------------
    # TASK 10 - MEDIAN RESOLUTION DURATION BY AGENCY
    # --------------------------------------------------

    st.subheader("Median Resolution Duration by Agency")

    valid_df = df[
        df["agency"].notna()
        & df["resolution_hours"].notna()
        & (df["resolution_hours"] >= 0)
    ].copy()

    agency_resolution = (
        valid_df.groupby(
            ["agency", "agency_name"],
            dropna=False
        )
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
    agency_resolution = agency_resolution[
        agency_resolution["valid_resolution_records"] >= 10
    ]

    agency_resolution = agency_resolution.sort_values(
        "median_resolution_hours",
        ascending=False
    )

    if agency_resolution.empty:

        st.info(
            "No agencies meet the minimum requirement "
            "of 10 valid resolution records."
        )

    else:

        fig_resolution = px.bar(
            agency_resolution.sort_values(
                "median_resolution_hours"
            ),
            x="median_resolution_hours",
            y="agency",
            orientation="h",
            hover_data=[
                "agency_name",
                "valid_resolution_records",
                "mean_resolution_hours"
            ],
            labels={
                "agency": "Agency",
                "median_resolution_hours": "Median Duration (Hours)"
            },
            color_discrete_sequence=["#F97316"]
        )

        fig_resolution.update_layout(height=500)

        st.plotly_chart(fig_resolution, theme=None)

        st.dataframe(
            agency_resolution.round(2),
            hide_index=True
        )

    st.caption(
        "Only agencies with at least 10 valid resolution "
        "records are included. Differences in complaint "
        "complexity should be considered when comparing agencies."
    )