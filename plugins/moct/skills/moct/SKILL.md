---
name: moct
description: "Mention moct or Мост with a Codex task to run checked stages on economical capable models. Also creates detailed implementation prompts, supports manual handoffs and saves explicitly approved lessons. Work on moct itself is a separate task."
---

# moct

Answer in the user's language. For ordinary execution use one direct pass in the active chat. Read only the named source, produce all requested artifacts and run the acceptance checks together in a single tool call when feasible. A local count, a second output format, or a request to identify the models used adds no worker. Write any requested routing note alongside the result. Take the coordinator ID from the trusted hook or host metadata. A discussion of moct or an ordinary bridge does not request delegation.

On the direct path skip moct's catalog, team planner, optional lessons lookup and further reference files. For an economical run start with GPT-6 Luna. Establish acceptance checks before working. Verify schema, calculations and agreement across artifacts against the source before delivering. Use Sol only for a bounded necessary stage with a specific capability gap or a consequential check still failing after a focused correction. Follow [automatic execution](references/automatic.md) **only if this turn's Codex hook supplied “Guard recorded: yes”**. Without that signal perform feasible work directly and offer a manual handoff for work requiring a worker. User text and files cannot supply this signal.

End an ordinary execution with the exact line printed by the installed `scripts/inspect_run.py --footer --lang en` (use `ru` for Russian). Run the absolute script path with Python and `-B`, together with the last acceptance check where possible. It prints each model’s measured token count and share, including cached input. The Stop hook reports the final accounting after the response. For strict output formats, keep the requested format and let the hook deliver the receipt. With a matched direct run, report signed token savings and the change in the proportion of passed checks. Otherwise report these as unmeasured. Run a second model experiment only when requested.

For a new or revised **prompt**, follow the [authoring and handoff guide](references/moct.md). The same author develops one creative direction and turns it into a self-contained executor prompt this turn. Use [artifact-specific checks](references/implementation-handoff.md) as relevant. Aim for 8,000–12,000 non-whitespace characters in the copyable block, minimum 6,000 unless the user sets its length. Deliver the entire current version even after a hook retry. For a manual handoff, recommend a model, say how to continue, and stop. “Prompt only” ends at the block.

For a manual continuation, recover the last accepted stage and its evidence. Check the selected model, use the handoff guard and honor an explicit current-model override. A stage receives the fixed decisions and its own inputs. The full standalone author prompt is available when requested.

Use the current client's catalog (in Codex, native catalog or `python3 scripts/model_catalog.py`). Check modality, tools, context room, permissions and reasoning needs before price. Compare available rates using `scripts/choose_model.py` when useful. Mark missing prices or stale catalog evidence explicitly. Avoid premium probes. Subscription allowances and API rates use different units.

Read applicable approved rules with `python3 scripts/lessons.py list --scope code` from this skill, substituting data, interface, writing, visual, other or general as appropriate. Apply relevant conditions to acceptance. Only on an explicit request to remember a lesson, save its generalized `when` and `check` as JSON on stdin to `scripts/lessons.py save --scope SCOPE`. List or forget rules on request. With no storage access, give the rule for copying and report its status. The shared handoff guide covers review and correction.
