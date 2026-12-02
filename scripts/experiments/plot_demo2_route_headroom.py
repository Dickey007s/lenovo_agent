"""Plot measured complete-draft coverage. Requires matplotlib and a Chinese font."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    p.add_argument("image", type=Path)
    args = p.parse_args()
    report = json.loads(args.report.read_bytes())
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "DejaVu Sans"]
    cohorts = ("equal_calls", "equal_including_direct", "holdout")
    fig, axes = plt.subplots(3, 1, figsize=(8, 7.5), sharex=True, layout="constrained")
    end = max(s["from_inclusive"] for b in cohorts
              for s in report[b]["common_per_todo_cap"])
    right = ((end // 250) + 1) * 250
    for ax, name, title in zip(axes, cohorts,
            ("第一批：只比较三次调用的路线", "同一批：允许一次作答也作为交付稿", "第二批：一次作答或串行分读作为对照")):
        series = report[name]["common_per_todo_cap"]
        x = [s["from_inclusive"] for s in series] + [right]
        def values(key):
            return [s[key] for s in series] + [series[-1][key]]
        lo, hi = values("without_isolation"), values("with_isolation")
        ax.fill_between(x, lo, hi, step="post", color="#F3C075", alpha=.7)
        ax.step(x, hi, where="post", lw=2.8, color="#197251", label="可再选隔离分读")
        ax.step(x, lo, where="post", lw=1.8, ls="--", color="#323E65", label="只从非隔离路线中选")
        ax.set(ylabel="可交付份数", yticks=range(report[name]["n"]+1),
               xlim=(0, right), ylim=(-.15,report[name]["n"]+.4))
        ax.set_title(title, loc="left", fontweight="bold")
        ax.grid(axis="y", alpha=.18)
        ax.spines[["top","right"]].set_visible(False)
    axes[0].legend(loc="upper left", frameon=False)
    axes[-1].set_xlabel("每条待办的 token 上限（按已运行的完整稿回看）")
    with args.image.open("xb") as out:
        fig.savefig(out, format="png", dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    main()
