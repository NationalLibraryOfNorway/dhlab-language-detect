import plotly.graph_objects as go
from plotly.basedatatypes import BaseTraceType


def figure_with_dropdown(
    traces: dict[str, BaseTraceType], titles: dict[str, str]
) -> go.Figure:
    # One trace per variant, the dropdown chooses which one is visible
    fig = go.Figure(list(traces.values()))
    buttons = [
        {
            "label": variant,
            "method": "update",
            "args": [
                {"visible": [other == variant for other in traces]},
                {"title": {"text": titles[variant]}},
            ],
        }
        for variant in traces
    ]
    for i, trace in enumerate(fig.data):
        trace.visible = i == 0
    fig.update_layout(
        title={"text": titles[next(iter(traces))]},
        updatemenus=[{"buttons": buttons, "x": 1, "xanchor": "right", "y": 1.08}],
    )
    return fig
