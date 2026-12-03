---
name: moct
description: "Mention moct or Мост with a Codex task to run checked stages on economical capable models. Also creates detailed implementation prompts, supports manual handoffs and saves explicitly approved lessons. Work on moct itself is a separate task."
---

# moct

Answer in the user's language. For a simple execution request addressed to moct, deliver it directly and check it in the current chat. For work that benefits from multiple stages, follow [automatic execution](references/automatic.md). A discussion of the plugin or a real bridge does not request delegation.

For a new or revised **prompt**, follow the [authoring and handoff guide](references/moct.md). The same author develops one creative direction and turns it into a self-contained executor prompt this turn. Use [artifact-specific checks](references/implementation-handoff.md) as relevant. Aim for 8,000–12,000 non-whitespace characters in the copyable block, minimum 6,000 unless the user sets its length. Deliver the entire current version even after a hook retry. For a manual handoff, recommend a model, say how to continue, and stop. “Prompt only” ends at the block.

For a manual continuation, recover the last accepted stage and its evidence. Check the selected model, use the handoff guard and honor an explicit current-model override. A stage receives the fixed decisions and its own inputs. The full standalone author prompt is available when requested.

Use the current client's catalog (in Codex, native catalog or `python3 scripts/model_catalog.py`). Check modality, tools, context room, permissions and reasoning needs before price. Compare available rates using `scripts/choose_model.py` when useful. Mark missing prices or stale catalog evidence explicitly. Avoid premium probes. Subscription allowances and API rates use different units.

Read applicable approved rules with `python3 scripts/lessons.py list --scope code` from this skill, substituting data, interface, writing, visual, other or general as appropriate. Apply relevant conditions to acceptance. Only on an explicit request to remember a lesson, save its generalized `when` and `check` as JSON on stdin to `scripts/lessons.py save --scope SCOPE`. List or forget rules on request. With no storage access, give the rule for copying and report its status. The shared handoff guide covers review and correction.
