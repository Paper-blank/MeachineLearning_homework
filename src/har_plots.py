"""Render printable figures directly from measured results."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot_results(folder, matrix, labels, train, test, ablations):
    folder.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    rows = matrix / matrix.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(7.6, 4.0), layout="constrained")
    ax.imshow(rows, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    for i, j in np.ndindex(matrix.shape):
        ax.text(j, i, str(matrix[i, j]), ha="center", va="center",
                color="white" if rows[i, j] > .55 else "#132a3a")
    ax.set_xticks(range(6), labels)
    ax.set_yticks(range(6), labels)
    ax.set(xlabel="Predicted activity", ylabel="Observed activity")
    fig.savefig(folder / "confusion_matrix.png", dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.6, 3.1), layout="constrained")
    pos = np.arange(6)
    for delta, data, name, color in [(-.19, train, "Development", "#305b82"),
                                     (.19, test, "Test", "#c37748")]:
        bars = ax.bar(pos + delta, [data["class_counts"][k] for k in labels], .36,
                      color=color, label=name)
        ax.bar_label(bars, fontsize=9, padding=2)
    ax.set_xticks(pos, labels)
    ax.set(ylabel="Windows", ylim=(0, max(train["class_counts"].values()) * 1.28))
    ax.legend(frameon=False, ncol=2, loc="upper left")
    fig.savefig(folder / "class_distribution.png", dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.6, 2.8), layout="constrained")
    names = {"both": "Acceleration + gyroscope", "acc_only": "Acceleration only",
             "gyro_only": "Gyroscope only"}
    for i, row in enumerate(ablations):
        ax.plot([row["cv_f1"], row["macro_f1"]], [i, i], color="#758694", zorder=1)
        ax.scatter(row["cv_f1"], i, color="#305b82", marker="s", s=55,
                   label="Grouped CV mean" if i == 0 else None, zorder=2)
        ax.scatter(row["macro_f1"], i, color="#c37748", s=55,
                   label="Held-out test" if i == 0 else None, zorder=2)
    ax.set_yticks(range(len(ablations)), [names[r["sensors"]] for r in ablations])
    ax.invert_yaxis()
    ax.set(xlim=(0, 1.01), xlabel="Macro-F1")
    ax.grid(axis="x", alpha=.2)
    ax.legend(loc="lower left", frameon=False)
    fig.savefig(folder / "sensor_ablation.png", dpi=220)
    plt.close(fig)
