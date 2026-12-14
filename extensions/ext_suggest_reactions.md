# `ext:suggest_reactions`

Lets the sender of a message suggest reactions to it, so that a reader can
answer with one tap.

**This extension is for clients only. Servers don't advertise it, and keep it
as any other `ext` of a message ([§4.13](../PROTOCOL.md#413-ext)). Clients
send it only to a server that advertises capability `ext`, and show it on
messages from any server.**

```jsonc
// <- a bot asks Bob in a reply to his post. Alice is not in mentions, so she is not offered the suggestions.
{
  "method": "message", "params": {
    "message_id": "1724803200057", "log_id": "1724803200057", "room_id": "general",
    "from": {"user_id": "publicist", "name": "Publicist"},
    "reply_to": {"message_id": "1724803200042"},
    "body": {
      "text": "@bob Your post was proposed for publishing by @alice. React with 👍 to accept, 👎 to decline, 🥷 to post the content anonymously.",
      "format": "markdown", "mentions": ["bob"]
    },
    "ext": {"suggest_reactions": {"emojis": ["👍", "👎", "🥷"], "scope": "mentioned", "labels": {"👍": "Publish", "👎": "Don't publish", "🥷": "Publish without my name"}}}
  }
}
// -> Bob chooses 🥷: his set on the message, with 🥷 added
{"method": "reactions", "id": "c18", "params": {"message_id": "1724803200057", "emojis": ["🥷"]}}
```

```ts
class SuggestReactions {                 // message.ext.suggest_reactions
  emojis: string[];                      // the suggested entries (§4.7), in the order to show them
  scope?: "all" | "mentioned" = "all";   // who is offered them
  labels?: {[entry: string]: string};    // what reacting with each entry means
}
```

- Each entry of `emojis` is a reaction entry, and clients compare entries as
  [§4.7](../PROTOCOL.md#47-reactions) says.
- Clients do not offer the suggestions if `emojis` is absent or is not an
  array. They ignore an entry that is not a string.
- Clients offer each entry once, in its first place in `emojis`.
- `scope` defines who is offered the suggestions:
  - `"all"` offers them to every user.
  - `"mentioned"` offers them only to the users in the message's current
    `body.mentions` ([§3.5.5](../PROTOCOL.md#355-mentions)).
  - A value that a client does not know offers them to no user.
- Clients offer the suggestions only where the user can react: with
  capability `reactions`, and where server policy does not refuse the user.
- `scope` limits only what clients offer, not who may react. A sender that
  counts reactions as answers, such as a bot, checks the `from` of each
  reaction itself. (Otherwise any user could answer for a mentioned user.)
- Each value of `labels` is a short plain text that says what reacting with
  its entry means, such as "Publish without my name".
- A label's entry is the entry of `emojis` that is the same entry as the
  label's property name. Clients ignore a label that has no entry in
  `emojis`.
- Clients ignore `labels` if it is not an object. They ignore a label whose
  value is not a string.
- Senders MUST NOT give two labels for the same entry. If a message does,
  clients MAY use any one of them.
- For a user who is offered the suggestions:
  - Clients show each suggested entry that no user has reacted with as a
    reaction with a count of 0. They show it apart from the reactions that
    users made, such as faded or monochrome.
  - Clients show the suggested entries first, in the order of `emojis`,
    whether or not users have reacted with them. The message's other
    reactions follow.
  - Once a user reacts with a suggested entry, clients show it as a reaction
    with its count, in the same place.
  - Clients show an entry's label with the entry, such as in its tooltip, in
    the list of who reacted, or in its accessible name.
  - Choosing a suggested entry sets the user's reactions
    ([§4.7](../PROTOCOL.md#47-reactions)) to the user's set with that entry
    added.
- Other users see the message's reactions as without the extension.
- The sender ends the suggestions by saving the message with
  `suggest_reactions` cleared ([§4.13](../PROTOCOL.md#413-ext)), such as when
  a bot has its answer.
- Senders SHOULD also write the choices in the message's text, as in the
  example, so that the message reads the same without the extension.
- Without the extension, clients show only the reactions that users made.
