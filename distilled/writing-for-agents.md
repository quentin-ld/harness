---
name: writing-for-agents
description: >-
  TODO(describe in one line what this skill does, in house voice).
source: >-
  distilled from mattpocock/skills/writing-for-agents (https://raw.githubusercontent.com/mattpocock/skills/main/skills/productivity/writing-for-agents/SKILL.md)
  sha256 551adca942227b44192edba88acd4e8db911f0121ce58ad16944ccf6a896a74a
  fetched 2026-09-25T17:00:11Z
---

# Writing For Agents

TODO(state the trigger: when must an agent load this skill).

## House rules this must respect

- WordPress Coding Standards, text domain `{{PROJECT_TEXT_DOMAIN}}`.
- The backend is DDEV first, LocalWP as fallback. Never assume the host has
  PHP or Node.
- `@wordpress/scripts` is the front-end toolchain. No bespoke build files.
- Output prose is US English, WordPress Documentation Style Guide.

## What survives from upstream

TODO(list the upstream advice kept, and why it is still true here).

## What is dropped, and why

TODO(list what was removed. A distillation that keeps everything is a copy).

## What upstream was missing

TODO(list the gaps that had to be written from scratch).

## Procedure

TODO(the actual steps, in the house format).

## Verification

TODO(how an agent proves it followed this skill correctly).


---

## Quarantine report

- bytes: 10886
- findings: 0 (0 blocking)
- clean under the deterministic rules (this is not a guarantee)
