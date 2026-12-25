import plotly.io as pio
import plotly.graph_objects as go


def configure_plotly_theme():

    pio.templates["urban_pulse"] = go.layout.Template(

        layout=go.Layout(

            font=dict(
                family="Arial",
                size=13,
                color="#14283F"
            ),

            paper_bgcolor="#FFFFFF",

            plot_bgcolor="#FFFFFF",

            colorway=[
                "#2563EB",
                "#0D9488",
                "#F97316",
                "#7C3AED",
                "#DC2626",
                "#64748B"
            ],

            xaxis=dict(
                gridcolor="#E5E7EB"
            ),

            yaxis=dict(
                gridcolor="#E5E7EB"
            ),

            margin=dict(
                l=30,
                r=30,
                t=55,
                b=30
            )
        )
    )

    pio.templates.default = (
        "plotly_white+urban_pulse"
    )