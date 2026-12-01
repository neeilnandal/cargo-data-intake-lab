import unittest
from datetime import date

import pandas as pd

from integritygate import samples_iam
from integritygate.engine import carry_forward, run_pack
from integritygate.iam import IAM_LIFECYCLE, build_iam_frame, recommend_dispositions, version_tuple

AS_OF = date(2026, 11, 27)


def component(**overrides):
    row = {
        "component_id": "C1", "product": "Entra Connect Sync", "version": "2.6.92.0", "owner": "idp-squad",
        "steward_team": "IDP", "last_review": "2026-10-01", "alternative_available": "no",
        "active_users_90d": 50, "active_users_prev_90d": 50, "dependent_apps": 3,
    }
    row.update(overrides)
    return row


def frame(rows, as_of=AS_OF):
    return build_iam_frame(pd.DataFrame(rows), samples_iam.SUPPORT, as_of)


def codes(rows, as_of=AS_OF):
    return set(run_pack(IAM_LIFECYCLE, frame(rows, as_of), as_of)["rule_code"])


def disposition(**overrides):
    return recommend_dispositions(frame([component(**overrides)])).iloc[0]


class VersionTests(unittest.TestCase):
    def test_versions_compare_as_numbers_not_text(self):
        self.assertLess(version_tuple("8.9.0"), version_tuple("8.10.0"))
        self.assertIsNone(version_tuple("not-a-version"))


class LifecycleRuleTests(unittest.TestCase):
    def test_healthy_component_has_no_findings(self):
        self.assertEqual(codes([component()]), set())

    def test_each_lifecycle_problem_maps_to_one_reason(self):
        self.assertEqual(codes([component(owner="")]), {"IAM01"})
        self.assertEqual(codes([component(product="Active Roles", version="8.1.5")]), {"IAM02"})
        self.assertEqual(codes([component(product="RSA Authentication Manager", version="8.7.2")]), {"IAM03"})
        self.assertEqual(codes([component(product="Unknown tool", version="1.0")]), {"IAM04"})
        self.assertEqual(codes([component(last_review="2026-01-01")]), {"IAM05"})
        self.assertEqual(codes([component(active_users_90d=0)]), {"IAM06"})

    def test_below_minimum_but_deadline_far_is_not_a_finding_yet(self):
        self.assertEqual(codes([component(version="2.5.190.0")]), set())


class DispositionTests(unittest.TestCase):
    def test_unused_component_is_phase_out(self):
        self.assertEqual(disposition(active_users_90d=0)["disposition"], "PHASE_OUT")

    def test_falling_use_with_an_alternative_is_phase_out_and_lists_blockers(self):
        d = disposition(alternative_available="yes", active_users_90d=30, active_users_prev_90d=90, dependent_apps=4)
        self.assertEqual(d["disposition"], "PHASE_OUT")
        self.assertEqual(d["phase_out_blockers"], 4)

    def test_component_stewarded_elsewhere_is_transfer(self):
        self.assertEqual(disposition(steward_team="Privileged Access")["disposition"], "TRANSFER")

    def test_fixable_gap_is_improve_with_the_fix_named(self):
        d = disposition(version="2.5.190.0")
        self.assertEqual(d["disposition"], "IMPROVE")
        self.assertIn("2.6.84.0", d["why"])

    def test_healthy_component_is_maintain(self):
        self.assertEqual(disposition()["disposition"], "MAINTAIN")


class SampleRunTests(unittest.TestCase):
    def test_week_two_shows_new_open_and_resolved(self):
        regs = []
        for week, as_of in ((1, samples_iam.WEEK1), (2, samples_iam.WEEK2)):
            inv = samples_iam.aggregate_signins(samples_iam.component_register(week),
                                                samples_iam.signin_events(as_of), as_of)
            regs.append(run_pack(IAM_LIFECYCLE, build_iam_frame(inv, samples_iam.SUPPORT, as_of), as_of))
        wk2 = carry_forward(regs[0], regs[1]).set_index(["record_id", "rule_code"])
        self.assertEqual(wk2.loc[("ROLES-01", "IAM01"), "status"], "RESOLVED")   # owner named
        self.assertEqual(wk2.loc[("SYNC-02", "IAM05"), "status"], "RESOLVED")    # review done
        self.assertEqual(wk2.loc[("SYNC-03", "IAM05"), "status"], "NEW")         # crossed 180 days
        self.assertEqual(wk2.loc[("ROLES-01", "IAM02"), "age_days"], 7)

    def test_reference_collector_counts_users_and_apps(self):
        inv = samples_iam.aggregate_signins(samples_iam.component_register(2),
                                            samples_iam.signin_events(samples_iam.WEEK2), samples_iam.WEEK2)
        mfa = inv.set_index("component_id").loc["MFA-01"]
        self.assertEqual((mfa["active_users_90d"], mfa["active_users_prev_90d"], mfa["dependent_apps"]), (30, 90, 4))


if __name__ == "__main__":
    unittest.main()
