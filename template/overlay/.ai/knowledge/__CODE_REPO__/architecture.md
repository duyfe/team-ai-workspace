---
title: {{CODE_REPO}} architecture
component: {{CODE_REPO}}
scope: architecture
summary: Components, build / deploy flow, environments and integrations of {{CODE_REPO}} (template — replace with the real summary).
updated: {{TODAY}}
tags: [architecture, build, deploy, ci]
# environments:                # per environment, values from vocabulary.yaml — "where does prod run" is answered from the index
#   prod:
#     runtime: cloud-run
#     deploy: github-actions
#     access_control: public
#     url: https://…
# secrets:                     # names + locations only, NEVER values
#   - name: <secret-id>
#     location: secret-manager
#     env_var: <ENV_VAR>
# integrations: []             # external systems, e.g. [slack, sendgrid]
verification:
  status: unverified   # only a named person changes this: know.py verify
---
**TL;DR:** <Main components and how they fit together, dev / staging / prod environments, 2–3 sentences>.

# {{PROJECT}} architecture

## Components
| Component | Technology | Runs on | Notes |
|---|---|---|---|
| | | | |

## Build / deploy flow
<!-- A mermaid flowchart works well here -->

## Environments
| Environment | URL | Deployed by | Who may deploy |
|---|---|---|---|
| dev | | | |
| production | | | Needs separate approval |

## Data / external integrations
| System | Used for | Where the secret lives (location only) |
|---|---|---|
| | | |
