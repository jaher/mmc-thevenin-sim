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
| Individual capacitor | 8 mF, precharged to $\frac{100{,}000}{49}\,\mathrm{V}$ (2,040.816 V) |
| Initial state | All currents, PI integrators and prior cycle voltage errors zero, phase A at positive crest, first mask computed at $t=0$ |
| Grid active power target | Linear 0 to −16 MW over 0–60 ms, hold until 120 ms, linear to +32 MW at 200 ms, hold until 360 ms |
| Grid reactive power target | 0 Mvar throughout |
| Control and modulation | 20 kHz, synchronous sampling, zero-order hold on gates |
| Integrator | Implicit midpoint, 50 µs, 360 ms total, 18 cycles |

## Circuit and signs

For phase $k$, the upper current $i_{\mathrm{u}}$ flows from DC+ to the phase node. The lower current $i_{\ell}$ flows from there to DC−. AC current $i$ flows from converter to grid. Positive DC current $I$ enters the converter at DC+. Thus positive AC power denotes export. The AC star is floating, so the sum of phase currents is zero. The DC source absorbs power during import.

Phase quantities are applied elementwise. At time $t$, the ideal phase-to-neutral grid voltage vector $e$ follows from frequency $f$ and line-to-line RMS voltage $V_{\mathrm{LL}}$. The projection $\Pi$ removes the three-phase mean from a vector $y$, with $\mathbf{1}$ the three-entry vector of ones.

$$
\begin{aligned}
\theta_k &= 2\pi f t - \frac{2\pi k}{3}, \qquad k\in\{0,1,2\}, \\
e_k &= \sqrt{\frac{2}{3}}\, V_{\mathrm{LL}}\cos\theta_k, \\
\Pi y &= y - \operatorname{mean}(y)\,\mathbf{1}.
\end{aligned}
$$

Let $z$ denote the circulating current in each leg. The arm currents and DC current satisfy

$$
\begin{aligned}
i &= i_{\mathrm{u}} - i_{\ell}, & z &= \frac{i_{\mathrm{u}}+i_{\ell}}{2}, \\
i_{\mathrm{u}} &= z + \frac{i}{2}, & i_{\ell} &= z - \frac{i}{2}.
\end{aligned}
\tag{1}
$$

$$
I = \sum_{k=0}^{2} z_k
  = \sum_{k=0}^{2} i_{\mathrm{u},k}
  = \sum_{k=0}^{2} i_{\ell,k}.
\tag{2}
$$

For cell $j$ of an arm, $C$ is the capacitance, $v_j$ the capacitor voltage and $s_j$ the insertion state. The inserted voltage $u_{\mathrm{arm}}$ depends on the gate mask, while $S_{\mathrm{arm}}$ sums all cells. An overdot denotes a time derivative.

$$
\begin{aligned}
C\dot v_j &= s_j i_{\mathrm{arm}}, \qquad s_j\in\{0,1\}, \\
u_{\mathrm{arm}} &= \sum_{j=1}^{49} s_j v_j, \qquad
S_{\mathrm{arm}} = \sum_{j=1}^{49} v_j.
\end{aligned}
\tag{3}
$$

The ideal DC source voltage is $E_{\mathrm{dc}}$ and the converter terminal voltage is $V$. Resistance and inductance subscripts $\mathrm{dc}$, $\mathrm{arm}$ and $s$ denote the DC loop, each arm and each AC grid phase, respectively. The upper and lower inserted voltages are $u_{\mathrm{u}}$ and $u_{\ell}$.

$$
V = E_{\mathrm{dc}} - R_{\mathrm{dc}} I - L_{\mathrm{dc}}\dot I.
\tag{4}
$$

$$
L_{\mathrm{arm}}\dot z = \frac{V-u_{\mathrm{u}}-u_{\ell}}{2} - R_{\mathrm{arm}} z.
\tag{5}
$$

$$
\left(L_s+\frac{L_{\mathrm{arm}}}{2}\right)\dot i = \Pi\!\left[\frac{u_{\ell}-u_{\mathrm{u}}}{2}-e\right] - \left(R_s+\frac{R_{\mathrm{arm}}}{2}\right)i.
\tag{6}
$$

The DC current derivative couples all three $z$ equations through the common series inductance. Substitution gives the mass matrix $L_{\mathrm{arm}}\mathbf{I}_3 + \frac{L_{\mathrm{dc}}}{2}\mathbf{1}\mathbf{1}^{\mathsf T}$, where $\mathbf{I}_3$ is the identity matrix. The six stored arm currents have five independent degrees of freedom under the three-wire constraint. Grid and DC currents follow from KCL, so duplicating them as independent states would overconstrain the circuit.

In [mmc.py](mmc.py), $x$ stacks the six currents. $D$ and $Z$ map $x$ to $i$ and $z$. The matrix $K$ maps arm driving voltages to current derivatives on the constrained subspace. With gate masks fixed for a step $h$, the midpoint inserted voltage equals the initial inserted sum plus $\frac{h n i_{\mathrm{mid}}}{2C}$, where $n$ counts inserted cells in that arm and $i_{\mathrm{mid}}$ is its midpoint current. This eliminates the capacitor unknowns from a $6 \times 6$ linear solve. Every capacitor then receives its own update $\Delta v_j = \frac{h s_j i_{\mathrm{mid}}}{C}$. A positive current charges inserted cells. Bypassed cells hold their voltage.

## Controller

The grid angle is known exactly, so no PLL is needed. The amplitude-invariant Park transform has rows $\cos\theta$ and $-\sin\theta$ scaled by $\frac{2}{3}$. Let $E$ be the phase peak and define the effective inductance, resistance and angular frequency by

$$
L = L_s + \frac{L_{\mathrm{arm}}}{2}, \qquad
R = R_s + \frac{R_{\mathrm{arm}}}{2}, \qquad
\omega = 2\pi f.
$$

Stars mark references. Active and reactive power commands $P^\ast$ and $Q^\ast$ set the direct and quadrature current references. With current error $\varepsilon$, PI state $\xi$ and control interval $h_{\mathrm{control}}$, the controller computes the differential voltage $u_{dq}$ and its phase command $a_k$.

$$
\begin{aligned}
\begin{bmatrix} i_d^\ast \\ i_q^\ast \end{bmatrix}
&= \frac{1}{1.5 E}\begin{bmatrix} P^\ast \\ -Q^\ast \end{bmatrix}, \\
u_{dq} &= \begin{bmatrix} E \\ 0 \end{bmatrix} + 1200 L\varepsilon + \xi + \omega L \begin{bmatrix} -i_q \\ i_d \end{bmatrix}, \\
\xi_{\mathrm{next}} &= \xi + 1200 h_{\mathrm{control}} R\varepsilon, \\
a_k &= u_d\cos\theta_k - u_q\sin\theta_k.
\end{aligned}
$$

For each leg let $b_{\mathrm{u}}$ and $b_{\ell}$ be the trailing 400-sample averages of $S_{\mathrm{arm}} - E_{\mathrm{dc}}$ in volts. The common voltage $m$ regulates $z$. Mean error corrects leg energy and differential error adds an in-phase fundamental to exchange energy between the arms.

$$
\begin{aligned}
z^\ast &= \frac{P^\ast}{3 E_{\mathrm{dc}}} - 0.006\,\frac{b_{\mathrm{u}}+b_{\ell}}{2} + 0.016\,(b_{\mathrm{u}}-b_{\ell})\cos\theta_k, \\
m &= \frac{E_{\mathrm{dc}}-R_{\mathrm{dc}}I}{2} - R_{\mathrm{arm}}z + 35\,(z-z^\ast), \\
u_{\mathrm{u}}^\ast &= m - a_k, \qquad u_{\ell}^\ast = m + a_k.
\end{aligned}
$$

The 35 Ω proportional feedback damps circulating current, including the 100 Hz component. There is no dedicated resonant controller. Each requested voltage divided by the measured arm mean cell voltage is rounded to nearest integer (ties to even) and clipped to $[0,49]$. At each sample, insert the lowest-voltage cells for nonnegative current and highest for negative current. Equal voltages use stable cell order. The mask holds until the next control instant.

## Numerical checks

For $320\,\mathrm{ms} \le t < 360\,\mathrm{ms}$, each trace has 800 samples. The peak-to-peak ripple as a percentage of the arm mean is

$$
\mathrm{Ripple}\,(\%) =
100\,\frac{\max S_{\mathrm{arm}} - \min S_{\mathrm{arm}}}{\operatorname{mean}(S_{\mathrm{arm}})}.
$$

| Arm | Mean (kV) | Peak-to-peak (kV) | Ripple (%) |
|---|---:|---:|---:|
| A upper | 99.846 | 3.872 | 3.878 |
| A lower | 99.840 | 3.871 | 3.878 |
| B upper | 99.968 | 3.850 | 3.851 |
| B lower | 99.968 | 3.844 | 3.846 |
| C upper | 99.948 | 3.865 | 3.867 |
| C lower | 99.941 | 3.862 | 3.864 |

Mean AC power moved from −16.042 MW over 100–120 ms to +31.984 MW and −0.00255 Mvar in the final window. Phase RMS currents were 369.40, 369.10 and 369.50 A. Their range was 0.108% of their mean. Mean DC voltage and current were 99.887 kV and 322.00 A. All arm means were within 0.16% of the nominal DC voltage. The largest simultaneous spread within one arm across the entire run was 2.374 V.

Stored energy $W$ and net input power $p$ include **all** series inductors, resistances and cell capacitors. Here the capacitor sum covers all 294 cells. The cumulative residual uses the midpoint power $p_{\mathrm{mid},r}$ of each step $r$ up to time $t$.

$$
\begin{aligned}
W &= \frac{1}{2}\left(C\sum_{j=1}^{294}v_j^2 + L_{\mathrm{arm}}x^{\mathsf T}x + L_s i^{\mathsf T}i + L_{\mathrm{dc}} I^2\right), \\
p &= E_{\mathrm{dc}}I - e^{\mathsf T}i - R_{\mathrm{arm}}x^{\mathsf T}x - R_s i^{\mathsf T}i - R_{\mathrm{dc}} I^2, \\
\operatorname{residual}(t) &= W(t)-W(0)-\sum_{r=1}^{t/h} h\,p_{\mathrm{mid},r}.
\end{aligned}
$$

The maximum cumulative mismatch was $1.02 \times 10^{-8}\,\mathrm{J}$ over 7.63 MJ of absolute AC energy transfer. The largest midpoint KVL residual was $1.82 \times 10^{-10}\,\mathrm{V}$, and the largest absolute sum of grid currents was $7.62 \times 10^{-12}\,\mathrm{A}$. These residuals check algebraic consistency. For a step sensitivity check, two 25 µs solves per gate interval changed arm means by at most 77 V, peak-to-peak values by at most 26 V and mean DC current by 0.073 A. Rounding near a switching threshold can change subsequent selections across numerical libraries.

## Limits

This case assumes ideal binary half-bridges with no semiconductor losses, dead time, ESR, leakage or sensor noise. It starts precharged and omits inrush, start-up sequencing, faults, protection and saturation management beyond insertion clipping. Sorting is unconstrained by switching cost. The AC grid is balanced and stiff behind its impedance. Results characterize this finite operating sequence, without establishing general stability, hardware ratings or switching-loss performance.

## Publishing and verification

Use **Settings → Pages → Build and deployment → Source → GitHub Actions** before pushing to main. A branch build can publish a Jekyll rendering of this README over the tested site, even after the custom workflow has deployed successfully.

From a clean main checkout on an authenticated host with GitHub CLI, NumPy and repository permissions for workflow pushes and Pages administration, run `./publish.sh`. It tests, sets and confirms the Pages source before pushing without force, watches the [workflow run](https://github.com/jaher/mmc-thevenin-sim/actions/workflows/pages.yml) for the pushed SHA, and checks remote main and the [deployed revision](https://jaher.github.io/mmc-thevenin-sim/revision.txt).

The workflow publishes the static contents of `docs/` plus a revision stamp. Pull requests only run tests. Main deployments also check the canonical HTML, rendered plots, KaTeX equations and narrow layout. The live-waveforms artifact contains the waveform and equation screenshots.

To check locally, install Playwright with `python -m pip install playwright` and run `python verify_site.py` with Chromium or Google Chrome on PATH. Alternatively install the browser with `python -m playwright install chromium`. To compare a live deployment with a clean checkout, pass the Pages URL as the first argument. The check requires HTTP 200 and matching bytes for the revision and every site file.
