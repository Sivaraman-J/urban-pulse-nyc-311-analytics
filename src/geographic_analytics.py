import streamlit as st
import pandas as pd
import plotly.express as px


def render_geographic_analytics(df):

    st.header("Geographic Analytics")

    st.caption(
        "Analysis of borough-wise request distribution "
        "and geographic complaint concentration."
    )

    # --------------------------------------------------
    # TASK 04 - BOROUGH-WISE REQUEST DISTRIBUTION
    # --------------------------------------------------

    st.subheader("Borough-wise Request Distribution")

    borough_df = df[
        df["borough"].notna()
        & df["borough"].str.strip().ne("")
    ]

    borough_distribution = (
        borough_df.groupby("borough")
        .size()
        .reset_index(name="total_requests")
        .sort_values(
            "total_requests",
            ascending=False
        )
    )

    borough_distribution["percentage"] = (
        borough_distribution["total_requests"]
        / len(df) * 100
    ).round(2)

    named_boroughs = borough_distribution[
        borough_distribution["borough"] != "Unspecified"
    ]

    if not named_boroughs.empty:

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Boroughs Represented",
            named_boroughs["borough"].nunique(),
            border=True
        )

        col2.metric(
            "Highest Request Borough",
            named_boroughs.iloc[0]["borough"],
            border=True
        )

        col3.metric(
            "Highest Request Volume",
            f'{named_boroughs.iloc[0]["total_requests"]:,}',
            border=True
        )

    if not borough_distribution.empty:

        fig_borough = px.bar(
            borough_distribution.sort_values(
                "total_requests"
            ),
            x="total_requests",
            y="borough",
            orientation="h",
            text="total_requests",
            hover_data=["percentage"],
            labels={
                "total_requests": "Number of Requests",
                "borough": "Borough"
            },
            color_discrete_sequence=["#2563EB"]
        )

        st.plotly_chart(fig_borough, theme=None)

        st.dataframe(
            borough_distribution,
            hide_index=True
        )

    else:

        st.info("No borough records are available.")

    st.caption(
        "Absolute request counts are not normalized "
        "by borough population or land area."
    )

    st.divider()


    # --------------------------------------------------
    # TASK 13 - GEOGRAPHIC DATA VALIDATION
    # --------------------------------------------------

    st.subheader("Geographic Coordinate Coverage")

    geo_df = df.copy()

    geo_df["borough"] = (
        geo_df["borough"]
        .fillna("Unspecified")
        .str.strip()
        .replace("", "Unspecified")
    )

    geo_df["latitude"] = pd.to_numeric(
        geo_df["latitude"],
        errors="coerce"
    )

    geo_df["longitude"] = pd.to_numeric(
        geo_df["longitude"],
        errors="coerce"
    )

    geo_df["has_coordinates"] = (
        geo_df["latitude"].notna()
        & geo_df["longitude"].notna()
    )

    geo_df["valid_coordinates"] = (
        geo_df["has_coordinates"]
        & geo_df["latitude"].between(-90, 90)
        & geo_df["longitude"].between(-180, 180)
    )

    records_with_coordinates = int(
        geo_df["has_coordinates"].sum()
    )

    missing_coordinates = (
        len(geo_df) - records_with_coordinates
    )

    coordinate_coverage = (
        records_with_coordinates
        / len(geo_df) * 100
    )

    valid_geo = geo_df[
        geo_df["valid_coordinates"]
        & (geo_df["borough"] != "Unspecified")
    ].copy()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Coordinate Records",
        f"{records_with_coordinates:,}",
        border=True
    )

    col2.metric(
        "Missing Coordinates",
        f"{missing_coordinates:,}",
        border=True
    )

    col3.metric(
        "Coordinate Coverage",
        f"{coordinate_coverage:.2f}%",
        border=True
    )

    col4.metric(
        "Map-Eligible Records",
        f"{len(valid_geo):,}"
    )


    # --------------------------------------------------
    # BOROUGH-WISE COORDINATE COVERAGE
    # --------------------------------------------------

    geographic_summary = (
        geo_df.groupby("borough")
        .agg(
            total_requests=("unique_key", "size"),
            records_with_coordinates=(
                "has_coordinates", "sum"
            )
        )
        .reset_index()
    )

    geographic_summary["missing_coordinates"] = (
        geographic_summary["total_requests"]
        - geographic_summary["records_with_coordinates"]
    )

    geographic_summary["coverage_percentage"] = (
        geographic_summary["records_with_coordinates"]
        / geographic_summary["total_requests"] * 100
    ).round(2)

    geographic_summary = geographic_summary.sort_values(
        "total_requests",
        ascending=False
    )

    st.dataframe(
        geographic_summary,
        hide_index=True
    )

    st.divider()


    # --------------------------------------------------
    # GEOGRAPHIC COMPLAINT CONCENTRATION
    # --------------------------------------------------

    st.subheader("Geographic Complaint Concentration")

    if valid_geo.empty:

        st.warning(
            "No valid geographic records are available "
            "for the selected filters."
        )

        return


    # Aggregate coordinates into geographic grid cells
    grid_size = 0.005

    valid_geo["grid_latitude"] = (
        valid_geo["latitude"] / grid_size
    ).round() * grid_size

    valid_geo["grid_longitude"] = (
        valid_geo["longitude"] / grid_size
    ).round() * grid_size

    map_data = (
        valid_geo.groupby([
            "borough",
            "grid_latitude",
            "grid_longitude"
        ])
        .size()
        .reset_index(name="total_requests")
    )

    view_type = st.radio(
        "Select Geographic View",
        [
            "Interactive Map",
            "Coordinate Scatter Plot"
        ],
        horizontal=True
    )


    # --------------------------------------------------
    # INTERACTIVE MAP
    # --------------------------------------------------

    if view_type == "Interactive Map":

        if hasattr(px, "scatter_map"):

            fig_map = px.scatter_map(
                map_data,
                lat="grid_latitude",
                lon="grid_longitude",
                color="borough",
                size="total_requests",
                hover_name="borough",
                hover_data=["total_requests"],
                size_max=15,
                opacity=0.65,
                zoom=9.5,
                center={
                    "lat": valid_geo["latitude"].median(),
                    "lon": valid_geo["longitude"].median()
                },
                map_style="open-street-map",
                height=650
            )

            fig_map.update_layout(
                margin={
                    "r": 0,
                    "t": 0,
                    "l": 0,
                    "b": 0
                }
            )

            st.plotly_chart(fig_map, theme=None)

        else:

            st.warning(
                "Interactive map requires a compatible "
                "Plotly version. Select Coordinate "
                "Scatter Plot or update Plotly."
            )


    # --------------------------------------------------
    # COORDINATE SCATTER PLOT
    # --------------------------------------------------

    else:

        fig_scatter = px.scatter(
            map_data,
            x="grid_longitude",
            y="grid_latitude",
            color="borough",
            size="total_requests",
            hover_data=["total_requests"],
            size_max=20,
            labels={
                "grid_longitude": "Longitude",
                "grid_latitude": "Latitude"
            },
            height=650
        )

        st.plotly_chart(fig_scatter, theme=None)


    st.caption(
        "Map markers aggregate requests into geographic "
        "grid cells. Larger markers indicate higher "
        "recorded request counts. These are not "
        "population-normalized complaint rates."
    )

    st.write(
        f"Total requests represented on the map: "
        f"{map_data['total_requests'].sum():,}"
    )

    st.write(
        f"Total geographic grid groups: "
        f"{len(map_data):,}"
    )