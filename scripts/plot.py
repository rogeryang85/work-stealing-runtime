#!/usr/bin/env python3
import csv
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
TAG = ARGS[0] if ARGS else "ghc"
POSTER = "--poster" in sys.argv
OUT = ROOT / ("poster" if POSTER else "report") / "figs"
OUT.mkdir(parents=True, exist_ok=True)

C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
MK = ["o", "s", "^", "D", "v"]
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "figure.facecolor": "white",
    "lines.linewidth": 2, "lines.markersize": 5, "legend.frameon": False,
})
if POSTER:
    plt.rcParams.update({"font.size": 12, "axes.titlesize": 14, "lines.linewidth": 2.6,
                         "lines.markersize": 7, "legend.fontsize": 12})
BENCHES = ["fib", "qsort", "nqueens", "uts"]
NAMES = {"fib": "fib", "qsort": "quicksort", "nqueens": "n-queens", "uts": "UTS"}

def load(name):
    p = ROOT / "results" / f"{TAG}_{name}.csv"
    if not p.exists():
        print("missing", p)
        return None
    with open(p) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ["threads", "n", "cutoff"]:
            r[k] = int(r[k])
        for k in ["median_s", "min_s", "cpu_s", "idle_s"]:
            r[k] = float(r[k])
        for k in ["tasks", "steals", "steal_attempts"]:
            r[k] = int(r[k])
    return rows

def find(rows, **kw):
    out = [r for r in rows if all(r[k] == v for k, v in kw.items())]
    return out

def one(rows, **kw):
    m = find(rows, **kw)
    return m[0] if m else None

def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)
    print("wrote", OUT / name)

def legend_top(fig, ax, ncol):
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=ncol, bbox_to_anchor=(0.5, 1.0))

def series(rows):
    s = [("ws", "new", "work stealing"), ("ws", "pool", "work stealing + task pool"),
         ("cq", None, "central queue"), ("omp", None, "OpenMP (libgomp)")]
    if any(r["impl"] == "libomp" for r in rows):
        s.append(("libomp", None, "OpenMP (libomp)"))
    return s

def four_panels():
    if POSTER:
        fig, axes = plt.subplots(2, 2, figsize=(10, 8))
        return fig, list(axes.flat), [0, 2], [2, 3], 0.92
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.1))
    return fig, list(axes), [0], [0, 1, 2, 3], 0.9

TITLE_FS = None if POSTER else 10

def scaling():
    rows = load("scaling")
    if not rows:
        return
    fig, axes, ylab, xlab, top = four_panels()
    for ax, b in zip(axes, BENCHES):
        serial = one(rows, bench=b, impl="serial")["median_s"]
        base = one(rows, bench=b, impl="ws", alloc="pool", threads=1)["median_s"] if b == "fib" else serial
        ax.plot([1, 8], [1, 8], color=MUTED, lw=1, ls=":", label="ideal")
        for i, (impl, alloc, label) in enumerate(series(rows)):
            kw = dict(bench=b, impl=impl)
            if alloc:
                kw["alloc"] = alloc
            pts = sorted((r["threads"], base / r["median_s"]) for r in find(rows, **kw))
            ax.plot(*zip(*pts), color=C[i], marker=MK[i], label=label)
        r0 = one(rows, bench=b, impl="ws")
        ax.set_title(f"{NAMES[b]} ({size_label(b, r0['n'])})", loc="left", fontsize=TITLE_FS)
        ax.set_ylim(0, 8.5)
        ax.set_xticks(range(1, 9))
    for i in ylab:
        axes[i].set_ylabel("speedup")
    for i in xlab:
        axes[i].set_xlabel("threads")
    legend_top(fig, axes[1], 3 if POSTER else 6)
    fig.tight_layout(rect=(0, 0, 1, top - 0.02 if POSTER else top))
    fig.savefig(OUT / "scaling.png", dpi=200)
    plt.close(fig)
    print("wrote scaling.png")

def size_label(b, n):
    if b == "fib":
        return f"n={n}, task per call"
    if b == "qsort":
        return f"{n // 1_000_000}M ints"
    if b == "nqueens":
        return f"n={n}"
    return {22: "1.7M", 18: "4.6M", 19: "8.7M", 21: "29M"}.get(n, str(n)) + " nodes"

def sizes():
    rows = load("sizes")
    if not rows:
        return
    fig, axes, ylab, xlab, top = four_panels()
    for ax, b in zip(axes, BENCHES):
        ns = []
        for r in find(rows, bench=b, impl="serial"):
            if r["n"] not in ns:
                ns.append(r["n"])
        xs = list(range(len(ns)))
        for i, (impl, alloc, label) in enumerate(series(rows)):
            if impl == "ws" and alloc == "new":
                continue
            ys = []
            for n in ns:
                serial = one(rows, bench=b, impl="serial", n=n)["median_s"]
                if b == "fib":
                    serial = one(rows, bench=b, impl="ws", threads=1, n=n)["median_s"]
                kw = dict(bench=b, impl=impl, n=n, threads=8)
                r = one(rows, **kw)
                ys.append(serial / r["median_s"] if r else None)
            pts = [(x, y) for x, y in zip(xs, ys) if y is not None]
            ax.plot(*zip(*pts), color=C[i], marker=MK[i], label=label)
        ax.axhline(8, color=MUTED, lw=1, ls=":")
        ax.set_xticks(xs)
        ax.set_xticklabels([short_size(b, n) for n in ns])
        ax.set_title(NAMES[b] + (" (vs. 1 thread)" if b == "fib" else ""), loc="left", fontsize=TITLE_FS)
        ax.set_xlabel({"fib": "n", "qsort": "ints", "nqueens": "n", "uts": "tree nodes"}[b])
        ax.set_ylim(0, 8.5)
    for i in ylab:
        axes[i].set_ylabel("speedup, 8 threads")
    legend_top(fig, axes[1], 4)
    fig.tight_layout(rect=(0, 0, 1, top))
    fig.savefig(OUT / "sizes.png", dpi=200)
    plt.close(fig)
    print("wrote sizes.png")

def short_size(b, n):
    if b == "qsort":
        return f"{n // 1_000_000}M"
    if b == "uts":
        return {22: "1.7M", 18: "4.6M", 19: "8.7M", 21: "29M"}.get(n, str(n))
    return str(n)

def granularity():
    rows = load("granularity")
    if not rows:
        return
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 8)) if POSTER else plt.subplots(1, 2, figsize=(9, 3.3))
    fibr = find(rows, bench="fib")
    cs = sorted({r["cutoff"] for r in fibr})
    a1.plot(cs, [one(fibr, impl="serial", cutoff=c)["median_s"] for c in cs], color=MUTED, ls="--",
            lw=1.5, label="serial")
    utsr = [r for r in find(rows, bench="uts") if r["n"] == 19]
    ks = sorted({r["cutoff"] for r in utsr})
    for i, (impl, alloc, label) in enumerate(series(rows)):
        if impl == "ws" and alloc == "new":
            continue
        pts = [(c, one(fibr, impl=impl, cutoff=c)) for c in cs]
        pts = [(c, r["median_s"]) for c, r in pts if r]
        a1.plot(*zip(*pts), color=C[i], marker=MK[i], label=label)
        pts = []
        for k in ks:
            r = one(utsr, impl=impl, cutoff=k)
            s = one(utsr, impl="serial", cutoff=k)
            if r:
                pts.append((k, s["median_s"] / r["median_s"]))
        a2.plot(*zip(*pts), color=C[i], marker=MK[i], label=label)
    a1.set_yscale("log")
    a1.set_xlabel("cutoff (calls with n ≤ cutoff run serially)")
    a1.set_ylabel("time (s, log)")
    a1.set_title("fib(35), 8 threads", loc="left", fontsize=TITLE_FS)
    a1.legend(fontsize=None if POSTER else 8)
    a2.set_xscale("log", base=4)
    a2.set_xticks(ks)
    a2.set_xticklabels([str(k) for k in ks])
    a2.axhline(8, color=MUTED, lw=1, ls=":")
    a2.set_ylim(bottom=0)
    a2.set_xlabel("hash rounds per node (work per task)")
    a2.set_ylabel("speedup vs. serial")
    a2.set_title("UTS 8.7M nodes, 8 threads", loc="left", fontsize=TITLE_FS)
    save(fig, "granularity.png")

def alloc():
    rows = load("alloc")
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(5.5, 3))
    ts = [1, 2, 4, 8]
    w = 0.2
    for j, t in enumerate(ts):
        ys = []
        for b in BENCHES:
            new = one(rows, bench=b, impl="ws", alloc="new", threads=t)["median_s"]
            pool = one(rows, bench=b, impl="ws", alloc="pool", threads=t)["median_s"]
            ys.append(new / pool)
        ax.bar([i + (j - 1.5) * w for i in range(4)], ys, w * 0.9, color=C[j], label=f"{t} thread" + ("s" if t > 1 else ""))
    ax.axhline(1, color=MUTED, lw=1)
    ax.set_xticks(range(4))
    ax.set_xticklabels([NAMES[b] for b in BENCHES])
    ax.set_ylabel("speedup of pool over new/delete")
    ax.set_ylim(0.8, None)
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, 1.15))
    save(fig, "alloc.png")

def victim():
    rows = load("victim")
    if not rows:
        return
    pols = [("random", "random"), ("rr", "round-robin"), ("last", "last victim")]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3))
    cases = [(b, 19 if b == "uts" else None, 64) for b in BENCHES] + [("uts", 22, 1)]
    labels = [NAMES[b] for b in BENCHES] + ["UTS small\n(1 round)"]
    w = 0.27
    for j, (v, label) in enumerate(pols):
        t_ys, s_ys = [], []
        for b, n, k in cases:
            kw = dict(bench=b, impl="ws", threads=8)
            if b == "uts":
                kw.update(n=n, cutoff=k)
            base = one(rows, victim="random", **kw)
            r = one(rows, victim=v, **kw)
            t_ys.append(base["median_s"] / r["median_s"])
            s_ys.append(100 * r["steals"] / max(1, r["steal_attempts"]))
        xs = [i + (j - 1) * w for i in range(len(cases))]
        a1.bar(xs, t_ys, w * 0.9, color=C[j], label=label)
        a2.bar(xs, s_ys, w * 0.9, color=C[j], label=label)
    for a in (a1, a2):
        a.set_xticks(range(len(cases)))
        a.set_xticklabels(labels, fontsize=8)
    a1.axhline(1, color=MUTED, lw=1)
    a1.set_ylim(0.8, None)
    a1.set_ylabel("speedup vs. random (8 threads)")
    a2.set_ylabel("successful steals (%)")
    legend_top(fig, a1, 3)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(OUT / "victim.png", dpi=200)
    plt.close(fig)
    print("wrote victim.png")

def idle():
    rows = load("idle")
    if not rows:
        return
    pols = ["spin", "yield", "sleep"]
    benches = ["qsort", "nqueens", "uts"]
    fig, axes = plt.subplots(2, 3, figsize=(9, 5), sharex=True)
    for col, b in enumerate(benches):
        serial = one(rows, bench=b, impl="serial")["median_s"]
        for j, p in enumerate(pols):
            rs = sorted(find(rows, bench=b, impl="ws", idle=p), key=lambda r: r["threads"])
            ts = [r["threads"] for r in rs]
            axes[0, col].plot(ts, [serial / r["median_s"] for r in rs], color=C[j], marker=MK[j], label=p)
            axes[1, col].plot(ts, [r["cpu_s"] / serial for r in rs], color=C[j], marker=MK[j], label=p)
        axes[0, col].set_title(NAMES[b], loc="left", fontsize=10)
        axes[0, col].set_ylim(bottom=0)
        axes[1, col].set_ylim(bottom=0)
        axes[1, col].set_xlabel("threads (8 cores)")
        axes[1, col].set_xticks([4, 8, 12, 16])
        for a in axes[:, col]:
            a.axvline(8, color=GRID, lw=1.5, zorder=0)
    axes[0, 0].set_ylabel("speedup vs. serial")
    axes[1, 0].set_ylabel("CPU time / serial time")
    legend_top(fig, axes[0, 0], 3)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT / "idle.png", dpi=200)
    plt.close(fig)
    print("wrote idle.png")

def timeline():
    names = [("uts", "UTS, 8.7M nodes"), ("qsort", "quicksort, 100M ints"), ("uts_small", "UTS, 1.7M nodes, 1 round")]
    present = [(f, t) for f, t in names if (ROOT / "results" / "trace" / f"{TAG}_{f}.csv").exists()]
    if not present:
        return
    fig, axes = plt.subplots(len(present), 1, figsize=(9, (2.6 if POSTER else 1.6) * len(present) + 0.4))
    if len(present) == 1:
        axes = [axes]
    for ax, (f, title) in zip(axes, present):
        idle = defaultdict(list)
        total = 0
        for line in open(ROOT / "results" / "trace" / f"{TAG}_{f}.csv"):
            if line.startswith("worker"):
                continue
            if line.startswith("#"):
                total = float(line.split()[2]) / 1e6
                continue
            w, s, e = line.strip().split(",")
            idle[int(w)].append((int(s) / 1e6, max(int(e) - int(s), 1) / 1e6))
        nw = max(idle) + 1 if idle else 8
        nw = max(nw, 8)
        for w in range(nw):
            ax.broken_barh([(0, total)], (w - 0.4, 0.8), color=C[0], linewidth=0)
            ax.broken_barh(idle[w], (w - 0.4, 0.8), color="#d9d8d4", linewidth=0)
        frac = sum(d for w in idle for _, d in idle[w]) / (nw * total) if total else 0
        ax.set_title(f"{title}: {100 * frac:.1f}% of thread time idle", loc="left", fontsize=10)
        ax.set_yticks(range(nw))
        ax.set_yticklabels([str(w) for w in range(nw)], fontsize=7)
        ax.set_ylabel("worker")
        ax.set_xlim(0, total)
        ax.invert_yaxis()
        ax.grid(False)
    axes[-1].set_xlabel("time (ms)   blue = working, gray = looking for work")
    save(fig, "timeline.png")

def overhead_bar():
    rows = load("overhead")
    if not rows:
        return
    ntask = 14930351
    t = {(r["impl"], r["alloc"]): r["median_s"] for r in rows}
    s = t[("serial", "new")]
    ns = lambda k: (t[k] - s) / ntask * 1e9
    closure = ns(("inline", "pool"))
    deque = ns(("ws", "pool")) - closure
    malloc = ns(("ws", "new")) - ns(("ws", "pool"))
    lock = ns(("cq", "pool")) - closure
    bars = [
        ("work stealing\n+ pool", [("create task", closure, C[0]), ("deque", deque, C[1])]),
        ("work stealing\n+ new/delete", [("create task", closure, C[0]), ("deque", deque, C[1]),
                                         ("malloc/free", malloc, C[2])]),
        ("central queue\n+ pool", [("create task", closure, C[0]), ("mutex queue", lock, C[3])]),
        ("OpenMP\n(libgomp)", [("libgomp", ns(("omp", "new")), "#a6a5a0")]),
    ]
    fig, ax = plt.subplots(figsize=(8.5, 6.5) if POSTER else (8.5, 3.6))
    for i, (name, segs) in enumerate(bars):
        x = 0
        for label, w, color in segs:
            ax.barh(i, w, left=x, color=color, height=0.62, edgecolor="white", linewidth=2)
            ax.text(x + w / 2, i, f"{label}\n{w:.0f} ns", ha="center", va="center", fontsize=14 if POSTER else 11,
                    color="white" if color in (C[0], "#a6a5a0") else INK)
            x += w
        ax.text(x + 1, i, f"{x:.0f} ns", va="center", fontsize=16 if POSTER else 13, fontweight="bold", color=INK)
    ax.set_yticks(range(len(bars)))
    ax.set_yticklabels([b[0] for b in bars], fontsize=14 if POSTER else None)
    ax.invert_yaxis()
    ax.set_xlim(0, 80)
    ax.set_xlabel("ns per task over serial (fib, 1 thread)")
    ax.grid(axis="y", visible=False)
    ax.set_axisbelow(True)
    save(fig, "overhead.png")

def knobs():
    ar, vr = load("alloc"), load("victim")
    if not ar or not vr:
        return
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2) if POSTER else (10, 3.4))
    w = 0.38
    for j, t in enumerate([1, 8]):
        ys = [one(ar, bench=b, impl="ws", alloc="new", threads=t)["median_s"] /
              one(ar, bench=b, impl="ws", alloc="pool", threads=t)["median_s"] for b in BENCHES]
        a1.bar([i + (j - 0.5) * w for i in range(4)], ys, w * 0.92, color=C[j],
               label=f"{t} thread" + ("s" if t > 1 else ""))
    a1.set_title("task pool vs. new/delete", loc="left")
    a1.set_ylabel("speedup")
    pols = [("rr", "round-robin"), ("last", "last victim")]
    for j, (v, label) in enumerate(pols):
        ys = []
        for b in BENCHES:
            base = one(vr, bench=b, impl="ws", threads=8, victim="random", n=one(vr, bench=b, impl="ws")["n"])
            r = one(vr, bench=b, impl="ws", threads=8, victim=v, n=base["n"], cutoff=base["cutoff"])
            ys.append(base["median_s"] / r["median_s"])
        a2.bar([i + (j - 0.5) * w for i in range(4)], ys, w * 0.92, color=C[j + 2], label=label)
    a2.set_title("victim choice vs. random (8 threads)", loc="left")
    for a in (a1, a2):
        a.axhline(1, color=MUTED, lw=1.2)
        a.set_ylim(0.8, 1.4)
        a.set_xticks(range(4))
        a.set_xticklabels([NAMES[b] for b in BENCHES])
        a.legend(loc="upper right")
    save(fig, "knobs.png")

def idle_poster():
    rows = load("idle")
    if not rows:
        return
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2) if POSTER else (10, 3.4))
    pols = ["spin", "yield", "sleep"]
    su = one(rows, bench="uts", impl="serial")["median_s"]
    sq = one(rows, bench="qsort", impl="serial")["median_s"]
    for j, p in enumerate(pols):
        rs = sorted(find(rows, bench="uts", impl="ws", idle=p), key=lambda r: r["threads"])
        a1.plot([r["threads"] for r in rs], [su / r["median_s"] for r in rs], color=C[j], marker=MK[j], label=p)
        rs = sorted(find(rows, bench="qsort", impl="ws", idle=p), key=lambda r: r["threads"])
        a2.plot([r["threads"] for r in rs], [r["cpu_s"] for r in rs], color=C[j], marker=MK[j], label=p)
    a1.set_title("UTS speedup", loc="left")
    a2.set_title("quicksort: CPU-seconds used", loc="left")
    for a in (a1, a2):
        a.axvspan(8, 16.5, color="#f3f2ef", zorder=0)
        a.text(12.25, 0.05, "more threads\nthan cores", ha="center", va="bottom", color=MUTED, fontsize=11,
               transform=a.get_xaxis_transform())
        a.set_xticks([4, 8, 12, 16])
        a.set_xlim(3.5, 16.5)
        a.set_xlabel("threads (8 cores)")
        a.set_ylim(bottom=0)
    legend_top(fig, a1, 3)
    fig.tight_layout(rect=(0, 0, 1, 0.88))
    fig.savefig(OUT / "idle_poster.png", dpi=200)
    plt.close(fig)
    print("wrote idle_poster.png")

FIGS = [scaling, sizes, granularity, knobs, idle_poster, timeline]
if POSTER:
    FIGS = [scaling, sizes, granularity, idle_poster, timeline, overhead_bar, knobs]
for f in FIGS:
    try:
        f()
    except Exception as e:
        print("failed", f.__name__, repr(e))
