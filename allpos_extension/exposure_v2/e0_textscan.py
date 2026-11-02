#!/usr/bin/env python3
"""e0_textscan.py — STEP 1 inventory: which hit-related text patterns exist in pbp `desc` (DEV games, 2016-2023).
Counts only; no removal outcome, no band, no diagnosis. Sample desc strings (names) -> out/private (git-ignored).
Also checks how injury notes attach to plays (same play vs a following administrative row)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecommon import *

dev, _ = load_split()
PATS = {
    "was injured": r"was injured",
    "injured (any)": r"injur",
    "Injury update": r"injury update",
    "concussion": r"concussion",
    "head (word)": r"\bhead\b",
    "helmet": r"helmet",
    "neck": r"\bneck\b",
    "hit (word)": r"\bhit\b",
    "hit by": r"hit by",
    "violent": r"violent",
    "defenseless": r"defenseless",
    "targeting": r"targeting",
    "lowering the head (penalty)": r"lowering the head",
    "unnecessary roughness": r"unnecessary roughness",
    "face mask": r"face ?mask",
    "horse collar": r"horse collar",
    "crackback": r"crackback",
    "blindside": r"blindside",
    "roughing the passer": r"roughing the passer",
    "brackets [x] (qb hit/pressure)": r"\[[^\]]+\]",
    "incomplete pass with (defender)": r"pass incomplete[^.]*\([^)]+\)",
    "tackle list with ';' (2+ tacklers)": r"\([^)]*;[^)]*\)",
    "assisted/shared marker": r"\bshared\b",
    "replay / medical": r"medical|trainer|spotter|evaluat",
    "evaluated for": r"evaluated for",
    "return is": r"return is",
}
cnt = {k: 0 for k in PATS}
cnt_null_pt = {k: 0 for k in PATS}
tot = 0; tot_null = 0
samples = {k: [] for k in PATS}
attach = []
for y in SEASONS:
    p = read_pbp(y, ["desc", "play_type", "order_sequence", "timeout"], dev)
    p["desc"] = p.desc.fillna("")
    tot += len(p); tot_null += int(p.play_type.isna().sum())
    for k, rx in PATS.items():
        m = p.desc.str.contains(rx, case=False, regex=True)
        cnt[k] += int(m.sum())
        cnt_null_pt[k] += int((m & p.play_type.isna()).sum())
        if len(samples[k]) < 12:
            samples[k] += list(p.desc[m].sample(min(int(m.sum()), 3), random_state=y).values) if m.sum() else []
    # injury notes: on which row type do they sit?
    m = p.desc.str.contains("was injured", case=False)
    attach.append(p.loc[m, "play_type"].fillna("NULL").value_counts())
print(f"DEV pbp rows 2016-23: {tot:,} (null play_type {tot_null:,})")
res = pd.DataFrame({"pattern": list(PATS), "regex": list(PATS.values()), "n_rows": [cnt[k] for k in PATS],
                    "n_rows_null_play_type": [cnt_null_pt[k] for k in PATS]})
print(res.to_string(index=False))
res.to_csv(os.path.join(OUT, "e0_textscan_counts.csv"), index=False)
a = pd.concat(attach, axis=1).sum(axis=1).sort_values(ascending=False)
print("\n'was injured' rows by play_type of the row carrying it:\n", a.to_string())
a.rename("n").to_csv(os.path.join(OUT, "e0_injnote_rowtype.csv"))
with open(os.path.join(PRIV, "e0_textscan_samples.txt"), "w") as f:
    for k, v in samples.items():
        f.write(f"\n=== {k} ===\n")
        for s in v[:12]:
            f.write(s + "\n")
print("samples -> out/private/e0_textscan_samples.txt")
