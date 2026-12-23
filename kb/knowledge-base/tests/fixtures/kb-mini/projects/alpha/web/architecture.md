---
project: alpha
component: web
scope: architecture
environments:
  dev:
    runtime: cloud-run
    gcp_project: alpha-dev-gcp
    access_control: public
    deploy: github-actions
    url: https://dev.alpha.example/
  prod:
    runtime: cloud-run
    gcp_project: alpha-prod-gcp
    access_control: public
    deploy: github-actions
    url: https://alpha.example/
integrations: [contentful, api]
tags: [nextjs]
updated: 2026-01-01
source:
  origin: repo-code
  url: https://github.com/example/alpha-web
  source_updated: 2026-01-01
  imported: 2026-01-01
verification:
  status: verified
  verified_against: abc1234
---

# alpha web
