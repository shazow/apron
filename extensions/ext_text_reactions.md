# `ext:text_reactions`

Adds text reactions: short labels, such as `<Accept>`, that clients show as
text in place of an emoji.

**This extension is for clients only. It has no data, and servers don't
advertise it. Clients follow it with any server. Servers accept text
reactions as server policy allows ([§4.7](../PROTOCOL.md#47-reactions)).**

```jsonc
// -> Carol reacts with a text reaction
{"method": "reactions", "id": "c21", "params": {"message_id": "1724803200061", "emojis": ["<Accept>"]}}
// <- (broadcast)
{
  "method": "reactions", "params": {
    "log_id": "1724803312020", "message_id": "1724803200061", "room_id": "general",
    "reactions": [{"from": {"user_id": "carol", "name": "Carol"}, "emojis": ["<Accept>"]}]
  }
}
```

Clients show this reaction as the label "Accept", with a count of 1, in place
of an emoji.

- A text reaction is a reaction entry ([§4.7](../PROTOCOL.md#47-reactions))
  that is `<`, a text, and `>`.
- The text is not empty. It does not contain `<`, `>`, or control
  characters, and does not start or end with whitespace.
- A bridge maps a custom emoji written as `<:name:id>` or `<a:name:id>`, such
  as from Discord, to an [`ext:emoji`](ext_emoji.md) key, and does not pass it
  through.
- Clients show a text reaction as its text, without the brackets, in place of
  an emoji.
- Clients show the text on one line, as plain text: they don't render
  markdown, custom emoji, mentions, or links in it. They collapse each run of
  whitespace to one space.
- Clients ignore bidirectional overrides in the text, as in other strings
  that users write ([§3.5.2](../PROTOCOL.md#352-rendering)).
- Clients MAY cut a long text with an ellipsis, and show the whole entry in
  its hover text.
- Clients compare text reactions as other entries, brackets and case
  included ([§4.7](../PROTOCOL.md#47-reactions)). So `<Accept>` and
  `<accept>` are different entries.
- A suggested entry of [`ext:suggest_reactions`](ext_suggest_reactions.md)
  can be a text reaction. Clients still show its label as that extension
  says, not in place of the text.
- Without the extension, clients show a text reaction as a key that they do
  not support: a placeholder, with the entry as its hover text
  ([§4.7](../PROTOCOL.md#47-reactions)).
