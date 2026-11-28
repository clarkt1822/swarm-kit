---
description: Architect plans a feature into a design doc and work orders
argument-hint: <feature request>
---

Use the architect subagent to plan this feature. Set the task description to "Plan: <short feature name>".

Feature request: $ARGUMENTS

When it finishes, show me the design doc path and the list of work orders it issued, and ask whether to run them with /swarm.
