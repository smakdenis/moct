# moct

In 2.3.1 Astra handles one bounded implementation with an existing acceptance check directly by default. For separable work it considers worker startup and review before assigning a stage. The final receipt counts the supervisor and workers after the response.

**Write a detailed brief once. Give each executor the decisions, inputs and checks its stage needs.**

moct 2.3 lets a capable supervisor assign work to economical executors in Codex, DeepSeek Harness and Kimi Code. A short job stays with one model. For complex work, a coordinator can divide the task at a change of capability or a useful checkpoint, select an affordable capable executor, and verify its output before the next stage. Codex can dispatch native agents where the client permits it. Harness and Kimi use manual handoffs.

## Install on Mac or Windows

1. [Download the ZIP](https://github.com/smakdenis/moct/archive/refs/heads/main.zip) and extract the whole folder. On Windows choose **Extract All**.
2. Open **START-HERE.html** from the extracted folder. Click **Open moct in Codex**, check the version and choose **Install**. The page uses the [Codex local plugin link](https://learn.chatgpt.com/docs/app/commands) and opens the plugin card in your desktop app. Keep the extracted folder for this local source.
3. Review the three moct hooks when Codex prompts you. They need Python 3.9 or newer (the Windows launcher is `py -3`). Open a new chat and write **moct, prepare a stock summary from this file**. To get just the brief, ask **moct, write a prompt for the stock report**.

To keep GitHub as your update source, or install into **DeepSeek Harness** or **Kimi Code**, double-click **install.command** on macOS or **Install-Windows.cmd** on Windows. The installer asks which client you use. For GitHub installs it finds the Codex CLI and Git, refreshes the source and checks the installed version. An old single-plugin home catalog can be backed up with your consent. If you have only the desktop app, the local folder option opens the install card. Download and open a fresh ZIP for future local-folder updates.

## How the team works

Start a Codex chat on **Astra** when you want a supervisor. Astra defines the goal and checks, assigns routine stages to Luna and demanding implementation to Sol, and handles consequential decisions and unresolved repairs itself. It chooses the executor before implementation and reviews the result. Combine adjacent tasks for the same executor and send only the relevant inputs to reduce repeated context and coordination. The selected chat remains on Astra and consumes its allowance for each supervisor response.

For a short task, staying in the selected model can cost less than preparing a separate worker. If you start a chat on Luna, bounded work still stays there with the existing Sol fallback. Neither route guarantees lower usage. Compare completed runs on the same task and checks.

Automatic delegation requires a positive guard signal from the current turn. Run `python3 tools/check_hooks.py` from your workspace using the script from the extracted package (on Windows use `py -3`). It reads the effective Codex state. If a handler is modified, review the current package in `/hooks` and check again. To audit actual workers, keep a non-ephemeral Codex session and inspect host child threads and their model metadata. Use `python3 tools/inspect_run.py THREAD_ID` on a saved local Codex CLI run to read the coordinator and linked workers, actual model IDs, completion events and recorded tokens. The diagnostic uses the local Codex state schema and exits with an error on missing evidence.


Codex reports input plus output tokens for every participating model, including cached input. The last line of an ordinary answer is a measured snapshot. After the answer is generated, the Stop hook posts the whole-turn counts and percentages as a separate Codex notice and saves the measured result to the local receipt linked from the answer. Savings are computed only after the final response tokens are available. A strict JSON or prompt-only response keeps its format. The local inspector can reproduce a completed turn with `python3 -B tools/inspect_run.py THREAD_ID --footer`. A host with missing usage records reports that accounting is unavailable.

A paired comparison uses the same task, conditions and named acceptance checks. It reports the token difference in both tokens and percent, and the change in the pass rate in percentage points. An ordinary run never pays for a duplicate baseline automatically. For a requested experiment, an evaluator can put `.moct-comparison.json` in the task directory with `baseline` and `candidate` objects, each containing `thread_id`, `turn_id`, identical `task` and `conditions` strings and a `checks` map of named booleans. The receipt reads actual counts from both Codex sessions and checks that the candidate IDs match the current turn. Without a matching pair it reports savings and quality change as unmeasured. For a matched cash-drawer experiment and the costs of separate Sol and Astra trials, see the [2.2.1 verification report](VERIFICATION.md#moct-221-verification).


A coordinator fixes the goal and binding decisions once. Only a stage with an independent deliverable gets a worker. For a scanned stock report, a vision model might extract the rows. A local calculation can check totals without calling another model. A writing model needs the verified counts and labels to draft the summary. All stages must preserve the difference between zero and an unknown count.

Workers receive short packets. The coordinator advances after inspecting the output, reuses accepted results, and sends a failed check back with the smallest necessary repair. Independent reads may run together. Dependent stages and edits to shared files run in order. The [stage planner](plugins/moct/skills/moct/references/stages.md) supports fresh model catalogs and a manual route when the client cannot delegate.

**The 20–30% token reduction is a target.** Compare all input and output tokens for the same task and acceptance checks, including coordination, tool turns, failed attempts and verification. When a direct pass fits the same budget and quality bar, the planner can prefer it over a split projected to save under 20%. Lower model prices can reduce cost even when token usage rises. [Measured example and comparison instructions](VERIFICATION.md)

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

A bare model pattern in `confirm-models.txt` always requires confirmation. Use `supervisor gpt-*-astra` to permit your selected Astra coordinator and prompt author while requiring confirmation for new Astra workers. An existing bare matching pattern still takes precedence. The optional `after-sol gpt-*-astra` rule permits one verified Sol-to-Astra worker fallback in economical chats. These preferences can coexist.

An Astra supervisor can assign an implementation stage directly to Sol and a routine stage to Luna. It keeps difficult judgments and final review in the selected chat. When a stage fails its check, it can reuse the executor with a focused correction, move that stage from Luna to Sol, or handle the unresolved work itself. Subsequent routine stages return to an economical executor. On a chat started on Luna, the original same-check Sol-to-Astra fallback remains available. Total token use includes the supervisor, every executor, repeated inputs, verification and retries.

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

Natural-language requests such as “Create a prompt for …” can also activate the skill. The click-to-install workflows above cover macOS and Windows.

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
