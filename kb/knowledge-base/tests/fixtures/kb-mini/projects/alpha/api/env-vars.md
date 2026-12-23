---
project: alpha
component: api
scope: env-vars
environments:
  prod:
    runtime: cloud-run
    gcp_project: alpha-prod-gcp
    access_control: public
    deploy: github-actions
    url: https://contact-api-123.asia-northeast1.run.app
integrations: [zendesk, web]
secrets:
  - name: zendesk_secret_key
    location: secret-manager
    env_var: ZENDESK_TOKEN
    envs: [prod]
  - name: GCP_CRED
    location: github-actions
updated: 2026-01-01
source:
  origin: confluence
  url: https://wiki.example/pages/1
  source_updated: 2025-12-01
  imported: 2026-01-01
verification:
  status: unverified
---

# alpha api env
