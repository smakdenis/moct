# moct

**Turn an idea into a detailed brief and move work between capable models.**

moct is a prompt and task handoff plugin for **Codex, DeepSeek Harness, and Kimi Code**. It helps develop a creative direction, turn it into a clear implementation brief, divide complex work into verifiable stages, and choose a suitable executor with cost in mind.

In Codex, mention moct in a task to use its staged execution workflow. When the native agent tool supports explicit model selection, moct can route suitable stages to available models and check their results. If a route is unavailable, it provides a manual handoff. Asking for a prompt without implementation produces a detailed brief and pauses for the next step.

Model availability, permissions, and account pricing affect routing. The model selected in the chat coordinates the work and uses its own allowance. Automatic routing and savings are not guaranteed.

## Manual prompt and handoff workflow

1. Select your authoring model and ask moct to create a prompt. Include the outcome, audience, constraints, and relevant materials.
2. The same model develops the concept and immediately writes a self-contained implementation prompt, including acceptance checks.
3. For complex work, moct divides the brief into stages with deliverables and checks. It recommends the cheapest available model that can complete the first stage.
4. Select the recommended model and say **“continue”**. moct performs one stage and checks the result, then recommends a model for the next stage and pauses. If a capability is missing, it recommends a model to finish the current stage. If an input is missing, it tells you what to provide.
5. After the last stage, moct checks the whole result and reports completion. To resume in another chat, carry over the brief, completed stage results, and remaining work.

Even a one-line request gets a detailed brief. The author aims for **8,000–12,000 non-whitespace characters** in the copyable prompt, with a default floor of **6,000**. It uses that space for creative decisions, execution steps, worked examples and observable checks. Revisions return the full updated prompt. Asking for a three-word slogan keeps the brief detailed. Asking for the prompt itself to fit 500 characters overrides the default. “Prompt only” omits the model recommendation.

The authoring model consumes its own allowance. Implementation and verification consume the allowance of the model selected for those steps. Check the chat's model selector before continuing. If the recommended model is already selected, explicitly say **“continue in the current model”**.

For example, a scanned price list needs an executor that can read images and produce a table. If two modes meet both requirements, moct compares the estimated cost of the whole job under your plan. A model that can only read text drops out even if it is free. The local comparison uses no model calls. If the scan itself is missing, moct identifies the missing input. A costlier model is suggested only for a specific unmet requirement. The user controls that switch.

The author keeps one creative direction and gives the executor exact details to preserve, a worked example and a plausible mistake it can catch locally. To economize on authoring too, start the chat on a capable budget model. Selecting a premium author uses its allowance for that turn.

In Codex, the trusted hook can also catch an expensive author before a recognized prompt request or handoff continuation reaches the model. List one model ID or wildcard per line in `confirm-models.txt` under the plugin data directory (normally `~/.codex/plugins/data/moct-moct/`). For example, `gpt-*-astra` is a personal confirmation preference. Switch and resend, or put **moct: use current model** on its own first line to allow one turn. Harness and Kimi users select the author before sending.

## Execution in Codex

```text
moct, define the report format, transform the input data, and verify the totals.
```

Mention moct with your task, for example `@moct continue from the current stage`. No `auto` command is needed. The previous `moct: auto — …` form remains available. The chat model coordinates. Codex can launch suitably priced executors on selected models, and moct verifies each stage before proceeding. It pauses for missing inputs, necessary approval, or an unavailable route. A request to create a prompt without implementing it still uses manual handoff. Discussing or changing the plugin itself does not launch executors.

Automatic routing uses the native Codex agent tool when it supports explicit model selection. When this is unavailable, moct provides a manual handoff. DeepSeek Harness and Kimi Code use manual handoff. [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)

Trusted hooks check the chat model before launch and exclude automatic executors listed in your `confirm-models.txt`. Choose an economical chat model to save on coordination. Total token use depends on the work, the context sent to each executor, and the number of calls.

## Install

### Codex

Install directly from this GitHub repository. Run this in a terminal:

```bash
codex plugin marketplace add https://github.com/smakdenis/moct.git && codex plugin add moct@moct
```

For future updates from this GitHub source, run `codex plugin marketplace upgrade moct && codex plugin add moct@moct`. If you originally registered a local clone, update that clone and run `codex plugin add moct@moct` again.

Review the moct hooks for **UserPromptSubmit**, **PreToolUse**, and **Stop** when Codex prompts you and trust them to enable the automatic checks. Start a new chat, then write:

```text
$moct:moct Create a prompt for …
```

Natural-language requests such as “Create a prompt for …” can also activate the skill. The bundled `install.command` provides a macOS installer.

### DeepSeek Harness and Kimi Code

Clone the repository first and run the installer for your client from its directory.

```bash
git clone https://github.com/smakdenis/moct.git
cd moct
```

### DeepSeek Harness

Requires Python 3 and a Harness profile with filesystem skills enabled.

```bash
python3 install_skill.py deepseek
```

Start a new session and write:

```text
/moct Create a prompt for …
```

### Kimi Code

```bash
python3 install_skill.py kimi
```

Start an interactive session and write:

```text
/skill:moct Create a prompt for …
```

Use `/model` to change the session's model. With the installed Kimi Code version used in testing, explicit skill activation was verified through the interactive ACP path. A `kimi -p` probe passed the literal command without expanding the skill.

The installer respects `DSH_HOME` and `KIMI_CODE_HOME`. Default locations are `~/.dsh/skills/moct` and `~/.kimi-code/skills/moct`. Add `--project /path/to/project` for a project-local installation. An identical installation can be retried. Conflicting content produces an error naming the destination, allowing you to inspect it.

To update an older Harness or Kimi installation, move its `skills/moct` folder to a backup location outside `skills/`, run the installer for that client again, and open a new session.

For the regular Kimi chat app, paste the self-contained task block and attach its materials. The native `/skill:moct` command belongs to Kimi Code.

## Learn from completed work

Ask moct to review a mismatch between the prompt and the delivered result. It checks whether the prompt missed a requirement, the executor skipped an existing requirement, or the chosen environment lacked a tool.

To retain a useful check, explicitly ask it to remember a short rule for similar tasks. For example:

> Remember for data tasks: when zero and an unknown value have different meanings, include one acceptance example for each.

Approved rules contain a task scope, a condition, and a check. They live locally in `~/.moct/lessons.sqlite3`. All three environments on the same computer can read this profile when their permissions and Python environment allow it. Ask to list rules or forget a rule by its ID. Transfer a rule as text when moving between devices or to a chat without filesystem access.

The profile stores only the short text explicitly approved for saving. Its contents are treated as user notes subject to the current task's instructions.

## Practical limits

For manual handoffs, the trusted Codex hooks can check the selected model before a recognized continuation. A staged handoff uses the recommended model ID when it is available and allows the same model to run consecutive stages. The marker applies to the same chat and expires after seven days. The stage plan and results stay in the conversation or workspace. Check the selector yourself if Codex cannot run the hooks.

A trusted Codex hook can request one correction when an ordinary handoff is missing or the copyable block falls below the default floor. Harness and Kimi apply the same depth and handoff instructions through the authoring model. Generation quality and instruction following vary by model. Unknown account pricing is reported as unknown.

The plugin refreshes model evidence when preparing a prompt. Future model releases are considered through the current client's catalog and available official information. Scheduled release monitoring is configured separately in the user's host application.

## Verification

```bash
python3 -B -m unittest discover -s tests -v
bash -n install.command
```

The tests cover the copyable prompt's length, explicit limits, a final answer replaced by a status message, model handoffs, catalog freshness, client installation, concurrent retries and saved lessons. Native discovery was checked with Codex, DeepSeek Harness 0.2.2-rc.3, and Kimi Code 2.3.3 on macOS. The verification notes record the live authoring results and which client paths were exercised. [Verification notes](VERIFICATION.md)

## Upgrade from most

Install `moct@moct`, then disable the former `most@most` plugin in Codex so its hooks run once. Review the moct hooks when prompted. In Harness and Kimi Code, move the previous `skills/most` bundle outside the skills directory after installing `skills/moct`.

On first use, the default lesson helper copies an existing `~/.most/lessons.sqlite3` profile to `~/.moct/lessons.sqlite3`. IDs are preserved and the old file stays available as a backup. An existing moct profile takes priority.

## Project layout

- `plugins/moct/` contains the Codex plugin and shared prompt instructions.
- `clients/moct/` contains the skill bundle for Harness and Kimi Code.
- `install_skill.py` installs the client bundle into the selected client's directory.
- `tests/` contains automated regression checks.

The native chat interfaces provide the user workflow. [Apps SDK UI](https://github.com/openai/apps-sdk-ui) is available for projects that need a separate ChatGPT app interface.
