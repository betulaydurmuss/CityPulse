"""Chart style for the notebooks, taken from ``brand/tokens``.

City colours are fixed per city and never reassigned. Four of the six sit
below 3:1 contrast on white, so every chart names cities in text (titles,
axis labels or direct labels) and never by colour alone.
"""

import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap

CITY_COLORS = {
    34: "#257DE0",
    6: "#F47230",
    35: "#00B894",
    16: "#F2A600",
    7: "#EE7FAC",
    26: "#008A17",
}
CITY_NAMES = {34: "İstanbul", 6: "Ankara", 35: "İzmir", 16: "Bursa", 7: "Antalya", 26: "Eskişehir"}
PILOTS = list(CITY_NAMES)
OTHER = "#8A94A0"
# Province clusters are a different entity from cities, so they get their own
# categorical palette (validated for colour-vision deficiency and contrast).
CLUSTER_COLORS = ["#2B7BB9", "#D9480F", "#7B4FC9", "#3E8E3E"]
INK = "#1B2430"
MUTED = "#5B6673"
GRID = "#DDE2E6"
TEAL = "#0F766E"
CORAL = "#FF5A4E"

SEQUENTIAL = LinearSegmentedColormap.from_list("cp_teal", ["#F5F7F8", "#9CCFC9", TEAL, "#073B37"])
DIVERGING = LinearSegmentedColormap.from_list("cp_div", [TEAL, "#F5F7F8", CORAL])


def apply() -> None:
    mpl.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 160,
            "savefig.bbox": "tight",
            "font.family": ["Segoe UI", "DejaVu Sans"],
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "axes.edgecolor": GRID,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "lines.linewidth": 2,
            "legend.frameon": False,
        }
    )
