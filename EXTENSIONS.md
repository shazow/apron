# Apron Extensions

Extensions add optional features beyond what [PROTOCOL.md](PROTOCOL.md)
defines. This page lists extensions in common use, so that clients and
servers who do not know about each other can benefit from implementing the
same extensions.

- Each extension's heading is the capability that the server advertises.
- Clients use an extension only while the latest `server` frame lists its
  capability, unless the extension says otherwise.
- An extension keeps its data under its name in `ext`
  ([§4.13](PROTOCOL.md#413-ext)).
- Clients ignore a field whose value has the wrong type, and use its default.
- Each extension says what clients do without it.

Each extension has its own file in [extensions/](extensions/):

- [`ext:settings`](extensions/ext_settings.md): Adds server-wide settings to the
  `server` frame, so that clients offer only the controls that work.
- [`ext:limits`](extensions/ext_limits.md): Adds a category, `data.ext.limits`,
  to `retry_after` errors ([§1.1](PROTOCOL.md#11-envelope-and-replies)), so that
  clients hold back every request that the same limit counts, rather than send
  each one to be refused.
- [`ext:media`](extensions/ext_media.md): Adds the server's media origins and
  file limits to the `server` frame, so that clients load media from them and
  fit a file before they upload it.
- [`ext:permissions`](extensions/ext_permissions.md): Adds the user's
  permissions to `you` ([§3.3](PROTOCOL.md#33-identity)), so that clients offer
  only the controls that the user may use.
- [`ext:access`](extensions/ext_access.md) (draft): Adds rules for who may see
  and write in a room ([§3.4](PROTOCOL.md#34-rooms)), such as an announcements
  room where only admins post and everyone can react.
- [`ext:command_list`](extensions/ext_command_list.md): Adds the
  `ext:command_list` request, which returns the commands
  ([§4.1](PROTOCOL.md#41-command)) that the user can use.
- [`ext:bio`](extensions/ext_bio.md): Adds a short bio to user objects
  ([§3.3](PROTOCOL.md#33-identity)), such as what the user works on.
- [`ext:emoji`](extensions/ext_emoji.md): Adds custom emoji: images that the
  server defines, and that users write as `:name:` in reactions and text.
- [`ext:markdown`](extensions/ext_markdown.md): Adds a common syntax for
  extensions to `"markdown"` text ([§3.5.2](PROTOCOL.md#352-rendering)), so
  that clients that implement the same extension render and write it the same
  way.
- [`ext:editors`](extensions/ext_editors.md): Lets the sender of a message share
  the editing of its text with the users that it mentions, such as a list that
  the people in it keep up to date.
- [`ext:oauth`](extensions/ext_oauth.md): Adds the standard OAuth 2.1 and OpenID
  Connect parts that external sign-in
  ([§4.12](PROTOCOL.md#412-external-sign-in)) leaves out.
- [`ext:auth_external`](extensions/ext_auth_external.md): Lists the ways that a
  server's external sign-in ([§4.12](PROTOCOL.md#412-external-sign-in)) can go,
  such as "GitHub" and "Google", and lets a client send the user's choice with
  the begin.
- [`ext:push_filters`](extensions/ext_push_filters.md): Adds filters to a push
  registration's triggers ([§4.9.2](PROTOCOL.md#492-triggers)), so that a
  registration selects only the reactions that it needs, also from public
  rooms that the user has not joined.
- [`ext:suggest_reactions`](extensions/ext_suggest_reactions.md): Lets the
  sender of a message suggest reactions to it, so that a reader can answer
  with one tap.
- [`ext:text_reactions`](extensions/ext_text_reactions.md) (draft): Adds text
  reactions: short labels, such as `[Accept]`, that clients show as text in
  place of an emoji.
