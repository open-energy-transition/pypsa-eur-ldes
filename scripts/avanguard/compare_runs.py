# SPDX-FileCopyrightText: Open Energy Transition gGmbH
#
# SPDX-License-Identifier: MIT
"""
Compare the reference and piecewise runs produced by ``solve_piecewise.py``:
installed capacities, electricity generation mix and total system cost.

Writes CSV tables and PNG figures to ``--outdir``.
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pypsa

RUNS = ["reference", "piecewise"]
COLORS = {"reference": "#7f8c8d", "piecewise": "#c0392b"}


def capex_by_carrier(n: pypsa.Network) -> pd.Series:
    """
    Capital costs by carrier, using the piecewise cost where it applies.

    ``n.statistics.capex()`` (PyPSA 1.4) adds the linear *and* the piecewise
    capital cost for components with a piecewise curve, so the carriers that
    have piecewise components are recomputed here from the component data.
    """
    capex = n.statistics.capex(groupby="carrier")
    nice = n.carriers.nice_name.where(n.carriers.nice_name != "", n.carriers.index)
    for c in n.components:
        if c.static.empty or not c.has_piecewise("capital_cost"):
            continue
        pw_names = c.piecewise["capital_cost"].columns.unique("name")
        nom = "e_nom_opt" if c.name == "Store" else "p_nom_opt"
        static = c.static[c.static.carrier.isin(c.static.loc[pw_names, "carrier"])]
        static = static[static[nom.replace("_opt", "_extendable")]]
        unit_cost = static.capital_cost.where(
            ~static.index.isin(pw_names), static.capital_cost_piecewise_opt
        )
        corrected = (static[nom] * unit_cost).groupby(static.carrier).sum()
        for carrier, value in corrected.items():
            key = (c.name, nice.get(carrier, carrier))
            if key not in capex.index:
                raise KeyError(f"{key} not found in statistics.capex()")
            capex.loc[key] = value
    return capex.groupby(level="carrier").sum()


def summarise(n: pypsa.Network) -> dict[str, pd.Series]:
    s = n.statistics
    ac_supply = s.supply(
        bus_carrier="AC", groupby="carrier", aggregate_across_components=True
    )
    # flows over lines / grid are transport, not generation
    ac_supply = ac_supply.drop(
        ["AC", "DC", "electricity distribution grid"], errors="ignore"
    )
    power_cap = s.optimal_capacity(
        bus_carrier="AC", groupby="carrier", aggregate_across_components=True
    )
    energy_cap = s.optimal_capacity(
        storage=True, groupby="carrier", aggregate_across_components=True
    )
    capex = capex_by_carrier(n)
    opex = s.opex(groupby="carrier", aggregate_across_components=True)
    cost = capex.add(opex, fill_value=0)
    return {
        "generation_TWh": ac_supply / 1e6,
        "power_capacity_GW": power_cap / 1e3,
        "storage_energy_GWh": energy_cap / 1e3,
        "system_cost_MEUR": cost / 1e6,
    }


def bar_compare(df: pd.DataFrame, title: str, ylabel: str, fn: Path, top: int = 15):
    df = df.replace([float("inf"), float("-inf")], float("nan")).dropna(how="all")
    df = df.fillna(0)
    df = df.loc[df.abs().max(axis=1) > 1e-3 * df.abs().max().max()]
    if df.empty:
        print(f"Nothing to plot for '{title}', skipping {fn.name}")
        return
    df = df.loc[df.abs().max(axis=1).sort_values(ascending=False).index[:top]]
    ax = df.plot.barh(
        figsize=(8, 0.35 * len(df) + 1.5), color=[COLORS[c] for c in df.columns]
    )
    ax.invert_yaxis()
    ax.set_title(title)
    ax.set_xlabel(ylabel)
    ax.set_ylabel("")
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    plt.savefig(fn, dpi=150)
    plt.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--indir", required=True, help="folder with reference.nc, piecewise.nc"
    )
    parser.add_argument("--outdir", required=True)
    parser.add_argument("--carrier", default="pair", help="piecewise technology")
    args = parser.parse_args()

    indir, outdir = Path(args.indir), Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    networks = {r: pypsa.Network(indir / f"{r}.nc") for r in RUNS}
    summaries = {r: summarise(n) for r, n in networks.items()}

    labels = {
        "generation_TWh": ("Electricity generation by carrier", "TWh"),
        "power_capacity_GW": ("Installed power capacity (AC-connected)", "GW"),
        "storage_energy_GWh": ("Installed storage energy capacity", "GWh"),
        "system_cost_MEUR": ("System cost by carrier (capex + opex)", "M€"),
    }
    for key, (title, unit) in labels.items():
        df = pd.concat({r: summaries[r][key] for r in RUNS}, axis=1)
        df["difference"] = df["piecewise"].sub(df["reference"], fill_value=0)
        df.to_csv(outdir / f"{key}.csv")
        bar_compare(df[RUNS], title, unit, outdir / f"{key}.png")

    # focus on the technology with the piecewise curve
    ldes = {}
    for r, n in networks.items():
        st = n.stores[n.stores.carrier == args.carrier]
        ch = n.links[n.links.carrier == f"{args.carrier} charger"]
        dis = n.links[n.links.carrier == f"{args.carrier} discharger"]
        capex = capex_by_carrier(n)
        nice = n.carriers.nice_name.get(args.carrier, args.carrier) or args.carrier
        e = st.e_nom_opt.sum()
        ldes[r] = {
            "energy capacity [GWh]": e / 1e3,
            "charging power [GW]": ch.p_nom_opt.sum() / 1e3,
            # electric output rating (discharger p_nom is on the store side)
            "discharging power [GW]": (dis.p_nom_opt * dis.efficiency).sum() / 1e3,
            "storage capex [M€]": capex.get(nice, 0) / 1e6,
            "avg. energy cost [€/MWh]": capex.get(nice, 0) / e if e else float("nan"),
        }
    ldes = pd.DataFrame(ldes)
    ldes.to_csv(outdir / f"{args.carrier}_summary.csv")
    fig, axes = plt.subplots(1, len(ldes), figsize=(3 * len(ldes), 3.2))
    for ax, (metric, row) in zip(axes, ldes.iterrows()):
        ax.bar(row.index, row.values, color=[COLORS[r] for r in row.index])
        ax.set_title(metric, fontsize=9)
        ax.tick_params(axis="x", labelsize=8)
        for i, v in enumerate(row.values):
            ax.text(i, v, f"{v:,.2f}", ha="center", va="bottom", fontsize=8)
    fig.suptitle(f"'{args.carrier}' (piecewise technology), all nodes")
    plt.tight_layout()
    plt.savefig(outdir / f"{args.carrier}_summary.png", dpi=150)
    plt.close()

    total = pd.Series(
        {r: (n.objective + n.objective_constant) / 1e6 for r, n in networks.items()},
        name="total_system_cost_MEUR",
    )
    total.to_csv(outdir / "total_system_cost.csv")
    ax = total.plot.bar(color=[COLORS[r] for r in total.index], figsize=(4, 4), rot=0)
    ax.set_ylabel("M€ (modelled period)")
    ax.set_title("Total system cost")
    for i, v in enumerate(total):
        ax.text(i, v, f"{v:,.0f}", ha="center", va="bottom")
    plt.tight_layout()
    plt.savefig(outdir / "total_system_cost.png", dpi=150)
    plt.close()

    print("Total system cost [M€]:")
    print(total.round(1).to_string())
    print(f"Change: {100 * (total['piecewise'] / total['reference'] - 1):+.2f}%")
    print("\nStorage energy capacity [GWh]:")
    print(
        pd.concat({r: summaries[r]["storage_energy_GWh"] for r in RUNS}, axis=1)
        .round(2)
        .to_string()
    )


if __name__ == "__main__":
    main()
