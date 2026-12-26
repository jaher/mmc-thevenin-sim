# 50-level MMC between AC and DC Thévenin grids

**49 half-bridge submodules per arm give 50 nominal arm voltage levels** by inserting 0 through 49 cells. Six arms have 294 independent capacitor voltages and 294 binary gate states. The instantaneous inserted voltage depends on which capacitors are selected. The level count refers to the arm, not to the AC line-to-line waveform.

The simulated converter reverses from absorbing 16 MW at the AC grid to delivering 32 MW. The final two cycles show **3.846–3.878% peak-to-peak ripple**. Each trace sums all 49 cell voltages, including bypassed cells.

![Six upper and lower arm capacitor sums over the last two cycles and the complete power reversal](docs/sums.png)

[Interactive Pages site](https://jaher.github.io/mmc-thevenin-sim/) · [All supporting plots](docs/signals.png) · [7,200 samples](docs/run.csv) · [Unrounded metrics](docs/metrics.json) · [Workflow runs](https://github.com/jaher/mmc-thevenin-sim/actions)

## Reproduce the case

Use Python 3.11. Only NumPy is required to simulate or run the unit tests. Matplotlib generates the two PNGs. Serve the committed site as static files without a build step.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python results.py
python -m http.server 8000 --directory docs
```

Open [localhost:8000](http://localhost:8000). Toggle individual traces, switch time windows or use the arrow keys on a focused plot. PNGs provide a fallback when JavaScript or CSV fetching is unavailable.

For the complete switching history, run this in the repository root.

```python
import numpy as np
from mmc import Case, simulate

t, x, v, s, checks = simulate(Case())
np.savez_compressed("states.npz", time=t, arm_current=x, capacitor=v, inserted=s)
```

The simulation returns 7,201 endpoint samples and 7,200 gate intervals. The arm axis is AU, BU, CU, AL, BL, CL. Arrays `v[k, arm, cell]` and `s[k, arm, cell]` retain fixed cell identities throughout. Each CSV row starts an interval. DC terminal voltage is the interval midpoint value. The other electrical samples are left endpoints. The A-upper min/max columns span all 49 cells at that instant. The site and reported statistics describe the supplied case. Changing the case also requires updating the fixed plot windows and text.

## Operating point

| Quantity | Value |
|---|---|
| Reference rating | 40 MVA, three phases, 50 Hz |
| AC ideal source | 50 kV line-to-line RMS, 40.825 kV phase peak, positive abc sequence |
| AC series impedance per phase | 0.20 Ω and 8 mH |
| DC ideal source | 100 kV, capable of sourcing and sinking current |
| DC loop impedance, both conductors combined | 0.35 Ω and 12 mH |
| Each upper or lower arm | 0.16 Ω and 18 mH in series with 49 cells |
| Individual capacitor | 8 mF, precharged to 100,000/49 V (2,040.816 V) |
| Initial state | All currents, PI integrators and prior cycle voltage errors zero, phase A at positive crest, first mask computed at t = 0 |
| Grid active power target | Linear 0 to −16 MW over 0–60 ms, hold until 120 ms, linear to +32 MW at 200 ms, hold until 360 ms |
| Grid reactive power target | 0 Mvar throughout |
| Control and modulation | 20 kHz, synchronous sampling, zero-order hold on gates |
| Integrator | Implicit midpoint, 50 µs, 360 ms total, 18 cycles |

## Circuit and signs

For phase k, the upper current flows from DC+ to the phase node. The lower current flows from there to DC−. AC current i flows from converter to grid. Positive DC current I enters the converter at DC+. Thus positive AC power denotes export. The AC star is floating, so the sum of phase currents is zero. The DC source absorbs power during import.

The following equations use elementwise phase quantities, with e the vector of ideal phase-to-neutral grid voltages and Π the projection that removes the three-phase mean. Subscripts u and l denote upper and lower arms. V is the converter's DC terminal voltage.

```text
θk = 2π f t − 2π k/3,   k = 0,1,2        e_k = √(2/3) V_LL cos θk
i = i_u − i_l                             z = (i_u + i_l)/2
i_u = z + i/2                             i_l = z − i/2
I = Σ_k z_k = Σ_k i_u,k = Σ_k i_l,k       Π y = y − mean(y)

C dv_j/dt = s_j i_arm,   s_j ∈ {0,1}      u_arm = Σ_j s_j v_j
S_arm = Σ_j v_j                           V = E_dc − R_dc I − L_dc dI/dt

L_arm dz/dt = (V − u_u − u_l)/2 − R_arm z
(L_s + L_arm/2) di/dt = Π[(u_l − u_u)/2 − e] − (R_s + R_arm/2) i
```

The DC current derivative couples all three z equations through the common series inductance. Substitution gives the mass matrix L_arm Id + (L_dc/2) 11ᵀ. The six stored arm currents have five independent degrees of freedom under the three-wire constraint. Grid and DC currents follow from KCL, so duplicating them as independent states would overconstrain the circuit.

In [mmc.py](mmc.py), x stacks the six currents. D and Z map x to i and z. The matrix K maps arm driving voltages to current derivatives on the constrained subspace. With gate masks fixed for a step h, the midpoint inserted voltage equals the initial inserted sum plus h n i_mid/(2C), where n counts inserted cells in that arm. This eliminates the capacitor unknowns from a 6 × 6 linear solve. Every capacitor then receives its own update h s_j i_mid/C. A positive current charges inserted cells. Bypassed cells hold their voltage.

## Controller

The grid angle is known exactly, so no PLL is needed. The amplitude-invariant Park transform has rows cos θ and −sin θ scaled by 2/3. Set E to phase peak, L = L_s + L_arm/2, R = R_s + R_arm/2 and ω = 2π f. With current error ε and PI state ξ, the commanded differential voltage is

```text
[id*, iq*] = [P*, −Q*] / (1.5 E)
u_dq = [E, 0] + 1200 L ε + ξ + ω L [−iq, id]
ξ_next = ξ + h_control 1200 R ε
a_k = u_d cos θk − u_q sin θk
```

For each leg let b_u and b_l be the trailing 400-sample averages of S_arm − E_dc in volts. The common voltage m regulates z. Mean error corrects leg energy and differential error adds an in-phase fundamental to exchange energy between the arms.

```text
z* = P*/(3 E_dc) − 0.006 (b_u + b_l)/2 + 0.016 (b_u − b_l) cos θk
m  = (E_dc − R_dc I)/2 − R_arm z + 35 (z − z*)
u_u* = m − a_k                      u_l* = m + a_k
```

The 35 Ω proportional feedback damps circulating current, including the 100 Hz component. There is no dedicated resonant controller. Each requested voltage divided by the measured arm mean cell voltage is rounded to nearest integer (ties to even) and clipped to 0…49. At each sample, insert the lowest-voltage cells for nonnegative current and highest for negative current. Equal voltages use stable cell order. The mask holds until the next control instant.

## Numerical checks

For 320 ms ≤ t < 360 ms, ripple is 100 × (maximum − minimum) / mean. The window includes 800 samples per trace.

| Arm | Mean (kV) | Peak-to-peak (kV) | Ripple (%) |
|---|---:|---:|---:|
| A upper | 99.846 | 3.872 | 3.878 |
| A lower | 99.840 | 3.871 | 3.878 |
| B upper | 99.968 | 3.850 | 3.851 |
| B lower | 99.968 | 3.844 | 3.846 |
| C upper | 99.948 | 3.865 | 3.867 |
| C lower | 99.941 | 3.862 | 3.864 |

Mean AC power moved from −16.042 MW over 100–120 ms to +31.984 MW and −0.00255 Mvar in the final window. Phase RMS currents were 369.40, 369.10 and 369.50 A. Their range was 0.108% of their mean. Mean DC voltage and current were 99.887 kV and 322.00 A. All arm means were within 0.16% of the nominal DC voltage. The largest simultaneous spread within one arm across the entire run was 2.374 V.

The stored energy and net input power include **all** series inductors, resistances and cell capacitors.

```text
W = (C Σ v_j² + L_arm xᵀx + L_s iᵀi + L_dc I²)/2
p = E_dc I − eᵀi − R_arm xᵀx − R_s iᵀi − R_dc I²
residual(t) = W(t) − W(0) − Σ h p_mid
```

The maximum cumulative mismatch was 1.02 × 10⁻⁸ J over 7.63 MJ of absolute AC energy transfer. The largest midpoint KVL residual was 1.82 × 10⁻¹⁰ V, and the largest absolute sum of grid currents was 7.62 × 10⁻¹² A. These residuals check algebraic consistency. For a step sensitivity check, two 25 µs solves per gate interval changed arm means by at most 77 V, peak-to-peak values by at most 26 V and mean DC current by 0.073 A. Rounding near a switching threshold can change subsequent selections across numerical libraries.

## Limits

This case assumes ideal binary half-bridges with no semiconductor losses, dead time, ESR, leakage or sensor noise. It starts precharged and omits inrush, start-up sequencing, faults, protection and saturation management beyond insertion clipping. Sorting is unconstrained by switching cost. The AC grid is balanced and stiff behind its impedance. Results characterize this finite operating sequence, without establishing general stability, hardware ratings or switching-loss performance.

## Publishing and verification

At initial preparation on 26 December 2026, GitHub reported an empty remote and `has_pages: false`. The authoring container had no GitHub login and Pages creation returned HTTP 401. [Current workflow status](https://github.com/jaher/mmc-thevenin-sim/actions/workflows/pages.yml) and the [deployed commit](https://jaher.github.io/mmc-thevenin-sim/revision.txt) supersede that initial observation after publication.

From a clean main checkout on an authenticated host with GitHub CLI, NumPy and repository permissions for workflow pushes and Pages administration, run `./publish.sh`. It tests, pushes without force, selects **Settings → Pages → GitHub Actions**, watches the run for the pushed SHA, and checks remote main and the deployed bytes. The workflow uploads the static contents of `docs/` plus a revision stamp. Pull requests only run tests. Main deployments also verify the rendered plots and save a screenshot as the live-waveforms artifact.

To check locally, install Playwright with `python -m pip install playwright` and run `python verify_site.py` with Chromium or Google Chrome on PATH. Alternatively install the browser with `python -m playwright install chromium`. To compare a live deployment with a clean checkout, pass the Pages URL as the first argument. The check requires HTTP 200 and matching bytes for the revision and every site file.
