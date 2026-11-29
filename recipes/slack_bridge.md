# Slack bridge

**Status**: Work in progress. Nothing here is built or tested, and the
[open questions](#open-questions) come first. Slack facts were checked on
2026-11-29.

**Can an Apron room and a Slack channel be one conversation, with each person
as themselves on both sides?** Mostly, with a bridge built on
[trusted federation](trusted_federation.md). People who link their Slack and
Apron accounts are **double puppeted**: their Slack messages show on Apron
from their own Apron account, and their Apron messages show on Slack as posted
by them. Everyone else shows on Apron as a remote user, and on Slack as the
bridge's bot with their name and server.

## How it works

The bridge takes one of two places, depending on where the conversation lives
([question 1](#open-questions)). The Slack side is the same in both.

When Slack hosts the channel, the bridge is the **owner**:

1. The bridge is an Apron server with a Slack adapter, such as the Go or
   Cloudflare server with hooks for the adapter. Each bridged channel is a
   room on it, with the channel ID as its `room_id`. Slack users are the
   bridge's own users, with their Slack user IDs, such as `U0BOB`.
2. The Slack app receives the channel's events, and the adapter writes each
   one as a record of the room.
3. An admin of an Apron server mirrors the room: `/remote invite` on the
   bridge, and `/remote connect` on the Apron server, as in trusted
   federation. Several Apron servers can mirror one channel.
4. When Alice has linked her accounts, the adapter writes her Slack message
   as from her remote user on the bridge, `alice@apron.example`, with
   `ext.remote`. The mirror writes a record of a remote user whose server is
   the mirror itself as its own user, so Apron shows the message from
   `alice`. Nothing new is on the wire.
5. An Apron user's write reaches the bridge as an act-as request through the
   link. The adapter posts it to Slack, records it, and answers the request.
6. Slack is the authority for the channel. A delete on Slack reaches every
   mirror, and an Apron moderator hides copies only for their own users.

When Apron hosts the room, the bridge is a **mirror**:

1. The Apron server invites the bridge, and the Slack channel is the bridge's
   mirror room.
2. The bridge reads the room through its link. A webhook call wakes it when
   the room changes (push kind `webhook`, protocol v11, in progress), so it
   can run serverless. It posts each record to Slack.
3. A Slack user's message is an act-as request through the link, from a
   remote user such as `U0BOB@bridge.example`. A linked user shows as a
   remote user too, beside their own Apron account: a link acts only as
   remote users ([question 3](#open-questions)).
4. Slack has already shown a Slack user's message when the Apron server
   answers. When the server refuses it, the bridge tells the author, such
   as with an ephemeral message, because the two sides now differ.

Linking accounts:

- The person proves their Apron account by signing in with the Apron server
  as an OpenID Connect provider
  ([§4.12](../PROTOCOL.md#412-external-sign-in), with
  [`ext:oauth`](../extensions/ext_oauth.md#identity-provider-optional)), or
  with a one-time code that the bridge posts in the room.
- They then authorize the Slack app with OAuth, which gives the bridge their
  Slack user token. Ask for the user scopes `chat:write`, `reactions:write`,
  and `files:write`, and no history scopes: the bridge reads with its bot
  token.
- Turn on Slack's token rotation (12-hour tokens). It cannot be turned off.
  Keep tokens encrypted with a key outside the database, and never log them.
- Either side can unlink. When a token is revoked or expires for good, the
  bridge posts for that person as the bot, and tells them once.

On the Slack side:

- The bridge posts for a linked person with their user token, and for anyone
  else with the bot token and `chat:write.customize`, with a name such as
  "Alice (apron.example)". Slack forbids impersonation, so a customized name
  always shows the person's server.
- Answer each Events API delivery within 3 seconds, and do the work after.
  Slack retries 3 times. Deduplicate by `event_id`.
- Recognize the bridge's own posts by the `ts` that each call returned, not
  by `bot_id`. Slack can deliver the event before the call returns, so post
  one message at a time in each channel, and hold the channel's events until
  the call returns.
- `chat.postMessage` takes no idempotency key. Keep an outbox, so that a post
  whose answer was lost is not sent again blindly.
- Only the token that posted a message can edit or delete it, so remember
  which token posted each `ts`.
- `message_changed` also arrives for unfurls. Send an edit only when the
  text, blocks, or files changed.

## Mapping

| Thing | Slack to Apron | Apron to Slack |
|---|---|---|
| Messages | A `message` event becomes a record (bridge as owner) or a `message` request through the link (bridge as mirror), with the channel and `ts` kept for the bridge. | `chat.postMessage` with the person's token, or with the bot and a customized name. Text over Slack's limit of about 4,000 characters is split. |
| Formatting | Read `rich_text` blocks rather than mrkdwn, and write Markdown. | Markdown goes as `markdown_text`, up to 12,000 characters. Headings, tables, and images degrade. |
| Edits | `message_changed` becomes a new snapshot. | `chat.update`, with the token that posted. Slack's edit window can refuse it. |
| Deletes | `message_deleted` becomes a tombstone. | `chat.delete`, with the token that posted. A moderator's delete of a Slack user's message stays on Apron only ([question 10](#open-questions)). |
| Reactions | `reaction_added` and `reaction_removed` set each person's reactions. Slack names, such as `thumbsup::skin-tone-2`, map to emoji. | `reactions.add` and `reactions.remove` with a linked person's token. People who have not linked share the bot's one reaction for each emoji. |
| Custom emoji | Slack's custom emoji belong to the workspace. | Keys go to Slack only where a custom emoji of the same name exists, and as text otherwise. |
| Threads | `thread_ts` becomes an Apron thread of the room, with the root's text as its title. | An Apron thread starts with a root message on Slack, and its messages go with `thread_ts`. Slack has no threads of threads. |
| Replies | A Slack thread reply maps as above. | `reply_to` outside a thread becomes a thread reply, or a post that starts with a permalink to the message ([question 8](#open-questions)). |
| Mentions | `<@U…>` becomes a mention of the linked account, or of the remote user. `<!here>` and `<!channel>` stay as text. | A mention becomes `<@U…>` for people on Slack, and plain text for others. |
| Files | The bridge downloads the file with its bot token, and copies it as an `upload` embed ([§4.8.4](../PROTOCOL.md#484-embedupload)). A link to Slack's file needs a Slack sign-in. | Uploads go through `files.getUploadURLExternal` and `files.completeUploadExternal`, with the person's token if they linked. |
| Memberships | `member_joined_channel` and `member_left_channel` become joins and leaves. A large channel can seed only its recent writers. | Joins and leaves stay on Apron. Inviting someone on Slack is a policy decision, not a mirror. |
| Profiles | Names, and avatars, come from `users.info` and `user_change`. | Slack keeps no profile for a customized name, so each post carries the name and an icon URL. |
| Channel name and topic | They set the room's title and description when the bridge is the owner. | The bridge can set the topic with its bot token, or leave it. |
| Private | A private channel is a private room, and the reverse. Members must match on both sides by policy. | The same. |
| Typing, presence, read state | Modern Slack apps get no typing or read events, and only polled presence. | The bridge can mark a linked person's messages read, but `ext:remote` does not carry read state. |
| Slack Connect | People of other organizations show as remote users, and cannot link unless their organization installs the app. | A customized name cannot be the name of someone in another organization. |

## Open questions

Decisions:

1. **Where does the conversation live?** On Slack, with the bridge as owner,
   on Apron, with the bridge as mirror, or chosen for each channel. As owner,
   double puppeting works both ways today. As mirror, the bridge is lighter
   and serverless, but needs question 3.
2. **A server, or serverless?** As owner, the bridge is an Apron server. As
   mirror, it can be two HTTP handlers, apart from question 9.
3. **Should a link act as a local user who consented?** Proposed for the
   draft `ext:remote`:
   - The person approves a grant on their own server's consent page
     ([§4.12](../PROTOCOL.md#412-external-sign-in), with a scope such as
     `ext:remote`), never because the bridge says so.
   - The grant ties the link and a Slack user ID to that local user. Act-as
     requests with that ID then run as the local user, with the same six
     methods, in the link's rooms only, and with no reads.
   - Snapshots written this way carry `ext.remote` with the link's server,
     so clients can show "via Slack", and the bridge can skip its own
     records.
   - The person can list and revoke grants. Removing the link revokes them.
4. **Should a mirror check attribution?** Today a mirror writes any record of
   its own users' remote users as its own users. So an owner, such as a
   compromised bridge, can post as any of the mirror's users, admins
   included. A mirror could write such a record as its own user only when it
   sent the request that made it, or when the user allowed that owner.
   Otherwise, it writes the record from a remote user of the owner. This
   would apply to trusted federation too.
5. **One app for each customer, or one distributed app?**
   - Since 2025-05-29, distributed apps outside Slack's Marketplace get
     `conversations.history` and `conversations.replies` at 1 request a
     minute, with at most 15 items.
   - Internal apps that each customer creates from a manifest keep the
     usual limits, which is why mautrix-slack and matterbridge use them.
   - Marketplace apps need Events over HTTP, not Socket Mode, and a reason
     for every user scope.
6. **Slack Connect channels:** leave them out, or bridge them only with the
   consent of both organizations' admins?
7. **Files:** copy them both ways, or send links? A copy is a persistent copy
   of Slack data, which Slack's terms constrain. A link to a Slack file needs
   a Slack sign-in.
8. **Replies outside threads:** a Slack thread reply, or a permalink post?
9. **Posting over HTTP.** Messages that start on Slack need an Apron
   connection, because Apron has no way to post over HTTP. On the Cloudflare
   server, an account has at most 8 connections, and an address 30 a minute,
   so a connection for each Slack event fails in a busy channel. A small
   extension, a POST of frames that returns their results, would fix it, and
   answers the same open question of the bots recipe. Until then, one Durable
   Object holds the link's connection for a short time.
10. **Moderation across the bridge:** keep each side's deletes of the other
    side's messages as local hides, or let a Slack admin link to delete on
    Slack?

Smaller gaps in Apron:

- **Webhook tokens for links.** The v11 bots recipe suggests that a webhook
  call's token only posts, reacts, shows typing, and reads `history`. A link
  that connects back after a call also needs `room_list`, `room_join`,
  `room_leave`, `me`, and `room_set`. The federation and bots recipes could
  say that a link's call token allows everything the link may do.
- **Full webhook calls for links.** The federation recipe asks links for
  calls that only knock. A call with the records would save the bridge a
  connection when it only posts to Slack.
- **Avatars.** A link's `me` sends only `name`. With an `https` URL for the
  avatar, ghosts on both sides would have images.
- **Thread anchors.** Slack threads start at a message, and Apron threads
  don't. Suggested convention: a bridged thread's first message has
  `reply_to` set to the root message in the room.
- **Backfill.** A mirror room starts at the owner's latest record. Slack's
  limits and terms argue against copying older history anyway.

To test on Slack before building:

- whether the bot can delete its own posts with a customized name (the docs
  say a message "sent impersonating another user" cannot be deleted);
- whether `markdown_text` keeps `<@U…>` mentions;
- whether a post's `metadata` comes back in Events API payloads, as a tag for
  the bridge's own posts;
- which of `bot_id`, `app_id`, and `user` a post with a user token carries.

## Limits

- **The host must be up.** While the owner, or Slack behind a bridge that
  owns the room, is down, the other side can read but not write.
- **Rate limits.** Slack counts each method for each workspace and app, and
  user tokens share the app's budget. Posting is about 1 message a second in
  each channel. Edits, deletes, and reactions share about 50 requests a
  minute across the workspace. The Events API sends at most 30,000 events an
  hour for each workspace.
- **Slack's terms.** Storing message data needs the installing
  organization's explicit authorization. Bulk export and training language
  models on it are forbidden. An uninstalled app deletes its data within 14
  business days. A bridge as mirror stores no message content, apart from
  copied files; a bridge as owner can keep its log short.
- **Slack's controls stop at the bridge.** Slack's retention policies, legal
  holds, and encryption keys do not reach the Apron copies.
- **User tokens are broad.** A Slack user token cannot be limited to one
  channel, so the bridge can post anywhere the person can.
- **No typing, and little presence.** Modern Slack apps cannot receive or
  send typing, and can only poll presence.
- **Slack's own features stay on Slack:** direct messages, huddles,
  canvases, lists, workflows, ephemeral messages, and slash commands.
