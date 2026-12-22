"""Domain profiles the base pipeline can run.

The base pipeline names no domain. It asks this registry what is available, and a domain contributes
its own steps, its own evidence collection and its own track. Each module in this package declares a
single `DOMAIN` mapping; registration is by presence, not by the base holding a list of names.

This is the extension point the CS2 extraction needs. Today both entries are in-repo. When a domain
moves out to a plugin, its module leaves this directory and the harness supplies the same mapping
instead -- the base pipeline does not change either way, which is the property being bought here.

Required keys:
    id                  a nonblank profile identifier; must not claim a core profile or
                        another domain's procedural selector
Optional keys, each defaulting to "contributes nothing":
    setupSteps          ((step_id, command), ...) spliced into the setup phase
    setupAnchorBefore   base step id to splice before; required when setupSteps is non-empty
    passSteps           ((step_id, command), ...) spliced into every correction pass
    passAnchorBefore    base step id to splice before; required when passSteps is non-empty
    specCollection      an extra local-evidence collection to search; when present, a nonblank name
                        without NUL bytes, kept verbatim
    rigSteps            ((step_id, command), ...) appended after the FINAL steps as the rig track;
                        no anchor -- the rig phase always follows the terminal steps (v1.5.2)
"""

from __future__ import annotations

import errno
import importlib.util
import json
import os
import stat
from pathlib import Path
from typing import Any, Final

try:  # imported as forge._shared.domains
    from ..textured_profile import BASE_PROFILES, PROCEDURAL_PREFIX, normalize_profile
except ImportError:  # imported as the top-level `domains`, with forge/_shared on sys.path
    from textured_profile import BASE_PROFILES, PROCEDURAL_PREFIX, normalize_profile

_PACKAGE_DIR: Final = Path(__file__).resolve().parent

_REQUIRED: Final = ("id",)
_ALLOWED: Final = {
    "id",
    "setupSteps",
    "setupAnchorBefore",
    "passSteps",
    "passAnchorBefore",
    "specCollection",
    "rigSteps",
}
# What Path.is_file() reads as "not a file": absence keeps meaning "contributes nothing".
_ABSENT_ERRNOS: Final = frozenset({errno.ENOENT, errno.ENOTDIR, errno.EBADF, errno.ELOOP})
# Base-owned workflow step ids that a domain declaration cannot claim (they would otherwise collide
# at checklist validation time with a confusing duplicate-step error or shadow base enforcement).
RESERVED_BASE_STEP_IDS: Final = frozenset({
    "image-analysis",
    "reference-suitability",
    "reference-admission",
    "local-spec-search",
    "pre-spec-assessment",
    "detail-inventory",
    "projection-route",
    "spec-authoring",
    "material-evidence",
    "material-spec-wiring",
    "strict-validation",
    "build-current-pass",
    "render-capture",
    "review-contract-read",
    "tier1-diagnostics",
    "multi-angle-review",
    "pass-gate-check",
    "ai-review-recorded",
    "pipeline-sync",
    "part-coverage",
    "action-ready",
    "emission-target",
    "plugin-gates",
    "post-rig-plugin-gates",
    "generate",
    "inspect",
    "normalize",
    "render",
    "likeness",
    "decide",
    "deliver",
})


class DomainRegistryError(ValueError):
    pass


def _load_module(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(f"_img2_domain_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise DomainRegistryError(f"cannot load domain module {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _validate(entry: Any, source: str) -> str:
    """Validate the declaration and return its one-step selector normalization."""
    if not isinstance(entry, dict):
        raise DomainRegistryError(f"{source}: DOMAIN must be a mapping")
    for key in _REQUIRED:
        if not entry.get(key):
            raise DomainRegistryError(f"{source}: DOMAIN is missing required key {key!r}")
    domain_id = entry["id"]
    if not isinstance(domain_id, str):
        # The id becomes a --profile choice and a dict key; a container or number is neither.
        raise DomainRegistryError(f"{source}: DOMAIN id must be a string, not {type(domain_id).__name__}")
    if domain_id.isspace():
        raise DomainRegistryError(f"{source}: DOMAIN id {domain_id!r} must be nonblank")
    normalized_id = normalize_profile(domain_id)
    if normalized_id in BASE_PROFILES:
        raise DomainRegistryError(f"{source}: DOMAIN id {domain_id!r} is reserved for the core profile")
    unknown = sorted(set(entry) - _ALLOWED)
    if unknown:
        # Refused rather than ignored: a typo'd key would otherwise silently contribute nothing.
        raise DomainRegistryError(f"{source}: DOMAIN has unknown key(s) {unknown}")
    for steps_key, anchor_key in (("setupSteps", "setupAnchorBefore"), ("passSteps", "passAnchorBefore")):
        if entry.get(steps_key) and not entry.get(anchor_key):
            raise DomainRegistryError(f"{source}: {steps_key} needs {anchor_key}")
    for key in ("setupSteps", "passSteps", "rigSteps"):
        for step in (entry.get(key) or ()):
            step_id = step[0] if isinstance(step, (list, tuple)) and step else None
            if step_id in RESERVED_BASE_STEP_IDS:
                raise DomainRegistryError(
                    f"{source}: {key} cannot use reserved base step id {step_id!r}"
                )
    if "specCollection" in entry:
        # Absent means "no collection of its own"; a present value that names nothing must not read
        # the same way, or the selected domain is silently assessed against the generic corpus.
        collection = entry["specCollection"]
        if not isinstance(collection, str) or not collection.strip() or "\0" in collection:
            raise DomainRegistryError(f"{source}: specCollection must be a nonblank collection name without "
                                      f"NUL bytes, not {collection!r:.60}")
    return normalized_id


def registered_domains() -> dict[str, dict[str, Any]]:
    """Every domain profile available to this run, keyed by id.

    Two sources, treated identically once loaded: modules in this package (in-repo domains) and
    `domain.json` in each installed plugin. A domain that moves from the first to the second changes
    nothing for the base pipeline -- that equivalence is the point of the registry.
    """
    found: dict[str, dict[str, Any]] = {}

    def claim(entry: Any, source: str) -> None:
        normalized_id = _validate(entry, source)
        domain_id = entry["id"]
        if domain_id in found:
            # Two providers claiming one id is ambiguous; the base must not pick one.
            raise DomainRegistryError(f"domain id {domain_id!r} is declared twice")
        # Either the literal id is an earlier domain's alias or this domain's alias is an earlier id.
        conflict = normalized_id if normalized_id in found else PROCEDURAL_PREFIX + domain_id
        if conflict in found:
            raise DomainRegistryError(f"{source}: DOMAIN id {domain_id!r} conflicts with domain id {conflict!r} "
                                      "through a procedural alias")
        found[domain_id] = entry

    for path in sorted(_PACKAGE_DIR.glob("*.py")):
        if path.name == "__init__.py":
            continue
        module = _load_module(path)
        entry = getattr(module, "DOMAIN", None)
        if entry is None:
            raise DomainRegistryError(f"{path.name}: a domain module must declare DOMAIN")
        claim(entry, path.name)

    for path, entry in _installed_plugin_domains():
        claim(entry, _where(path))

    return found


def _img2_home() -> Path:
    return Path(os.environ.get("IMG2_HOME") or Path.home() / ".img2")


def _where(path: Path) -> str:
    """A file named for an error message: repr escapes control characters a registry id may carry."""
    return repr(str(path))


def _is_file(path: Path, what: str) -> bool:
    """Path.is_file() without turning a check that could not run into a raw error or into absence.

    Nothing there (or a non-directory, dangling or looping component) still means "contributes
    nothing". Anything else -- an unsearchable parent above all -- names the file instead.
    """
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except OSError as exc:
        if exc.errno in _ABSENT_ERRNOS:
            return False
        raise DomainRegistryError(f"cannot check {what} at {_where(path)}: {exc.strerror or exc}") from exc
    except ValueError as exc:  # os.stat refuses a path with an embedded NUL byte
        raise DomainRegistryError(f"cannot check {what} at {_where(path)}: {exc}") from exc


def _read_json(path: Path, what: str) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DomainRegistryError(f"cannot read {what} at {_where(path)}: {exc.strerror or exc}") from exc
    except UnicodeDecodeError as exc:
        raise DomainRegistryError(f"{what} at {_where(path)} is not UTF-8: {exc.reason} at byte {exc.start}") from exc
    try:
        return json.loads(text)
    except (ValueError, RecursionError) as exc:  # JSONDecodeError, oversized integers, runaway nesting
        raise DomainRegistryError(f"{what} at {_where(path)} is not valid JSON: {exc}") from exc


def _step_rows(rows: Any, declaration: Path, key: str, plugin_dir: str) -> tuple[tuple[str, str], ...]:
    """Steps arrive as JSON arrays; the splice unpacks them as (id, command) pairs.

    Checked by type rather than by attempting the unpack: a two-character string or a mapping
    unpacks without error and would otherwise contribute steps nobody wrote.
    """
    if not isinstance(rows, list):
        raise DomainRegistryError(f"{_where(declaration)}: {key} must be an array of [id, command] pairs")
    for index, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != 2:
            raise DomainRegistryError(f"{_where(declaration)}: {key}[{index}] must be an [id, command] pair")
        for field, value in zip(("id", "command"), row):
            if not isinstance(value, str) or not value.strip():
                raise DomainRegistryError(f"{_where(declaration)}: {key}[{index}] {field} must be a nonblank string")
    # {plugin_dir} is resolved here, the same substitution the harness performs, so a checklist command
    # a plugin supplied is runnable from the workspace without the caller knowing where it lives.
    return tuple((step_id, command.replace("{plugin_dir}", plugin_dir)) for step_id, command in rows)


def _installed_plugin_domains() -> list[tuple[Path, Any]]:
    """Domain declarations from installed plugins.

    Reads the harness registry rather than globbing the plugins directory, so a checkout left behind
    by a removed plugin does not silently contribute steps. A plugin that ships no `domain.json`
    simply contributes no domain -- it may still provide capabilities.

    Both files are external input: every malformed, undecodable or unreadable form is a
    DomainRegistryError naming the file, which callers already handle -- state.py degrades its
    choices to the base profiles -- and never a raw exception or an extra profile choice.
    """
    home = _img2_home()
    registry = home / "plugins.json"
    if not _is_file(registry, "the plugin registry"):
        return []
    document = _read_json(registry, "the plugin registry")
    if not isinstance(document, dict):
        raise DomainRegistryError(f"the plugin registry at {_where(registry)} must be a JSON object, "
                                  f"not {type(document).__name__}")
    rows = document.get("plugins")
    if rows is None:
        rows = []
    if not isinstance(rows, list):
        raise DomainRegistryError(f"the plugin registry at {_where(registry)}: \"plugins\" must be an array, "
                                  f"not {type(rows).__name__}")

    out: list[tuple[Path, Any]] = []
    for index, row in enumerate(rows):
        plugin_id = row.get("id") if isinstance(row, dict) else None
        if not isinstance(plugin_id, str) or not plugin_id:
            raise DomainRegistryError(f"the plugin registry at {_where(registry)}: plugins[{index}] must be an "
                                      "object with a non-empty string id")
        declaration = home / "plugins" / plugin_id / "domain.json"
        if not _is_file(declaration, f"plugin {plugin_id!r}'s domain declaration"):
            continue
        entry = _read_json(declaration, f"plugin {plugin_id!r}'s domain declaration")
        if not isinstance(entry, dict):
            # Before any key access: `key in entry` on a string is a substring test, on a number a TypeError.
            raise DomainRegistryError(f"{_where(declaration)}: DOMAIN must be a mapping, not {type(entry).__name__}")
        for key in ("setupSteps", "passSteps", "rigSteps"):
            if key in entry:
                entry[key] = _step_rows(entry[key], declaration, key, str(declaration.parent))
        out.append((declaration, entry))
    return out


def domain_profile(profile: str) -> dict[str, Any] | None:
    """The registered domain for `profile`, or None for the generic pipeline."""
    if profile == "generic":
        return None
    domains = registered_domains()
    if profile not in domains:
        known = ", ".join(sorted(["generic", *domains]))
        raise DomainRegistryError(
            f"no installed provider serves profile {profile!r}; available: {known}. "
            "Install the domain plugin that provides it, or start the run as generic."
        )
    return domains[profile]
