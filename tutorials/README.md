# CHIMES tutorials

Install the optional notebook dependencies from the repository root:

```bash
python -m pip install -e ".[notebook,masks]"
```

Open any notebook using JupyterLab or Jupyter Notebook with the Python environment where CHIMES is installed. Each notebook provides its own imports and configuration. Run cells individually. Optional desktop launch cells open either the live interactive simulator (`interactive()`) or the batch setup window (`simulate(gui=True)`). Close each window before continuing. Skip these cells for headless work.

| Notebook | What you will learn |
|---|---|
| [01 · Getting started](01_getting_started.ipynb) | Explore the desktop interface, configure a scenario and run a first simulation |
| [02 · Movement models](02_movement_models.ipynb) | Compare published models, neighbourhoods and collective patterns |
| [03 · Individual variation](03_individual_variation.ipynb) | Agent types, trait distributions and directed interactions |
| [04 · Environment](04_environment.ipynb) | Initial conditions, structures, zones and resources |
| [05 · Running simulations](05_running_simulations.ipynb) | Repeats, conditions, batch setup, file output and benchmarking |
| [06 · Analysing results](06_analysing_results.ipynb) | Trajectory tables, group metrics, individual position history and plotting |

For full parameter descriptions, see the [user guide](../docs/usage.md) and [model guide](../docs/models.md).
