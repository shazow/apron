# Fancy reactions

**Status**: Work in progress. Nothing is built. It depends on a
[planned revision of §4.7](#the-planned-reactions-revision), which is not yet
in [PROTOCOL.md](../PROTOCOL.md#47-reactions), and on
[draft additions](#draft-additions-to-extsuggest_reactions) to
[`ext:suggest_reactions`](../extensions/ext_suggest_reactions.md).

**Can reactions carry polls, votes, buttons, and free answers, and still
work in clients that only know emoji?** Yes. Every choice is an emoji
reaction, and the message, or its room, says what each emoji means. A free
answer is a reply. Clients that know a style show it natively, such as a poll
as one bar per option. Other clients show the emoji as reactions, and their
users can still take part.

## How it works

1. The sender attaches suggestions to a message, with a style, such as
   `"poll"` ([draft additions](#draft-additions-to-extsuggest_reactions)).
   Each suggestion is an emoji, with the option that it stands for. A room
   can hold default suggestions for its messages. A message can instead ask
   for replies, as [write-in options](#freeform-answers).
2. Clients that know the style show it, such as a poll's bars. Other clients
   show the suggested emoji as reactions.
3. A user chooses an option. The client sends one `reactions` request
   ([revision](#the-planned-reactions-revision)), such as the new vote and
   the removal of the old one.
4. A client that showed the option's label adds `option` to the entry. The
   entry then records that the user knew what they chose.
5. Whoever counts the choices, such as a bot, checks the `from` and the
   `option` of each entry. A bot gets the entries as in
   [Acting on reactions](bot.md#acting-on-reactions).

## Buttons

A bot asks Bob to accept or decline. Clients that know style `"buttons"`
show Bob the buttons Accept and Decline. Other clients show ✅ and ❌ as
reactions.

```jsonc
// <- the bot asks Bob in a reply to his post. Only Bob is offered the buttons.
{
  "method": "message", "params": {
    "message_id": "1724803200057", "log_id": "1724803200057", "room_id": "general",
    "from": {"user_id": "publicist", "name": "Publicist"},
    "reply_to": {"message_id": "1724803200042"},
    "body": {
      "text": "@bob Your post was proposed for publishing by @alice. React with ✅ to accept, or ❌ to decline.",
      "format": "markdown", "mentions": ["bob"]
    },
    "ext": {"suggest_reactions": {
      "style": "buttons", "scope": "mentioned", "max": 1,
      "reactions": [
        {"emoji": "✅", "option": "accept", "label": "Accept"},
        {"emoji": "❌", "option": "decline", "label": "Decline"}
      ]
    }}
  }
}
// -> Bob taps Accept. His client showed the label, so it adds the option.
{"method": "reactions", "id": "c18", "params": {"message_id": "1724803200057", "reactions": [{"emoji": "✅", "option": "accept"}]}}
// <- (broadcast)
{
  "method": "reactions", "params": {
    "log_id": "1724803312030", "message_id": "1724803200057", "room_id": "general",
    "reactions": [{"from": {"user_id": "bob", "name": "Bob"}, "emoji": "✅", "option": "accept"}]
  }
}
// <-
{"id": "c18", "result": {}}
```

- The bot acts on the entry: its `from` is Bob, and its `option` matches the
  suggestion for ✅.
- A ✅ from a client that does not know the style has no `option`. It still
  counts as a ✅, but the bot does not know that Bob saw "Accept". The bot
  can ask him to confirm.
- If Bob then taps Decline, his client sends ❌ with `"option": "decline"`
  and the removal of ✅ in one request, because of `max: 1`.

## Polls

```jsonc
// <- Alice's poll
{
  "method": "message", "params": {
    "message_id": "1724803400000", "log_id": "1724803400000", "room_id": "general",
    "from": {"user_id": "alice", "name": "Alice"},
    "body": {"text": "Lunch on Friday? 1️⃣ Tacos, 2️⃣ Pizza, 3️⃣ Ramen"},
    "ext": {"suggest_reactions": {
      "style": "poll", "max": 1,
      "reactions": [
        {"emoji": "1️⃣", "option": "tacos", "label": "Tacos"},
        {"emoji": "2️⃣", "option": "pizza", "label": "Pizza"},
        {"emoji": "3️⃣", "option": "ramen", "label": "Ramen"}
      ]
    }}
  }
}
// -> Carol changes her vote from Tacos to Ramen
{
  "method": "reactions", "id": "c31", "params": {
    "message_id": "1724803400000",
    "reactions": [{"emoji": "3️⃣", "option": "ramen"}, {"emoji": "1️⃣", "removed": true}]
  }
}
// <- (broadcast) one record with both entries
{
  "method": "reactions", "params": {
    "log_id": "1724803400120", "message_id": "1724803400000", "room_id": "general",
    "reactions": [
      {"from": {"user_id": "carol", "name": "Carol"}, "emoji": "3️⃣", "option": "ramen"},
      {"from": {"user_id": "carol", "name": "Carol"}, "emoji": "1️⃣", "removed": true}
    ]
  }
}
// <-
{"id": "c31", "result": {}}
```

- Clients that know style `"poll"` show one line for each option, with its
  label and its count as a bar. Other clients show 1️⃣, 2️⃣, and 3️⃣ as
  reactions.
- Write the options in the text too, as `ext:suggest_reactions` says, so
  that the poll reads the same without it.

Alice closes the poll by saving the message with `closed: true`. A save
replaces `suggest_reactions` whole ([§4.13](../PROTOCOL.md#413-ext)), so it
carries the options again:

```jsonc
// ->
{
  "method": "message", "id": "c40", "params": {
    "message_id": "1724803400000", "room_id": "general",
    "body": {"text": "Lunch on Friday? 1️⃣ Tacos, 2️⃣ Pizza, 3️⃣ Ramen"},
    "ext": {"suggest_reactions": {
      "style": "poll", "max": 1, "closed": true,
      "reactions": [
        {"emoji": "1️⃣", "option": "tacos", "label": "Tacos"},
        {"emoji": "2️⃣", "option": "pizza", "label": "Pizza"},
        {"emoji": "3️⃣", "option": "ramen", "label": "Ramen"}
      ]
    }}
  }
}
```

Clients then stop offering the options, and keep showing the labels and
counts.

## Upvotes and downvotes

A room default gives every message in the room votes:

```jsonc
// <- the room, with its default suggestions
{
  "method": "room_update", "params": {
    "updated": [
      {
        "room_id": "ideas", "log_id": "1724803600000", "title": "Ideas",
        "latest_log_id": "1724803600000", "history_log_id": "1724800000000",
        "ext": {"suggest_reactions": {
          "style": "vote", "max": 1,
          "reactions": [
            {"emoji": "👍", "option": "up", "score": 1},
            {"emoji": "👎", "option": "down", "score": -1}
          ]
        }}
      }
    ]
  }
}
```

- An admin sets the default with `room_set`, as any other key of a room's
  `ext` ([`ext:access`](../extensions/ext_access.md#setting-the-rules)
  suggests that only admins and moderators change such keys).
- Clients that know style `"vote"` show ▲ net ▼ on each message. The net is
  the sum of the scores of the options that users hold. So 3 users with 👍
  and 1 with 👎 show as ▲ 2 ▼.
- Other clients show 👍 3 👎 1.
- A message with suggestions of its own, such as a poll, shows those in
  place of the room's.

## Freeform answers

A suggestion can ask for a number, such as a rating. The entry carries the
answer as `value`:

```jsonc
// <- Alice asks for ratings
{
  "method": "message", "params": {
    "message_id": "1724803800000", "log_id": "1724803800000", "room_id": "general",
    "from": {"user_id": "alice", "name": "Alice"},
    "body": {"text": "How was the offsite?"},
    "ext": {"suggest_reactions": {
      "reactions": [
        {"emoji": "⭐", "option": "rating", "label": "Rate 1–5", "input": "number", "min": 1, "max": 5}
      ]
    }}
  }
}
// -> Bob rates it 4
{"method": "reactions", "id": "c52", "params": {"message_id": "1724803800000", "reactions": [{"emoji": "⭐", "option": "rating", "value": 4}]}}
// <- (broadcast)
{
  "method": "reactions", "params": {
    "log_id": "1724803800150", "message_id": "1724803800000", "room_id": "general",
    "reactions": [{"from": {"user_id": "bob", "name": "Bob"}, "emoji": "⭐", "option": "rating", "value": 4}]
  }
}
// <-
{"id": "c52", "result": {}}
```

- The entry is still identified by its user and emoji, so each user has one
  answer.
- Sending the entry again with a new `value` changes the answer. The change
  is logged, and the entry keeps its place.
- Clients that know `input: "number"` show a summary, such as the average
  or a histogram.
- Other clients show ⭐ with its count. A ⭐ from their users counts as an
  answer without a value.

A write-in question takes its answers as replies
([§3.5.4](../PROTOCOL.md#354-references)), such as names for a new room:

```jsonc
// <- Alice's question. It has no preset options.
{
  "method": "message", "params": {
    "message_id": "1724803900000", "log_id": "1724803900000", "room_id": "general",
    "from": {"user_id": "alice", "name": "Alice"},
    "body": {"text": "What should we call the new room? Reply with a name, and 👍 the one you like."},
    "ext": {"suggest_reactions": {"style": "poll", "input": "reply", "vote": "👍", "max": 1}}
  }
}
// <- (broadcast) Bob's write-in, an ordinary reply
{
  "method": "message", "params": {
    "message_id": "1724803900040", "log_id": "1724803900040", "room_id": "general",
    "from": {"user_id": "bob", "name": "Bob"},
    "reply_to": {"message_id": "1724803900000"},
    "body": {"text": "Foo"}
  }
}
// -> Carol votes for Bob's write-in
{"method": "reactions", "id": "c61", "params": {"message_id": "1724803900040", "reactions": [{"emoji": "👍"}]}}
```

- Each reply to the question is a write-in option.
- A vote is a reaction with the `vote` emoji on a reply.
- Clients that know `input: "reply"` show a text box under the question.
  Submitting it posts a reply.
- They show each reply as an option, with its `vote` count as a bar, sorted
  by that count.
- Tapping an option reacts with the `vote` emoji on that reply.
- Other clients take part in full. Their users read the replies, reply with
  their own name, and react with 👍 on the one that they like.
- Write-ins are messages. Their authors edit and delete them, and moderation
  applies as to any message. Every client shows them.
- With `max: 1`, choosing an option also removes the user's `vote` reaction
  from the other replies. Each reply is its own message, so this takes one
  request for each reply.
- If a user holds more `vote` reactions anyway, clients count only the
  user's latest one among the replies, by the order in which the user began
  holding them.
- Without `vote`, the question asks for a single response. The replies are
  the answers, and clients that know `input: "reply"` show the text box.

Text as an entry's `value`, with identical values grouped as votes, was left
out: other clients could not see or add the names, and nobody could moderate
them.

## The planned reactions revision

This recipe assumes a planned revision of
[§4.7](../PROTOCOL.md#47-reactions), which is not yet in PROTOCOL.md:

- A reactions record carries one entry for each user and reaction, not one
  set for each user: `{"from": {…}, "emoji": "1️⃣"}`.
- A removal is the same entry with `"removed": true`.
- State is kept for each `(message_id, user_id, emoji)`.
- The field name is the kind of reaction, such as `emoji`. Clients skip an
  entry whose kind field they don't know.
- Clients show an `emoji` value that they can't render, such as a custom
  emoji key, as a placeholder, as today.
- A request adds or removes single entries. Several entries in one request
  are logged in one record.
- Reactions keep the order in which users began holding them.

The examples write a request's params as `message_id` and `reactions`, the
entries without `from`.

## Draft additions to `ext:suggest_reactions`

These additions to
[`ext:suggest_reactions`](../extensions/ext_suggest_reactions.md) are a
draft: they can still change, and they move into that extension once they
have proved themselves. The sections above show them in whole examples.

Adds styles, a limit on choices, closing, room defaults, informed choices,
and answers to suggested reactions.

```ts
class SuggestReactions {                 // message.ext.suggest_reactions, room.ext.suggest_reactions
  reactions?: Suggestion[];              // the suggested entries, in the order to show them
  style?: "buttons" | "poll" | "vote";   // how clients that know it show the suggestions
  scope?: "all" | "mentioned" = "all";   // who is offered them, as today
  max?: number;                          // the most options that one user's choice counts
  closed?: boolean = false;              // the options are no longer offered
  input?: "reply";                       // replies to the message are its answers or write-in options
  vote?: string;                         // the emoji that votes for a reply
}

class Suggestion {
  emoji: string;                         // the reaction (§4.7)
  option?: string;                       // a short ID that the sender chooses, such as "accept" or "tacos"
  label?: string;                        // short plain text
  score?: number;                        // for style "vote"
  input?: "number";                      // what the option asks for beyond the reaction
  min?: number;                          // the lowest value, for input "number"
  max?: number;                          // the highest value, for input "number"
}
```

- `reactions` replaces `emojis` and `labels`.
- `style` defines how clients that know it show the suggestions:
  - `"buttons"` shows native toggle buttons.
  - `"poll"` shows one line for each option, with its count as a bar.
  - `"vote"` shows up and down controls, with the net score.
- Clients show the suggestions of a style that they don't know as without
  `style`.
- With `max: 1`, choosing an option sends, in one request, the new entry and
  the removal of the user's other suggested entries.
- If a user holds more than `max` options anyway, clients count only the
  user's latest ones, by the order in which the user began holding them. (So
  every client agrees on the result.)
- With `closed: true`, clients stop offering the options. They keep showing
  the labels and counts. (Clearing `suggest_reactions` also ends the
  suggestions, but drops the labels.)
- A room's `ext.suggest_reactions` ([§4.13](../PROTOCOL.md#413-ext)) applies
  to every message in the room that has none of its own.
- A message's own suggestions replace the room's.
- `scope` stays as today.

Informed choice:

- A client that showed an option's label adds `option` to the entry:
  `{"from": {…}, "emoji": "✅", "option": "accept"}`.
- An entry is still identified by its user and emoji. An entry without
  `option` still counts in the plain totals.
- An entry whose `option` does not match the suggestion for its emoji counts
  as if it had no `option`.
- Whoever acts on the choice, such as a bot, acts only on entries whose
  `option` matches the current suggestion for that emoji. It can ask the
  other users to confirm.
- Adding `option` to an entry that the user already holds is a change, and
  is logged. The entry keeps its place.
- `option` also keeps a choice's meaning if the sender later edits the
  suggestions.

Answers:

- An entry can carry `value`, a number, when its suggestion has
  `input: "number"`.
- `min` and `max` are inclusive.
- A `value` outside `min`..`max` counts as if the entry had no value.
- A `value` on an entry whose suggestion does not have `input: "number"`
  counts as if the entry had no value.
- The replies to a message are the messages whose `reply_to` refers to it.
- With `input: "reply"` and `vote`, clients show the replies as options,
  counted by their `vote` reactions.
- `max` applies to `vote` reactions across the replies.

## Open questions

1. **The §4.7 revision.** How is the break gated? During a transition, one
   record could carry the old `emojis` sets after the new entries. Clients
   that know only today's `emojis` and `labels` offer no suggestions without
   them, so senders could also send both for a while.
2. **Server enforcement of `max` and `scope`.** The extension is for clients
   only, so today only whoever counts enforces them. A server that knows it
   could refuse an entry as `denied`.
3. **`ext:text_reactions`.** Does it retire in favor of buttons backed by
   emoji?
4. **Names:** the style values, `option`, `score`, `input`, `value`, and
   `vote`.
5. **Room defaults.** Should a room's suggestions and a message's own merge,
   instead of the message's replacing the room's?
6. **Two kinds of `reactions`.** The field holds suggestions in
   `suggest_reactions`, and entries with `from` in a reactions record. Should
   one of them have a distinct name?
7. **Kind fields.** Which fields of an entry are its kind, such as `emoji`,
   and which change it, such as `option`, `value`, and `removed`? Clients
   need to tell them apart to skip an entry whose kind field they don't
   know.
8. **Where `option` lives.** Servers store entries and can drop unknown
   keys, but `ext:suggest_reactions` is for clients only. Does `option`
   become a core field of the revision, or go under `ext`?
9. **Informed votes.** The options of style `"vote"` have no label. Does a
   vote client add `option`?
10. **Relabelling.** An edit that keeps an `option` but changes its label
    still matches the entries made under the old label. Do they still count
    as informed?
11. **Entries after closing.** Do entries added after `closed: true`, such
    as from clients that don't know it, count in the shown totals?
12. **Other kinds of `value`.** Does `value` take types beyond numbers, such
    as a date or a choice from a list?
13. **Where `value` lives.** As with `option`, does `value` become a core
    field of the revision, or go under `ext`?
14. **Name clashes.** `max` has three meanings: the most options, the most
    `vote` reactions across the replies, and the highest value in
    `Suggestion`. `input` is in two objects, with different values. `vote`
    is both a field and a style value. Which of them need distinct names?
15. **Preset and write-in options.** How do preset options, the suggested
    emoji on the question, and write-in replies combine in one poll?
16. **Whole numbers and one bound.** Is a `value` always a whole number?
    What range applies when only `min` or only `max` is given?
17. **Threads for write-ins.** Replies can be spread through a busy room.
    The protocol cannot list a message's replies, so a client loads history
    to find them. Replies in other rooms can also refer to the question.
    Should a write-in question start a
    [thread](../PROTOCOL.md#424-creating-and-editing) for its replies?
18. **Switching write-in votes.** With `max: 1`, switching a vote takes one
    request for each reply, so the switch is not atomic. Other clients can
    briefly see two votes.
19. **Other fields on a write-in question.** What do `scope`, `closed`, room
    defaults, and `option` mean for a write-in question? Does `closed` stop
    the text box? Do replies that aren't answers, such as "great idea",
    count as write-ins?

## Limits

- **Votes are not anonymous.** Every entry carries its `from`.
- A `value` is public, as every entry is.
- Free text is never a reaction's value. It goes in a reply.
- A client that does not know `max` can hold more options than `max`.
  Clients agree only to count the latest ones.
- `closed` and `scope` are advice to clients.
- A reaction with an emoji that is not suggested is an ordinary reaction.
- Who may react at all in a room is the `reactions` rule of
  [`ext:access`](../extensions/ext_access.md). Rate limits stay with
  [`ext:limits`](../extensions/ext_limits.md).
