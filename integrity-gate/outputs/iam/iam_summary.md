# IAM lifecycle run (synthetic data, week of 2026-11-27)

- Components checked: 10; without findings: 5
- Open findings: 8 (new this week: 1; high severity: 2)
- Resolved since last run: 2

## Recommended dispositions (the team decides)

| Component | Product | Disposition | Why | Apps to move first |
|---|---|---|---|---|
| ROLES-01 | Active Roles 8.1.5 | IMPROVE | Upgrade to 8.2.0 (vendor support ended 2025-07-01) | 0 |
| SYNC-02 | Entra Connect Sync 2.5.190.0 | IMPROVE | Upgrade to 2.6.84.0 before 2027-04-07 | 0 |
| SYNC-03 | Entra Connect Sync 2.6.92.0 | IMPROVE | Repeat the lifecycle review | 0 |
| MFA-02 | RSA Authentication Manager 8.8.0 | MAINTAIN | Owned, in use, supported and reviewed | 0 |
| ROLES-02 | Active Roles 8.6.0 | MAINTAIN | Owned, in use, supported and reviewed | 0 |
| ROLES-03 | Active Roles 8.5.0 | MAINTAIN | Owned, in use, supported and reviewed | 0 |
| SYNC-01 | Entra Connect Sync 2.6.92.0 | MAINTAIN | Owned, in use, supported and reviewed | 0 |
| LDAP-01 | Legacy LDAP proxy 3.1.0 | PHASE_OUT | No sign-ins in 90 days | 0 |
| MFA-01 | RSA Authentication Manager 8.7.2 | PHASE_OUT | Alternative in place and use fell from 90 to 30 users | 4 |
| PAG-01 | Privileged access gateway 5.2.1 | TRANSFER | Main stewardship sits with Privileged Access, not IDP | 0 |
