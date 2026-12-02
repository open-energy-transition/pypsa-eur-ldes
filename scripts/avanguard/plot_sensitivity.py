# SPDX-FileCopyrightText: Open Energy Transition gGmbH
#
# SPDX-License-Identifier: MIT
"""
Summarise the reference vs. piecewise runs across several capacity limits.

Expects ``<indir>/limit_<X>GW/{reference,piecewise}.nc`` as produced by
``solve_piecewise.py --limit 'Link:pair charger:<X*1000>' --outdir ...``.
Writes ``sensitivity.csv`` and ``sensitivity.png`` to ``<indir>``.
"""

import argparse
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pypsa

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_runs import COLORS, RUNS  # noqa: E402


def summarise(n: pypsa.Network, carrier: str) -> dict:
    st = n.stores[n.stores.carrier == carrier]
    ch = n.links[n.links.carrier == f"{carrier} charger"]
    solar = n.generators[n.generators.carrier.isin(["solar", "solar-hsat"])]
    return {
        "charging power [GW]": ch.p_nom_opt.sum() / 1e3,
        "energy capacity [GWh]": st.e_nom_opt.sum() / 1e3,
        "solar [GW]": solar.p_nom_opt.sum() / 1e3,
        "system cost [M€]": (n.objective + n.objective_constant) / 1e6,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--indir", required=True)
    parser.add_argument("--carrier", default="pair")
    args = parser.parse_args()
    indir = Path(args.indir)

    rows = []
    for d in sorted(indir.glob("limit_*GW")):
        limit = float(re.search(r"limit_([\d.]+)GW", d.name).group(1))
        for run in RUNS:
            fn = d / f"{run}.nc"
            if fn.exists():
                rows.append(
                    {"limit [GW]": limit, "run": run}
                    | summarise(pypsa.Network(fn), args.carrier)
                )
    df = pd.DataFrame(rows).set_index(["limit [GW]", "run"]).sort_index()
    wide = df.unstack("run")
    saving = (
        wide["system cost [M€]"]["reference"] - wide["system cost [M€]"]["piecewise"]
    )
    wide[("saving from piecewise [M€]", "")] = saving
    wide[("saving from piecewise [%]", "")] = (
        100 * saving / wide["system cost [M€]"]["reference"]
    )
    wide.round(3).to_csv(indir / "sensitivity.csv")
    print(wide.round(2).to_string())

    metrics = ["charging power [GW]", "energy capacity [GWh]", "solar [GW]"]
    fig, axes = plt.subplots(1, len(metrics) + 1, figsize=(16, 3.8))
    limits = wide.index.values
    for ax, metric in zip(axes, metrics):
        for run in RUNS:
            ax.plot(limits, wide[metric][run], "o-", color=COLORS[run], label=run)
        if metric == "charging power [GW]":
            ax.plot(limits, limits, "k:", lw=1, label="limit per node")
        ax.set_title(f"{args.carrier} {metric}" if "solar" not in metric else metric)
        ax.set_xlabel("charging power limit per node [GW]")
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set_xticks(limits, [f"{x:g}" for x in limits])
        ax.grid(alpha=0.3)
    axes[0].legend(fontsize=8)
    ax = axes[-1]
    ax.bar(range(len(limits)), saving.values, color=COLORS["piecewise"])
    ax.set_xticks(range(len(limits)), [f"{x:g}" for x in limits])
    ax.set_xlabel("charging power limit per node [GW]")
    ax.set_title("system cost saving from piecewise [M€]")
    for i, v in enumerate(saving.values):
        ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(indir / "sensitivity.png", dpi=150)
    plt.close()


if __name__ == "__main__":
    main()
