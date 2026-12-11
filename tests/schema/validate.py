# /// script
# requires-python = ">=3.10"
# dependencies = ["jsonschema>=4.18"]
# ///
"""Validate the fixtures and PROTOCOL.md examples against schema/apron.schema.json.

Besides the schema, it checks rules the schema cannot express: every server
frame speaks the version in PROTOCOL.md's front matter, which with its date is
the newest entry of HISTORY.md, names that PROTOCOL.md does not define start
with ext:, no session fixture delivers a frame between an auth request and its
result, a client writes each ext key only to a server with capability ext or
the capability of the extension that defines the key (ext:<key>), no fixture
repeats a variant, seen stays the same while a user's shown status stays
offline and arrives with each complete user object with a shown offline and
each user notification that changes it to offline,
and the cases of tests/fixtures/push.json are valid, or break a rule, as they
say (including the 2048-byte limit of a webpush payload). The cases of
tests/fixtures/terminal.json have unique names, a level, and an expected
screen that fits 80×40 as the file describes it.

Run from the repository root: uv run tests/schema/validate.py
"""

import glob
import json
import re
import sys
import unicodedata
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema/apron.schema.json").read_text())
Draft202012Validator.check_schema(SCHEMA)
validators = {}
errors = []
checked = {}


def camel(method):
    return "".join(part.capitalize() for part in method.split("_"))


def check(instance, name, where):
    """Validate instance against $defs/name and record any errors."""
    if name not in SCHEMA["$defs"]:
        errors.append(f"{where}: no schema {name}")
        return
    if name not in validators:
        wrapper = {k: v for k, v in SCHEMA.items() if k != "anyOf"}
        wrapper["$ref"] = f"#/$defs/{name}"
        validators[name] = Draft202012Validator(wrapper)
    source = where.split(":")[0].split(" ")[0]
    source = "PROTOCOL.md" if source == "PROTOCOL.md" else "fixtures"
    checked[source] = checked.get(source, 0) + 1
    for error in validators[name].iter_errors(instance):
        path = "/".join(str(p) for p in error.absolute_path)
        errors.append(f"{where}: {name} at /{path}: {error.message}")


# Frames a fixture sends on purpose to test that clients reject them.
INVALID = {
    ("history-recovery-failure.json", "invalid-page", 15): "a page without metadata",
}

# PROTOCOL.md's front matter: key: value lines between --- rules.
front = re.match(r"---\n(.*?)\n---\n", (ROOT / "PROTOCOL.md").read_text(), re.S)
if not front:
    sys.exit("PROTOCOL.md: no front matter")
META = dict(line.split(": ", 1) for line in front[1].splitlines())
VERSION = int(META["version"])
latest = re.search(r"^## (v\d+ \(.*?\))$", (ROOT / "HISTORY.md").read_text(), re.M)
if not latest or latest[1] != f"v{VERSION} ({META['updated']})":
    errors.append(f"HISTORY.md: newest entry is not v{VERSION} ({META['updated']}), from PROTOCOL.md's front matter")

# Names that PROTOCOL.md defines, by the list that an extension can add to (§4).
# Any other name starts with "ext:".
KNOWN = {
    "method": set(SCHEMA["$defs"]["UnknownMethod"]["not"]["enum"]),
    "capability": {"command", "history", "rooms", "edit", "status", "activity", "reactions", "embed:upload", "embed:append", "embed:terminal", "ext"},
    "auth scheme": {"guest", "token", "webauthn", "email", "external"},
    "embed kind": {"upload", "append", "terminal", "iframe", "html"},
    "push kind": {"webpush", "webhook"},
    "trigger": {"mentions", "private", "replies", "joined", "reactions", "records", "unread"},
}

# Unknown names a fixture keeps without the prefix on purpose.
UNPREFIXED = {
    ("core-session.json", "method", "future_notice"): "a method that a later protocol version defines",
}

PUSH_LIMIT = 2048

def names(value):
    """Yield (list, name) for each extensible name in a frame or params."""
    if isinstance(value, list):
        for item in value:
            yield from names(item)
    if not isinstance(value, dict):
        return
    if isinstance(value.get("method"), str):
        yield "method", value["method"]
    params = value.get("params") if isinstance(value.get("params"), dict) else {}
    if value.get("method") == "server":
        yield from (("capability", c) for c in params.get("capabilities", []))
        yield from (("auth scheme", s) for s in params.get("auth", []) + params.get("signup", []))
        for kind, config in params.get("push", {}).items():
            yield "push kind", kind
            if isinstance(config, dict):
                yield from (("trigger", w) for w in config.get("triggers", []))
    if value.get("method") == "auth" and "scheme" in params:
        yield "auth scheme", params["scheme"]
    if value.get("method") == "push_register":
        if "kind" in params:
            yield "push kind", params["kind"]
        yield from (("trigger", w) for w in params.get("triggers", []))
    for key, item in value.items():
        if key == "embeds" and isinstance(item, list):
            yield from (("embed kind", e["kind"]) for e in item if isinstance(e, dict) and isinstance(e.get("kind"), str))
        if key not in ("method", "ext"):
            yield from names(item)


def check_names(value, where, file=None):
    for kind, name in names(value):
        if name in KNOWN[kind] or name.startswith("ext:") or (file, kind, name) in UNPREFIXED:
            continue
        errors.append(f"{where}: unknown {kind} {name!r} does not start with ext:")


def check_version(frame, where):
    if frame.get("method") == "server" and frame.get("params", {}).get("apron") != VERSION:
        errors.append(f"{where}: server frame apron is not {VERSION}")


def check_result(method, reply, where):
    if "error" in reply:
        check(reply["error"], "Error", where)
    elif camel(method) + "Result" in SCHEMA["$defs"]:
        check(reply["result"], camel(method) + "Result", where)


def shown_users(step):
    """Yield (object, is_user_notification) for each shown user object a step delivers."""
    frame = step.get("receive") or {}
    params = frame.get("params", {})
    if frame.get("method") == "user" and "new" in params:
        yield params["new"], True
    result = (step.get("reply") or frame).get("result")
    containers = [result] if isinstance(result, dict) else []
    if frame.get("method") == "room_update":
        containers.append(params)
    for container in containers:
        for user in container.get("users", []):
            yield user, False


def check_seen(state, step, at, sends_seen):
    """seen changes only when the shown status changes to offline (§4.5.2)."""
    if step.get("disconnect"):
        state.clear()  # what happened while the client was away is unknown
    for user, notification in shown_users(step):
        if "status" not in user:
            continue
        before = state.get(user["user_id"])
        status, seen = user["status"], user.get("seen")
        if status == "offline" and before and before[0] == "offline":
            if seen is not None and before[1] is not None and seen != before[1]:
                errors.append(f"{at}: seen of {user['user_id']} changes from {before[1]} to {seen} while the shown status stays offline (§4.5.2)")
            seen = seen or before[1]
        elif status == "offline" and notification and sends_seen and seen is None:
            errors.append(f"{at}: the user notification that changes the shown status of {user['user_id']} to offline carries no seen (§4.5.2)")
        if status == "offline" and not notification and sends_seen and user.get("seen") is None:
            errors.append(f"{at}: the complete user object of {user['user_id']} has a shown offline and no seen (§4.5.2)")
        state[user["user_id"]] = (status, seen)


def check_steps(steps, where, file, variant):
    sends_seen = '"seen"' in json.dumps(steps)
    shown = {}  # user_id: (shown status, seen), as the server last sent them
    requests = {}
    signing_in = set()  # auth requests captured and not yet answered
    capabilities = []  # of the latest server frame
    for i, step in enumerate(steps):
        at = f"{where} step {i}"
        check_names(step, at, file)
        check_seen(shown, step, at, sends_seen)
        frame = step.get("receive", {})
        if frame.get("method") == "server":
            capabilities = frame.get("params", {}).get("capabilities", [])
        match = step.get("request", {}).get("match", {})
        ext = match.get("params", {}).get("ext")
        for key in ext if isinstance(ext, dict) and "ext" not in capabilities else ():
            if f"ext:{key}" not in capabilities:
                errors.append(f"{at}: the client writes ext.{key} to a server without capability ext or ext:{key} (§4.13)")
        if "receive" in step and signing_in:
            errors.append(f"{at}: a frame arrives between auth {sorted(signing_in)} and its result (§3.2)")
        if "request" in step and step["request"]["match"].get("method") == "auth":
            signing_in.add(step["request"]["as"])
        if "reply" in step:
            signing_in.discard(step["reply"]["to"])
        if "receive" in step:
            check_version(step["receive"], at)
        if (file, variant, i) in INVALID:
            continue
        if "receive" in step:
            frame = step["receive"]
            check(frame, "ServerFrame", at)
            if "result" in frame:
                result = frame["result"]
                method = "history" if "more" in result else "room_list"
                check(result, camel(method) + "Result", at)
        elif "request" in step:
            match = step["request"]["match"]
            requests[step["request"]["as"]] = match["method"]
            if "params" in match:
                check(match["params"], camel(match["method"]) + "Params", at)
        elif "reply" in step:
            reply = step["reply"]
            check_result(requests[reply["to"]], reply, at)


def check_fixtures():
    for path in sorted(glob.glob(str(ROOT / "tests/fixtures/**/*.json"), recursive=True)):
        where = Path(path).relative_to(ROOT)
        data = json.loads(Path(path).read_text())
        kind = data.get("kind")
        if kind in ("session", "replay"):
            seen = {}
            for variant in data["variants"]:
                name = variant.get("name", "")
                check_steps(variant["steps"], f"{where} {name}", Path(path).name, name)
                steps = json.dumps(variant["steps"], sort_keys=True)
                if steps in seen:
                    errors.append(f"{where} {name}: same steps as variant {seen[steps]}")
                seen.setdefault(steps, name)
        elif kind == "history":
            for case in data["cases"]:
                at = f"{where} {case['name']}"
                if "room" in case:
                    check(case["room"], "Room", at)
                for message in case.get("messages", []):
                    check(message, "Message", at)
                if "history" in case:
                    check(case["history"], "Response", at)
                    check(case["history"]["result"], "HistoryResult", at)
        elif kind == "webauthn":
            for case in data["cases"]:
                for key in ("begin", "finish"):
                    if key in case:
                        check(case[key], "ClientRequest", f"{where} {case['name']} {key}")
                check(case["begin_result"], "AuthResult", f"{where} {case['name']}")
        elif kind == "terminal":
            check_terminal(data, where)
        elif kind == "push":
            for case in data["payloads"]:
                check_case(case, case["payload"], "PushPayload", f"{where} payload {case['name']}", PUSH_LIMIT)
            for case in data["registrations"]:
                check_case(case, case["params"], "PushRegisterParams", f"{where} registration {case['name']}")
            for case in data.get("unregistrations", []):
                check_case(case, case["params"], "PushUnregisterParams", f"{where} unregistration {case['name']}")
            for case in data.get("servers", []):
                check_case(case, case["frame"], "ServerFrame", f"{where} server {case['name']}")
            for case in data.get("webhooks", []):
                check_case(case, case["frame"], "ServerNotification", f"{where} webhook {case['name']}")


TERMINAL_COLS, TERMINAL_ROWS = 80, 40
TERMINAL_LEVELS = {"MUST", "SHOULD", "terminal"}
TERMINAL_FLAGS = {"bold", "dim", "italic", "underline", "inverse", "strikethrough"}


def columns(text):
    """The columns that text takes in a terminal: two for a wide character, none for a combining mark."""
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def check_terminal(data, where):
    """Check the shape of the terminal cases: what their description promises."""
    names = set()
    for case in data["cases"]:
        at = f"{where} {case.get('name')}"
        if set(case) != {"name", "level", "description", "output", "expected"}:
            errors.append(f"{at}: keys {sorted(case)}")
            continue
        if case["name"] in names:
            errors.append(f"{at}: repeats a case name")
        names.add(case["name"])
        if case["level"] not in TERMINAL_LEVELS:
            errors.append(f"{at}: level {case['level']!r}")
        if not isinstance(case["output"], str):
            errors.append(f"{at}: output is not a string")
        screen = case["expected"].get("screen")
        if not isinstance(screen, list) or not all(isinstance(row, str) for row in screen):
            errors.append(f"{at}: screen is not a list of rows")
            continue
        if len(screen) > TERMINAL_ROWS:
            errors.append(f"{at}: {len(screen)} rows, over {TERMINAL_ROWS}")
        if screen and not screen[-1]:
            errors.append(f"{at}: screen ends with an empty row")
        for i, row in enumerate(screen):
            if row != row.rstrip(" "):
                errors.append(f"{at}: row {i} has trailing spaces")
            if row != unicodedata.normalize("NFC", row):
                errors.append(f"{at}: row {i} is not in NFC")
            if columns(row) > TERMINAL_COLS:
                errors.append(f"{at}: row {i} is {columns(row)} columns, over {TERMINAL_COLS}")
        for cell in case["expected"].get("cells", []):
            spot = f"{at}: cell {cell.get('row')},{cell.get('col')}"
            if not (isinstance(cell.get("row"), int) and 0 <= cell["row"] < TERMINAL_ROWS and isinstance(cell.get("col"), int) and 0 <= cell["col"] < TERMINAL_COLS):
                errors.append(f"{spot}: outside the screen")
            if not isinstance(cell.get("char"), str) or cell["char"] != unicodedata.normalize("NFC", cell["char"]):
                errors.append(f"{spot}: char is not a string in NFC")
            for key, value in cell.items():
                if key in ("row", "col", "char"):
                    continue
                if key in ("fg", "bg"):
                    if not ((isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 255) or (isinstance(value, str) and re.fullmatch(r"#[0-9a-f]{6}", value))):
                        errors.append(f"{spot}: {key} {value!r}")
                elif key in TERMINAL_FLAGS:
                    if value is not True:
                        errors.append(f"{spot}: {key} is {value!r}, but a flag is left out unless set")
                else:
                    errors.append(f"{spot}: unknown key {key}")


def check_case(case, instance, name, where, limit=None):
    """Check a case that is valid, or that breaks at least one rule."""
    found = []
    check(instance, name, where)
    while errors and errors[-1].startswith(where + ":"):
        found.append(errors.pop())
    check_names(instance if name != "PushRegisterParams" else {"method": "push_register", "params": instance}, where)
    if name == "ServerFrame":
        check_version(instance, where)
    while errors and errors[-1].startswith(where + ":"):
        found.append(errors.pop())
    size = len(json.dumps(instance, ensure_ascii=False, separators=(",", ":")).encode())
    if limit is not None and size > limit:
        found.append(f"{where}: {size} bytes, over {limit}")
    if case["valid"]:
        errors.extend(reversed(found))
    elif not found:
        errors.append(f"{where}: expected to break a rule ({case['why']}), but conforms")


def check_protocol():
    """Validate each complete frame in PROTOCOL.md's JSON examples."""
    text = (ROOT / "PROTOCOL.md").read_text()
    # Appendix C uses the names of designs that are not part of the protocol yet.
    proposals = text.index("## Appendix C")
    decoder = json.JSONDecoder()
    for block in re.finditer(r"```jsonc?\n(.*?)```", text, re.S):
        line = text[: block.start()].count("\n") + 1
        lines = block.group(1).splitlines()
        body = "\n".join("" if l.strip().startswith("//") else l for l in lines)
        requests = {}
        for start in (m.start() for m in re.finditer(r"^\s*\{", body, re.M)):
            try:
                frame, _ = decoder.raw_decode(body, start + body[start:].index("{"))
            except json.JSONDecodeError:
                continue  # an elided example, such as one with "..."
            where = f"PROTOCOL.md:{line}"
            if block.start() < proposals:
                check_names(frame, where)
            check_version(frame, where)
            if "method" in frame and "id" in frame:
                requests[frame["id"]] = frame["method"]
                check(frame, "ClientRequest", where)
            elif "method" in frame:
                client = frame["method"] in ("activity", "ping") and "from" not in frame.get("params", {})
                check(frame, "ClientNotification" if client else "ServerNotification", where)
            elif "push_id" in frame or "unread" in frame:
                check(frame, "PushPayload", where)
            elif "result" in frame or "error" in frame:
                check(frame, "ServerFrame", where)
                if frame.get("id") in requests:
                    check_result(requests[frame["id"]], frame, where)


check_fixtures()
check_protocol()
for error in errors:
    print(error)
print(", ".join(f"{n} checks in {s}" for s, n in sorted(checked.items())) + f", {len(errors)} errors")
sys.exit(1 if errors else 0)
