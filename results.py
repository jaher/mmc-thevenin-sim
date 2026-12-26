"""Generate all data and fallback figures used by the static site."""
import json
from dataclasses import asdict
from pathlib import Path
import numpy as np
from mmc import ARMS, Case, Circuit, D, Z, simulate

OUT = Path(__file__).parent / 'docs'
COLORS = ['#215be5', '#008473', '#d14828', '#8e54d8', '#ce3783', '#b47a00']
ORDER = [0, 3, 1, 4, 2, 5]


def generate(p=Case()):
    t, x, v, s, checks = simulate(p)
    sums = v.sum(axis=2)
    ac = x @ D.T
    plant = Circuit(p)
    grid = np.array([plant.grid(tk) for tk in t])
    idc = (x @ Z.T).sum(axis=1)
    vdc_mid = p.vdc - p.rd * (idc[1:] + idc[:-1]) / 2 - p.ld * np.diff(idc) / p.period
    power = (ac * grid).sum(axis=1)
    q = (ac * (np.roll(grid, -1, axis=1) - np.roll(grid, 1, axis=1))).sum(axis=1) / np.sqrt(3)
    # One row per gate interval, left endpoint except DC terminal voltage.
    cols = {'ms': t[:-1]*1e3}
    for prefix, labels, data in [
            ('sum_kV', ARMS, sums/1e3), ('arm_A', ARMS, x),
            ('ac_A', 'ABC', ac), ('grid_kV', 'ABC', grid/1e3),
            ('count', ARMS, s.sum(axis=2))]:
        for name, series in zip(labels, data.T):
            cols[prefix+'_'+name] = series[:len(s)]
    cols.update(dc_A=idc[:-1], dc_mid_kV=vdc_mid/1e3,
                min_V_AU=v[:-1, 0].min(axis=1), max_V_AU=v[:-1, 0].max(axis=1),
                P_MW=power[:-1]/1e6, P_ref_MW=p.power(t[:-1])/1e6, Q_Mvar=q[:-1]/1e6)
    np.savetxt(OUT/'run.csv', np.column_stack(list(cols.values())), delimiter=',',
               header=','.join(cols), comments='', fmt='%.10g')
    w = slice(-801, -1)
    rms = np.sqrt(np.mean(ac[w]**2, axis=0))
    stats = dict(case=asdict(p), checks=checks, steady_start_ms=t[-801]*1000,
                 rms_A=rms.tolist(), rms_spread_pct=100*np.ptp(rms)/rms.mean(),
                 max_sm_spread_V=np.ptp(v, axis=2).max(), dc_A=idc[w].mean(),
                 dc_mid_kV=vdc_mid[-800:].mean()/1e3,
                 P_MW=power[w].mean()/1e6, Q_Mvar=q[w].mean()/1e6,
                 import_MW=power[2000:2400].mean()/1e6,
                 arms={arm: dict(mean_kV=a.mean(), min_kV=a.min(), max_kV=a.max(),
                                 pp_kV=np.ptp(a), ripple_pct=100*np.ptp(a)/a.mean())
                       for arm, a in zip(ARMS, sums[w].T/1e3)})
    (OUT/'metrics.json').write_text(json.dumps(stats, indent=2)+'\n')
    print(json.dumps(stats, indent=2))
    return cols


def figures(cols):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                        'axes.spines.left': False, 'axes.edgecolor': '#bdcbd8',
                        'text.color': '#182942', 'axes.labelcolor': '#465970',
                        'xtick.color': '#465970', 'ytick.color': '#465970'})

    def plot(ax, prefix, unit, title, start, labels=ARMS):
        sel = cols['ms'] >= start
        for j in ORDER if labels == ARMS else range(len(labels)):
            key = prefix+'_'+labels[j] if prefix else labels[j]
            name = (labels[j][0] + (' upper' if j < 3 else ' lower')) if labels == ARMS else labels[j]
            ax.plot(cols['ms'][sel], cols[key][sel], color=COLORS[j], label=name,
                    lw=1.4 if start else .8, ls='--' if labels == ARMS and j >= 3 else '-')
        ax.set_title(title, loc='left', fontweight='bold', pad=12)
        ax.grid(color='#e3eaf1', linewidth=.7)
        ax.set_xlim(start, 360)
        ax.set_ylabel(unit)
        ax.set_xlabel('Time (ms)')
        ax.legend(ncol=len(labels), frameon=False, loc='lower right', bbox_to_anchor=(1, 1),
                  fontsize=8, columnspacing=1)

    fig, axs = plt.subplots(2, 1, figsize=(12, 6.7), height_ratios=[2, 1], layout='constrained')
    plot(axs[0], 'sum_kV', 'Arm sum (kV)', 'Capacitor voltage sums · final two cycles', 320)
    plot(axs[1], 'sum_kV', 'Arm sum (kV)', 'Full reversal', 0)
    fig.savefig(OUT/'sums.png', dpi=165)
    plt.close(fig)
    fig, axs = plt.subplots(4, 2, figsize=(16, 13), layout='constrained')
    for ax, args in zip(axs.flat, [
            ('arm_A', 'A', 'Arm currents', 320),
            ('count', 'SMs', 'Inserted cells', 320),
            ('grid_kV', 'kV', 'Grid source', 320, 'ABC'),
            ('ac_A', 'A', 'Grid currents', 320, 'ABC'),
            ('', 'kV', 'DC terminal', 0, ['dc_mid_kV']),
            ('', 'A', 'DC current', 0, ['dc_A']),
            ('', 'V', 'A upper · cell range', 320, ['min_V_AU', 'max_V_AU']),
            ('', 'MW', 'Grid power', 0, ['P_MW', 'P_ref_MW'])]):
        plot(ax, *args)
    fig.savefig(OUT/'signals.png', dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    figures(generate())
