"""Explicit PPB reference selection and annual assignments.

No PDF extraction and no scientific processing equations are performed here.
Guide-derived values, legacy exceptions, and default values remain distinguishable.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

LEGACY_COLUMNS = [
    "Variety", "#Loads", "Avg_Worm", "Avg_Mold", "Avg_Green", "Avg_MOT", "Avg_Solids",
    "County", "Raw_variety", "previous_PPB", "previous_source", "guide_PPB", "guide_USE",
    "guide_year", "lab_year", "pdf_page", "source_pdf", "source_sha256", "verification",
    "PPB", "PPB_source", "assignment_basis", "route_before", "route_after", "route_changed",
    "value_changed", "county_loads", "source_tons", "ambiguity_group",
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(value) -> str:
    return "" if pd.isna(value) else str(value).strip()


def variety_key(value) -> str:
    """Formatting only. Do not strip genuine letters/suffixes or infer aliases.

    Confirmed TSL annotations were already removed in the review master. Raw PDF
    labels are retained there. A trailing literal CO is NOT blindly removed here.
    """
    return re.sub(r"[^A-Z0-9]", "", text(value).upper())


def number(value, context: str, allow_missing: bool = False) -> float:
    if not text(value):
        if allow_missing:
            return math.nan
        raise ValueError(f"Missing numeric value: {context}")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid number for {context}: {value!r}") from exc
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"Expected finite nonnegative value for {context}: {value!r}")
    return result


def path_from_root(root: Path, value: str) -> Path:
    p = Path(value)
    return p.resolve() if p.is_absolute() else (root / p).resolve()


def select_reference(root: Path, config_path: Path, target_year: int):
    config_path = config_path.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    mode = config.get("mode")
    if mode == "fixed":
        ref_year = int(config["fixed_reference_year"])
    elif mode in {"year_specific", "year_specific_with_fallback"}:
        ref_year = target_year
    elif mode == "mapping":
        mapping = config.get("reference_year_by_model_year", {})
        if str(target_year) not in mapping:
            raise ValueError(f"No reference year explicitly mapped for model year {target_year}")
        ref_year = int(mapping[str(target_year)])
    else:
        raise ValueError("PPB mode must be fixed, year_specific, year_specific_with_fallback, or mapping")
    spec = config.get("references", {}).get(str(ref_year))
    if not spec or not spec.get("master"):
        raise FileNotFoundError(
            f"PPB reference {ref_year} not configured for model year {target_year}; "
            "there is no silent substitution with the 2022 guide."
        )
    master_path = path_from_root(root, spec["master"])
    if not master_path.is_file():
        raise FileNotFoundError(f"Missing selected PPB reference: {master_path}")
    exceptions_path = path_from_root(root, spec["exceptions"]) if spec.get("exceptions") else None
    if exceptions_path is not None and not exceptions_path.is_file():
        raise FileNotFoundError(f"Missing explicitly configured exceptions: {exceptions_path}")
    return config, spec, ref_year, master_path, exceptions_path


def unique_rows(frame: pd.DataFrame, label: str) -> pd.DataFrame:
    if "Variety" not in frame:
        raise ValueError(f"{label}: missing Variety column")
    frame = frame.copy()
    frame["Variety_key"] = frame["Variety"].map(variety_key)
    if frame["Variety_key"].eq("").any():
        raise ValueError(f"{label}: empty variety key")
    dup = frame["Variety_key"].duplicated(keep=False)
    if dup.any():
        raise ValueError(f"{label}: duplicate normalized varieties: "
                         f"{frame.loc[dup, 'Variety'].tolist()[:15]}")
    return frame.set_index("Variety_key", drop=False)


def selected_evidence(row: pd.Series, spec: dict, ref_year: int) -> dict:
    """Retain source-reported values, not invented numeric evidence for proxies."""
    source = text(row.get("final_source", ""))
    if source.lower().startswith("agseed"):
        evidence = {
            "guide_PPB": row.get("agseed_PPB_raw", ""),
            "guide_USE": row.get("agseed_USE", ""),
            "pdf_page": row.get("agseed_page", ""),
            "source_pdf": row.get("agseed_source_pdf", ""),
            "source_sha256": row.get("agseed_sha256", ""),
            "guide_VISC": "",
        }
    elif source.lower().startswith("tsl"):
        evidence = {
            "guide_PPB": "",  # TSL VISC is a category, not a measured PPB.
            "guide_USE": row.get("tsl_PROCESSOR_USE", ""),
            "pdf_page": row.get("tsl_page", ""),
            "source_pdf": row.get("tsl_source_pdf", ""),
            "source_sha256": row.get("tsl_sha256", ""),
            "guide_VISC": row.get("tsl_VISC", ""),
        }
    else:
        evidence = {k: row.get(k, "") for k in (
            "guide_PPB", "guide_USE", "pdf_page", "source_pdf", "source_sha256", "guide_VISC")}
    # lab_year is a source metadata field; it is not the PTAB crop year.
    lab = row.get("lab_year", "")
    if not text(lab):
        lab = spec.get("source_lab_years", {}).get(source, "")
    evidence.update({"guide_year": ref_year, "lab_year": lab})
    return evidence


def build_assignments(root: Path, target_year: int, config_path: Path):
    config, spec, ref_year, master_path, exceptions_path = select_reference(
        root, config_path, target_year)
    master = unique_rows(pd.read_csv(master_path), "PPB master")
    if not {"final_PPB", "final_source"}.issubset(master.columns):
        raise ValueError("PPB master needs Variety, final_PPB, final_source columns")
    for key, row in master.iterrows():
        number(row["final_PPB"], f"master PPB {key}", allow_missing=True)

    # Optional cross-year guide fallback. The selected same-year master always has
    # precedence; the fallback is consulted only when that variety is unresolved.
    fallback_year = None
    fallback_spec = None
    fallback_master_path = None
    fallback_master = pd.DataFrame()
    if config.get("mode") == "year_specific_with_fallback":
        fy = int(config.get("fallback_reference_year", 2022))
        if fy != ref_year:
            fallback_year = fy
            fallback_spec = config.get("references", {}).get(str(fallback_year))
            if not fallback_spec or not fallback_spec.get("master"):
                raise FileNotFoundError(
                    f"Fallback PPB reference {fallback_year} not configured for model year {target_year}")
            fallback_master_path = path_from_root(root, fallback_spec["master"])
            if not fallback_master_path.is_file():
                raise FileNotFoundError(f"Missing fallback PPB reference: {fallback_master_path}")
            fallback_master = unique_rows(pd.read_csv(fallback_master_path), "Fallback PPB master")
            if not {"final_PPB", "final_source"}.issubset(fallback_master.columns):
                raise ValueError("Fallback PPB master needs Variety, final_PPB, final_source columns")
            for key, row in fallback_master.iterrows():
                number(row["final_PPB"], f"fallback master PPB {key}", allow_missing=True)

    exceptions = pd.DataFrame()
    if exceptions_path:
        exceptions = unique_rows(pd.read_csv(exceptions_path), "PPB exceptions")
        for col in ("PPB", "PPB_source", "assignment_basis"):
            if col not in exceptions:
                raise ValueError(f"PPB exceptions missing {col}")
        # An exception is used only when the selected guide master is unresolved.
        for key, row in exceptions.iterrows():
            number(row["PPB"], f"exception PPB {key}")

    raw_path = root / "inputs" / "sorting" / f"varieties_{target_year}.csv"
    raw = pd.read_csv(raw_path)
    if not {"Variety", "#Loads", "County"}.issubset(raw.columns):
        raise ValueError(f"{raw_path}: missing Variety, #Loads or County")
    raw["County"] = raw["County"].map(lambda x: " ".join(text(x).upper().split()))
    raw["Variety_key"] = raw["Variety"].map(variety_key)
    raw["#Loads"] = pd.to_numeric(raw["#Loads"], errors="raise")
    if raw["County"].eq("").any() or raw["Variety_key"].eq("").any():
        raise ValueError("Empty PTAB county or variety")
    if not np.isfinite(raw["#Loads"]).all() or (raw["#Loads"] < 0).any():
        raise ValueError("PTAB load counts must be finite and nonnegative")
    if not np.equal(raw["#Loads"], np.floor(raw["#Loads"])).all():
        raise ValueError("PTAB load counts must be integers")
    if raw.duplicated(["County", "Variety_key"]).any():
        raise ValueError("Duplicate county/normalized-variety records; review before joining")

    # Only a diagnostic baseline; not an implicit source for new assignments.
    old_path = root / "inputs" / "sorting" / "ppb_assignments_2022_verified.csv"
    old = pd.read_csv(old_path)
    inconsistent = old.groupby("Variety")["PPB"].nunique(dropna=False)
    if (inconsistent > 1).any():
        raise ValueError("Legacy reference has inconsistent PPB values within a variety")
    old_lookup = old.drop_duplicates("Variety", keep="last").set_index("Variety")
    missing_policy = config.get("unmatched_policy", "error")
    if missing_policy not in {"error", "default"}:
        raise ValueError("unmatched_policy must be error or default")
    default_ppb = number(config.get("default_ppb", 3.10), "default_ppb")
    allow_pending = bool(config.get("allow_pending_review", False))
    approved = {"VERIFIED", "APPROVED", "VERIFIED_BY_MARIANA"}
    records = []
    for _, rawrow in raw.iterrows():
        key = rawrow["Variety_key"]
        row = rawrow.to_dict()
        primary_record = master.loc[key] if key in master.index else None
        primary_resolved = primary_record is not None and pd.notna(primary_record["final_PPB"])
        fallback_record = None
        fallback_resolved = False
        if not primary_resolved and fallback_year is not None and key in fallback_master.index:
            fallback_record = fallback_master.loc[key]
            fallback_resolved = pd.notna(fallback_record["final_PPB"])
        guide_resolved = bool(primary_resolved or fallback_resolved)
        record = primary_record if primary_resolved else (fallback_record if fallback_resolved else primary_record)
        effective_ref_year = ref_year if primary_resolved else (fallback_year if fallback_resolved else None)
        effective_spec = spec if primary_resolved else (fallback_spec if fallback_resolved else spec)
        row.update({c: "" for c in LEGACY_COLUMNS if c not in row})
        row.update({
            "target_year": target_year, "ppb_reference_year": ref_year,
            "effective_ppb_reference_year": effective_ref_year if effective_ref_year is not None else "",
            # Compare the guide that supplied the value with the model year.
            # Selecting a fixed cross-year master does not require a fallback.
            "cross_year_ppb_reference": bool(
                effective_ref_year is not None and effective_ref_year != target_year
            ),
            "master_record_present": primary_record is not None,
            "fallback_master_record_present": fallback_record is not None,
            "guide_ppb_resolved": guide_resolved,
            "same_year_guide_resolved": bool(primary_resolved),
            "fallback_guide_resolved": bool(fallback_resolved),
            "reference_tier": ("same_year" if primary_resolved else
                               "cross_year_2022_fallback" if fallback_resolved else ""),
            "guide_VISC": "", "guide_route_conflict": False,
        })
        if guide_resolved:
            ppb = number(record["final_PPB"], f"{key} final PPB")
            status = text(record.get("verification_status", "PENDING_REVIEW"))
            if not allow_pending and status.upper() not in approved:
                raise ValueError(f"{key}: PPB source is still pending review ({status})")
            row.update(selected_evidence(record, effective_spec, int(effective_ref_year)))
            row.update({
                "PPB": ppb, "PPB_source": record["final_source"],
                "assignment_type": record.get("assignment_type", "guide_resolved"),
                "assignment_basis": (("Same-year guide: " if primary_resolved else
                                      f"Cross-year fallback to {fallback_year}: ") +
                                     text(record.get("assignment_basis", "selected master reference"))),
                "verification": status, "verification_status": status,
                "review_note": record.get("review_note", ""),
                "normalization_note": record.get("normalization_note", ""),
                "guide_route_conflict": text(record.get("guide_route_conflict", False)).lower() == "true",
            })
            # Retain source records from whichever guide master actually supplied the PPB.
            for col in record.index:
                if col.startswith(("agseed_", "tsl_", "Variety_raw_")):
                    row[col] = record[col]
        elif key in exceptions.index:
            e = exceptions.loc[key]
            row.update({
                "PPB": number(e["PPB"], f"{key} exception"), "PPB_source": e["PPB_source"],
                "assignment_type": e.get("assignment_type", "legacy_exception"),
                "assignment_basis": e["assignment_basis"],
                "verification": e.get("verification_status", "PENDING_EXCEPTION_REVIEW"),
                "verification_status": e.get("verification_status", "PENDING_EXCEPTION_REVIEW"),
                "review_note": e.get("review_note", ""),
                "exception_evidence_file": e.get("evidence_file", ""),
                "exception_evidence_sha256": e.get("evidence_sha256", ""),
                "reference_tier": "legacy_exception",
            })
            if not allow_pending and text(row["verification_status"]).upper() not in approved:
                raise ValueError(f"{key}: exception needs approval")
        elif missing_policy == "default":
            row.update({
                "PPB": default_ppb, "PPB_source": f"explicit_default_{default_ppb:.2f}",
                "assignment_type": "fallback", "assignment_basis": (
                    f"No resolved guide/exception match in reference {ref_year}; "
                    f"configured default PPB={default_ppb:.2f}"),
                "verification": "MODEL_ASSUMPTION_NOT_GUIDE_VERIFIED",
                "verification_status": "MODEL_ASSUMPTION_NOT_GUIDE_VERIFIED",
                "review_note": "No numeric PPB/viscosity source is claimed for this default.",
                "reference_tier": "generic_default",
            })
        else:
            raise ValueError(f"{key}: no guide or exception match in reference {ref_year}")

        if primary_record is not None and not primary_resolved:
            row["unresolved_master_note"] = primary_record.get("review_note", "")
        oldvar = rawrow["Variety"]
        if oldvar in old_lookup.index:
            prior = old_lookup.loc[oldvar]
            row["previous_PPB"] = float(prior["PPB"])
            row["previous_source"] = prior["PPB_source"]
        else:
            row["previous_PPB"] = 3.10
            row["previous_source"] = "default_3.10_missing_from_2022_reference"
        row["route_before"] = "paste" if row["previous_PPB"] < 4 else "peeled"
        row["route_after"] = "paste" if row["PPB"] < 4 else "peeled"
        row["route"] = row["route_after"]
        row["route_changed"] = row["route_before"] != row["route_after"]
        row["value_changed"] = not math.isclose(row["PPB"], row["previous_PPB"], abs_tol=1e-12)
        row["defaulted_missing_reference"] = (
            row["assignment_type"] == "fallback" or "default" in text(row["PPB_source"]).lower())
        row["ambiguity_group"] = "GUIDE_ROUTE_CONFLICT" if row["guide_route_conflict"] else "none"
        row["review_decision"] = ""
        row["reviewed_PPB"] = ""
        row["reviewer_comment"] = ""
        records.append(row)

    result = pd.DataFrame(records)
    result["county_loads"] = result.groupby("County")["#Loads"].transform("sum")
    if (result["county_loads"] <= 0).any():
        raise ValueError("County has no positive load denominator")
    result["source_tons"] = np.nan  # populated from the selected washing run, not guide loads.
    result["source_tons_basis"] = "Derived: county accepted mass * variety loads / county loads"
    result = result[LEGACY_COLUMNS + [c for c in result if c not in LEGACY_COLUMNS]]
    if len(result) != len(raw) or result["#Loads"].sum() != raw["#Loads"].sum():
        raise AssertionError("Assignment join altered PTAB row count or load total")
    total = float(result["#Loads"].sum())
    weighted = lambda mask: float(result.loc[mask, "#Loads"].sum())
    guide_loads = weighted(result["guide_ppb_resolved"])
    source_files = [config_path.resolve(), master_path, raw_path, old_path]
    if fallback_master_path is not None:
        source_files.append(fallback_master_path)
    if exceptions_path:
        source_files.append(exceptions_path)
    meta = {
        "ppb_mode": config["mode"], "ppb_reference_year": ref_year,
        "ppb_master_file": str(master_path), "ppb_master_sha256": digest(master_path),
        "ppb_config_file": str(config_path.resolve()),
        "total_ptab_loads": total,
        "guide_resolved_loads": guide_loads,
        "same_year_guide_resolved_loads": weighted(result["reference_tier"].eq("same_year")),
        "cross_year_2022_fallback_loads": weighted(result["reference_tier"].eq("cross_year_2022_fallback")),
        "guide_reference_load_coverage_pct": 100 * guide_loads / total if total else math.nan,
        "same_year_guide_coverage_pct": 100 * weighted(result["reference_tier"].eq("same_year")) / total if total else math.nan,
        "cross_year_2022_fallback_coverage_pct": 100 * weighted(result["reference_tier"].eq("cross_year_2022_fallback")) / total if total else math.nan,
        "predefault_load_coverage_pct": 100 * guide_loads / total if total else math.nan,
        "predefault_coverage_definition": "Same-year guide plus explicit 2022 guide fallback; excludes legacy exceptions and generic defaults",
        "final_assignment_coverage_pct": 100.0,
        "defaulted_loads": weighted(result["defaulted_missing_reference"]),
        "legacy_exception_loads": weighted(~result["guide_ppb_resolved"] & ~result["assignment_type"].eq("fallback")),
        "loads_with_route_change": weighted(result["route_changed"]),
        "loads_with_ppb_value_change": weighted(result["value_changed"]),
        "allow_pending_review": allow_pending,
        "default_rule": f"Explicit unmatched policy={missing_policy}, default_PPB={default_ppb}",
        "assignment_source_files": [str(p) for p in source_files],
        "reference_note": "Guide-year choice is explicit; review pending and legacy assumptions are not guide verification.",
    }
    return result, meta
