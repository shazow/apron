# `ext:push_filters`

Adds filters to a push registration's triggers
([§4.9.2](../PROTOCOL.md#492-triggers)), so that a registration selects only
the reactions that it needs, also from public rooms that the user has not
joined.

```jsonc
// <- the server frame offers the trigger reactions for webhooks, and ext:push_filters
{
  "method": "server", "params": {
    "apron": 11, "capabilities": ["reactions", "ext:push_filters"], "auth": ["token"],
    "push": {
      "webhook": {"signature_keys": ["whpk_UGPbZjhyIvQnydGh/Q+Wb1vVexqu0D1rOnceurAF15k="], "triggers": ["mentions", "replies", "private", "reactions"]}
    }
  }
}
// -> a bot that publishes each 📣, and asks the author for consent on its own reply
{
  "method": "push_register", "id": "c40", "params": {
    "kind": "webhook", "url": "https://bot.example/apron", "triggers": ["reactions"],
    "ext": {"push_filters": {"reactions": {"emojis": ["📣"], "emojis_on_mine": ["👍", "👎", "🥷"], "all_public_rooms": true}}}
  }
}
// <-
{"id": "c40", "result": {"endpoint_id": "wh_4f2kQ9xT", "state": "verifying"}}
```

```ts
class PushFilters {                     // push_register params.ext.push_filters
  reactions?: {                         // filters of the trigger reactions
    emojis?: string[];                  // changes on any message that add or remove one of these
    emojis_on_mine?: string[];          // changes on the user's own messages that add or remove one of these
    all_public_rooms?: boolean = false; // also reaction sets in public rooms that the user has not joined
  };
}
```

- Each key of `push_filters` is a trigger.
- With `emojis`, `emojis_on_mine`, or both, the trigger `reactions` matches
  only a change that either of them selects:
  - `emojis` selects a change that adds one of `emojis` to a user's set, or
    removes one from it, on any message.
  - `emojis_on_mine` selects a change that adds one of `emojis_on_mine` to a
    user's set, or removes one from it, on a message of the user.
- A registration with an empty `emojis` or `emojis_on_mine` fails with
  `invalid_params`.
- With `all_public_rooms`, the trigger `reactions` also matches in public
  rooms that the user has not joined. A public room is a room that the user
  can see without joining it
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)), and that is not a
  thread of a private room.
- A registration depends on each of its filters. A registration with a
  filter that the server does not apply fails with `invalid_params`
  ([§1](../PROTOCOL.md#1-transport--framing)). The server does not apply a
  filter that it does not know, or a filter for a trigger that the
  registration does not list, or that the server ignores
  ([§4.9.2](../PROTOCOL.md#492-triggers)).
- Server policy decides who may use `all_public_rooms`, and on what terms,
  such as only accounts with the role `bot`, and only together with `emojis`
  or `emojis_on_mine` (otherwise each reaction in each public room calls the
  webhook).
- Without the extension, clients register `reactions` without filters, and
  pick out from each call the emoji and the messages that they want. They do
  not get reactions from rooms that the user has not joined.
