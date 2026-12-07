import json
import os
import re
import sys

IGNORE_FILENAME = ".aiexclude"


def glob_to_regex(pattern: str) -> str:
    """Convert a .gitignore glob pattern to a regex string."""
    i = 0
    n = len(pattern)
    res = []

    while i < n:
        c = pattern[i]
        if c == "*":
            if i + 1 < n and pattern[i + 1] == "*":
                if i + 2 < n and pattern[i + 2] == "/":
                    res.append("(?:.*/)?")
                    i += 3
                else:
                    res.append(".*")
                    i += 2
            else:
                res.append("[^/]*")
                i += 1
        elif c == "?":
            res.append("[^/]")
            i += 1
        elif c == "[":
            j = i + 1
            if j < n and pattern[j] in ("!", "^"):
                j += 1
            if j < n and pattern[j] == "]":
                j += 1
            while j < n and pattern[j] != "]":
                j += 1
            if j >= n:
                res.append("\\[")
                i += 1
            else:
                stuff = pattern[i + 1 : j].replace("\\", "\\\\")
                if stuff.startswith("!"):
                    stuff = "^" + stuff[1:]
                res.append(f"[{stuff}]")
                i = j + 1
        else:
            res.append(re.escape(c))
            i += 1

    return "".join(res)


def compile_rule(raw_line: str):
    """Compile a single .aiexclude line into (action, regex, redirect)."""
    line = raw_line.strip()
    if not line or line.startswith("#"):
        return None

    redirect = None
    if "->" in line:
        left, right = line.split("->", 1)
        line = left.strip()
        redirect = right.strip() or None
        if not line:
            return None

    action = "deny"
    lower = line.lower()
    if line.startswith("!"):
        action = "allow"
        line = line[1:].strip()
    elif lower.startswith("force_ask:"):
        action = "force_ask"
        line = line[len("force_ask:") :].strip()
    elif lower.startswith("ask:"):
        action = "ask"
        line = line[len("ask:") :].strip()

    if not line:
        return None

    dir_only = line.endswith("/")
    if dir_only:
        line = line.rstrip("/")
        if not line:
            return None

    anchored = "/" in line
    if line.startswith("/"):
        line = line[1:]
        anchored = True

    regex_body = glob_to_regex(line)
    prefix = "^" if anchored else "(?:^|/)"

    if dir_only:
        full_regex = f"{prefix}{regex_body}/.+$"
    else:
        full_regex = f"{prefix}{regex_body}(?:/.*)?$"

    return (action, re.compile(full_regex), redirect)


def load_rules(ignore_file: str):
    if not os.path.exists(ignore_file):
        return []
    rules = []
    with open(ignore_file, "r", encoding="utf-8") as f:
        for line in f:
            compiled = compile_rule(line)
            if compiled:
                rules.append(compiled)
    return rules


def find_workspace_root(abs_path: str, candidates):
    """Find the most specific workspace root containing abs_path."""
    best = None
    for root in candidates:
        if not root:
            continue
        abs_root = os.path.abspath(root)
        try:
            common = os.path.commonpath([abs_path, abs_root])
        except ValueError:
            continue
        if common == abs_root:
            if best is None or len(abs_root) > len(best):
                best = abs_root
    return best


def evaluate_path(rel_path: str, rules):
    """Evaluate rules in order; last matching rule wins (like .gitignore)."""
    decision = "allow"
    redirect = None
    for action, regex, target in rules:
        if regex.search(rel_path):
            decision = action
            redirect = target
    return decision, redirect


def build_response(decision: str, rel_path: str, redirect):
    if decision == "allow":
        return {"decision": "allow"}

    if decision == "deny":
        if redirect:
            reason = (
                f"Reading '{rel_path}' is blocked by project {IGNORE_FILENAME}. "
                f"Read '{redirect}' instead."
            )
        else:
            reason = (
                f"Reading '{rel_path}' is blocked by project {IGNORE_FILENAME} "
                "(aiexclude-guard plugin)."
            )
        return {"decision": "deny", "reason": reason}

    # ask or force_ask
    if redirect:
        reason = (
            f"Reading '{rel_path}' requires approval per project {IGNORE_FILENAME}. "
            f"Suggested alternative: '{redirect}'."
        )
    else:
        reason = f"Reading '{rel_path}' requires approval per project {IGNORE_FILENAME}."
    return {"decision": decision, "reason": reason}


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return

    args = payload.get("toolCall", {}).get("args", {})
    path = (
        args.get("Path")
        or args.get("AbsolutePath")
        or args.get("TargetFile")
        or args.get("path")
        or ""
    )

    if not path:
        print(json.dumps({"decision": "allow"}))
        return

    workspace_paths = payload.get("workspacePaths") or []
    cwd = payload.get("cwd") or ""
    candidates = list(workspace_paths) + ([cwd] if cwd else [])

    abs_path = os.path.abspath(path)
    root = find_workspace_root(abs_path, candidates)
    if not root:
        print(json.dumps({"decision": "allow"}))
        return

    ignore_file = os.path.join(root, IGNORE_FILENAME)
    rules = load_rules(ignore_file)
    if not rules:
        print(json.dumps({"decision": "allow"}))
        return

    rel_path = os.path.relpath(abs_path, root).replace("\\", "/")
    decision, redirect = evaluate_path(rel_path, rules)
    print(json.dumps(build_response(decision, rel_path, redirect)))


if __name__ == "__main__":
    main()
