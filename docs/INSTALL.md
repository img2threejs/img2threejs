# Install img2threejs

The default installation selects the base skill and four routed plugins: character, cs2,
interior and pixi2d (source `plugin-pixi2d`). Jev is explicitly opt-in. Users may select a subset;
an unselected capability is unavailable by choice, never a reason to silently use generic.
Bundled installation/repair is an integration release interface; the core preflight below does
not install anything, and older published CLIs may still install only the base skill.

You need **Node.js ≥ 18**, **Git**, and **Python ≥ 3.10**, plus one of: Claude Code, Codex,
OpenCode, Hermes. Other agents: [§7](#7-other-coding-agents). The CLI supports macOS and Linux;
Windows is not supported yet (directory symlinks need Developer Mode, and the skill expects
`python3`).

## Paste this to your agent

If you would rather let your coding agent do it, paste:

```text
Install the img2threejs skill for me, following
https://github.com/img2threejs/img2threejs/blob/main/docs/INSTALL.md
1. Run `npx --yes img2threejs@latest install`. On any non-zero exit, show me the output and stop.
   Exit 2 means an existing skill is in the way: show me the path. After exit 0, run
   `npx --yes img2threejs@latest doctor`.
   Always use the npx form, never a bare `img2threejs` command.
2. For Hermes, once `doctor` shows `managed` for it, the default profile (`~/.hermes`) needs nothing
   more. If I name an existing Hermes profile, link it as in §1 with that exact ID. Never guess or
   create a profile.
3. Require the selected plugins and runtime preflight in §3 (default four, Jev opt-in); a base-skill link alone is not a complete install.
4. Re-running any step is safe. Do not edit dotfiles by hand.
5. Tell me which agents were linked and that I must restart them.
```

## 1. Install the skill

```bash
npx --yes img2threejs@latest install &&   # links the skill into every agent it finds
npx --yes img2threejs@latest doctor       # one line per agent: "managed" means installed
```

Expected output of `install` (one `✓` line per agent found):

```text
→ install skill img2threejs/img2threejs @ v2.0.0 into: hermes, claude
✓ hermes: ~/.hermes/skills/img2threejs → ~/.img2threejs/releases/<sha>/img2threejs (2.0.0, <sha>)
✓ claude: ~/.claude/skills/img2threejs → ~/.img2threejs/releases/<sha>/img2threejs (2.0.0, <sha>)
```

An agent is found when its folder exists: `~/.claude`, `~/.codex`, `~/.config/opencode`
(or `$XDG_CONFIG_HOME/opencode`), `~/.hermes`. Install into one only with `--host claude`
(or `codex`, `opencode`, `hermes`). Preview without changing anything with `--dry-run`.

If `install` exits non-zero, for instance when it cannot resolve the latest release, `doctor` does
not run. Stop there, do not assume `managed`, and add no profile link. The
[pinned release steps](#install-a-pinned-release) show the explicit pinned install.

**Hermes profiles.** The built-in default profile is `~/.hermes` itself. Once `doctor` shows
`managed` for `hermes`, it already uses the shared `~/.hermes/skills/img2threejs`. Add nothing and
restart Hermes. Do not create a `default` profile or link into `profiles/default`.

An existing named profile has its own `skills/` folder, so link the shared skill into it before the
restart. Use the profile's real ID, which is its folder name under `~/.hermes/profiles/` (lowercase
letters, digits, `_` and `-`). Replace the placeholder and run this once per profile:

```bash
(
  link="$HOME/.hermes/profiles/REPLACE-WITH-PROFILE-ID/skills/img2threejs"
  src="$HOME/.hermes/skills/img2threejs"
  if [ ! -d "${link%/*}" ] || [ ! -d "$src" ]; then
    echo "Nothing linked: no skills folder for that profile, or $src is missing" >&2; exit 1
  elif [ "$(readlink "$link")" = "$src" ]; then
    echo "Already linked"
  elif [ -e "$link" ] || [ -L "$link" ]; then
    echo "Not replaced: $link already exists" >&2; exit 1
  else
    ln -s "$src" "$link"
  fi
)
```

The parentheses keep a failed run from closing your own shell. The block creates no profile or
folder, never replaces another file or link, and is safe to repeat. A bare `ln -s` run twice would
put a stray link *inside* the skill checkout. `doctor` checks only the shared link, so it never lists
a profile link. Without the link a named profile reports "Unknown skill". The paths assume the
standard `~/.hermes` layout.

### Install a pinned release

The latest release may predate the one-photo procedural path, so pin a tag or commit that contains it. To pin an unreleased feature, check that the commit includes it. Replace the placeholder on the first line, and replace `codex` with your agent (`claude`, `codex`, `opencode` or `hermes`) in the install command.

```sh
REF="REPLACE-WITH-A-TAG-OR-40-CHARACTER-SHA" &&
npx --yes img2threejs@latest doctor &&
npx --yes img2threejs@latest install --host codex --ref "$REF" &&
npx --yes img2threejs@latest doctor
```

- `@latest` only picks which installer runs. Without `--ref`, install and update follow GitHub's latest release, which must be a plain `vX.Y.Z` tag.
- `--ref` takes a release or prerelease tag (`vX.Y.Z` or `vX.Y.Z-beta.N`) or a full 40-character lowercase commit SHA. Branches and short SHAs are refused.
- Without `--host`, install and update change every detected agent.
- `doctor` only reads. Run it before and after, since `install --ref` can move an agent to an older version. `update --ref` refuses a lower skill version but accepts an older commit at the same version.

Stop if installation fails. Check that `doctor` shows `managed` for the agent you selected.

For Hermes, the default profile already uses the shared link once `doctor` shows `managed`, so it needs nothing more. An existing named profile also needs [the extra link from the Hermes step](#1-install-the-skill), made with its actual ID before you restart. `doctor` checks only the shared location, so it does not report that link. The linked command already double-quotes its `$HOME/` paths.

Then restart your agent. The rest of this guide covers plugins, troubleshooting and the [update procedure](#4-update-an-existing-install).

## 2. Restart your agent and try it

Restart the agent (or start a new session) so it loads the skill. Then, with an image in your
project:

| Agent | Type |
|---|---|
| Claude Code | `/img2threejs Rebuild the object in ./reference.png as a procedural Three.js model.` |
| Codex, OpenCode, Hermes | `Use the img2threejs skill to rebuild the object in ./reference.png as a procedural Three.js model.` |

A base-skill link is not the default complete installation. Complete §3 before routing.

### Run the first steps yourself

The [one-prompt start](../README.md#try-it-with-one-photo) is enough for most readers. A standalone, explicit generic run can work without plugins, while the full installation and any plugin domain you request remain separate, as [§3](#3-required-plugins-and-runtime-preflight) describes.

The example uses Claude Code's installed path. For a ZIP or checkout, replace the value of `SKILL` below with the full path to the folder containing `SKILL.md`.

These commands and stop conditions are for the manual clean-setup example only. For agent-driven
standalone `procedural-generic`, follow the [skill preflight](../SKILL.md#profile-preflight-once-per-run-before-forgenextpy):
report unrelated blocked plugin rows, including damage or ambiguity, without blocking `init` or `next`
or proving absence. A blocked requested domain or any other error must still stop; never substitute
generic for a requested domain.

To run the manual example, set three full paths:

```sh
export SKILL="$HOME/.claude/skills/img2threejs"       # your pinned img2threejs checkout
export REFERENCE_IMAGE="$HOME/Pictures/red block.png" # the photo
export RUN_DIR="$HOME/red block run"                  # a new folder outside the checkout
```

Check optional plugin readiness, which is separate from this run, and note its exit code:

```sh
python3 -B "$SKILL/forge/preflight.py"
```

Exit 0 covers only the plugin domains you selected. With none selected it prints the same rows even over a corrupt unused registry, so it never means a healthy installation or permission for an unselected domain, and an empty selection alone is not an error. Even on 0, stop and report known or signaled damage, a partial or ambiguous setup or any other error. Otherwise carry on, because a new, explicit standalone `procedural-generic` request works with an empty selection.

Exit 1 lists `blocked` rows on a clean setup without plugins, but a damaged setup can print the same
rows. Exit 1 alone does not stop this manual clean-setup example: continue without repair only if
the rows concern unrelated plugins and this read-only check exits 0 because neither `$IMG2_HOME`
(default `~/.img2`) nor `$IMG2_HARNESS_DIR` (default `$IMG2_HOME/harness`) exists:

```sh
python3 - <<'PY'
import os, pathlib
home = pathlib.Path(os.environ.get("IMG2_HOME") or pathlib.Path.home() / ".img2")
for path in (home, pathlib.Path(os.environ.get("IMG2_HARNESS_DIR") or home / "harness")):
    if not path.is_absolute():
        raise SystemExit(path)
    try:
        os.lstat(path)
    except FileNotFoundError:
        if path.parent != home:
            path.parent.resolve(strict=True)
    else:
        raise SystemExit(f"{path} exists")
PY
```

Anything else stops this manual example until you report it. That includes invalid selectors, an
existing damaged, partial, ambiguous or unreadable setup, a dangling link, a relative path and any
other error. Do not repair, install or authorize anything to get past it. The static character
profile `procedural-character` is built-in and needs no plugin. A plugin domain such as
`procedural-animated-character` or `--profile procedural-cs2` is refused until its plugin is installed.
Do not swap in generic.

Start the run:

```sh
ls "$SKILL/forge/state.py" "$REFERENCE_IMAGE" &&
mkdir "$RUN_DIR" &&
cd "$RUN_DIR" &&
python3 -B "$SKILL/forge/state.py" init --state .img2threejs/state.json --reference "$REFERENCE_IMAGE" \
  --profile procedural-generic --spec object-sculpt-spec.json &&
python3 -B "$SKILL/forge/next.py" --state .img2threejs/state.json
```

It writes only `.img2threejs/state.json` in the new folder, and `next.py` exits 0 at `step=image-analysis`, which is a normal handoff and not a stop. You or your model must look at the photo before anything is analysed. Do not mark a step you have not done. The `forge/` and `grimoire/` paths it prints are inside `$SKILL`.

Later, resume without initializing again:

```sh
cd "$RUN_DIR" &&
python3 -B "$SKILL/forge/next.py" --state .img2threejs/state.json
```

If you are stuck:

- If `mkdir` says the folder exists, resume it or pick a new name. Never delete or re-initialize to get past a stop.
- A `STOP:` line or exit 3 is a real stop, so report the reason and give the input it asks for.
- If `spec-authoring` asks for a missing augmentation file (release 2.0.1, generic only), [follow this note](../grimoire/build/detail_construction.md#if-the-generic-spec-authoring-command-stops).
- If the skill does not load or link, see [installation troubleshooting](#6-when-something-is-off).

One photo cannot show the back or the inside. Treat those as inferred or unknown, never as captured.

## 3. Required plugins and runtime preflight

The harness registry (`$IMG2_HOME/plugins.json`) must register the selected plugins at the
commits in the installed harness's `plugins.lock.json`. Selection lives in
`$IMG2_HOME/runtime/selectors.json`; without that file, default host-model preflight requires
character, cs2, interior and pixi2d. Jev is excluded even from older all-five selections unless
`--decider jev` is explicitly requested. The
provisioning interface is `img2 provision --yes` (default four, without Jev) or
`img2 provision --plugins character,interior,jev --yes` (explicit subset). Provisioning supplies
runtime dependencies; it does not by itself prove plugin registration or Jev readiness.
The bundled installer's `img2threejs repair` restores the selected local bundle; this core
change supplies its check, not that installer/repair command.

From the skill checkout, run:

```bash
python3 forge/preflight.py
```

Exit 0 means every selected domain plugin is registered at its pin and its declared routing
probes pass. `python3 forge/preflight.py --decider jev` additionally requires Jev registration,
release pins, all four decision edges and core-approved auth, regardless of stored selection. No paid call
or consent grant is made. Exit 1 names the failure in a plain plugin/capability/status/reason
table and prints one repair command. Unselected rows say `not installed by choice`.
Ordinary `forge/route.py` uses `--decider model` without Jev auth or a terminal. Read each
`questionsRef` and its bound images, answer with the actual host model, and resume with accumulated
`--model-answers`. The closed answer envelope uses `authorizationId`, not `attestationId`;
see [default host routing](../grimoire/intake/routing.md#default-host-model-routing). This local
request grants routing only, not build/review/repair/native delivery.
Integrated build, review, repair and completion are unavailable for everyone in this release.
`forge/decision.py`, `forge/terminal.py`, `forge/cs2_evidence.py` and `route.py --complete-child`
return `routing-only` (exit 3) even with Jev, a live grant or caller-supplied policy.

Standalone textured likeness uses the named host model by default, whether or not Jev is
installed or configured. The user runs `forge/route.py attest-host-model ... --purpose quality-review`
personally on `/dev/tty`, before sharing the named reference and its bound review evidence.
See [host-model likeness review](TEXTURED.md#host-model-review-default) for the full command and
revocation. The attestation lasts at most one hour. It does not authorize paid calls or the
integrated lifecycle. Explicit Jev is optional and still requires its own login and paid-call consent.

Real process environment selectors always win, including explicitly empty values. File
fallbacks are accepted only from a user-owned regular mode-0600 selectors file, with schema 1,
allowlisted keys, existing absolute paths contained in the runtime tree without symlink escape,
and dependency/plugin lock digests matching the installed harness. Invalid files supply no
selectors; preflight reports them blocked. Three.js approval still recomputes the existing
fixed file inventory rather than trusting the declared digest.

The older separate harness CLI can bootstrap a registry, but its example `add` command below
alone is **not** a complete default install:

```bash
npx --yes @img2threejs/img2@latest install --yes     # once per machine: creates ~/.img2
npx --yes @img2threejs/img2@latest add cs2 --yes     # example id; `img2 plugins` lists all
npx --yes @img2threejs/img2@latest list              # the plugin must be listed here
```

Then restart the agent. `add` before `install` fails with `no harness checkout at …/harness` / ``run `img2 install` first``.

What `install` changes on your machine:

- creates `~/.img2` (or `$IMG2_HOME`) with the harness checkout and plugin registry;
- if `~/.claude/` exists, adds that folder to `permissions.additionalDirectories` in
  `~/.claude/settings.json`, whether or not Claude Code is installed;
- links an `img2` command into `~/.local/bin`, `/opt/homebrew/bin` or `/usr/local/bin`, whichever
  is on your `PATH` and writable. Other `PATH` folders are not used. If none qualifies it prints
  `No writable launcher directory on PATH; use npx instead`, and you keep using the `npx` form
  (or `alias img2='npx --yes @img2threejs/img2@latest'`).

`add` links the plugin as a skill (`img2-<id>`) for Claude Code, Codex and OpenCode. **Hermes**
needs it by hand, per plugin and per profile, apart from the skill link. Run the link block from
[§1](#1-install-the-skill), replacing only its `link` and `src` assignments with the lines below.
Keep the parentheses and use exactly one `link` line. The default profile uses `~/.hermes/skills`.
An existing named profile uses its own `skills/` folder, with its real ID, by swapping in the
commented `link` line:

```bash
src="${IMG2_HOME:-$HOME/.img2}/plugins/cs2"
link="$HOME/.hermes/skills/img2-cs2"   # default profile
# existing named profile instead: link="$HOME/.hermes/profiles/REPLACE-WITH-PROFILE-ID/skills/img2-cs2"
```

The `environment` plugin is private: it needs a GitHub account with access to its repository.
Why a run cannot see an installed plugin, and how plugins reach the pipeline:
[`PLUGINS.md`](PLUGINS.md).

## 4. Update an existing install

A person only needs to paste this to their agent:

```text
Update img2threejs for me: follow
https://github.com/img2threejs/img2threejs/blob/main/docs/INSTALL.md#4-update-an-existing-install
```

The rest of this section is the procedure for the agent.

### Procedure (for the agent)

Rules for every step:

- Run commands exactly as written, in the `npx --yes …@latest` form. Never run a bare
  `img2threejs` or `img2`: an old launcher on `PATH` runs old code.
- Never move, delete or re-link anything yourself, and never edit dotfiles. When a step says
  *stop*, show the user the command's output verbatim (skip `npm notice` lines) and what it asks
  them to do.
- Do not pass `--ref` unless the user gave you a tag.
- If your host blocks a command (sandbox, network or approval denied), show the user that exact
  command and stop; do not retry it another way.

**1. See what is installed.** Run both:

```bash
npx --yes img2threejs@latest --version
npx --yes img2threejs@latest doctor
```

`--version` prints `img2threejs CLI: <version>`. **0.1.x** always reinstalls v2.0.0 and cannot
replace a dangling link; tell the user no newer skill version is available through the CLI yet.

Each `doctor` agent line ends in one of these states. Match the first row that fits, and handle
each line on its own:

| State at the end of the line | Meaning | Action |
|---|---|---|
| `(no link)` | not installed for that agent | nothing to do |
| `managed → …/releases/<sha>/img2threejs (<version>)` | installed by this CLI | step 2 |
| `invalid skill: ENOENT: …, stat '<link>'` | the link points at a folder that no longer exists | CLI 0.2.0+: step 2 (it replaces the link). CLI 0.1.x: stop, tell the user to remove `<link>` and ask you again |
| `invalid skill: …`, any other message (e.g. `open '…/SKILL.md'`) | a folder without a usable `SKILL.md` | stop: the user decides whether to move it |
| `unmanaged → <path> …` and `git -C <path> remote get-url origin` ends in `/img2threejs/img2threejs` or `:img2threejs/img2threejs` (optionally `.git`) | the user's own clone | `git -C <path> pull --ff-only`; if that fails, stop |
| `unmanaged → <path> …`, anything else (including when `git remote get-url` fails) | a copied folder or someone else's link | stop: the user decides whether to move it |

If every line says `(no link)`, tell the user img2threejs is not installed and point them to
[§1](#1-install-the-skill); do not run step 2.

Hermes: `doctor` checks only `~/.hermes/skills`, the built-in default profile's folder, so it never
lists a named-profile link (§1, §5). This procedure does not touch that link. A §1 link points at
the shared link and follows the update. Say so if the user uses Hermes.

**2. Update the managed and dangling links**, one agent at a time. `<agent>` is the first word of
its `doctor` line (`claude`, `codex`, `opencode`, `hermes`). Always pass `--host`: without it,
one unmanaged agent makes the whole command exit 2, and `update` also installs into every detected
agent that has no link.

```bash
npx --yes img2threejs@latest update --host <agent>
```

| Result | Action |
|---|---|
| exit 0, `✓ <agent>: …` or `already up to date` | next agent |
| exit 0, `… is ahead of latest stable …` | a beta install; leave it, next agent |
| exit 1, `cannot resolve the latest release` / `lookup returned HTTP …` | no access to github.com, a proxy, or an unexpected latest release tag (not plain `vX.Y.Z`): stop, ask the user for a tag |
| exit 2 (e.g. `refusing to replace …`, `host … not detected`) | stop for this agent; continue with the next |
| any other exit code or message | stop for this agent; continue with the next |

**3. Update the plugin harness and plugins**, only if `${IMG2_HOME:-$HOME/.img2}/plugins.json` or
`${IMG2_HOME:-$HOME/.img2}/harness` exists:

```bash
npx --yes @img2threejs/img2@latest update
```

Non-zero exit: stop. Harness 0.4.x updates plugins only. Harness 0.5.0 and later also move the
harness checkout to the newest release; when they skip it they print why (`no checkout`,
`local origin`, `dirty`, `fetch failed: …`, `no semver tag on origin`, `tag … not on origin`,
`not behind …`). Report a skip reason to the user; do not fix it yourself.

**4. Check and report.** Run `npx --yes img2threejs@latest doctor` again. Tell the user:

- the version each agent now links, and anything you stopped on;
- that they must start a new session (Claude Code) or restart the agent (Codex, OpenCode, Hermes)
  before the new version is used.

### Options (for people running the CLIs by hand)

```bash
npx --yes img2threejs@latest update                         # every detected agent, latest release
npx --yes img2threejs@latest update --ref v2.0.0            # a specific tag or full 40-char SHA
npx --yes @img2threejs/img2@latest update --check           # exits 1 when an update is pending
npx --yes @img2threejs/img2@latest update cs2
npx --yes @img2threejs/img2@latest remove cs2               # unlinks it; checkout moves to ~/.img2/backups
```

Without `--ref`, `install` and `update` use the latest GitHub release, so tags without a published
release are ignored. `update` never downgrades; a beta install newer than the latest stable release
is left as is. `--ref` takes a `vX.Y.Z` tag or a 40-character SHA; branches and short SHAs are
refused. Behind an HTTP(S) proxy the latest-release lookup fails (Node's `fetch` ignores
`HTTPS_PROXY`); pass `--ref <tag>` instead, which only uses Git.

### Uninstall

There is no uninstall command for the skill. Delete each agent's `img2threejs` link (the paths in
`doctor` output, plus any Hermes profile link), then `~/.img2threejs/`. For the harness, `img2 remove`
each plugin, then delete `~/.img2` and the `img2` launcher.

## 5. Manual install (no CLI)

Keep one checkout and symlink it into each agent, so copies cannot drift. Use either this or the
CLI for a given path, not both: the CLI refuses (exit 2) to replace a link it did not create.

```bash
git clone https://github.com/img2threejs/img2threejs.git ~/src/img2threejs
ln -sfn ~/src/img2threejs ~/.claude/skills/img2threejs
ln -sfn ~/src/img2threejs ~/.codex/skills/img2threejs
ln -sfn ~/src/img2threejs ~/.config/opencode/skills/img2threejs
ln -sfn "$HOME/src/img2threejs" "$HOME/.hermes/skills/img2threejs"   # Hermes default profile, and what `doctor` checks
```

Create the parent `skills/` folder first if it does not exist, except under a named Hermes profile,
which must already exist. For an existing named profile, then run the [§1](#1-install-the-skill)
link block unchanged, since it links to that same path. A clone follows the default
branch; the CLI pins a release.

## 6. When something is off

| Symptom | Cause | Fix |
|---|---|---|
| `img2threejs: command not found` or `img2: command not found` | not installed globally (expected) | use the `npx --yes …@latest` form shown above |
| `img2threejs` starts something else (e.g. Hermes) | another program owns that name on your `PATH` | use the `npx` form; check `which img2threejs` |
| An agent is missing from the `install` plan | its folder does not exist yet | run that agent once, or pass `--host <name>` |
| `error (2): refusing to replace an unmanaged skill at <path>` | a manual install or other link is already there (a dangling link is replaced automatically) | keep it (for a git checkout: `git -C <path> pull --ff-only`), or move that path away and re-run |
| `error (1): cannot resolve the latest release` / `latest release lookup returned HTTP …` | no access to github.com, an HTTP(S) proxy, or an unexpected latest release tag (not plain `vX.Y.Z`) | pass `--ref` with a supported release tag or a full commit SHA (see [Install a pinned release](#install-a-pinned-release)) |
| `error (2): ref must be a vX.Y.Z tag or 40-char SHA` | `--ref` got a branch or short SHA | pass a tag or the full SHA |
| Slash command or skill not found after install | the agent was not restarted | restart it / open a new session |
| Hermes says "Unknown skill" on a named profile | that named profile has no link in its own `skills/` folder | the named-profile block in [§1](#1-install-the-skill), with its real ID, then restart |
| Hermes says "Unknown skill" on the default profile | no shared skill yet, or no restart | After a CLI install, `doctor` must show `managed`. After a [§5](#5-manual-install-no-cli) manual link, `unmanaged` is expected. Check that `~/.hermes/skills/img2threejs` points to your checkout and has a readable `SKILL.md`. Restart either way. No profile link is needed |
| `doctor` shows `hermes … (no link)` though a named profile works | `doctor` checks only the shared `~/.hermes/skills/` | link that path too, or ignore |
| A plugin is installed but the run does not offer its profile | it is registered in a different `$IMG2_HOME` | [`PLUGINS.md`](PLUGINS.md#what-a-run-sees-depends-on-img2_home) |
| `~/.claude/settings.json` changed after `img2 install` | `~/.claude/` exists (see §3) | expected; back the file up first if you want to restore it |
| `git ls-remote … failed` / `could not read Username for 'https://github.com'` | private plugin, no GitHub access | sign in with an account that has access and configure Git credentials |

Neither `doctor` proves the result looks right; that is what the reconstruction's own render
gates check.

## 7. Other coding agents

The installer knows four agents. Others can load the skill by hand: clone it (§5) and link or
reference it where the agent reads skills or instructions. **The paths below come from each
vendor's documentation and have not been tested with img2threejs**; check the vendor's docs if one
does not work, and tell us so we can fix the row.

| Agent | Where it reads skills / instructions | Note |
|---|---|---|
| Cursor | `.cursor/skills/<name>/SKILL.md`, `~/.cursor/skills/` | rules use `.cursor/rules/*.mdc` |
| JetBrains Junie | `.junie/skills/<name>/SKILL.md`, `~/.junie/skills/` | prefers `.junie/AGENTS.md` |
| Kiro | `.kiro/skills/<name>/SKILL.md`, `~/.kiro/skills/` | steering in `.kiro/steering/*.md` |
| Pi | `~/.pi/skills/<name>/SKILL.md` | also reads root `AGENTS.md` |
| Droid (Factory) | `~/.factory/skills/` | |
| Crush | `./.crush/skills/`, `~/.config/crush/skills/` | |
| Warp | scans `.agents/`, `.warp/`, `.claude/`, `.codex/` | a Claude/Codex link may be enough |
| Aider | root `AGENTS.md` / `CONVENTIONS.md` | add the file to `read:` in `.aider.conf.yml` |
| Mistral Vibe, Amp, Auggie, Zed | root `AGENTS.md` | point it at the checkout's `SKILL.md` |
| Trae | `AGENTS.md` (enable in Settings → Rules & Memories) | |
| Windsurf | `.windsurf/rules/*.md` | |
| Continue | `.continue/rules/*.md` | CLI is `cn` |

Plugins (`img2 add`) are linked only for Claude Code, Codex and OpenCode. In any other agent, have
it read the plugin's `SKILL.md` from `~/.img2/plugins/<id>/`.

## Reference: the two CLIs

| | Skill CLI | Plugin harness CLI |
|---|---|---|
| npm package | `img2threejs` | `@img2threejs/img2` |
| Installs | this skill into agents | plugins (domain steps, gates, output targets) |
| Agents it links | hermes, claude, codex, opencode | claude, codex, opencode |
| Version check | `npx --yes img2threejs@latest --version` (plain text) | `npx --yes @img2threejs/img2@latest --version --json` (JSON) |

Installing one does not install the other, and neither generates a model: the agent does that
when you ask it to. The first `--yes` in every command belongs to `npx` (allow the package
download); a trailing `--yes` on `img2` skips its confirmation prompt. Neither overwrites anything.
Skill checkouts live in `~/.img2threejs/releases/<sha>/img2threejs`, shared by every agent on the
same release. To test the CLI from a clone: `node bin/img2threejs.mjs install --dry-run`; packaging
checks are in [`CONTRIBUTING.md`](../CONTRIBUTING.md).

## Release maintenance: Jev provider lock

After deliberately updating the harness's Jev pin in `plugins.lock.json`, use a local Git
checkout containing that exact commit (no network access or checkout mutation is performed):

```bash
python3 scripts/regen_jev_release_lock.py --plugins-lock /path/to/harness/plugins.lock.json --checkout /path/to/plugin-jev
python3 scripts/regen_jev_release_lock.py --plugins-lock /path/to/harness/plugins.lock.json --checkout /path/to/plugin-jev --check
```

Review and commit the generated `forge/_shared/jev_release_lock.json` with the release.
The tool hashes committed provider bytes, not dirty working files, and refuses unexpected
changes to the core's required provider inventory. `--check` must pass before bundling; a
different Jev pin is a release mismatch, not permission to bypass the core's approval.
The core lock pins Jev at `ea15e4b0748f6af266c5b956041d974d1c01002f`, matching the
harness release pin. Set `IMG2_HARNESS_DIR` to the harness checkout when running
`forge.tests.test_regen_jev_release_lock` to enforce pin parity; the parity test skips
when the harness lock is absent.
