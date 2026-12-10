"""Charts from a results folder: python plot.py results"""
import json, os, sys, csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLORS = {"fish": "#4aa3df", "fruit": "#e8743b", "grain": "#e3b23c", "shell": "#7fd1b9",
          "mixed": "#888888", "none": "#333333", "no_money": "#333333"}
GOODS = ["fish", "fruit", "grain", "shell"]


def load(out, seed):
    with open(os.path.join(out, f"seed_{seed:03d}.csv")) as f:
        rows = list(csv.DictReader(f))
    return {k: [float(r[k]) for r in rows] for k in rows[0]}


def seed_chart(out, seed):
    d = load(out, seed)
    g = d["gen"]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for good in GOODS:
        a1.plot(g, d["moneyness_" + good], label=good, color=COLORS[good], lw=1.4)
    a1.set_ylabel("share of 'money' trades")
    a1.set_ylim(0, 1); a1.legend(loc="upper left", ncol=4)
    a1.set_title(f"Seed {seed}: which good do agents accept without needing it?")
    a2.plot(g, d["meals"], color="#222", label="meals per agent (of 100 days)")
    a2.plot(g, d["survivors"], color="#c33", label="survivors (of 99)")
    a2.plot(g, [x * 100 for x in d["dive_rate"]], color=COLORS["shell"], label="% of days spent diving")
    a2.set_xlabel("generation"); a2.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(out, f"seed_{seed:03d}.png"), dpi=110)
    plt.close(fig)


def summary_chart(out):
    s = json.load(open(os.path.join(out, "summary.json")))
    seeds = s["seeds"]
    fig, ax = plt.subplots(figsize=(11, max(3, len(seeds) * 0.18)))
    for i, r in enumerate(seeds):
        for e in r["eras"]:
            ax.barh(i, e[1] - e[0] + 1, left=e[0], color=COLORS[e[2]], height=0.8)
    ax.set_yticks(range(len(seeds)))
    ax.set_yticklabels([str(r["seed"]) for r in seeds], fontsize=6)
    ax.set_xlabel("generation"); ax.set_ylabel("seed")
    ax.set_title("Money eras per seed  " + str(s["outcome_counts"]))
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[k]) for k in ["none", "mixed", "fish", "fruit", "grain", "shell"]]
    ax.legend(handles, ["no money", "mixed", "fish", "fruit", "grain", "shell"], loc="lower right", fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "summary_eras.png"), dpi=120)
    plt.close(fig)


def make_all(out):
    s = json.load(open(os.path.join(out, "summary.json")))
    for r in s["seeds"]:
        seed_chart(out, r["seed"])
    summary_chart(out)
    print("charts written to", out)


if __name__ == "__main__":
    make_all(sys.argv[1] if len(sys.argv) > 1 else "results")
