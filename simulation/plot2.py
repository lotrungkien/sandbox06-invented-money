"""Phase 2 charts: python plot2.py results2"""
import csv, json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

STAGE_NAMES = ["prices + inheritance", "+ theft & guards", "+ revolt"]


def load(out, seed):
    with open(os.path.join(out, f"seed_{seed:03d}.csv")) as f:
        rows = list(csv.DictReader(f))
    return {k: [float(r[k]) for r in rows] for k in rows[0]}


def shade(ax, d):
    st = d["stage"]
    cols = ["#f4f1e8", "#e8eef4", "#f4e8e8"]
    start = 0
    for i in range(1, len(st) + 1):
        if i == len(st) or st[i] != st[start]:
            ax.axvspan(start, i - 1, color=cols[int(st[start])], zorder=0)
            start = i


def seed_chart(out, seed):
    d = load(out, seed)
    g = d["gen"]
    fig, ax = plt.subplots(4, 1, figsize=(11, 9), sharex=True)
    for a in ax: shade(a, d)
    ax[0].plot(g, d["gini"], label="Gini (shells)", color="#c0392b")
    ax[0].plot(g, d["top10_share"], label="top 10 villagers' share", color="#e3b23c")
    ax[0].plot(g, d["mobility_corr"], label="rich parents -> rich children", color="#555", lw=0.8)
    ax[0].set_ylim(-0.2, 1); ax[0].legend(loc="upper left", fontsize=8, ncol=3)
    ax[0].set_title(f"Seed {seed}: " + "  |  ".join(STAGE_NAMES))
    ax[1].plot(g, d["shell_share"], label="shell share of money trades", color="#2a9d8f")
    ax[1].plot(g, d["survivors"], label="survivors /100", color="#333", lw=0.8)
    ax[1].lines[-1].set_ydata([x / 100 for x in d["survivors"]])
    ax[1].set_ylim(0, 1.05); ax[1].legend(loc="lower left", fontsize=8, ncol=2)
    ax[2].plot(g, d["theft_try"], label="theft attempts", color="#8e44ad")
    ax[2].plot(g, d["theft_ok"], label="thefts that worked", color="#c39bd3")
    ax[2].plot(g, [x / 10 for x in d["guard_days"]], label="guard-days /10", color="#34495e")
    ax[2].legend(loc="upper right", fontsize=8)
    ax[3].bar(g, d["revolts"], color="#e67e22", label="revolts")
    ax[3].bar(g, d["revolt_ok"], color="#c0392b", label="revolts won")
    ax[3].set_xlabel("generation (phase 2)"); ax[3].legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, f"seed_{seed:03d}.png"), dpi=100)
    plt.close(fig)


def summary_chart(out):
    s = json.load(open(os.path.join(out, "summary2.json")))
    seeds = s["seeds"]
    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    for i, st in enumerate(("0", "1", "2")):
        ax[0].scatter([i] * len(seeds), [r["stages"][st]["gini"] for r in seeds], alpha=0.4, s=12)
    ax[0].set_xticks([0, 1, 2]); ax[0].set_xticklabels(STAGE_NAMES, fontsize=8)
    ax[0].set_ylabel("Gini (last 30 generations of stage)")
    ax[0].set_title("Inequality per stage, each dot = one world")
    ax[1].hist([r["revolts_total"] for r in seeds], bins=20, color="#e67e22")
    ax[1].set_xlabel("revolts in the whole run"); ax[1].set_ylabel("worlds")
    ax[1].set_title(f"{s['aggregate']['seeds_with_revolt']} of {len(seeds)} worlds ever revolted")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "summary2.png"), dpi=110)
    plt.close(fig)


def make_all(out):
    s = json.load(open(os.path.join(out, "summary2.json")))
    for r in s["seeds"]:
        seed_chart(out, r["seed"])
    summary_chart(out)
    print("charts written to", out)


if __name__ == "__main__":
    make_all(sys.argv[1] if len(sys.argv) > 1 else "results2")
