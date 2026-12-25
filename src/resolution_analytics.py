import streamlit as st
import pandas as pd
import plotly.express as px


def render_resolution_analytics(df):

    st.header("Resolution Analytics")

    st.caption(
        "Analysis of recorded closure, resolution duration, "
        "statistical distributions and outliers."
    )

    # --------------------------------------------------
    # TASK 07 - REQUEST STATUS DISTRIBUTION
    # --------------------------------------------------

    st.subheader("Request Status Distribution")

    status_distribution = (
        df["status"]
        .fillna("Unspecified")
        .value_counts()
        .rename_axis("status")
        .reset_index(name="total_requests")
    )

    status_distribution["percentage"] = (
        status_distribution["total_requests"]
        / len(df) * 100
    ).round(2)

    col1, col2 = st.columns(2)

    fig_status = px.pie(
        status_distribution,
        names="status",
        values="total_requests",
        hole=0.45,
        title="Request Status Distribution"
    )

    col1.plotly_chart(fig_status, theme=None)

    with col2:

        st.dataframe(
            status_distribution,
            hide_index=True
        )

    st.caption(
        "Status represents the standardized request "
        "classification from the data cleaning stage."
    )

    st.divider()


    # --------------------------------------------------
    # PREPARE VALID RESOLUTION DATA
    # --------------------------------------------------

    valid_resolution = df.loc[
        df["resolution_hours"].notna()
        & (df["resolution_hours"] >= 0),
        "resolution_hours"
    ]

    valid_count = len(valid_resolution)

    missing_count = (
        len(df) - valid_count
    )


    # --------------------------------------------------
    # TASK 08 - DESCRIPTIVE STATISTICS
    # --------------------------------------------------

    st.subheader("Descriptive Statistics")

    if not valid_resolution.empty:

        mean_hours = valid_resolution.mean()
        median_hours = valid_resolution.median()

        min_hours = valid_resolution.min()
        max_hours = valid_resolution.max()

        range_hours = max_hours - min_hours

        # Population statistics to match MySQL
        std_hours = valid_resolution.std(ddof=0)
        variance_hours = valid_resolution.var(ddof=0)

        q1 = valid_resolution.quantile(0.25)
        q3 = valid_resolution.quantile(0.75)

        iqr = q3 - q1

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Valid Durations",
            f"{valid_count:,}"
        )

        col2.metric(
            "Mean Duration",
            f"{mean_hours:.2f} hrs"
        )

        col3.metric(
            "Median Duration",
            f"{median_hours:.2f} hrs"
        )

        col4.metric(
            "Maximum Duration",
            f"{max_hours:.2f} hrs"
        )

        stats_df = pd.DataFrame({
            "Statistic": [
                "Valid Resolution Records",
                "Missing / Invalid Duration Records",
                "Mean (Hours)",
                "Median (Hours)",
                "Minimum (Hours)",
                "Maximum (Hours)",
                "Range (Hours)",
                "Population Standard Deviation (Hours)",
                "Population Variance (Hours²)",
                "First Quartile - Q1 (Hours)",
                "Third Quartile - Q3 (Hours)",
                "Interquartile Range (Hours)"
            ],
            "Value": [
                valid_count,
                missing_count,
                mean_hours,
                median_hours,
                min_hours,
                max_hours,
                range_hours,
                std_hours,
                variance_hours,
                q1,
                q3,
                iqr
            ]
        })

        st.dataframe(
            stats_df.round(2),
            hide_index=True
        )

        st.divider()


        # --------------------------------------------------
        # TASK 11 - IQR OUTLIER INVESTIGATION
        # --------------------------------------------------

        st.subheader("IQR-Based Outlier Investigation")

        lower_fence = q1 - 1.5 * iqr
        upper_fence = q3 + 1.5 * iqr

        lower_outliers = valid_resolution[
            valid_resolution < lower_fence
        ]

        upper_outliers = valid_resolution[
            valid_resolution > upper_fence
        ]

        total_outliers = (
            len(lower_outliers)
            + len(upper_outliers)
        )

        outlier_percentage = (
            total_outliers / valid_count * 100
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "IQR",
            f"{iqr:.2f} hrs"
        )

        col2.metric(
            "Upper Fence",
            f"{upper_fence:.2f} hrs"
        )

        col3.metric(
            "Total Outliers",
            f"{total_outliers:,}"
        )

        col4.metric(
            "Outlier Percentage",
            f"{outlier_percentage:.2f}%"
        )

        outlier_summary = pd.DataFrame({
            "Measure": [
                "Lower Fence (Hours)",
                "Upper Fence (Hours)",
                "Lower Outliers",
                "Upper Outliers",
                "Total Outliers",
                "Outlier Percentage"
            ],
            "Value": [
                lower_fence,
                upper_fence,
                len(lower_outliers),
                len(upper_outliers),
                total_outliers,
                outlier_percentage
            ]
        })

        st.dataframe(
            outlier_summary.round(4),
            hide_index=True
        )

        fig_box = px.box(
            x=valid_resolution,
            labels={
                "x": "Resolution Duration (Hours)"
            },
            title="Resolution Duration Boxplot",
            color_discrete_sequence=["#2563EB"]
        )

        st.plotly_chart(fig_box, theme=None)

        st.caption(
            "IQR outliers are statistical investigation "
            "indicators, not necessarily invalid records."
        )

        st.divider()


        # --------------------------------------------------
        # TASK 12 - SKEWNESS AND DISTRIBUTION
        # --------------------------------------------------

        st.subheader(
            "Resolution Time Skewness and Distribution"
        )

        skewness = valid_resolution.skew()
        kurtosis = valid_resolution.kurt()

        sample_std = valid_resolution.std(ddof=1)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Skewness",
            f"{skewness:.2f}"
            if pd.notna(skewness)
            else "N/A"
        )

        col2.metric(
            "Excess Kurtosis",
            f"{kurtosis:.2f}"
            if pd.notna(kurtosis)
            else "N/A"
        )

        col3.metric(
            "Sample Standard Deviation",
            f"{sample_std:.2f} hrs"
            if pd.notna(sample_std)
            else "N/A"
        )

        fig_hist = px.histogram(
            x=valid_resolution,
            nbins=50,
            labels={
                "x": "Resolution Duration (Hours)"
            },
            title="Distribution of Resolution Duration",
            color_discrete_sequence=["#2563EB"]
        )

        fig_hist.add_vline(
            x=mean_hours,
            line_dash="dash",
            line_color="red",
            annotation_text=f"Mean: {mean_hours:.2f}"
        )

        fig_hist.add_vline(
            x=median_hours,
            line_dash="dash",
            line_color="green",
            annotation_text=f"Median: {median_hours:.2f}"
        )

        fig_hist.add_vline(
            x=upper_fence,
            line_dash="dot",
            line_color="orange",
            annotation_text=f"IQR Fence: {upper_fence:.2f}"
        )

        st.plotly_chart(fig_hist, theme=None)

        if pd.isna(skewness):

            st.info(
                "Skewness is unavailable for the "
                "selected duration sample."
            )

        elif skewness > 0.5:

            st.info(
                "The distribution is right-skewed. "
                "The median may better represent typical "
                "recorded resolution time than the mean."
            )

        elif skewness < -0.5:

            st.info(
                "The distribution is left-skewed."
            )

        else:

            st.info(
                "The distribution is approximately "
                "symmetric based on a simple "
                "skewness screening rule."
            )

    else:

        st.warning(
            "No valid resolution durations are available "
            "for the selected filters."
        )


    st.divider()


    # --------------------------------------------------
    # TASK 14 - BOROUGH-WISE RECORDED CLOSURE RATE
    # --------------------------------------------------

    st.subheader("Recorded Closure Rate by Borough")

    closure_df = df.copy()

    closure_df["borough"] = (
        closure_df["borough"]
        .fillna("Unspecified")
        .replace("", "Unspecified")
    )

    closure_df["closed_flag"] = (
        closure_df["is_closed"] == 1
    ).astype(int)

    closure_df["not_closed_flag"] = (
        closure_df["is_closed"] == 0
    ).astype(int)

    borough_closure = (
        closure_df.groupby("borough")
        .agg(
            total_requests=("unique_key", "size"),
            closed_requests=("closed_flag", "sum"),
            open_requests=("not_closed_flag", "sum")
        )
        .reset_index()
    )

    borough_closure["closure_rate_percentage"] = (
        borough_closure["closed_requests"]
        / borough_closure["total_requests"] * 100
    ).round(2)

    borough_closure = borough_closure.sort_values(
        "closure_rate_percentage",
        ascending=False
    )

    chart_data = borough_closure[
        borough_closure["borough"] != "Unspecified"
    ]

    if not chart_data.empty:

        fig_closure = px.bar(
            chart_data.sort_values(
                "closure_rate_percentage"
            ),
            x="closure_rate_percentage",
            y="borough",
            orientation="h",
            text="closure_rate_percentage",
            hover_data=[
                "total_requests",
                "closed_requests",
                "open_requests"
            ],
            labels={
                "closure_rate_percentage": "Closure Rate (%)",
                "borough": "Borough"
            },
            color_discrete_sequence=["#16A34A"]
        )

        fig_closure.update_xaxes(
            range=[0, 100]
        )

        fig_closure.update_traces(
            texttemplate="%{text:.2f}%"
        )

        st.plotly_chart(fig_closure, theme=None)

    else:

        st.info(
            "No named boroughs are available "
            "for the selected filters."
        )

    st.dataframe(
        borough_closure,
        hide_index=True
    )

    st.caption(
        "Recorded closure rates do not directly measure "
        "citizen satisfaction or service quality."
    )