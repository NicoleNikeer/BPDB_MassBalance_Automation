# Canonical merge provenance

Canonical foundation:
- `BPDB_Historical_Guide_Setup(1).zip`

Hybrid overlay applied:
- `BPDB_Hybrid_Best_Available_Update(1).zip`

Current collaborator review copied from:
- `Mariana_Hybrid_PPB_Review(1).zip`

Applied hybrid components:
- overlay `ppb_reference.py` -> `pipeline/ppb_reference.py`
- overlay `ppb_hybrid_best_available.json` -> `config/ppb_hybrid_best_available.json`
- completed overlay reference run -> `results/reference_runs/hybrid_best_available_20260923/`

Canonical interface change:
- `run_bpdb.py` is the normal user-facing entry point.
- Added `--ppb-scenario {shared_2022,hybrid_best_available}`.
- Added `--reuse-upstream` to rerun PPB-dependent stages without recalculating crop/grading/washing.
- Old wrapper entry points and experimental configs were moved under `archive/` rather than deleted.

No crop, grading, washing, paste-processing, or peeled-processing scientific-equation module was intentionally rewritten by this consolidation. The PPB reference loader was updated to support explicit same-year -> 2022 fallback provenance.
