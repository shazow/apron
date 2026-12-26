---
draft: true
---

# `ext:access`

**Status**: Under consideration. Discussion and comments appreciated.

Adds rules for who may write in a room ([§3.4](../PROTOCOL.md#34-rooms)),
such as an announcements room where only admins post and everyone can react.

```jsonc
// <- an announcements room: admins and Alice post and start threads, and everyone reacts and replies in threads
{
  "method": "room_update", "params": {
    "updated": [
      {
        "room_id": "news", "log_id": "1724803600000", "title": "News",
        "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
        "ext": {"access": {
          "rules": {
            "default": {"roles": ["admin"], "user_ids": ["alice"]},
            "reactions": {"roles": ["*"]}
          },
          "inherit": {
            "default": {"roles": ["admin"], "user_ids": ["alice"]},
            "message": {"roles": ["*"]},
            "reactions": {"roles": ["*"]}
          }
        }}
      }
    ]
  }
}
// -> Bob posts in it
{"method": "message", "id": "c80", "params": {"room_id": "news", "body": {"text": "Congratulations!"}}}
// <-
{"id": "c80", "error": {"code": -32001, "message": "Only admins and Alice can post in News", "data": {"ext": {"access": {"kind": "message"}}}}}
```

```ts
class Access {                  // room.ext.access
  rules?: Rules = {};           // who may write in this room
  inherit?: Rules;              // the rules that new threads get; absent: a copy of rules
}

type Rules = {
  [kind in
    | "message"                 // new messages, and saves: edits, moves, and deletes (§4.4)
    | "reactions"               // changes to the user's reactions (§4.7)
    | "room_set"                // edits to the room (§4.2.4), and starting a thread
    | "default"                 // each kind above without a rule of its own; absent: every user matches
  ]?: {                         // a rule: a user matches if either list matches
    roles?: string[] = [];      // roles (§3.3.4); "*" matches every user
    user_ids?: string[] = [];
  }
};
```

- The rules tell clients which refusals to expect. What the server allows is
  server policy.
- The rule for a write is the room's rule for its kind, or else `default`.
  Without either, every user matches.
- A kind's own rule replaces `default`, and does not add to it.
- `default` covers only writes, of the other kinds in `Rules`.
- When the server refuses a write because the user does not match the rule,
  the error is `denied`. Its `data.ext.access.kind` is the kind of the write.
- `"*"` in `roles` also matches users without roles. Servers MUST NOT use
  `"*"` in `user_ids`, or assign it as a role.
- A move ([§4.4](../PROTOCOL.md#44-edit)) needs a match for `message` in both
  rooms.
- These writes do not need a match:
  - A user deletes their own message.
  - A user only removes their own reactions
    ([§4.7](../PROTOCOL.md#47-reactions)).
  - A user saves what [`ext:editors`](ext_editors.md) lets them save.
  - A user makes a change that the server allows as moderation, such as
    deleting or moving another user's message.
- A match does not replace the server's other permissions, such as `write` in
  [`ext:permissions`](ext_permissions.md).
- The rules do not cover reading or joining a room. `private`
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)) restricts both.
- The rules do not cover `command`. The server applies them to what a command
  writes as the user.
- If a later version splits a kind, the new kind falls back to the old kind
  before `default`. (Otherwise the new kind could be open in rooms that
  restrict the old one.)

## Threads

```jsonc
// a threads-only room: only admins write in it, and everyone can start threads and write in them
{
  "room_id": "projects", "log_id": "1724803600000", "title": "Projects",
  "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
  "ext": {"access": {
    "rules": {"default": {"roles": ["admin"]}},
    "inherit": {"default": {"roles": ["*"]}}
  }}
}
// a thread that Bob started in it
{
  "room_id": "1724803700000", "log_id": "1724803700000",
  "parent_room_id": "projects", "title": "Garden",
  "latest_log_id": "1724803700001", "history_log_id": "1724803700000",
  "ext": {"access": {"rules": {"default": {"roles": ["*"]}}}}
}
```

- A new thread gets a copy of its parent's `inherit` as its `rules`. If
  `inherit` is absent, it gets a copy of its parent's `rules` instead.
- An empty `inherit` is not absent: new threads then have no rules.
- Starting a thread is a `room_set`
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)) in the new thread. The
  server checks it against the `rules` that the thread would get.
- A later change to the parent's `access` does not change the thread's.

## Setting the rules

- Only the server sets `access`. It ignores `ext.access` in a `room_set`
  request. (Otherwise any user who may edit the room could change its rules.)
- Who sets the rules, and how, is server policy. Suggested convention: admins,
  and moderators where the room's `room_set` rule lists them, use the command
  ([§4.1](../PROTOCOL.md#41-command)) `/room ext <key> [<json value>]`, such as
  `/room ext access {"rules": …}`. Without a value, it shows the current one.
- The server lists the role of its operators, such as `admin`
  ([§3.3.4](../PROTOCOL.md#334-roles)), in every rule that does not list
  `"*"`. (Otherwise operators could lock themselves out.)
- When a user's `user_id` changes ([§3.3.3](../PROTOCOL.md#333-changes)), the
  server updates the rules that list it.
- Suggested convention: only admins and moderators change keys other than
  `access` in the `ext` of an existing room, even where the rules let other
  users edit the room. (Other extensions can keep settings there.)

## Clients

- Clients compare the `roles` and `user_id` in `you`
  ([§3.3](../PROTOCOL.md#33-identity)) with the rules. They offer only the
  writes whose rule the user matches, and the writes that do not need a match.
- Where clients do not offer to post, they SHOULD show who can. They still
  offer commands.
- Without the extension, clients offer every write, and handle `denied`.

## Examples

Each example is the `ext.access` of a room. The last one is of a thread.

```jsonc
// read-only: everyone reacts, and only admins post, start threads, and edit the room
"access": {
  "rules": {"default": {"roles": ["admin"]}, "reactions": {"roles": ["*"]}}
}

// selected posters: admins and Alice post, only admins edit the room and start threads, and everyone reacts
"access": {
  "rules": {
    "default": {"roles": ["admin"]},
    "message": {"roles": ["admin"], "user_ids": ["alice"]},
    "reactions": {"roles": ["*"]}
  }
}

// announcements with open discussion: only admins post and start threads, everyone reacts, and everyone replies in threads
"access": {
  "rules": {"default": {"roles": ["admin"]}, "reactions": {"roles": ["*"]}},
  "inherit": {
    "default": {"roles": ["admin"]},
    "message": {"roles": ["*"]},
    "reactions": {"roles": ["*"]}
  }
}

// threads only: only admins write in the room, and everyone starts threads and writes in them
"access": {
  "rules": {"default": {"roles": ["admin"]}},
  "inherit": {"default": {"roles": ["*"]}}
}

// locked: only admins write, and new threads get a copy of these rules
"access": {
  "rules": {"default": {"roles": ["admin"]}}
}

// one open thread in a locked room, after an admin changes the thread's rules: everyone posts and reacts in it
"access": {
  "rules": {
    "default": {"roles": ["admin"]},
    "message": {"roles": ["*"]},
    "reactions": {"roles": ["*"]}
  }
}
```
