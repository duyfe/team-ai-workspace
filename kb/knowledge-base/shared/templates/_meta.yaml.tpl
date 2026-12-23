# Project metadata — copy to projects/<project-slug>/_meta.yaml and fill in.
# `project` MUST match the folder name (slug).
# `my_role` is descriptive context only — it does NOT gate ADR write access.

project: <project-slug> # e.g. acme
client_dept: '<client department>' # client department managing the project
pj_code: 'PJ-XXXXXXX-XXX' # if available (from Confluence)
repos:
  <component>: # component name maps 1:1 to a code repo: frontend, api, infra...
    repo_url: https://github.com/<org>/<repo> # KEY used by agents to map repo -> KB
    primary_devs: [dev-a, dev-b] # who codes here daily (context, not a barrier)
    my_role: tech-lead # owner | tech-lead | advisor (see shared/vocabulary.yaml)
urls: # extracted from management docs (Confluence...)
  prod: https://...
  dev: https://...
  admin_prod: https://...
  admin_dev: https://...
