---
project: beta
component: site
scope: architecture
environments:
  prod:
    runtime: cloud-run
    gcp_project: beta-prod-gcp
    access_control: public
    deploy: github-actions
    url: https://beta.example/
integrations: [contentful, web]
tags: [nuxt]
updated: 2026-01-01
source:
  origin: repo-code
  url: https://github.com/example/beta-site
  source_updated: 2026-01-01
  imported: 2026-01-01
verification:
  status: verified
  verified_against: 0123abc
---

# beta site
