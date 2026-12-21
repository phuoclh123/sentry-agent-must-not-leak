#!/usr/bin/env python3
"""Design assets for the Sentry submission. Numbers come from
benchmark-results.json (36 runs); charts keep white background,
red = naive/leak, green = fixed/clean, purple = Sentry accent."""
import json
from PIL import Image, ImageDraw, ImageFont

S = json.load(open("benchmark-results.json"))["summary"]
N, F = S["naive"], S["fixed"]
RED, GREEN, PURPLE = (192, 57, 43), (30, 132, 73), (88, 60, 180)
INK, GREY, BG = (25, 25, 35), (90, 95, 110), (255, 255, 255)
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def center(d, cx, y, text, f, fill=INK):
    w = d.textlength(text, font=f)
    d.text((cx - w / 2, y), text, font=f, fill=fill)


def box(d, xy, fill, outline=None, width=3, radius=18):
    d.rounded_rectangle(xy, radius=radius, fill=fill,
                        outline=outline, width=width)


def arrow(d, x1, y, x2, fill=GREY):
    d.line([(x1, y), (x2 - 14, y)], fill=fill, width=6)
    d.polygon([(x2 - 16, y - 11), (x2, y), (x2 - 16, y + 11)], fill=fill)


# ---------- 1. Hero infographic ----------
img = Image.new("RGB", (1600, 900), BG)
d = ImageDraw.Draw(img)
center(d, 800, 42, "Tracing an Agent That Must Not Leak", font(FB, 54))
center(d, 800, 112, "36 runs, real model  ·  naive vs fixed  ·  "
       "leaks counted in the exact outbound Sentry payload",
       font(FR, 30), GREY)
box(d, (90, 185, 1510, 470), (250, 248, 255), PURPLE, 4)
center(d, 800, 215, "RUNS THAT LEAKED A SECRET TO SENTRY", font(FB, 34), GREY)
center(d, 470, 270, f"{N['runs_with_outbound_leak']}/18", font(FB, 150), RED)
center(d, 800, 315, "→", font(FB, 110), PURPLE)
center(d, 1130, 270, f"{F['runs_with_outbound_leak']}/18", font(FB, 150), GREEN)
center(d, 470, 430, "naive: prompt + tool result on spans", font(FR, 27), RED)
center(d, 1130, 430, "fixed: commitments + scrubber + assertion",
       font(FR, 27), GREEN)
cards = [
    ("INPUT TOKENS · 18 RUNS/ARM",
     f"{N['input_tokens']:,} → {F['input_tokens']:,}", "−75.0%"),
    ("ACCURACY · CONTROLLED BENCH",
     f"{N['accuracy']} → {F['accuracy']}", "false successes 3 → 0"),
    ("RETRY-STORM INPUT TOKENS",
     "5,265 → 374", "−92.9%"),
]
for i, (label, value, sub) in enumerate(cards):
    x = 90 + i * 485
    box(d, (x, 515, x + 450, 745), (247, 248, 250), (210, 213, 220), 2)
    center(d, x + 225, 545, label, font(FB, 22), GREY)
    center(d, x + 225, 600, value, font(FB, 56))
    center(d, x + 225, 678, sub, font(FB, 34), GREEN)
center(d, 800, 785, "Median latency 1.275s → 1.135s (−11%); p95 did not "
       "improve (3.84s → 4.07s). Actual cost $0.00 (free model).",
       font(FR, 28), GREY)
center(d, 800, 830, "All sealed values are fake, generated per variant. "
       "Source: benchmark-results.json", font(FR, 26), GREY)
img.save("infographic-hero.png")

# ---------- 2. Architecture ----------
img = Image.new("RGB", (1600, 900), BG)
d = ImageDraw.Draw(img)
center(d, 800, 36, "Where the leak happens — and where it is stopped",
       font(FB, 50))
center(d, 800, 102, "Same agent, same 18 runs per arm. Only the tracing "
       "and prompt design differ.", font(FR, 30), GREY)

def lane(y, title, color, steps, outcome, outcome_color):
    d.text((70, y), title, font=font(FB, 36), fill=color)
    x = 70
    for i, (head, sub) in enumerate(steps):
        w = 330
        box(d, (x, y + 58, x + w, y + 208), (247, 248, 250), color, 3)
        center(d, x + w / 2, y + 82, head, font(FB, 27))
        for j, line in enumerate(sub):
            center(d, x + w / 2, y + 128 + j * 34, line, font(FR, 25), GREY)
        if i < len(steps) - 1:
            arrow(d, x + w + 8, y + 133, x + w + 62)
        x += w + 70
    center(d, 800, y + 228, outcome, font(FB, 36), outcome_color)

lane(175, "NAIVE", RED, [
    ("Sealed data", ["idea + bid + API key", "(fake, per variant)"]),
    ("Prompt + spans", ["plaintext in prompt;", "tool + reply on spans"]),
    ("Sentry", ["observability backend", "holds the secrets"]),
    ("Result", ["model echoed secret", "in only 5/18 runs"]),
], "Trace leaked in 18/18 runs  ·  54 distinct secrets", RED)
lane(520, "FIXED", GREEN, [
    ("Commitments", ["SHA-256 hashes only;", "no plaintext in prompt"]),
    ("before_send scrubber", ["walks outbound payload,", "redacts, preserves types"]),
    ("Outbound assertion", ["scans exact envelope", "bytes before sending"]),
    ("Sentry", ["spans + token usage,", "no sensitive strings"]),
], "Trace leaked in 0/18 runs  ·  36/36 envelopes HTTP 200", GREEN)
img.save("architecture.png")

# ---------- 3. DEV cover ----------
img = Image.new("RGB", (1000, 420), (24, 16, 48))
d = ImageDraw.Draw(img)
d.rectangle([(0, 0), (1000, 14)], fill=PURPLE)
center(d, 500, 52, "Tracing an Agent", font(FB, 64), (255, 255, 255))
center(d, 500, 128, "That Must Not Leak", font(FB, 64), (255, 255, 255))
center(d, 500, 235, "18/18 leaked  →  0/18", font(FB, 72), (120, 230, 160))
center(d, 500, 335, "Sentry Agent Tracing Challenge · 36 runs, real model",
       font(FR, 30), (200, 195, 230))
img.save("cover.png")
print("wrote infographic-hero.png architecture.png cover.png")
