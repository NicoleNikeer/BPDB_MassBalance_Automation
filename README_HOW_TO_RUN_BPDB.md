# How to run BPDB and sensitivity analysis on Windows

This guide applies to `01_BPDB_sensitivity-analysis_and_washing-grading-corrected.zip`.

## 1. Extract the ZIP and find the project folder

Right-click the ZIP in File Explorer and select **Extract All**. Open the extracted folders until you reach **BPDB_hybrid_ready**.

The project has this structure:

```text
BPDB_hybrid_ready/
├── run_bpdb.py                 Main pipeline runner
├── RUN_HYBRID.cmd              Windows launcher
├── requirements.txt           Required Python packages
├── inputs/                    Source data and manual references
├── pipeline/                  Scientific calculation modules
├── validation/                Manual-model comparison scripts
├── results/                   Generated data and accuracy results
└── Monte Carlo Analysis/
    ├── sensitivity_analysis_v1/
    └── sensitivity_analysis_v2/  Commands below use this version
```

**The project root means the BPDB_hybrid_ready folder containing run_bpdb.py.** Run all commands in this guide from that folder.

## 2. Open PowerShell in the correct folder

While viewing **BPDB_hybrid_ready** in File Explorer:

1. Click the address bar at the top.
2. Type `powershell`.
3. Press **Enter**.

Check your location:

```powershell
pwd
dir
```

The file list should include `run_bpdb.py`, `RUN_HYBRID.cmd`, and `requirements.txt`. If it does not, navigate to **BPDB_hybrid_ready** before continuing.

## 3. Generate all data and hybrid accuracy

The easiest way is to run the Windows launcher:

```powershell
.\RUN_HYBRID.cmd
```

You can also double-click **RUN_HYBRID.cmd** in File Explorer.

The launcher finds Python, checks the dependencies, and attempts to install missing packages locally. Installation requires internet access. It runs:

```text
crop → grading → washing → hybrid PPB sorting → paste/peeled processing → manual-model comparison
```

It processes **2020, 2021, 2022, and 2023**, creating a new timestamped folder under `results/`. Record that folder's name if you want to use the fresh data in sensitivity analysis.

### Alternative: use your own Python environment

If `python` works in PowerShell, create an environment once:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then run the full pipeline:

```powershell
.\.venv\Scripts\python.exe run_bpdb.py --years 2020 2021 2022 2023 --ppb-scenario hybrid_best_available
```

If `python` is not recognized but the Windows Python launcher is installed, use `py -3 -m venv .venv` for the first setup command. If neither works, install Python or use the supplied Windows launcher, which can also find the Codex bundled Python runtime.

## 4. Select Python for sensitivity analysis

The sensitivity commands below use `$BPDBPython`. Set it once in the current PowerShell window using **one** of these options.

If you created `.venv` above:

```powershell
$BPDBPython = (Resolve-Path ".\.venv\Scripts\python.exe").Path
```

If you used **RUN_HYBRID.cmd** and have the Codex bundled runtime on this computer:

```powershell
$BPDBPython = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$env:PYTHONPATH = "$((Get-Location).Path)\.local_packages;$env:PYTHONPATH"
```

If you already have a working Python environment with the required packages:

```powershell
$BPDBPython = (Get-Command python).Source
```

Check that the selected interpreter can load the sensitivity dependencies:

```powershell
& $BPDBPython -c "import numpy, pandas; print('Sensitivity dependencies are available')"
```

If you close PowerShell, repeat this selection step when you reopen it.

## 5. Choose the source results for sensitivity analysis

The ZIP includes a completed hybrid run:

```text
results/hybrid_mass_conserving_20261015/downstream/
```

The commands below use that included run. To analyze a fresh pipeline run, replace `hybrid_mass_conserving_20261015` with the new folder name in **every** `--source-downstream` argument.

**After editing grading or washing, rerun the full pipeline before sensitivity analysis.** Sensitivity analysis reuses the source run's grading, washing, and sorting results; it does not recalculate those stages for each draw. Do not use `--reuse-upstream` when you need grading/washing changes to take effect.

## 6. Check baseline reproduction

Stay in **BPDB_hybrid_ready** and run:

```powershell
& $BPDBPython ".\Monte Carlo Analysis\sensitivity_analysis_v2\test_baseline_reproduction.py" --source-downstream ".\results\hybrid_mass_conserving_20261015\downstream"
```

This checks whether the parameterized processing equations reproduce the selected deterministic results using the original constants. Resolve any failed baseline check before interpreting sensitivity results.

## 7. Run a 100-draw pilot

```powershell
& $BPDBPython ".\Monte Carlo Analysis\sensitivity_analysis_v2\run_monte_carlo.py" --source-downstream ".\results\hybrid_mass_conserving_20261015\downstream" --draws 100 --seed 20261014 --output ".\results\MC_v2_pilot_100"
```

Open `results/MC_v2_pilot_100/` and inspect:

- `invalid_balance_draws.csv`: check for invalid draw-year balance records.
- `paste_initial_solids_by_county_year.csv`: check the county-year solids inputs.
- `uncertainty_summary.csv`: check the output estimates and intervals.
- `vine_scenario_summary.csv`: compare the vine formulations.

An optional 500-draw pilot uses the same command with `--draws 500` and `--output ".\results\MC_v2_pilot_500"`.

## 8. Run the 10,000-draw analysis

After reviewing the pilot:

```powershell
& $BPDBPython ".\Monte Carlo Analysis\sensitivity_analysis_v2\run_monte_carlo.py" --source-downstream ".\results\hybrid_mass_conserving_20261015\downstream" --draws 10000 --seed 20261014 --output ".\results\MC_v2_10000"
```

The fixed seed supports reproducibility with the same inputs, configuration, and software environment. Use a different output-folder name for a separate analysis so results do not become mixed with an earlier run.

These are downstream parameter-uncertainty runs. They do not quantify uncertainty in every input or in hybrid PPB routing. See the MC-v2 README and `parameters.json` for the scientific assumptions.

## 9. Find the results

### Full pipeline and hybrid accuracy

Inside `results/<run-folder>/`:

| Location | Contents |
|---|---|
| `2020/`, `2021/`, `2022/`, `2023/` | Crop, grading, washing, source extractions, and stage logs |
| `downstream/<year>/county_processing_results.csv` | County results through processing |
| `downstream/<year>/statewide_terminal_outputs.csv` | Statewide terminal streams in source tons |
| `downstream/<year>/ppb_assignments_<year>_FOR_REVIEW.csv` | PPB source and routing information |
| `downstream/<year>/county_balance_checks.csv` | County mass-balance diagnostics |
| `validation/<year>/overall_summary.csv` | Overall manual-model agreement |
| `validation/<year>/stage_threshold_summary.csv` | Agreement by stage at 1%, 2%, 5%, and 10% tolerances |
| `validation/<year>/cell_comparison.csv` | Individual manual-versus-automated comparisons |
| `validation/<year>/figures/` | PNG and PDF agreement figures |

The accuracy percentages measure agreement with the supplied manual model. Review missing comparisons and known manual-reference issues before using them in a publication.

### Sensitivity analysis

Inside the folder specified by `--output`, for example `results/MC_v2_10000/`:

| File | Contents |
|---|---|
| `uncertainty_summary.csv` | Reference estimates and Monte Carlo summary statistics/intervals |
| `sensitivity_spearman.csv` | Rank correlations for numeric uncertain parameters |
| `vine_scenario_summary.csv` | Results grouped by categorical vine formulation |
| `draw_parameters.csv` | Sampled parameters |
| `draw_year_outputs.csv` | Outputs for each draw and year |
| `run_metadata.json` | Source run, settings, and execution metadata |

## 10. Navigate in PowerShell

| Command | Action |
|---|---|
| `pwd` | Show the current directory |
| `dir` | List its files and folders |
| `cd "Monte Carlo Analysis"` | Enter a folder with spaces in its name |
| `cd sensitivity_analysis_v2` | Enter its v2 subfolder |
| `cd ..` | Move up one directory |
| `cd ..\..` | Move up two directories |
| `explorer .` | Open the current directory in File Explorer |
| `cd "C:\your\path\BPDB_hybrid_ready"` | Go directly to your project root; substitute its actual path |

Keep quotation marks around paths containing spaces. Enter each run command as **one line**. The commands above assume you are in **BPDB_hybrid_ready**, even when the script is inside a subfolder.

## Troubleshooting

- **Script not found:** run `pwd` and `dir`; confirm you are in **BPDB_hybrid_ready**.
- **Python not recognized:** use the Windows launcher, select the Codex runtime as described above, or install Python.
- **ModuleNotFoundError:** install `requirements.txt` into the interpreter you selected. For the `.venv` option, use `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
- **Source file not found in sensitivity analysis:** confirm `--source-downstream` points to a completed run's `downstream` folder containing all four year folders.
- **Balance check or baseline check fails:** read the reported error and inspect the relevant source data and diagnostics before interpreting the outputs.

Some README examples and default paths inside the supplied sensitivity folders refer to older directory layouts or result names. The commands in this guide explicitly specify the source path present in this ZIP, avoiding those defaults.
