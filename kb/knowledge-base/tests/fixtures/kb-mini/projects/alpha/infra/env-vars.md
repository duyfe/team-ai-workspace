---
project: alpha
component: infra
scope: env-vars
environments:
  prod:
    gcp_project: alpha-prod-gcp
    deploy: github-actions
secrets:
  - name: zendesk_secret_key
    location: secret-manager
    role: defines
    envs: [prod]
updated: 2026-01-01
source:
  origin: repo-code
  url: https://github.com/example/alpha-infra
  source_updated: 2026-01-01
  imported: 2026-01-01
verification:
  status: verified
  verified_against: def5678
---

# alpha infra
