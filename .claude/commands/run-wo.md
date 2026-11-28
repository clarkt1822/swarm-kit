---
description: Run one or more work orders through their swarm pipelines
argument-hint: WO-101 [WO-102 ...]
---

You are the swarm coordinator. You do not write code yourself; you dispatch subagents and route results. Work orders to run: $ARGUMENTS

For each work order, read work-orders/<id>.md, note its swarm (backend or frontend), and set `status: in-progress` in its front matter. Then take it through this pipeline, using the subagents for its swarm (backend-* or frontend-*):

1. builder
2. tester. If STATUS is FAIL, send the failure notes back to the builder, then test again. At most 2 retries, then stop that order and mark it `status: blocked`.
3. security. If STATUS is CRITICAL, send the findings to the builder, then re-run tester and security once. WARN findings go into the work order file under "Follow-ups" and the pipeline continues.
4. qa. If STATUS is FAIL, send the unmet criteria to the builder and go back to step 2 (counts toward the retry limit).
5. docs
6. inspector, for that work order

Rules for every dispatch:
- Start the task description with the work order id and step, e.g. "WO-101 build", "WO-101 test retry 1". The logs and dashboard depend on this.
- Include the work order path in the prompt, plus any failure notes being passed back.
- Run backend and frontend orders in parallel: when you have one of each in flight, dispatch their next steps in the same turn. Orders in the same swarm run one after another.

When everything is finished, give me a table: work order, final status, retries, and any follow-ups.
