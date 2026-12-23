---
project: <project-slug>
component: <component> # must match the component folder name
scope: <scope> # what this file covers: cicd, env-vars, architecture, conventions...
environments: # nested map per env — enables queries like environments.prod.runtime == "cloud-run"
  dev:
    runtime: cloud-run # see shared/vocabulary.yaml
    gcp_project: <gcp-project-id>
    access_control: ip-filter
    deploy: github-actions
    url: https://dev...
  prod:
    runtime: cloud-run
    gcp_project: <gcp-project-id>
    access_control: public
    deploy: github-actions
integrations: [] # e.g. [contentful, zendesk]
secrets: # names + locations ONLY, never values. Feeds the graph layer (USES_SECRET / STORED_IN / RESOLVES_TO). Delete if the component has none.
  - name: <secret-id> # id in the store, e.g. helpdesk_secret_key or GCP_CREDENTIAL_PROD
    location: secret-manager # see shared/vocabulary.yaml [secret_location]
    env_var: <ENV_VAR_NAME> # optional: env var the code reads it through
    envs: [dev, prod] # optional: default = every key under environments
    # role: uses # uses (default) | defines — IaC repos that only create the secret shell use `defines`
tags: [] # free-form tags, e.g. [nextjs, contact-form]
updated: YYYY-MM-DD
# --- The two blocks below are REQUIRED for files created from imported docs.
# --- For docs excavated from repo code: origin: repo-code, status: verified + verified_against.
# --- Delete both blocks only for hand-written notes with no external source.
source:
  origin: confluence # confluence | gslides | gsheets | gdocs | excel | repo-code
  url: <link to original document>
  source_updated: YYYY-MM-DD # last-updated date of the ORIGINAL document
  imported: YYYY-MM-DD
verification:
  status: unverified # unverified | verified | partially-verified | stale
  verified_against: null # repo commit hash at verification time
  notes: null # differences found during verification
---

# <Title>

<!-- Keep it distilled. Large tabular data goes to a sibling .csv file; this doc only
     holds the overview + decoding of conventions (cell colors, column symbols...). -->
