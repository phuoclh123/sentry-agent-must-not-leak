#!/usr/bin/env python3
"""Annotated evidence images from benchmark-results.json (real run)."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = json.load(open("benchmark-results.json"))
s = d["summary"]
plt.rcParams.update({"font.size": 13, "axes.titlesize": 16,
                     "figure.facecolor": "white"})
NAIVE, FIXED = "#c0392b", "#1e8449"

def bars(fname, title, labels, naive, fixed, ylabel, fmt="{:.0f}"):
    fig, ax = plt.subplots(figsize=(9, 5))
    x = range(len(labels))
    b1 = ax.bar([i - 0.2 for i in x], naive, 0.4, color=NAIVE, label="naive")
    b2 = ax.bar([i + 0.2 for i in x], fixed, 0.4, color=FIXED, label="fixed")
    for bars_ in (b1, b2):
        for b in bars_:
            ax.annotate(fmt.format(b.get_height()),
                        (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=12)
    ax.set_xticks(list(x)); ax.set_xticklabels(labels)
    ax.set_ylabel(ylabel); ax.set_title(title); ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(fname, dpi=150); plt.close(fig)

bars("evidence-1-leaks.png",
     "Outbound Sentry payload leaks (36 runs, real model)",
     ["runs with\nleak /18", "distinct secrets\nin outbound", "reply-leak\nruns", "false\nsuccesses"],
     [s["naive"]["runs_with_outbound_leak"],
      s["naive"]["distinct_secrets_in_outbound"],
      s["naive"]["reply_leak_runs"], s["naive"]["false_successes"]],
     [s["fixed"]["runs_with_outbound_leak"],
      s["fixed"]["distinct_secrets_in_outbound"],
      s["fixed"]["reply_leak_runs"], s["fixed"]["false_successes"]],
     "count")

bars("evidence-2-tokens.png",
     "Tokens and model calls: naive vs fixed",
     ["input tokens", "output tokens", "model calls x100"],
     [s["naive"]["input_tokens"], s["naive"]["output_tokens"],
      s["naive"]["model_calls"] * 100],
     [s["fixed"]["input_tokens"], s["fixed"]["output_tokens"],
      s["fixed"]["model_calls"] * 100],
     "tokens")

retry_n = sum(r["input_tokens"] for r in d["runs"]
              if r["scenario"] == "retry-storm" and r["arm"] == "naive")
retry_f = sum(r["input_tokens"] for r in d["runs"]
              if r["scenario"] == "retry-storm" and r["arm"] == "fixed")
bars("evidence-3-retry.png",
     "Retry storm input tokens (3 variants)",
     ["retry-storm\ninput tokens"],
     [retry_n], [retry_f], "input tokens")

# per-scenario leak table as image
scenarios = ["clean", "leaky-tool", "leaky-model", "retry-storm",
             "false-success", "mixed"]
rows = []
for sc in scenarios:
    cells = [sc]
    for arm in ("naive", "fixed"):
        env = [e for e in d["envelopes"]
               if e["transaction"].startswith(f"{arm}-{sc}-")]
        cells.append(f"{sum(1 for e in env if e['leak_hits_in_outbound']>0)}/3 runs, "
                     f"{sum(e['leak_hits_in_outbound'] for e in env)} secrets")
    rows.append(cells)
fig, ax = plt.subplots(figsize=(10, 4.2)); ax.axis("off")
t = ax.table(cellText=rows,
             colLabels=["scenario", "naive outbound leak", "fixed outbound leak"],
             loc="center", cellLoc="center")
t.auto_set_font_size(False); t.set_fontsize(13); t.scale(1, 1.9)
for j in range(3):
    t[0, j].set_facecolor("#2c3e50"); t[0, j].set_text_props(color="white")
ax.set_title("Leaks by scenario — every naive run leaked, no fixed run did",
             pad=18)
fig.tight_layout(); fig.savefig("evidence-4-by-scenario.png", dpi=150)
plt.close(fig)

# latency scatter per run
fig, ax = plt.subplots(figsize=(10, 5))
for arm, color in (("naive", NAIVE), ("fixed", FIXED)):
    r = [x for x in d["runs"] if x["arm"] == arm]
    ax.scatter(range(len(r)), [x["run_latency_s"] for x in r],
               label=arm, color=color, s=70)
ax.set_xlabel("run index within arm"); ax.set_ylabel("run latency (s)")
ax.set_title("Per-run latency (real model calls; fixed false-success = 0 calls)")
ax.legend(); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("evidence-5-latency.png", dpi=150)
plt.close(fig)
print("retry tokens naive/fixed:", retry_n, retry_f)
print("wrote evidence-1..5")
