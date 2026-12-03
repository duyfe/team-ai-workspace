---
title: CONTRACT — [[ID]] [[TITLE]]
tags: [contract, api, [[ID]]]
updated: [[DATE]]
---
**TL;DR:** <what FE, BE and QA agree on: endpoints / data / UI states>. Small change without an interface → replace everything below with `N/A — <reason>`.

# CONTRACT — [[ID]] [[TITLE]]

> The agreement FE, BE and QA build and test against. Changing it after Plan is approved = change control (`lifecycle.md` §5).

## 1. Interfaces (API / events / functions)
| Name | Method / type | Request | Response | Errors | AC |
|---|---|---|---|---|---|
| <`POST /api/...`> | | | | | AC-1 |

## 2. Data
<Entities, fields, validation, migrations — or "no data change">

## 3. UI states
| Screen / component | States (empty / loading / error / success) | AC |
|---|---|---|
| <…> | | |

## 4. Test data & environments
<Accounts, fixtures, which environment QA uses — never real secrets>
