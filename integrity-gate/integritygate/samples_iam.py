"""Synthetic IAM portfolio: a component register and raw sign-in events, two weeks.

Week 2 fixes some week-1 findings (an owner named, a review done) and lets
one review cross the 180-day line, so the register shows NEW, OPEN and
RESOLVED. One seed drives everything, so reruns give identical files.

aggregate_signins() is the reference for the PowerShell collector: both
must turn the same events into the same inventory snapshot.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import pandas as pd

WEEK1 = date(2026, 11, 20)
WEEK2 = date(2026, 11, 27)

SUPPORT = pd.DataFrame([
    {"product": "Entra Connect Sync", "min_version": "2.6.84.0", "deadline": "2027-04-07",
     "source": "https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/reference-connect-version-history"},
    {"product": "Active Roles", "min_version": "8.2.0", "deadline": "2025-07-01",
     "source": "https://support.oneidentity.com/product-notification/noti-00001673"},
    {"product": "RSA Authentication Manager", "min_version": "8.8.0", "deadline": "2027-01-31",
     "source": "VERIFY exact day: 8.7 SP2 primary support ends Jan 2027 (RSA community)"},
])

# component_id, product, version, owner, steward_team, last_review, alternative_available
_REGISTER_WK1 = [
    ("SYNC-01", "Entra Connect Sync", "2.6.92.0", "idp-squad", "IDP", "2026-10-15", "no"),
    ("SYNC-02", "Entra Connect Sync", "2.5.190.0", "idp-squad", "IDP", "2026-03-01", "no"),
    ("SYNC-03", "Entra Connect Sync", "2.6.92.0", "idp-squad", "IDP", "2026-05-25", "no"),
    ("ROLES-01", "Active Roles", "8.1.5", "", "IDP", "2026-09-01", "no"),
    ("ROLES-02", "Active Roles", "8.6.0", "idp-squad", "IDP", "2026-11-12", "no"),
    ("ROLES-03", "Active Roles", "8.5.0", "idp-squad", "IDP", "2026-08-30", "no"),
    ("MFA-01", "RSA Authentication Manager", "8.7.2", "auth-squad", "IDP", "2026-06-30", "yes"),
    ("MFA-02", "RSA Authentication Manager", "8.8.0", "auth-squad", "IDP", "2026-10-01", "yes"),
    ("LDAP-01", "Legacy LDAP proxy", "3.1.0", "", "IDP", "2024-02-01", "yes"),
    ("PAG-01", "Privileged access gateway", "5.2.1", "pam-squad", "Privileged Access", "2026-09-20", "no"),
]

# Week 2 changes: ROLES-01 gets an owner, SYNC-02 is reviewed. SYNC-03 simply ages past 180 days.
_CHANGES_WK2 = {"ROLES-01": {"owner": "idp-squad"}, "SYNC-02": {"last_review": "2026-11-24"}}

# component_id -> (users in last 90 days, users in the 90 days before, apps in use)
_USAGE = {
    "SYNC-01": (120, 118, 6), "SYNC-02": (40, 42, 3), "SYNC-03": (35, 34, 3),
    "ROLES-01": (15, 16, 2), "ROLES-02": (60, 58, 4), "ROLES-03": (22, 23, 2),
    "MFA-01": (30, 90, 4), "MFA-02": (80, 79, 5), "LDAP-01": (0, 0, 0), "PAG-01": (4, 5, 1),
}

REGISTER_COLUMNS = ["component_id", "product", "version", "owner", "steward_team",
                    "last_review", "alternative_available"]


def component_register(week: int) -> pd.DataFrame:
    df = pd.DataFrame(_REGISTER_WK1, columns=REGISTER_COLUMNS)
    if week == 2:
        for cid, change in _CHANGES_WK2.items():
            for col, value in change.items():
                df.loc[df["component_id"] == cid, col] = value
    return df


def signin_events(as_of: date, seed: int = 7) -> pd.DataFrame:
    """One row per sign-in: date, component, user, app. Users are unique per window."""
    r = random.Random(seed)
    rows = []
    for cid, (now, before, apps) in _USAGE.items():
        app_ids = [f"{cid}-APP{i + 1}" for i in range(max(apps, 1))]
        for window, n_users, lo, hi in (("now", now, 0, 89), ("before", before, 90, 179)):
            for u in range(n_users):
                when = as_of - timedelta(days=r.randint(lo, hi))
                # in the current window, every app gets at least one sign-in
                app = app_ids[u % len(app_ids)] if window == "now" else r.choice(app_ids)
                rows.append({"signin_date": when.isoformat(), "component_id": cid,
                             "user_id": f"{cid}-{window}-U{u:03d}", "app_id": app})
    return pd.DataFrame(rows).sort_values(["signin_date", "component_id", "user_id"]).reset_index(drop=True)


def aggregate_signins(register: pd.DataFrame, events: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Reference collector: register + sign-ins -> inventory snapshot.

    active_users_90d       distinct users with a sign-in in (as_of - 90 days, as_of]
    active_users_prev_90d  distinct users in (as_of - 180 days, as_of - 90 days]
    dependent_apps         distinct apps with a sign-in in the last 90 days
    """
    ev = events.copy()
    age = (pd.Timestamp(as_of) - pd.to_datetime(ev["signin_date"])).dt.days
    now, before = ev[(age >= 0) & (age < 90)], ev[(age >= 90) & (age < 180)]
    snap = register.copy()
    snap["active_users_90d"] = snap["component_id"].map(now.groupby("component_id")["user_id"].nunique()).fillna(0).astype(int)
    snap["active_users_prev_90d"] = snap["component_id"].map(before.groupby("component_id")["user_id"].nunique()).fillna(0).astype(int)
    snap["dependent_apps"] = snap["component_id"].map(now.groupby("component_id")["app_id"].nunique()).fillna(0).astype(int)
    snap["as_of"] = as_of.isoformat()
    return snap
