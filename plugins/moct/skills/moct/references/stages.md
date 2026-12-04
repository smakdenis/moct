# Planning a team

Use the helper for a branching plan or competing routes. For a single obvious operation, apply the same decisions directly in the chat. The coordinator chooses the decomposition and verifies the evidence. The helper is an offline scheduler. It creates no agent or API call.

Give each stage a specific operation, the capability it needs, input names, prerequisite stage IDs, a deliverable and an acceptance check. Name the result a worker should preserve. Supply only eligible, permitted models. Remove protected executors before routing. Use the client catalog and account price evidence. Costs below are illustrative whole-stage estimates; use per-stage options when workloads differ. The current model may be more expensive than a feasible worker. Include dispatch overhead in the decision to split.

Run `python3 scripts/stages.py` from the skill folder with JSON on stdin, for example:

```json
{
  "goal": "Publish an accurate stock summary",
  "keep": ["Unknown stock stays null; zero stays numeric."],
  "current": "chat",
  "agents_available": true,
  "sources": {"sample": "Book A: 0. Book B: unknown."},
  "options": [
    {"id": "chat", "capabilities": ["table"], "cost": {"unit": "credits/stage", "amount": 4}},
    {"id": "worker", "capabilities": ["table"], "cost": {"unit": "credits/stage", "amount": 1}}
  ],
  "stages": [
    {"id": "extract", "task": "Extract the two counts.", "needs": [], "inputs": ["sample"],
     "requires": ["table"], "output": "Two JSON rows", "check": "A is 0 and B is null."},
    {"id": "summarize", "task": "Count known and unknown entries.", "needs": ["extract"], "inputs": [],
     "requires": ["table"], "output": "A two-count summary", "check": "Known + unknown equals two."}
  ],
  "accepted": {}
}
```

With a selected Astra or Sol coordinator, provide one stage for an indivisible task or distinct stages for different requirements. Each declared stage goes through the capability and cost comparison, including the single stage. The optional whole-task shortcut applies to other coordinators. Before splitting, estimate total input and output tokens for one direct pass and the whole staged route, including repeated host context, coordinator turns, worker setup, tools, retries and final verification. When both plans fit the same quality requirements, price ceiling and permissions, supply an optional `direct` stage with its own inputs and criteria and `token_estimate` such as `{"direct":4000,"staged":3500}`. Below 20% projected savings the helper prefers that feasible direct pass. At or above 20% it uses the staged plan. On a direct route, verify its whole-task result and finish. If a single model cannot meet the acceptance checks within budget, omit that option. Estimates are planning inputs. Savings are measured from actual comparable runs. With a feasible whole-task candidate and no estimate, use the direct route. Missing estimates are never counted as savings.

Only send the selected stage's `packet` to its executor. On verified completion, add its ID under `accepted`, e.g. `{"extract":{"result":"A=0, B=null","evidence":"Two source rows matched, including the null."}}`, then request the next wave. Supply a short result or an accessible artifact reference. Only the needed predecessor receipts go into a packet. On a correction, set `invalidated` to the affected stage IDs. The planner discards their receipts and those of their dependents for this run. Remove those stale receipts from the plan before recording the new ones. Set `max_parallel` to the available slots and budget (default two, one for manual handoff). Set `parallel_read: true` only for independent side-effect-free reads. Route a writer separately. On identical model prices prefer the current model. `unresolved` distinguishes a missing capability from incomparable or unknown costs. Review the shortlist before making a manual decision. `verify_final` asks the coordinator to check the assembled output.

In DeepSeek Harness, Kimi Code or any plain chat receiving a copied brief, use the current model and manual handoff. Set `agents_available: false`. In text-only environments follow the same sequence on paper: goal and constraints → stage and inputs → output and observed check → next stage. A new chat needs the task, accepted results and relevant source material. Do not assume it can see another chat's files or history.
