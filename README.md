<!--
SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
SPDX-FileCopyrightText: Open Energy Transition gGmbH
SPDX-License-Identifier: CC-BY-4.0
-->

[![GitHub release (latest by date including pre-releases)](https://img.shields.io/github/v/release/pypsa/pypsa-eur?include_prereleases)](https://github.com/PyPSA/pypsa-eur/releases)
[![Documentation](https://readthedocs.org/projects/pypsa-eur/badge/?version=latest)](https://pypsa-eur.readthedocs.io/en/latest/?badge=latest)
[![Test workflows](https://github.com/pypsa/pypsa-eur/actions/workflows/test.yaml/badge.svg)](https://github.com/pypsa/pypsa-eur/actions/workflows/test.yaml)
![Size](https://img.shields.io/github/repo-size/pypsa/pypsa-eur)
[![Zenodo PyPSA-Eur](https://zenodo.org/badge/DOI/10.5281/zenodo.3520874.svg)](https://doi.org/10.5281/zenodo.3520874)
[![Zenodo PyPSA-Eur-Sec](https://zenodo.org/badge/DOI/10.5281/zenodo.3938042.svg)](https://doi.org/10.5281/zenodo.3938042)
[![Snakemake](https://img.shields.io/badge/snakemake-≥9-brightgreen.svg?style=flat)](https://snakemake.readthedocs.io)
[![Discord](https://img.shields.io/discord/911692131440148490?logo=discord)](https://discord.gg/AnuJBk23FU)
[![REUSE status](https://api.reuse.software/badge/github.com/pypsa/pypsa-eur)](https://api.reuse.software/info/github.com/pypsa/pypsa-eur)

# PyPSA-Eur-LDES test tutorial
<img src="https://raw.githubusercontent.com/open-energy-transition/oet-website/main/assets/img/oet-logo-red-n-subtitle.png" alt="Open Energy Transition Logo" width="260" height="100" align="right">

This repository is a soft-fork of [PyPSA-Eur](https://github.com/pypsa/pypsa-eur) and contains the test tutorial shown during the first workshop for the **Task 4.2** of the **AVANGUARD** project. This documentation builds upon the workshop slides already presented and integrate them with further details on the tutorial configuration settings.

Quick links:
- OET soft fork of PyPSA-Eur: https://github.com/open-energy-transition/pypsa-eur
- PyPSA-Eur documentation: https://pypsa-eur.readthedocs.io/en/latest/
- PyPSA documentation: https://pypsa.org/

## How to run the workflow

### 1-Set up the repository

Clone the repository either using https (web credentials) or ssh (public-private key pair) protocols ([guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/about-ssh) on how to use the SSH protocol):

```sh
# https
git clone https://github.com/open-energy-transition/pypsa-eur-ldes.git

# ssh
git clone git@github.com:open-energy-transition/pypsa-eur-ldes.git
```

You need [pixi](https://pixi.sh/latest/) to run the analysis.
Once installed, activate your pixi environment in a terminal session:

```sh
pixi shell
```

>[!NOTE]
>`pixi` will create a distinct environment in every project directory, even if you have identical copies of a project cloned locally.
>As there is a common system-level package cache, `pixi` efficiently conserves disk space in such cases.

>[!TIP]
>If `pixi` isn't working, you can install from one of the fallback `conda` environment files found in `envs`.
>For more details see [the PyPSA-Eur installation guide](https://pypsa-eur.readthedocs.io/en/latest/installation.html).

### 2-Solve the model
To run the entire workflow (data retrieval, network building, network solving, default result post-processing), you need to run the following snakemake command (N.B.: `-call` is a shorthand for `--cores all`, i.e., use all the available CPUs):

```sh
snakemake all --configfile config/test/config.avanguard.test.yaml -call
```

For a dry-run, i.e., to preview rules without actually executing them:
```sh
snakemake all --configfile config/test/config.avanguard.test.yaml -call -n
```

## Tutorial configuration settings
PyPSA-Eur model configurations are defined in configuration `.yaml` files and are pulled into the model with a hierarchical structure, with the following features:
* Setting overrides: only the settings changed in the tutorial configuration file [`config.avanguard.test.yaml`](config/test/config.avanguard.test.yaml) overrides the default ones defined in [`config.default.yaml`](config/config.default.yaml).
* Multi-scenario runs: more scenarios might be run at once. In this regard, the scenarios must be defined in a scenario file, which is then linked to the configuration files used. For the tutorial, the scenario file is  [`scenarios.avanguard.test.yaml`](config/test/scenarios.avanguard.test.yaml), where two scenarios are available:
  1) electricity storage technologies modelled with fixed duration (i.e., as `Storage Units`).
  2) adiabatic compressed air storage modelled without fixed duration (i.e., as `Store` + `Links` for charging and discharging power).
  >[!NOTE]
  > PyPSA allows to model storage technologies either as `Storage Units` or `Store` + `Links`. For more details, see the slides presented during the workshop and this pypsa [example](https://docs.pypsa.org/latest/examples/replace-generator-storage-units-with-store/).

As for the defaul configuration, the tutorial setup shares overnight foresight, i.e., implying greenfiedl optimization, and uses 2013 as weather year. In addition, Table 1 summarizes the tutorial configuration settings, pointing out the definition of the specific settings and the differences compared to the default ones.

**Table 1** — Cross-reference of the tutorial settings, one subsection per configuration section. The scenario-specific values refer to the two scenarios of [`scenarios.avanguard.test.yaml`](config/test/scenarios.avanguard.test.yaml). Definitions follow the [PyPSA-Eur configuration documentation](https://pypsa-eur.readthedocs.io/en/latest/configuration/#configuration).

### `run`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `run.name` | Name of the results folder; with scenarios enabled it is the **list of scenarios** to run (entries must match the keys in the scenario file) | `["avanguard-test-sector-overnight-2030", "avanguard-test-sector-overnight-2030-store"]` | `""` (single unnamed run) |
| `run.scenarios.enable` | Enable multi-scenario mode: the overrides of the scenario file are merged into the configuration for each run | `true` | `false` |
| `run.scenarios.file` | Path to the `.yaml` file holding the per-scenario overrides | `config/test/scenarios.avanguard.test.yaml` | `config/scenarios.yaml` |
| `run.disable_progressbar` | Disable the progress bars (atlite, data retrieval); useful for non-interactive runs | `true` | `false` |
| `run.shared_resources.policy` | Which intermediate resources are shared across runs instead of being rebuilt for each of them (`false` / `base` / `true`) | `false` | `false` *(same)* |

### `scenario`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `scenario.clusters` | Wildcard for the number of nodes of the clustered network; `adm` uses administrative units instead of a cluster count | `["adm"]` | `[50]` |
| `scenario.sector_opts` | Wildcard of sector options applied downstream (e.g. `T-H-B`, custom CO<sub>2</sub> limits) | `['']` | `[""]` *(same)* |
| `scenario.planning_horizons` | Investment years to be optimised | `[2030]` | `[2050]` |

### `countries`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `countries` | Two-letter ISO codes of the modelled countries | `['BE']` | 34 countries (all of Europe) |

### `electricity`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `electricity.extendable_carriers.Generator` | Generation technologies whose capacity the optimiser may expand | `[solar, onwind, OCGT, CCGT, nuclear]` | `[solar, solar-hsat, onwind, offwind-ac, offwind-dc, offwind-float, OCGT, CCGT]` |
| `electricity.extendable_carriers.StorageUnit` | Storage technologies modelled as `StorageUnit`, i.e. with the energy-to-power ratio **fixed** by `electricity.max_hours` | **Scenario 1** (`avanguard-test-sector-overnight-2030`): `["li-ion", lfp, vanadium, lair, pair]`<br>**Scenario 2** (`avanguard-test-sector-overnight-2030-store`): `["li-ion", lfp, vanadium, lair]`, with `pair` moved to `Store` | `[]` |
| `electricity.extendable_carriers.Store` | Storage technologies modelled as a `Store` plus charging/discharging `Links`, i.e. with power and energy sized **independently** | Base file: `[H2]`<br>**Scenario 1**: `[H2]`<br>**Scenario 2**: `[H2, pair]` | `[battery, H2]` |
| `electricity.extendable_carriers.Link` | Expandable links in the electricity model | `[H2 pipeline]` | `[]` |
| `electricity.renewable_carriers` | Renewable technologies for which generation profiles and land-availability potentials are built | `[solar, solar-hsat, onwind, offwind-ac, offwind-dc, offwind-float]` | `[solar, solar-hsat, onwind, offwind-ac, offwind-dc, offwind-float, hydro]` |

### `renewable`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `renewable.offwind-ac.max_depth` | Maximum seabed depth for the eligibility of offshore areas; `false` means no limit | `false` | `60.0` m |
| `renewable.offwind-dc.max_depth` | Same, for DC-connected offshore wind | `false` | `60.0` m |
| `renewable.offwind-float.max_depth` | Same, for floating offshore wind | `false` | `1000.0` m |
| `renewable.offwind-float.min_depth` | Minimum seabed depth, which keeps floating turbines from overlapping the bottom-fixed areas | `false` | `60.0` m |

Removing the bathymetric constraints makes the whole Belgian offshore area available to all three technologies, which is helpful in a single-country test with a small exclusive economic zone.

### `clustering`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `clustering.mode` | How the network nodes are defined: `busmap` (k-means/HAC clustering down to `scenario.clusters`) or `administrative` (aggregation onto administrative boundaries) | `administrative` | `busmap` |
| `clustering.administrative.level` | Administrative/NUTS level used for the aggregation | `2` (NUTS2) | `1` |
| `clustering.temporal.resolution_sector` | Temporal resampling of the sector-coupled network | `3h` | `false` (hourly resolution) |

### `sector`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `sector.gas_network` | Include the existing gas grid (SciGRID_gas) as links between the nodes | `true` | `true` *(same)* |
| `sector.H2_retrofit` | Allow the retrofit of methane pipelines to hydrogen, with the H<sub>2</sub> capacity tied to the decommissioned CH<sub>4</sub> one | `true` | `false` |
| `sector.hydrogen_turbine` | Hydrogen-fired gas turbine for the reconversion of H<sub>2</sub> into electricity | `false` | `true` |
| `sector.regional_oil_demand` | Resolve the demand for oil products node by node instead of on a single EU bus | `false` | `true` |
| `sector.regional_co2_sequestration_potential.enable` | Use regionalised CO<sub>2</sub> storage potentials (CO2StoP) instead of an EU-wide limit only | `false` | `true` |
| `sector.co2_spatial` | One CO<sub>2</sub> bus per node instead of a single atmosphere/storage bus | `false` | `true` |
| `sector.co2_network` | CO<sub>2</sub> transport network between the nodes (requires `co2_spatial`) | `false` | `true` |
| `sector.methanol.methanol_to_power.ocgt` | Methanol-fired open-cycle gas turbine | `false` | `true` |
| `sector.methanol.biomass_to_methanol` | Biomass-to-methanol conversion process | `false` | `true` |
| `sector.ammonia` | Explicit ammonia carrier, with its own bus, Haber-Bosch synthesis and cracker | `false` | `true` |
| `sector.biomass_spatial` | One biomass bus per node instead of an aggregated potential | `false` | `true` |
| `sector.biomass_to_liquid` | Biomass-to-liquid fuels process (biomass Fischer-Tropsch) | `false` | `true` |
| `sector.electrobiofuels` | Hydrogen-boosted biofuels, i.e. biomass combined with H<sub>2</sub> to produce liquid fuels | `false` | `true` |

All these deactivations reduce the number of buses and links, and therefore the size of the optimisation problem: they are test simplifications rather than scenario assumptions.

### `solving`

| Setting | Description | `config.avanguard.test.yaml` | `config.default.yaml` |
|---|---|---|---|
| `solving.solver.name` | Solver used for the linear optimisation problem | `gurobi` | `gurobi` *(same)* |
| `solving.solver.options` | Key selecting the option set within `solving.solver_options` | `gurobi-default` (barrier method, 32 threads, `BarConvTol` of 1e-5) | `gurobi-default` *(same)* |

>[!NOTE]
>The tutorial model can be solved by using the open-source solver `highs`, too.


### `plotting`

| Setting | Description | `config.avanguard.test.yaml` | `plotting.default.yaml` |
|---|---|---|---|
| `plotting.map.boundaries` | Geographic extent of the maps as `[x1, x2, y1, y2]`; if empty, it is fitted automatically to the modelled countries | *(empty)* | `[-11, 30, 34, 71]` (all of Europe) |
| `plotting.eu_node_location.x` / `.y` | Coordinates at which the fictitious `EU` node, collecting the non-spatially-resolved buses, is drawn on the maps | `-5.5` / `46.` | `-5.5` / `46.` *(same)* |
| `plotting.costs_max` | Upper bound of the system-cost axis, in bn€/a | `1000` | `1000` *(same)* |
| `plotting.costs_threshold` | Threshold below which a cost item is not plotted | `1e-7` | `1` |
| `plotting.energy_max` | Upper bound of the energy-balance axis, in TWh | *(empty)* | `20000` |
| `plotting.energy_min` | Lower bound of the same axis | *(empty)* | `-20000` |
| `plotting.energy_threshold` | Threshold below which an energy carrier is not plotted | `1e-6` | `50.` |

The near-zero thresholds and the empty axis bounds are needed because a single country yields absolute values two to three orders of magnitude smaller than the European ones, so that the default settings would produce nearly empty plots.

>[!NOTE]
>The defaults of the `plotting` section are not part of [`config.default.yaml`](config/config.default.yaml) but of [`plotting.default.yaml`](config/plotting.default.yaml).


<sup>*</sup> Open Energy Transition (g)GmbH, Königsallee 52, 95448 Bayreuth, Germany