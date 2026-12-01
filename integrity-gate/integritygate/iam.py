"""ClearOwner, the IAM lifecycle pack: owned, in use, current, reviewed.

Runs on an inventory of identity components (sync servers, directory
management tools, authentication servers). Each row is one component, with
its version, owner, last lifecycle review and usage counts produced by the
collector (collector/Export-IamInventory.ps1).

Two outputs:
  1. Breaks, through the same engine and register as the other packs, so
     every finding gets a reason, an owner and an age.
  2. A recommended disposition per component, in the four words an IAM
     lifecycle team uses: MAINTAIN, IMPROVE, TRANSFER or PHASE_OUT. The tool
     recommends; the team decides.

All data is synthetic. Vendor dates come from public vendor pages and are
listed with their source in data/iam/support_dates.csv; check them before use.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from .engine import Rule, RulePack

DUE_SOON_DAYS = 120          # warn this many days before a vendor deadline
REVIEW_MAX_AGE_DAYS = 180    # lifecycle review older than this is overdue
HOME_TEAM = "IDP"            # the team that runs this portfolio


def version_tuple(text: object) -> tuple[int, ...] | None:
    """'2.6.92.0' -> (2, 6, 92, 0). Compares numerically, so 8.10 > 8.9."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        return tuple(int(part) for part in text.strip().split("."))
    except ValueError:
        return None


def _below(version: object, minimum: object) -> bool:
    v, m = version_tuple(version), version_tuple(minimum)
    if v is None or m is None:
        return False
    width = max(len(v), len(m))
    return v + (0,) * (width - len(v)) < m + (0,) * (width - len(m))


def build_iam_frame(inventory: pd.DataFrame, support: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Join each component with its vendor support entry and derive the lifecycle facts."""
    d = inventory.merge(support[["product", "min_version", "deadline"]], on="product", how="left")
    d["supported_product"] = d["min_version"].notna()
    d["below_min"] = [_below(v, m) for v, m in zip(d["version"], d["min_version"])]
    days_left = (pd.to_datetime(d["deadline"], errors="coerce") - pd.Timestamp(as_of)).dt.days
    d["days_to_deadline"] = days_left
    review_age = (pd.Timestamp(as_of) - pd.to_datetime(d["last_review"], errors="coerce")).dt.days
    d["review_age_days"] = review_age
    d["owner"] = d["owner"].fillna("").astype(str).str.strip()
    return d


IAM_LIFECYCLE = RulePack(
    name="iam_lifecycle",
    id_column="component_id",
    owner_column="owner",
    rules=(
        Rule("IAM01", "Component has no named owner", "High",
             lambda d, t: d["owner"] == ""),
        Rule("IAM02", "Version below vendor minimum and the support deadline has passed", "High",
             lambda d, t: d["below_min"] & (d["days_to_deadline"] < 0)),
        Rule("IAM03", f"Version below vendor minimum; support deadline within {DUE_SOON_DAYS} days", "Medium",
             lambda d, t: d["below_min"] & d["days_to_deadline"].between(0, DUE_SOON_DAYS)),
        Rule("IAM04", "Product not in the vendor support table, so its lifecycle is unknown", "Medium",
             lambda d, t: ~d["supported_product"]),
        Rule("IAM05", f"Lifecycle review older than {REVIEW_MAX_AGE_DAYS} days or missing", "Medium",
             lambda d, t: d["review_age_days"].isna() | (d["review_age_days"] > REVIEW_MAX_AGE_DAYS)),
        Rule("IAM06", "No sign-ins in the last 90 days (possible orphan)", "Medium",
             lambda d, t: d["active_users_90d"] == 0),
    ),
)


def _disposition(row: pd.Series) -> tuple[str, str]:
    """First matching rule wins. Plain rules, so a reviewer can argue with each one."""
    users, before = row["active_users_90d"], row["active_users_prev_90d"]
    alternative = str(row["alternative_available"]).strip().lower() == "yes"

    if users == 0:
        return "PHASE_OUT", "No sign-ins in 90 days"
    if alternative and before > 0 and users <= before / 2:
        return "PHASE_OUT", f"Alternative in place and use fell from {before} to {users} users"
    if str(row["steward_team"]).strip() != HOME_TEAM:
        return "TRANSFER", f"Main stewardship sits with {row['steward_team']}, not {HOME_TEAM}"

    reasons = []
    if row["below_min"]:
        if row["days_to_deadline"] < 0:
            reasons.append(f"upgrade to {row['min_version']} (vendor support ended {row['deadline']})")
        else:
            reasons.append(f"upgrade to {row['min_version']} before {row['deadline']}")
    if not row["supported_product"]:
        reasons.append("add a vendor support entry")
    if row["owner"] == "":
        reasons.append("name an owner")
    if pd.isna(row["review_age_days"]) or row["review_age_days"] > REVIEW_MAX_AGE_DAYS:
        reasons.append("repeat the lifecycle review")
    if reasons:
        return "IMPROVE", "; ".join(reasons).capitalize()
    return "MAINTAIN", "Owned, in use, supported and reviewed"


def recommend_dispositions(frame: pd.DataFrame) -> pd.DataFrame:
    """One recommendation per component, with the apps that block a phase-out."""
    out = frame[["component_id", "product", "version", "owner", "active_users_90d", "dependent_apps"]].copy()
    picked = frame.apply(_disposition, axis=1, result_type="expand")
    out["disposition"], out["why"] = picked[0], picked[1]
    out["phase_out_blockers"] = out["dependent_apps"].where(out["disposition"] == "PHASE_OUT", 0)
    return out.sort_values(["disposition", "component_id"]).reset_index(drop=True)
