# SPDX-FileCopyrightText: Open Energy Transition gGmbH
#
# SPDX-License-Identifier: MIT
"""
Solve a prepared PyPSA-Eur network twice: once with the standard (linear)
capital costs and once with piecewise-linear capital costs for selected
technologies (e.g. LDES).

Requires PyPSA >= 1.3 (piecewise support). The network is built by the
regular workflow, e.g.:

    snakemake resources/<run>/networks/base_s_adm___2030.nc \
        --configfile config/test/config.avanguard.piecewise.yaml -call

The piecewise curve is read from a CSV (see
``data/avanguard/piecewise_capital_costs.csv``) where every row is a segment:

- ``size_up_to``: end of the segment, in MW (``p_nom``) or MWh (``e_nom``),
  per component, i.e. per node.
- ``cost_factor``: cost of each *additional* unit in that segment, relative to
  the capital cost the component already has in the network.

Both runs use the same PyPSA-Eur solve-time constraints (``prepare_network``
and ``extra_functionality`` from ``scripts/solve_network.py``) and are solved
in a single pass (no iterative line-impedance updates) so that they are
directly comparable.
"""

import argparse
import copy
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pypsa
import yaml
from snakemake.utils import update_config

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.solve_network import (  # noqa: E402
    collect_kwargs,
    create_optimization_model,
    prepare_network,
)

logger = logging.getLogger(__name__)

# x-axis of the piecewise capital cost curve for each component
NOMINAL_ATTR = {
    "Generator": "p_nom",
    "Link": "p_nom",
    "Line": "s_nom",
    "StorageUnit": "p_nom",
    "Store": "e_nom",
}


def load_config(configfile: str, run_name: str) -> dict:
    """Rebuild the merged workflow config (defaults + config file + scenario)."""
    config = {}
    for fn in [
        ROOT / "config/config.default.yaml",
        ROOT / "config/plotting.default.yaml",
        Path(configfile),
    ]:
        with open(fn) as f:
            update_config(config, yaml.safe_load(f))

    scenarios_cfg = config["run"].get("scenarios", {})
    if scenarios_cfg.get("enable"):
        with open(ROOT / scenarios_cfg["file"]) as f:
            scenarios = yaml.safe_load(f)
        update_config(config, scenarios.get(run_name, {}))
    return config


def add_piecewise_capital_costs(n: pypsa.Network, curve: pd.DataFrame) -> None:
    """
    Replace the linear capital cost of extendable components by a piecewise
    curve, scaled to each component's existing capital cost.
    """
    for (component, carrier), segments in curve.groupby(["component", "carrier"]):
        c = n.components[component]
        names = c.static.index[
            (c.static.carrier == carrier)
            & c.static[f"{NOMINAL_ATTR[component]}_extendable"]
        ]
        if names.empty:
            logger.warning(f"No extendable {component} with carrier '{carrier}'.")
            continue

        segments = segments.sort_values("size_up_to")
        x_attr = NOMINAL_ATTR[component]
        frames = {}
        for name in names:
            # cut the curve at the component's upper limit (e.g. set by --limit);
            # the last breakpoint is an upper bound for the optimisation
            nom_max = c.static.at[name, f"{x_attr}_max"]
            if segments.size_up_to.iloc[-1] < nom_max and pd.notna(nom_max):
                if nom_max != float("inf"):
                    logger.warning(
                        f"Curve for '{name}' ends at {segments.size_up_to.iloc[-1]} "
                        f"< {x_attr}_max={nom_max}: the curve is the binding limit."
                    )
            seg = segments[segments.size_up_to < nom_max]
            x = [0.0] + seg.size_up_to.tolist()
            # value at breakpoint i = marginal cost of the segment ending at i;
            # the value at x=0 is not used, it is set to the first segment's cost.
            factors = [segments.cost_factor.iloc[0]] + seg.cost_factor.tolist()
            if len(seg) < len(segments) and nom_max > x[-1]:
                x.append(nom_max)
                factors.append(segments.cost_factor.iloc[len(seg)])

            base_cost = c.static.at[name, "capital_cost"]
            frames[name] = pd.DataFrame(
                {x_attr: x, "capital_cost": [f * base_cost for f in factors]}
            )
        df = pd.concat(frames, axis=1)
        df.index.name = "breakpoint"
        df.columns.names = ["name", "attribute"]
        n._import_piecewise_from_df(df, component, "capital_cost", overwrite=True)

        logger.info(
            f"Piecewise capital cost for {component} '{carrier}' on {list(names)}:\n"
            + df.xs(names[0], axis=1, level="name").to_string()
        )


def apply_limits(n: pypsa.Network, limits: list[str]) -> None:
    """
    Set upper capacity limits per node, e.g. ``Link:pair charger:5000``
    (MW, or MWh for stores). Applied identically in both runs.
    """
    for limit in limits:
        component, carrier, value = limit.split(":")
        c = n.components[component]
        attr = f"{NOMINAL_ATTR[component]}_max"
        names = c.static.index[c.static.carrier == carrier]
        if names.empty:
            raise ValueError(f"No {component} with carrier '{carrier}' for limit.")
        c.static.loc[names, attr] = float(value)
        logger.info(f"Limit {attr}={float(value)} on {list(names)}")


def add_bicharger_constraints(n: pypsa.Network, carriers: list[str]) -> None:
    """
    Tie discharger to charger capacity for 'bicharger' storage technologies.

    For bicharger technologies (e.g. adiabatic compressed air, ``pair``),
    PyPSA-Eur puts the whole power cost on the charger link and gives the
    discharger zero capital cost, without linking the two capacities. The
    discharger can then be expanded for free. As for batteries in
    ``add_battery_constraints``, this enforces
    ``charger_p_nom = efficiency_discharger * discharger_p_nom``,
    i.e. the same electric power rating in both directions.
    """
    for carrier in carriers:
        ext = n.links.p_nom_extendable
        chargers = n.links.index[ext & (n.links.carrier == f"{carrier} charger")]
        dischargers = n.links.index[ext & (n.links.carrier == f"{carrier} discharger")]
        if chargers.empty or dischargers.empty:
            logger.warning(f"No extendable charger/discharger for '{carrier}'.")
            continue
        # match by node (bus of the store)
        dischargers = pd.Index(
            [
                dischargers[n.links.loc[dischargers, "bus0"] == n.links.at[c, "bus1"]][
                    0
                ]
                for c in chargers
            ]
        )
        eff = n.links.loc[dischargers, "efficiency"].values
        p_nom = n.model["Link-p_nom"]
        lhs = p_nom.loc[chargers] - p_nom.loc[dischargers] * eff
        n.model.add_constraints(lhs == 0, name=f"Link-{carrier}-charger_ratio")
        logger.info(f"Tied discharger to charger capacity for '{carrier}'.")


def solve(
    n: pypsa.Network,
    config: dict,
    planning_horizons: str,
    solver_options: dict | None,
    bicharger_carriers: list[str] = (),
) -> None:
    solving = copy.deepcopy(config["solving"])
    params = SimpleNamespace(custom_extra_functionality=None, solving=solving)

    prepare_network(
        n,
        solve_opts=solving["options"],
        foresight=config["foresight"],
        planning_horizons=planning_horizons,
        co2_sequestration_potential=config["sector"].get(
            "co2_sequestration_potential", 200
        ),
        limit_max_growth=config["sector"].get("limit_max_growth"),
        rolling_horizon=False,
    )

    model_kwargs, solve_kwargs = collect_kwargs(
        config, solving, planning_horizons, mode="single"
    )
    if solver_options is not None:
        solve_kwargs["solver_options"] = solver_options

    create_optimization_model(
        n,
        config=config,
        params=params,
        model_kwargs=model_kwargs,
        solve_kwargs=solve_kwargs,
        planning_horizons=planning_horizons,
    )
    add_bicharger_constraints(n, list(bicharger_carriers))
    status, condition = n.optimize.solve_model(**solve_kwargs)
    logger.info(f"Status: {status}, condition: {condition}")
    if status != "ok":
        raise RuntimeError(f"Solve failed: {status} / {condition}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--network", required=True, help="prepared network (.nc)")
    parser.add_argument("--configfile", required=True)
    parser.add_argument("--run", required=True, help="run/scenario name")
    parser.add_argument("--planning-horizons", default="2030")
    parser.add_argument(
        "--curve", default=str(ROOT / "data/avanguard/piecewise_capital_costs.csv")
    )
    parser.add_argument("--outdir", required=True)
    parser.add_argument(
        "--only", choices=["reference", "piecewise"], help="solve only one run"
    )
    parser.add_argument(
        "--mip-gap", type=float, default=1e-4, help="relative MIP gap (piecewise run)"
    )
    parser.add_argument("--time-limit", type=float, default=3600, help="seconds")
    parser.add_argument(
        "--limit",
        nargs="*",
        default=[],
        help="Upper capacity limits per node applied to both runs, "
        "as Component:carrier:value, e.g. 'Link:pair charger:5000'",
    )
    parser.add_argument(
        "--bicharger-carriers",
        nargs="*",
        default=["pair"],
        help="Store carriers whose discharger capacity is tied to the charger "
        "(pass no value to disable)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")

    config = load_config(args.configfile, args.run)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    curve = pd.read_csv(args.curve)

    base_options = copy.deepcopy(
        config["solving"]["solver_options"][config["solving"]["solver"]["options"]]
    )

    runs = ["reference", "piecewise"] if args.only is None else [args.only]
    for run in runs:
        logger.info(f"===== Solving '{run}' =====")
        n = pypsa.Network(args.network)
        apply_limits(n, args.limit)
        options = copy.deepcopy(base_options)

        if run == "reference" and config["solving"]["solver"]["name"] == "highs":
            # without crossover HiGHS' IPM may end with status "Unknown"
            options["run_crossover"] = "on"
        if run == "piecewise":
            add_piecewise_capital_costs(n, curve)
            if config["solving"]["solver"]["name"] == "highs":
                # piecewise curves with economies of scale make the problem a MIP;
                # the LP-tuned PyPSA-Eur options (loose tolerances, matrix-value
                # filtering) give wrong MIP bounds, so HiGHS defaults are used
                options = {"threads": options.get("threads", 1)}
                options["mip_rel_gap"] = args.mip_gap
                options["time_limit"] = args.time_limit
            elif config["solving"]["solver"]["name"] == "gurobi":
                options["MIPGap"] = args.mip_gap
                options["TimeLimit"] = args.time_limit

        solve(n, config, args.planning_horizons, options, args.bicharger_carriers)

        fn = outdir / f"{run}.nc"
        n.export_to_netcdf(fn)
        logger.info(f"Saved {fn} (objective {n.objective:.4e})")

    # sanity check: piecewise costs are <= linear costs, so the piecewise
    # optimum can never be more expensive than the reference
    ref_fn, pw_fn = outdir / "reference.nc", outdir / "piecewise.nc"
    if ref_fn.exists() and pw_fn.exists():
        ref, pw = pypsa.Network(ref_fn).objective, pypsa.Network(pw_fn).objective
        if pw > ref * (1 + args.mip_gap):
            logger.warning(
                f"Piecewise objective ({pw:.6e}) > reference ({ref:.6e}): "
                "check solver numerics/tolerances before using these results."
            )


if __name__ == "__main__":
    main()
