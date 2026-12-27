---
draft: true
---

# `ext:access`

**Status**: Under consideration. Discussion and comments appreciated.

Adds rules for who may see and write in a room
([§3.4](../PROTOCOL.md#34-rooms)), such as an announcements room where only
admins post and everyone can react.

```jsonc
// <- a read-only room: only admins write in it, and everyone reacts
{
  "method": "room_update", "params": {
    "updated": [
      {
        "room_id": "news", "log_id": "1724803600000", "title": "News",
        "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
        "ext": {"access": {"rules": {
          "write": {"roles": ["admin"]},
          "reactions": {"roles": ["*"]}
        }}}
      }
    ]
  }
}
// -> Bob posts in it
{"method": "message", "id": "c80", "params": {"room_id": "news", "body": {"text": "Congratulations!"}}}
// <-
{"id": "c80", "error": {"code": -32001, "message": "Only admins can post in News", "data": {"ext": {"access": {"kind": "message"}}}}}
```

```jsonc
// a more complete room: admins and Alice post in it, moderators can also change its title,
// everyone reacts, and everyone replies in the threads that admins and Alice start
{
  "room_id": "news", "log_id": "1724803600000", "title": "News",
  "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
  "ext": {"access": {
    "rules": {
      "write": {"roles": ["admin"], "user_ids": ["alice"]},
      "reactions": {"roles": ["*"]},
      "room_set.title": {"roles": ["admin", "moderator"], "user_ids": ["alice"]}
    },
    "child_rules": {
      "write": {"roles": ["admin"], "user_ids": ["alice"]},
      "message": {"roles": ["*"]},
      "reactions": {"roles": ["*"]}
    }
  }}
}
```

```ts
class Access {                  // room.ext.access
  rules?: Rules = {};
  child_rules?: Rules;          // copied into new threads as their rules; absent: rules (Threads)
  follow_parent?: boolean = false;  // on a thread: gets later changes to the parent's child_rules
}

type Rules = {
  [kind in
    | "read"                    // seeing and joining the room (Reading)
    | "write"                   // every write, except where a rule below replaces it

    // kinds of write
    | "message"                 // also edits, moves, and deletes (§4.4)
    | "reactions"
    | "room_set"                // also starting a thread (§4.2.4)

    // Narrow field access control, servers MAY implement these
    | "message.body.mentions"
    | "message.body.embeds"
    | "message.reply_to"
    | "message.ext"
    | `message.ext.${string}`   // one key of ext, such as "message.ext.irc"
    | "room_set.title"
    | "room_set.description"
    | "room_set.ext"
    | `room_set.ext.${string}`  // one key of ext, such as "room_set.ext.irc"
  ]?: {                         // a user matches if either list matches
    roles?: string[] = [];      // "*" matches every user
    user_ids?: string[] = [];
  }
};
```

- The rules tell clients which refusals to expect. What the server allows is
  server policy.
- The rule for a write is the rule for its kind. Without one, it is `write`.
  Without either, every user matches.
- A kind's rule replaces `write`, and does not add to it.
- `write` does not cover `read`. A `write` rule alone leaves a room visible to
  everyone, so a room that only moderators may see needs a `read` rule.
- When the server refuses a write because the user does not match the rule,
  the error is `denied`. Its `data.ext.access.kind` is the kind of the write,
  or the key of the field rule that refused it, such as `room_set.title`. Its
  `message` says who may make the write, for people.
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
    deleting or moving another user's message (`delete_any` and `move_any` in
    [`ext:permissions`](ext_permissions.md)).
- A match does not replace the server's other permissions, such as `write` in
  [`ext:permissions`](ext_permissions.md).
- The rules do not cover `command`. The server applies them to what a command
  writes as the user.

## Threads

```jsonc
// a threads-only room: only admins write in it, and everyone can start threads and write in them
{
  "room_id": "projects", "log_id": "1724803600000", "title": "Projects",
  "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
  "ext": {"access": {
    "rules": {"write": {"roles": ["admin"]}},
    "child_rules": {"write": {"roles": ["*"]}}
  }}
}
// a thread that Bob started in it
{
  "room_id": "1724803700000", "log_id": "1724803700000",
  "parent_room_id": "projects", "title": "Garden",
  "latest_log_id": "1724803700001", "history_log_id": "1724803700000",
  "ext": {"access": {"rules": {"write": {"roles": ["*"]}}, "follow_parent": true}}
}
```

- A new thread gets a copy of its parent's `child_rules` as its `rules`. If
  `child_rules` is absent, it gets a copy of its parent's `rules` instead.
- An empty `child_rules` is not absent: new threads then have no rules.
- Starting a thread is a `room_set`
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)) in the new thread. The
  server checks it against the `rules` that the thread would get.
- A new thread has `follow_parent: true`.
- When the rules that the parent gives new threads change, the server copies
  them into each of its threads with `follow_parent: true`.
- A change that sets a thread's own `rules` removes `follow_parent`.
- A change that sets `follow_parent: true` without `rules` makes the thread
  follow its parent again. The server copies the parent's current rules for
  new threads into the thread.
- The server refuses a change that sets both a thread's `rules` and
  `follow_parent: true`, unless those `rules` are the parent's current rules
  for new threads, as `invalid_params`. The error says to leave out
  `follow_parent` to set the thread's own rules, or to leave out `rules` to
  follow the parent.
- Clients MAY show whether a thread follows its parent.

## Reading

```jsonc
// a room that only admins, moderators, and Alice see and join; Bob's room_list leaves it out
{
  "room_id": "mods", "log_id": "1724803600000", "title": "Mods",
  "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
  "ext": {"access": {"rules": {"read": {"roles": ["admin", "moderator"], "user_ids": ["alice"]}}}}
}
```

- A room is hidden from a user who does not match its `read` rule. The server
  leaves it out of the user's listings, history, deliveries, and pushes.
- The server refuses every write by such a user in the room, even one that
  does not need a match.
- A user who matches can see the room and join it, unless it has
  `private: true`.
- On a room with `private: true`
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)), a user also needs a
  match to see the room or be added to it.
- A room without a `read` rule is as visible as without the extension.
- When a user stops matching, such as after losing a role, the server sends
  `room_update` with the room in `left` ([§4.2.3](../PROTOCOL.md#423-updates)).
- A user who cannot see a room cannot see its threads, whatever the threads'
  rules say.
- The server sends a `read` rule only on a room where it hides the room as
  above. (Otherwise clients would tell users that the room is hidden when it
  is not.)

## Field rules

- A server MAY support field rules. A field rule's key is the kind, a dot, and
  the path of a client field of the request. Under `ext`, the path can name
  one key ([§4.13](../PROTOCOL.md#413-ext)). A later version can add field
  rules.
- A write sets a field when it changes the field's value. A save resends every
  field ([§4.4](../PROTOCOL.md#44-edit)), so a rule for one field does not stop
  edits to the others.
- The rule for a write that sets a field is the room's most specific rule for
  it, such as `room_set.ext.irc`, then `room_set.ext`, then `room_set`, then
  `write`.
- A more specific rule replaces the less specific ones, and does not add to
  them.
- A write that sets several fields needs a match for each of them. Otherwise
  the server refuses all of it.

## Setting the rules

```jsonc
// -> an admin makes the room read-only
{
  "method": "room_set", "id": "c81", "params": {
    "room_id": "news",
    "ext": {"access": {"rules": {"write": {"roles": ["admin"]}, "reactions": {"roles": ["*"]}}}}
  }
}
// <-
{"id": "c81", "result": {"room_id": "news"}}
```

- Clients change the rules with `room_set`
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)), as any other `ext` key
  ([§4.13](../PROTOCOL.md#413-ext)). `ext.access` holds the complete new value.
  So clients can offer their own controls for the rules, on any server with
  the extension.
- Who may change `access` is server policy. Suggested convention: admins, and
  moderators where the room's `room_set` rule lists them. The server refuses
  the change from other users as `denied`. (Otherwise any user who may edit
  the room could change its rules.)
- A server MAY also offer a command ([§4.1](../PROTOCOL.md#41-command)).
  Suggested convention: `/room ext <key> [<json value>]`, such as
  `/room ext access {"rules": …}`. Without a value, it shows the current one.
- The server refuses a change to `access` that has a kind it does not
  support, such as a field rule, as `invalid_params`. (Otherwise clients would
  expect refusals that do not happen.)
- The server lists the role of its operators, such as `admin`
  ([§3.3.4](../PROTOCOL.md#334-roles)), in every rule that does not list
  `"*"`. (Otherwise operators could lock themselves out.)
- When a user's `user_id` changes ([§3.3.3](../PROTOCOL.md#333-changes)), the
  server updates the rules that list it.
- Suggested convention: where no field rule covers it, only admins and
  moderators change a key other than `access` in the `ext` of an existing
  room, even where the rules let other users edit the room. (Other extensions
  can keep settings there.)

## Clients

- Clients compare the `roles` and `user_id` in `you`
  ([§3.3](../PROTOCOL.md#33-identity)) with the rules. They offer only the
  writes whose rule the user matches, and the writes that do not need a match.
- Where clients do not offer to post, they SHOULD show who can. They still
  offer commands.
- Without the extension, clients offer every write, and handle `denied`.

## Examples

Each example is the `ext.access` of a room, from the simplest to the most
complete. The last one is of a thread.

```jsonc
// locked: only admins write, and new threads get a copy of these rules
"access": {
  "rules": {"write": {"roles": ["admin"]}}
}

// read-only: everyone reacts, and only admins post, start threads, and edit the room
"access": {
  "rules": {"write": {"roles": ["admin"]}, "reactions": {"roles": ["*"]}}
}

// selected posters: admins and Alice post, only admins edit the room and start threads, and everyone reacts
"access": {
  "rules": {
    "write": {"roles": ["admin"]},
    "message": {"roles": ["admin"], "user_ids": ["alice"]},
    "reactions": {"roles": ["*"]}
  }
}

// threads only: only admins write in the room, and everyone starts threads and writes in them
"access": {
  "rules": {"write": {"roles": ["admin"]}},
  "child_rules": {"write": {"roles": ["*"]}}
}

// announcements with open discussion: only admins post and start threads, everyone reacts, and everyone replies in threads
"access": {
  "rules": {"write": {"roles": ["admin"]}, "reactions": {"roles": ["*"]}},
  "child_rules": {
    "write": {"roles": ["admin"]},
    "message": {"roles": ["*"]},
    "reactions": {"roles": ["*"]}
  }
}

// hidden: only admins, moderators, and Alice see the room and join it, and each of them may write
"access": {
  "rules": {"read": {"roles": ["admin", "moderator"], "user_ids": ["alice"]}}
}

// read-only, where moderators can also change the title (a field rule)
"access": {
  "rules": {
    "write": {"roles": ["admin"]},
    "room_set.title": {"roles": ["admin", "moderator"]},
    "reactions": {"roles": ["*"]}
  }
}

// open, except that only admins and the IRC bridge change the room's IRC settings (a field rule for one ext key)
"access": {
  "rules": {"room_set.ext.irc": {"roles": ["admin"], "user_ids": ["irc_bridge"]}}
}

// one open thread in a locked room, after an admin changes the thread's rules: everyone posts and reacts in it
"access": {
  "rules": {
    "write": {"roles": ["admin"]},
    "message": {"roles": ["*"]},
    "reactions": {"roles": ["*"]}
  }
}
```
