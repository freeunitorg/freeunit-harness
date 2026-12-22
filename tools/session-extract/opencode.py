#!/usr/bin/env python3
"""OpenCode sqlite -> one normalized line per session. Usage: opencode.py [session id | --all] [--db FILE]; default: newest.

Reads both stores: OpenCode 2 (tables session_v2, session_message, session_part; checked with 2.6.7) and OpenCode 1
(session, message, part). A database that went through the upgrade can hold both; a session id found in the v2 tables is
read from there. The database is --db, else $OPENCODE_DB, else ~/.local/share/opencode/opencode.db.
Tokens and cost come from the session row, so read the row. In v1 they equal the sum over the assistant messages (checked
2026-10-07); in v2 they also count the request that names the session, so they can be higher than that sum.
The line holds no transcript text. tools/model-quorum imports read() to get at the text of the sessions it started."""
import json, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import common

COLS = "directory, time_created, time_updated, model, cost, tokens_input, tokens_output, tokens_cache_read"


def connect(path=None):
    path = path or os.environ.get("OPENCODE_DB") or os.path.expanduser("~/.local/share/opencode/opencode.db")
    if not os.path.isfile(path): sys.exit(f"no OpenCode database at {path}")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def stores(con):
    """The session tables this database has, the v2 one first."""
    have = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
    return [t for t in ("session_v2", "session") if t in have]


def session_ids(con):
    """Every session id, newest first."""
    found = {}
    for t in stores(con):
        for sid, at in con.execute(f"select id, time_created from {t}"): found.setdefault(sid, at)
    return sorted(found, key=found.get, reverse=True)


def read(con, sid):
    """One session in one shape for both stores, or None. messages: the user and assistant messages in
    order, each {role, model, finish, error, parts}; a part is {type, text} or {type: "tool", tool, input, status}."""
    for table in stores(con):
        row = con.execute(f"select {COLS} from {table} where id=?", (sid,)).fetchone()
        if row: break
    else: return None
    v2 = table == "session_v2"
    try: m = json.loads(row[3] or "{}")
    except ValueError: m = {}
    s = {"id": sid, "directory": row[0], "start": row[1], "end": row[2], "cost": row[4] or 0, "outcome": None,
         "model": f"{m.get('providerID')}/{m.get('id')}" if m.get("id") else None,
         "tokens": {"in": row[5], "out": row[6], "cache_read": row[7]}, "messages": []}
    if v2:
        s["outcome"] = con.execute("select idle_outcome from session_v2 where id=?", (sid,)).fetchone()[0]
        msgs = con.execute("select id, type, data from session_message where session_id=? and type in ('user', 'assistant') order by seq", (sid,))
        parts = "select data from session_part where message_id=? order by ordinal"
    else:
        msgs = con.execute("select id, json_extract(data,'$.role'), data from message where session_id=? order by time_created, id", (sid,))
        parts = "select data from part where message_id=? order by id"
    for mid, role, data in msgs.fetchall():
        d = json.loads(data); ref = d.get("model") or {}
        out = {"role": role, "model": f"{ref.get('providerID')}/{ref.get('id')}" if v2 else f"{d.get('providerID')}/{d.get('modelID')}",
               "finish": d.get("finish"), "error": d.get("error"), "parts": []}
        if v2 and role == "user": out["parts"].append({"type": "text", "text": d.get("text") or ""})
        for (pd,) in con.execute(parts, (mid,)):
            p = json.loads(pd); st = p.get("state") or {}
            if p.get("type") == "tool":
                inp = st.get("input")                              # v2 keeps a partial input as a string while it streams
                out["parts"].append({"type": "tool", "tool": p.get("name" if v2 else "tool") or "?",
                                     "input": inp if isinstance(inp, dict) else {}, "status": st.get("status")})
            elif p.get("type") in ("text", "reasoning"): out["parts"].append({"type": p["type"], "text": p.get("text") or ""})
        s["messages"].append(out)
    return s


def record(s):
    rec = common.new("opencode", "opencode-db", s["id"])
    rec["cwd"] = common.cwd_class(s["directory"]); rec["start"], rec["end"] = common.iso(s["start"]), common.iso(s["end"])
    if s["model"]: rec["models"][s["model"]] += 0
    rec["cost_usd"] = round(s["cost"], 4); rec["tokens"] = s["tokens"]
    for m in s["messages"]:
        if m["role"] == "assistant": rec["turns"] += 1; rec["models"][m["model"]] += 1
        for p in m["parts"]:
            if p["type"] == "text": common.scan(rec, p["text"])
            elif p["type"] == "tool":
                rec["tools"][p["tool"]] += 1; path = p["input"].get("filePath") or p["input"].get("path")
                if isinstance(path, str) and p["tool"] not in ("glob", "grep"): common.note_file(rec, os.path.join(s["directory"] or "", path))
                common.scan(rec, json.dumps(p["input"]))
                if p["status"] == "error": rec["markers"]["tool_errors"] += 1
    return rec


def main(argv):
    db = None
    if "--db" in argv:
        i = argv.index("--db")
        if i + 1 == len(argv): sys.exit("--db needs a file")
        db = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    con = connect(db); arg = argv[0] if argv else None
    for sid in session_ids(con)[:None if arg == "--all" else 1] if arg in (None, "--all") else [arg]:
        s = read(con, sid)
        if not s: sys.exit(f"no session {sid}")
        common.emit(record(s))


if __name__ == "__main__": main(sys.argv[1:])
