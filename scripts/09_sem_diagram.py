"""
Create SEM path diagram for the PMT model.
Publication-quality figure showing latent constructs and structural paths.
Reports both unstandardized (B) and standardized (beta) coefficients.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import os

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "font.family": "serif",
    "figure.dpi": 150,
    "savefig.dpi": 300,
})


def draw_path_diagram():
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.set_xlim(-1, 11)
    ax.set_ylim(-1, 9)
    ax.set_aspect("equal")
    ax.axis("off")

    # Colors
    threat_color = "#e74c3c"
    coping_color = "#2980b9"
    pm_color = "#27ae60"
    sig_color = "#2c3e50"
    nonsig_color = "#bdc3c7"

    # --- LATENT CONSTRUCTS (ellipses) ---
    def draw_ellipse(x, y, label, color, width=2.2, height=0.9):
        ellipse = mpatches.Ellipse((x, y), width, height, facecolor=color,
                                    edgecolor="black", linewidth=1.5, alpha=0.2)
        ax.add_patch(ellipse)
        ax.text(x, y, label, ha="center", va="center", fontsize=10,
                fontweight="bold", color=color)

    # Threat appraisal (left)
    draw_ellipse(1.5, 7, "Perceived\nSeverity\n(SEV)", threat_color)
    draw_ellipse(1.5, 4, "Perceived\nVulnerability\n(VULN)", threat_color)

    # Coping appraisal (middle)
    draw_ellipse(5.5, 7, "Self-\nEfficacy\n(SE)", coping_color)
    draw_ellipse(5.5, 4, "Response\nEfficacy\n(RE)", coping_color)

    # Protection motivation (right)
    rect1 = mpatches.FancyBboxPatch((8.2, 6.3), 2.2, 1.2, boxstyle="round,pad=0.1",
                                     facecolor=pm_color, alpha=0.15, edgecolor="black", linewidth=1.5)
    ax.add_patch(rect1)
    ax.text(9.3, 6.9, "Destination\nChoice\nInfluence", ha="center", va="center",
            fontsize=9, fontweight="bold", color=pm_color)

    rect2 = mpatches.FancyBboxPatch((8.2, 3.3), 2.2, 1.2, boxstyle="round,pad=0.1",
                                     facecolor=pm_color, alpha=0.15, edgecolor="black", linewidth=1.5)
    ax.add_patch(rect2)
    ax.text(9.3, 3.9, "Willingness\nto Pay", ha="center", va="center",
            fontsize=9, fontweight="bold", color=pm_color)

    # --- STRUCTURAL PATHS (arrows) ---
    def draw_arrow(x1, y1, x2, y2, label, significant=True, lw=2):
        color = sig_color if significant else nonsig_color
        style = "-" if significant else "--"
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color,
                                    lw=lw, linestyle=style,
                                    connectionstyle="arc3,rad=0.05"))
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        fontw = "bold" if significant else "normal"
        ax.text(mx, my + 0.25, label, ha="center", va="bottom", fontsize=7.5,
                color=color, fontweight=fontw,
                bbox=dict(boxstyle="round,pad=0.15", facecolor="white",
                         edgecolor="none", alpha=0.8))

    # Threat appraisal paths — B (beta)
    draw_arrow(2.6, 7, 2.6, 4.8, "B=0.49 (\u03b2=.47)***", significant=True, lw=2.5)

    # SEV -> coping
    draw_arrow(2.6, 7.2, 4.4, 7.2, "B=0.34 (\u03b2=.28)***", significant=True, lw=2)
    draw_arrow(2.6, 6.5, 4.4, 4.5, "n.s.", significant=False, lw=1.5)

    # VULN -> coping
    draw_arrow(2.6, 4.3, 4.4, 6.7, "B=0.34 (\u03b2=.29)***", significant=True, lw=2)
    draw_arrow(2.6, 3.8, 4.4, 3.8, "B=0.86 (\u03b2=.78)***", significant=True, lw=3)

    # Direct to PM (destination)
    draw_arrow(2.6, 7.5, 8.2, 7.2, "n.s.", significant=False, lw=1.5)
    draw_arrow(2.6, 4.6, 8.2, 6.6, "B=1.29 (\u03b2=.78)***", significant=True, lw=3)

    # Coping -> PM (destination)
    draw_arrow(6.6, 7, 8.2, 7, "B=\u22120.20 (\u03b2=\u2212.13)**", significant=True, lw=2)
    draw_arrow(6.6, 4.3, 8.2, 6.5, "n.s.", significant=False, lw=1.5)

    # To WTP (ordered logit)
    draw_arrow(6.6, 3.7, 8.2, 3.9, "OR=1.87***", significant=True, lw=2.5)

    # --- LABELS ---
    ax.text(1.5, 8.3, "THREAT APPRAISAL", ha="center", fontsize=11,
            fontweight="bold", color=threat_color, style="italic")
    ax.text(5.5, 8.3, "COPING APPRAISAL", ha="center", fontsize=11,
            fontweight="bold", color=coping_color, style="italic")
    ax.text(9.3, 8.3, "PROTECTION\nMOTIVATION", ha="center", fontsize=11,
            fontweight="bold", color=pm_color, style="italic")

    # Model fit annotation
    ax.text(5.5, -0.3,
            "Model fit: CFI=0.901, TLI=0.878, RMSEA=0.074, SRMR=0.054. N=580.\n"
            "B=unstandardized; \u03b2=standardized. ***p<0.001; **p<0.01.\n"
            "Dashed lines = non-significant paths. WTP: ordered logistic regression.",
            ha="center", va="top", fontsize=8, color="gray",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8f9fa",
                     edgecolor="#dee2e6"))

    # R-squared annotations
    ax.text(9.3, 5.8, "$R^2$=0.343", ha="center", fontsize=8, color=pm_color)
    ax.text(9.3, 2.8, "Pseudo $R^2$=0.049", ha="center", fontsize=8, color=pm_color)

    fig.suptitle("PMT Structural Model: Climate Risk Perception and Tourist Behavioral Intentions",
                 fontsize=12, fontweight="bold", y=0.98)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_sem_path_diagram.png"), bbox_inches="tight")
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_sem_path_diagram.pdf"), bbox_inches="tight")
    plt.close()
    print("Saved fig_sem_path_diagram.png and .pdf")


if __name__ == "__main__":
    draw_path_diagram()
