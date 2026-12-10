"""
charts.py  --  Matplotlib charts for the Statistics tab
-------------------------------------------------------
Pure Matplotlib (no Tkinter), so the same function can draw into a Tk canvas
or be saved as an image.
"""
import numpy as np

ORANGE, DARK, GREY = "#F37021", "#3b3b3b", "#9aa0a6"
PALETTE = ["#F37021", "#2E86AB", "#4CAF7A", "#F6C445", "#8E6BBF", "#E4572E",
           "#17BEBB", "#7A7A7A"]


def _no_data(ax, title):
    ax.set_title(title, fontsize=11, fontweight="bold", color=DARK)
    ax.text(0.5, 0.5, "No data yet", ha="center", va="center", color=GREY,
            fontsize=11, transform=ax.transAxes)
    ax.set_xticks([])
    ax.set_yticks([])


def draw_dashboard(fig, stats):
    """Draw the 4 charts of the dashboard on the given Matplotlib Figure."""
    fig.clear()
    axes = fig.subplots(2, 2)
    ax1, ax2, ax3, ax4 = axes.flatten()

    # 1. Bookings by car type -------------------------------------------------
    data = stats["bookings_by_type"]
    if len(data):
        bars = ax1.bar(data.index, data.values, color=PALETTE[:len(data)])
        ax1.bar_label(bars, padding=2, fontsize=9)
        ax1.set_title("Bookings by Car Type", fontsize=11, fontweight="bold", color=DARK)
        ax1.set_ylabel("Bookings")
        ax1.set_ylim(0, data.max() * 1.18)
    else:
        _no_data(ax1, "Bookings by Car Type")

    # 2. Revenue by brand -----------------------------------------------------
    data = stats["revenue_by_brand"]
    if len(data):
        data = data.sort_values()
        bars = ax2.barh(data.index, data.values, color=ORANGE)
        ax2.bar_label(bars, labels=[f"₹{v:,.0f}" for v in data.values],
                      padding=3, fontsize=8)
        ax2.set_title("Revenue by Brand (top 8)", fontsize=11, fontweight="bold", color=DARK)
        ax2.set_xlabel("Revenue (₹)")
        ax2.set_xlim(0, data.max() * 1.25)
    else:
        _no_data(ax2, "Revenue by Brand (top 8)")

    # 3. Monthly revenue ------------------------------------------------------
    data = stats["monthly_revenue"]
    if len(data):
        x = np.arange(len(data))
        ax3.plot(x, data.values, marker="o", color="#2E86AB", linewidth=2)
        ax3.fill_between(x, data.values, alpha=0.15, color="#2E86AB")
        ax3.set_xticks(x)
        ax3.set_xticklabels(data.index, rotation=30, ha="right", fontsize=8)
        ax3.set_title("Monthly Revenue", fontsize=11, fontweight="bold", color=DARK)
        ax3.set_ylabel("Revenue (₹)")
        ax3.grid(axis="y", alpha=0.3)
    else:
        _no_data(ax3, "Monthly Revenue")

    # 4. Fleet availability ---------------------------------------------------
    data = stats["availability"]
    if len(data):
        colors = {"Available": "#4CAF7A", "Rented": "#E4572E"}
        ax4.pie(data.values, labels=data.index, autopct="%1.0f%%", startangle=90,
                colors=[colors.get(k, GREY) for k in data.index],
                wedgeprops={"edgecolor": "white"}, textprops={"fontsize": 9})
        ax4.set_title("Fleet Status Today", fontsize=11, fontweight="bold", color=DARK)
    else:
        _no_data(ax4, "Fleet Status Today")

    for ax in (ax1, ax2, ax3):
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    return fig
