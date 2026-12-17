from matplotlib.colors import to_rgb

# Categorical colors, use them in this order
categorical_colors = [
    "#257de0",  # blue
    "#f47230",  # orange
    "#00b894",  # aqua
    "#f2a600",  # yellow
    "#ee7fac",  # magenta
    "#008a17",  # green
    "#6a4ce2",  # violet
    "#ec4647",  # red
]
# For "Other" categories that group the rest
other_color = "#c4c4c4"
# Transparency that gives the colors a pastel look
pastel_alpha = 0.35


def rgba(color: str, alpha: float) -> str:
    # For plotly, which takes transparency as part of the color
    red, green, blue = (round(255 * value) for value in to_rgb(color))
    return f"rgba({red},{green},{blue},{alpha})"
