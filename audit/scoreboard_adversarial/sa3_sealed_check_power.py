"""SA3 - what could the sealed S4 directional check have shown? Uses ONLY (a) the committed sealed-run OUTPUT text
(prereg/OUTPUT_sealed_run.txt: the sealed DiD, z and cell sizes) and (b) DEV 2009-2023 cell rates from
audit/out/a2_inference_s4_dev.txt. No 2024-25 raw data or table is opened; nothing new is computed from sealed data
(post-hoc analysis of the run's saved outputs is permitted by prereg commitment 3).

1. Enumerates the integer removal counts in the four sealed cells that reproduce the committed DiD (+0.1771) and
   z (0.95) to the printed precision.
2. Simulates the pre-registered sealed criterion (consistent if DiD > 0; inconsistent if DiD < -0.05) under
   (i) a no-score-effect null calibrated to DEV rates and (ii) the DEV estimate as truth, at the sealed cell sizes.
Usage: /usr/local/bin/python3 audit/scoreboard_adversarial/sa3_sealed_check_power.py
"""
import os, math, re
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "audit", "scoreboard_adversarial", "out")
txt = open(os.path.join(ROOT, "prereg", "OUTPUT_sealed_run.txt")).read()
m = re.search(r"SEALED-ONLY.*?S4 diagnosed DiD: \+([0-9.]+)\s+z=([0-9.]+).*?\('CLOSE', 0\): (\d+), \('CLOSE', 1\): (\d+), \('DECIDED', 0\): (\d+), \('DECIDED', 1\): (\d+)", txt, re.S)
did_s, z_s = float(m.group(1)), float(m.group(2))
nC0, nC1, nD0, nD1 = map(int, m.groups()[2:])
L = [f"Sealed S4 (committed output): DiD +{did_s}, z {z_s}, cells n: C0 {nC0}, C1 {nC1}, D0 {nD0}, D1 {nD1}"]

sols = []
for a in range(nC0 + 1):
    for b in range(nC1 + 1):
        for c in range(nD0 + 1):
            for d in range(nD1 + 1):
                r = [a / nC0, b / nC1, c / nD0, d / nD1]
                did = (r[3] - r[2]) - (r[1] - r[0])
                var = sum(x * (1 - x) / n for x, n in zip(r, [nC0, nC1, nD0, nD1]))
                if var <= 0:
                    continue
                z = did / math.sqrt(var)
                if abs(did - did_s) < 5e-5 and abs(z - z_s) < 5e-3:
                    sols.append((a, b, c, d))
L.append("Removal counts (C0, C1, D0, D1) consistent with the committed DiD and z: " + str(sols))

# DEV rates (audit/out/a2_inference_s4_dev.txt): C0 21/916, C1 5/81, D0 10/311, D1 7/31
qc, vc, qd, vd = 21 / 916, 5 / 81, 10 / 311, 7 / 31
null_vd = qd + (vc - qc)          # no score effect: same violent excess in DECIDED as in CLOSE
rng = np.random.default_rng(20261104)
def sim(vd_true, R=200000):
    a = rng.binomial(nC0, qc, R) / nC0; b = rng.binomial(nC1, vc, R) / nC1
    c = rng.binomial(nD0, qd, R) / nD0; d = rng.binomial(nD1, vd_true, R) / nD1
    did = (d - c) - (b - a)
    return np.mean(did > 0), np.mean(did >= -0.05), np.mean(d > 0)
for lab, v in [("null (no score effect; violent-DECIDED rate %.3f)" % null_vd, null_vd), ("DEV estimate true (violent-DECIDED rate %.3f)" % vd, vd)]:
    pos, notinc, any_d = sim(v)
    L.append(f"{lab}: P(sealed DiD > 0) = {pos:.2f}; P(not 'inconsistent', DiD >= -0.05) = {notinc:.2f}; P(>=1 removal among {nD1} violent DECIDED snaps) = {any_d:.2f}")
L.append("Likelihood ratio of 'consistent' (DEV-true vs null) = %.2f" % (sim(vd)[0] / sim(null_vd)[0]))
open(os.path.join(OUT, "sa3_sealed_check_power.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
