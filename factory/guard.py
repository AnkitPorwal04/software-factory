"""Hard rules that no agent can talk its way past.

These are plain functions, so the same rules run in three places:
the Agent SDK hooks (factory/hooks.py), the Claude Code command hooks
(.claude/hooks/*.py), and the unit tests.
"""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from urllib.parse import urlparse

# Shell commands a builder may never run. Each entry is (pattern, reason).
BLOCKED_COMMANDS: list[tuple[str, str]] = [
    (r"\bgit\s+reset\s+--hard\s+origin", "reset over the remote"),
    (r"\bgit\s+(checkout|switch)\s+(main|master)\b", "leaving the task branch"),
    (r"\b(curl|wget)\b[^\n]*\|\s*(ba)?sh\b", "pipe a download into a shell"),
    (r"\bchmod\s+-R\s+777\b", "open permissions on a whole tree"),
    (r"\b(mkfs|dd\s+if=|shutdown|reboot)\b", "machine-level command"),
    (r"\b(npm|pnpm|yarn)\s+publish\b", "publish a package"),
    (r"\bkubectl\b[^\n]*\b(delete|apply)\b", "change a live cluster"),
    (r"\bterraform\s+(apply|destroy)\b", "change live infrastructure"),
]

# Used only when a command cannot be split into words (for example an open quote).
# Normal commands go through _token_verdict, which reads git and rm word by word.
FALLBACK_COMMANDS: list[tuple[str, str]] = [
    (r"\brm\s+-[a-z]*r[a-z]*f?\s+(/|~|\$HOME|\.\s*$|\*)", "recursive delete of a root, home or whole tree"),
    (r"\bgit\b[^\n]*\bpush\b[^\n]*\b(main|master)\b", "push to the main branch"),
    (r"\bgit\b[^\n]*\bpush\b[^\n]*(--force|-f\b|\s\+)", "force push"),
]

PROTECTED_BRANCHES = {"main", "master"}
DELETE_TARGETS = {"/", "/*", "~", "~/", "~/*", "$HOME", "$HOME/", "${HOME}", ".", "./", "*", "./*"}
# git options that come before the subcommand and take a value as the next word.
GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
SEGMENT_BREAKS = {"&&", "||", ";", "|", "&", "\n", "(", ")"}


def _segments(command: str) -> list[list[str]]:
    """Split a shell command into simple commands, each a list of words."""
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    parts: list[list[str]] = [[]]
    for word in lexer:
        if word in SEGMENT_BREAKS or set(word) <= set(";&|()"):
            parts.append([])
        else:
            parts[-1].append(word)
    return [p for p in parts if p]


def _strip_prefix(words: list[str]) -> list[str]:
    """Drop VAR=value assignments and wrappers such as sudo, env, command."""
    i = 0
    while i < len(words):
        w = words[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w) or w in {"sudo", "env", "command", "exec", "nohup", "time"}:
            i += 1
            continue
        break
    return words[i:]


def _git_push_verdict(args: list[str]) -> str | None:
    positional: list[str] = []
    for a in args:
        if a in {"--force", "--force-with-lease", "--force-if-includes", "--mirror"} \
                or a.startswith("--force-with-lease=") or a.startswith("--force"):
            return "force push"
        if re.match(r"^-[a-zA-Z]*f[a-zA-Z]*$", a):
            return "force push"
        if a.startswith("-"):
            continue
        positional.append(a)
    for ref in positional[1:]:  # positional[0] is the remote
        if ref.startswith("+"):
            return "force push"
        dest = ref.split(":", 1)[1] if ":" in ref else ref
        dest = dest.removeprefix("refs/heads/")
        if dest in PROTECTED_BRANCHES:
            return "push to the main branch"
    return None


def _git_verdict(args: list[str]) -> str | None:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        opt = args[i]
        i += 2 if opt in GIT_GLOBAL_WITH_VALUE else 1
    if i < len(args) and args[i] == "push":
        return _git_push_verdict(args[i + 1:])
    return None


def _rm_verdict(args: list[str]) -> str | None:
    recursive = False
    targets: list[str] = []
    end_of_options = False
    for a in args:
        if not end_of_options and a == "--":
            end_of_options = True
        elif not end_of_options and a.startswith("--"):
            recursive = recursive or a in {"--recursive"}
        elif not end_of_options and a.startswith("-") and len(a) > 1:
            recursive = recursive or "r" in a.lower()
        else:
            targets.append(a)
    if recursive and any(t.rstrip("/") in {"", "~", "$HOME", "${HOME}", ".", "*", "/*", "~/*", "./*"} or t in DELETE_TARGETS
                         for t in targets):
        return "recursive delete of a root, home or whole tree"
    return None


def _token_verdict(command: str) -> str | None:
    """Read git push and rm word by word. Returns a reason to block, or None.

    Raises ValueError when the command cannot be split into words.
    """
    for words in _segments(command):
        words = _strip_prefix(words)
        if not words:
            continue
        name = words[0].rsplit("/", 1)[-1]
        if name == "git":
            reason = _git_verdict(words[1:])
        elif name == "rm":
            reason = _rm_verdict(words[1:])
        else:
            reason = None
        if reason:
            return reason
    return None


# Paths an agent may never write. Matched against the end of the path.
PROTECTED_PATHS: list[str] = [
    r"(^|/)\.env(\..*)?$",
    r"(^|/)\.git/",
    r"(^|/)\.github/workflows/",
    r"(^|/)\.claude/(settings(\.local)?\.json|hooks/)",
    r"(^|/)factory\.toml$",
    r"\.(pem|key|p12)$",
    r"(^|/)id_(rsa|ed25519)",
]

# Package registries a builder may install from. factory.toml can replace this
# list with allowed_registries = [...]. A host matches itself and its subdomains.
DEFAULT_REGISTRIES: tuple[str, ...] = (
    "pypi.org",
    "files.pythonhosted.org",
    "registry.npmjs.org",
    "registry.yarnpkg.com",
)

# Ways a command can point an installer at another registry. Group 1 is the URL.
REGISTRY_SOURCES: list[re.Pattern[str]] = [
    re.compile(r"--(?:extra-)?index-url(?:\s+|=)(\S+)", re.IGNORECASE),
    re.compile(r"--registry(?:\s+|=)(\S+)", re.IGNORECASE),
    re.compile(r"\bpip3?\b[^\n;&|]*?\s-i\s+(\S+)", re.IGNORECASE),
    re.compile(r"\b(?:PIP_INDEX_URL|PIP_EXTRA_INDEX_URL|NPM_CONFIG_REGISTRY|YARN_REGISTRY)=(\S+)", re.IGNORECASE),
    re.compile(r"\bconfig\s+set\s+registry\s+(\S+)", re.IGNORECASE),
]

SECRET_HINTS = re.compile(r"(PROD|PRODUCTION)_[A-Z_]*(KEY|TOKEN|SECRET)|AKIA[0-9A-Z]{16}|sk-ant-[A-Za-z0-9-]{10,}")


@dataclass
class Verdict:
    allowed: bool
    reason: str = ""


def _host(url: str) -> str:
    url = url.strip("'\"")
    if "://" not in url:
        url = "//" + url
    return (urlparse(url).hostname or "").lower()


def _host_allowed(host: str, allowed: tuple[str, ...] | list[str]) -> bool:
    for entry in allowed:
        entry = entry.lower().strip().rstrip(".")
        if host == entry or host.endswith("." + entry):
            return True
    return False


def check_registries(command: str, allowed_registries: tuple[str, ...] | list[str] | None = None) -> Verdict:
    """Block installs that point at a registry host not on the allow list."""
    allowed = DEFAULT_REGISTRIES if allowed_registries is None else allowed_registries
    for pattern in REGISTRY_SOURCES:
        for match in pattern.finditer(command):
            host = _host(match.group(1))
            if not host or not _host_allowed(host, allowed):
                shown = host or match.group(1)
                return Verdict(
                    False,
                    f"Blocked by the factory guard: package registry {shown} is not on the allow list "
                    "(allowed_registries in factory.toml).",
                )
    return Verdict(True)


def check_command(command: str, allowed_registries: tuple[str, ...] | list[str] | None = None) -> Verdict:
    """Return a Verdict for one shell command."""
    try:
        token_reason = _token_verdict(command)
        extra: list[tuple[str, str]] = []
    except ValueError:  # cannot split into words: fall back to the plain patterns
        token_reason = None
        extra = FALLBACK_COMMANDS
    if token_reason:
        return Verdict(False, f"Blocked by the factory guard: {token_reason}.")
    for pattern, reason in BLOCKED_COMMANDS + extra:
        if re.search(pattern, command, flags=re.IGNORECASE):
            return Verdict(False, f"Blocked by the factory guard: {reason}.")
    if SECRET_HINTS.search(command):
        return Verdict(False, "Blocked by the factory guard: the command touches a production secret.")
    return check_registries(command, allowed_registries)


def check_path(path: str) -> Verdict:
    """Return a Verdict for one file the agent wants to write or edit."""
    p = path.replace("\\", "/")
    for pattern in PROTECTED_PATHS:
        if re.search(pattern, p):
            return Verdict(False, f"Blocked by the factory guard: {path} is a protected file.")
    return Verdict(True)


WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def check_tool(tool_name: str, tool_input: dict, read_only: bool = False,
               allowed_registries: tuple[str, ...] | list[str] | None = None) -> Verdict:
    """One entry point for every tool call.

    read_only=True is the inspector role: it may read and run checks,
    but it may not change files. allowed_registries=None uses DEFAULT_REGISTRIES.
    """
    if tool_name in WRITE_TOOLS:
        if read_only:
            return Verdict(False, "Blocked: the inspector only reads. Report the problem, do not fix it.")
        return check_path(str(tool_input.get("file_path") or tool_input.get("notebook_path") or ""))
    if tool_name == "Bash":
        cmd = str(tool_input.get("command", ""))
        if read_only and re.search(r"(>\s*[^&\s]|\btee\b|\bsed\s+-i\b|\bgit\s+(commit|add|push)\b)", cmd):
            return Verdict(False, "Blocked: the inspector only reads. Report the problem, do not fix it.")
        return check_command(cmd, allowed_registries)
    return Verdict(True)
