# Bots

**Status**: Draft, for protocol v11. Next come a template daemon, a template
webhook bot for Cloudflare Workers, and webhooks in the Cloudflare server
(apron-server-cloudflare).

**How can a bot run on Apron?** In one of two ways. A **daemon** holds a
connection, reads every message in its rooms, and picks out what it needs.
A **webhook bot** keeps no connection: the server calls its webhook when a
message needs it, and the bot connects only for as long as it has work.
Daemons work with any server. Webhook bots need a server whose `server.push`
offers [`webhook`](../PROTOCOL.md#494-webhook).

A daemon suits a host that runs all the time, such as a server, a
container, or a computer at home. It also suits a bot that reads most
messages, or that answers at once and often. A webhook bot suits a
serverless host, such as a Cloudflare Worker, an AWS Lambda function, or a
Cloud Run service. It suits a bot that answers now and then, and it costs
nothing while it waits. A bot that posts on its own schedule, such as a
deploy hook or a cron job
([Appendix B.2](../PROTOCOL.md#b2-a-bot-connects-posts-once-and-disconnects)),
works like a webhook bot that something other than the server starts. It
connects only when it has something to post, such as a digest or the new
items of an RSS feed.

Avoid starting a bot on a timer to look for changes in its rooms, such as
by reading `history` every few minutes. Each run signs in and reads
`history`. Frequent runs meet rate limits, and still answer late. Where the
server does not offer `webhook`, run a daemon. Otherwise, let the server's
webhook calls and people's actions start the bot:

- Register the triggers for what the bot acts on (step 8), such as
  `reactions` with an `emojis` filter
  ([`ext:push_filters`](../extensions/ext_push_filters.md)).
- When something that the bot made can go stale, such as after an edit to a
  message that it acted on, let a person refresh it. The person mentions
  the bot, or removes a reaction and adds it again.
- For example, a bot that publishes each message with a 📣 to an RSS feed
  updates the message's item when a person adds 📣 again. It makes the
  request `id` of what it posts then from the reaction set's `log_id`
  (step 11), so that the server does not drop it as a retry.
- Catch up (step 14) when a call shows that the bot missed one, not on a
  timer.

## How it works

The **owner** is the person who runs the bot. Bullets under a step give
advice to the bot, or to the server where they say so.
[Issue #139] has a longer checklist for bots.

Every bot:

1. The owner gets a bearer token for the bot
   ([§3.2.1](../PROTOCOL.md#321-bearer-tokens)). The bot has the role `bot`
   ([§3.3.4](../PROTOCOL.md#334-roles)).
   - The token signs in from any origin.
   - Keep the token in one place. Keep the part of the bot that holds it
     small, apart from the part that decides what to say.
   - Remove token-like strings from what the bot sends, as [issue #139]
     suggests.
2. The bot picks out the messages that are meant for it:
   - a message that mentions the bot in `body.mentions`
     ([§3.5.5](../PROTOCOL.md#355-mentions));
   - a reply to a message of the bot's
     ([§3.5.4](../PROTOCOL.md#354-references));
   - a message in a private room that the bot joined, or in one of its
     threads.

   Advice:
   - Servers never parse `text` for mentions. A bot that also wants
     `@user_id` in text, as [issue #139] suggests, reads every message.
   - Skip the bot's own messages. By default, also skip messages from users
     with the role `bot`, so that two bots cannot answer each other forever.
   - Decide who may ask for what by their `roles`, before the bot acts and
     again where it acts, as [issue #139] asks.
3. The bot answers in the room where it was asked, with `reply_to` where it
   fits.
   - Make the request `id` from the message that the bot answers, such as
     `reply-<message_id>`. The server deduplicates requests by `user_id` and
     `id` ([§1.2](../PROTOCOL.md#12-retries-and-deduplication)). So a retry
     posts once, even from a bot with no state.
   - React at once to a new message that is meant for the bot, such as with
     👀, as [issue #139] suggests. Skip the reaction once the moment has
     passed, such as during a catch-up, or on a webhook call whose `attempt`
     is above 1. The `message_id` says when the message came. A bot that
     reads every message after a thin call goes by the `message_id` alone.
   - Show typing before a long answer ([§4.6](../PROTOCOL.md#46-activity)).
   - Wait for `retry_after` when the server asks for it
     ([§1.1](../PROTOCOL.md#11-envelope-and-replies)).
   - Cloudflare server: it remembers request `id`s for 24 hours.

A daemon:

4. The daemon connects, and joins each room that it watches. It gets
   broadcasts only for the rooms that it joined
   ([§3.4](../PROTOCOL.md#34-rooms)).
   - Hold one connection, ever.
   - A server that hibernates idle connections, as the Cloudflare server
     does, pays little for a daemon that waits.
   - Cloudflare server: it allows 8 signed-in connections for each account,
     and the newest signs out the oldest.
   - Cloudflare Workers: a daemon in a Durable Object stays awake for as
     long as its own WebSocket client is open. Only WebSockets that the
     object accepts can hibernate. So a daemon costs as much there as on
     any other host, or more.
5. The daemon checks each message as it comes (step 2).
   - Remember the IDs of the bot's own messages, so that replies to them
     count.
   - Save the `log_id` of each record after the daemon handles it.
6. After a disconnect, the daemon connects again and catches up.
   - Reconnect with backoff. Stop when `auth` is denied.
   - A timeout for connecting does not apply to idle reads.
   - Read `history` with no `room_id`, with `after` one past the saved
     `log_id` ([§4.3.2](../PROTOCOL.md#432-bounds-and-order)). One log then
     covers every room that the daemon joined
     ([§4.3](../PROTOCOL.md#43-history)), and the Cloudflare server
     supports it. Buffer the live records meanwhile
     ([§4.3.5](../PROTOCOL.md#435-replay-and-recovery)).
7. The daemon runs under a supervisor that checks its liveness.
   - Give it a kill switch that keeps the bot off until its owner turns it
     on.

A webhook bot:

8. The bot registers its webhook: `push_register` with the kind `webhook`,
   its URL, and the messages that are meant for it in `triggers`
   ([§4.9.2](../PROTOCOL.md#492-triggers)).

   ```jsonc
   // ->
   {
     "method": "push_register", "id": "c33", "params": {
       "kind": "webhook", "url": "https://bot.example/apron", "triggers": ["mentions", "replies", "private"]
     }
   }
   // <-
   {"id": "c33", "result": {"endpoint_id": "wh_4f2kQ9xT", "state": "verifying"}}
   ```

   - The URL is a public `https` URL
     ([§4.9.1](../PROTOCOL.md#491-registration)).
   - Read `server.push.webhook.triggers` first. A server ignores the
     triggers that it does not support, and refuses `triggers` with none
     that it supports as `invalid_params`.
   - Without `triggers`, a server uses its defaults, which for a webhook are
     usually `mentions`, `replies`, and `private`.
   - The owner can opt in to every new message in the bot's rooms with
     `joined`. `records` adds every record of them: message snapshots, such
     as edits and deletes, reactions, memberships, and room records. It also
     includes the bot's own records. Every platform that we looked at makes
     the full stream an opt-in.
   - A bot that acts on an emoji, such as one that files an issue for each
     🐛, registers `reactions`. The server then calls the webhook for each
     reaction set in which another user changes their set, in the bot's
     rooms. With
     [`ext:push_filters`](../extensions/ext_push_filters.md), the server
     calls only for the emoji that the bot chooses, and can also call for
     public rooms that the bot has not joined.
   - The bot needs no trigger to hear that it joined or left a room. Its own
     membership records always call the webhook, with the room in `joined`
     or `left`. So the bot can greet a room once, as [issue #139] asks.
   - The default `mode` is `full`. A `thin` call carries only the rooms
     with new records, for an account that reads them itself, as a
     [federation link](trusted_federation.md#draft-extension-extremote)
     does. The account reads `history` for each room in `rooms`, which also
     reaches public rooms that it has not joined.
   - Registering again with the same `url` keeps the `endpoint_id`, and
     returns the current `state`. So the bot can register each time that it
     starts. `push_unregister` removes the webhook, and with `kind`
     `"webhook"` and no `url`, every webhook of the bot
     ([§4.9.1](../PROTOCOL.md#491-registration)).
   - The bot hears of no rooms that it joined before it registered. Read
     `room_list` with the filter `joined` when it registers, to greet them
     and to learn which are private.
   - Server: which accounts may register a `webhook` is server policy
     ([§4.9.1](../PROTOCOL.md#491-registration)). Allow it for bots and
     federation links, and refuse it for other accounts as `denied`
     ([§1.1](../PROTOCOL.md#11-envelope-and-replies)).
   - Server: a `webhook` registration needs no renewal, unlike Web Push
     ([§4.9.3](../PROTOCOL.md#493-web-push)). Rules that sign out idle
     accounts also need to leave a bot that is called rarely alone.
     Otherwise the bot has to sign in on a schedule.
   - Server: a new token does not drop the webhook, and a change to the
     webhook does not rotate the token.
   - Server: let the owner see, pause, and remove the webhook, with commands
     such as `/webhook` and `/webhook pause`. A pause keeps the settings,
     and `state` is `"paused"`. It is the kill switch that [issue #139] asks
     for.
9. The bot answers the server's endpoint verification
   ([§4.9.4](../PROTOCOL.md#494-webhook)). The server sends it right after
   the `push_register` result. `state` stays `"verifying"` until the URL
   passes.
   - Serve the URL before the bot registers.
   - The answer needs the `endpoint_id`. Save it where the webhook can read
     it, such as in a Durable Object, as soon as the result comes. The
     challenge can come before the bot has saved it.
   - The verification's body carries `server` and `you`. So a URL that
     serves several registrations finds the `endpoint_id` to answer with.
   - Registering again while `state` is `"verifying"` or `"failing"` sends
     a new verification, which replaces one that the server is still
     retrying. So a bot that missed the first one registers again.
   - Server: try the verification again a few times, such as on the
     schedule of a call's retries. After the last try fails, `state` is
     `"failing"`, and `reason` says why, such as `verification: no answer
     within 30 seconds`.
   - Server: don't keep the records that match before the URL passes. The
     first call then has no `since`, and the bot catches up (step 14).
   - The verification also stops an owner from aiming the server's calls at
     a URL that is not a bot
     ([§5.5](../PROTOCOL.md#55-network-privacy-and-server-requests)).
10. The server calls the webhook with a `webhook` notification
    ([§4.9.4](../PROTOCOL.md#494-webhook)). It carries:
    - the whole records, with `log_id`, split by kind as in a `history`
      result ([§4.3](../PROTOCOL.md#43-history)). So the bot parses a call
      as it parses a `history` result.
    - `server` and `you`, which say whom the call is for. So one URL can
      serve several servers and bots.
    - `matches`, with an entry for each message that called the webhook. The
      entry lists every trigger that the message matches, whether or not the
      bot registered them. The server knows who wrote the message that was
      replied to, so the bot does not have to remember the IDs of its own
      messages.
    - the `rooms`, each `reply_to` as a full snapshot, and the `users` as
      complete objects, with their `roles`. Each record's `from` is as
      recorded, so read the `roles` from `users`. The bot then needs no
      `room_list` or `history` in the common case.
    - for each reaction set that matches `reactions`, the message. So the
      bot sees what the user reacted to.
    - `attempt`, `since`, and `token`, which other steps use.

    Advice for the server:
    - Call at once. Don't wait first, or check whether the bot is attended,
      as for push to a person. One call can still carry several records that
      came together.
    - Choosing whom to call needs no storage reads in the common case.
    - `mute` and `dnd` don't apply to a webhook. They silence Web Push only
      ([§4.9.3](../PROTOCOL.md#493-web-push)). A bot that wants fewer calls
      changes its `triggers`.
    - Send the `rooms`, the `users`, each `reply_to`, and the message of each
      reaction set as they are when the server first sends the call. The bot
      merges later records over them as any record
      ([§2.3](../PROTOCOL.md#23-records-and-replay)).
    - When one call carries several snapshots of a message, such as the
      message and its edit, its entry in `matches` holds the triggers that
      any of them matched.
    - Limit calls for each bot and for the whole server, each day, such as
      10,000 for each bot. After the server skips calls for a limit, the
      next call says how many in `skipped`, as Slack's `app_rate_limited`
      does.
    - Keep each call within a size limit, such as 256 KiB, as for a frame
      ([§1](../PROTOCOL.md#1-transport--framing)).
      To fit it, first send `reply_to` bare. Then leave out the `rooms` and
      `users` that only help read the call. Then split the records over
      several calls. Keep the message of each reaction set in the call that
      carries the set, and leave it out only when the two do not fit
      together.
    - The signature covers the `endpoint_id`, the timestamp, and the raw
      body. So nobody can replay a call later, or to another bot. With
      Ed25519, the server keeps no secret for each bot, and the bot holds no
      second secret next to its token, which [issue #139] asks for.
11. The bot checks the call, and acknowledges it.
    - Check the signature with the `signature_keys` of the server that
      `server` refers to, and only those. Keep the keys by the exact
      `server` address.
    - Refresh the keys from each `server` frame. A bot that answers only in
      the response never sees one. When a call carries only signatures from
      keys that the bot does not know, connect to the server, read its
      `signature_keys`, and check again. So the bot keeps working after the
      server changes its keys.
    - Refresh the keys at most once a minute for each server. Anyone can
      send the bot a call with an unknown key, so a bot that connects for
      each one can be made to connect for every forged call.
    - Answer `401` to a call that fails these checks. A server that follows
      this recipe does not retry a `4xx`, so the bot catches up from the next
      call's `since` (step 14). Answer `410` for an account that the bot no
      longer serves, which removes the registration.
    - Answer `503` or `429`, with `Retry-After`, when the bot cannot take
      the call for now, such as while its storage is down. The server
      retries it.
    - Test the check with the example call of
      [§4.9.4](../PROTOCOL.md#494-webhook), with its body exactly as shown:
      from `{` to `}`, with `\n` line ends, in UTF-8, and with no newline at
      the end. It verifies with the key in `signature_keys` of the §4.9 example, and
      the example's `endpoint_id`, `wh_4f2kQ9xT`.
    - Refuse a `webhook-timestamp` more than 5 minutes from the bot's clock.
    - A retry keeps its `webhook-id` and its records. Answer it as if it
      were new. The request `id`s that the bot makes from the messages
      (step 3) post each answer once. Keep the `webhook-id`s only for work
      outside Apron, such as a call to a paid API.
    - Answer the messages whose entry in `matches` lists a trigger that the
      bot answers to, such as `mentions`, `replies`, or `private`. Apply the
      other records as any record ([§2.3](../PROTOCOL.md#23-records-and-replay)).
    - `joined` and `records` show on most messages in the bot's rooms. The
      bot's own messages show only `records`.
    - A bot that answers in the response does its work first (step 12).
      Otherwise, answer `202` at once, and do the work after the answer,
      such as with `waitUntil` or a queue.
    - Answer with a 2xx within 30 seconds. Servers wait at least that long
      ([§4.9.4](../PROTOCOL.md#494-webhook)), the top of the range that
      Standard Webhooks suggests. Discord and Slack allow 3 seconds.
    - Server: wait 30 seconds, as the Cloudflare server does, and not much
      longer, so that a slow bot cannot keep the server busy.
    - Server: retry a call that timed out, could not connect, or got 429 or
      5xx, a few times, such as at once, after 5 seconds, and after 5
      minutes. Then give up. Honor `Retry-After`.
    - Server: don't retry a call that got 3xx or another 4xx, and don't
      follow redirects. A 410 removes the registration
      ([§4.9.1](../PROTOCOL.md#491-registration)).
    - Server: `"failing"` alone does not stop calls
      ([§4.9.1](../PROTOCOL.md#491-registration)). When most calls fail for an
      hour, stop calling until the bot registers again, and tell the owner.
      Slack's rule is more than 95% of calls in 60 minutes, and only for apps
      with at least 1,000 calls an hour.
    - The bot or its owner sees the webhook's `state` by registering again
      with the same `url`. While the webhook is `"failing"`, that sends a new
      verification, and the result says `"failing"` until it passes.
      `reason` says what failed, such as `delivery: HTTP 503 from the URL`, as
      Telegram's `getWebhookInfo` does. It comes only while something is
      wrong, so a webhook that is `"on"` has none.
    - Server: write `reason` as what failed, `verification` or `delivery`,
      then `: ` and why, so that a program can split it
      ([§4.9.1](../PROTOCOL.md#491-registration)). Messages for people, such
      as the answer to `/webhook`, read as prose.
    - Server: when the bot registers again, or passes a verification, send
      a call that waits for a retry at once. A bot that restarts then gets
      its calls without waiting minutes for the next retry.

    Advice for reactions:
    - Register `reactions` without `records`, and an `emojis` filter
      ([`ext:push_filters`](../extensions/ext_push_filters.md)) with the one
      emoji that the bot acts on. Each reaction set in a call then adds or
      removes that emoji: the user added it when their set holds it, and
      removed it when their set does not. Compare emoji without U+FE0F
      ([§4.7](../PROTOCOL.md#47-reactions)).
    - The `push_register` result does not return the filters. So the bot
      keeps its own copy of them.
    - A filter of 👍 does not match 👍🏽. List each skin tone of the emoji
      that the bot acts on, such as 👍 and 👍🏽, and treat them as one emoji.
    - One call can carry several sets of the same user on one message, such
      as an add and then a remove. Read them in `log_id` order. The newest
      set decides.
    - A call can lack the message of a reaction set. The server left it out
      to fit the size limit, or could not read it, or the set called the
      webhook only through `records`. Then read the message with `history`
      (step 13).
    - A `records` bot can look up the message in the records of its earlier
      calls. Those hold only the messages that were logged after it
      registered, in rooms that it had joined. For a reaction on an older
      message, it reads `history`.
    - Without a filter, with several emoji in it, or with `records`, a call
      does not say what changed. Keep the user's last set for each message,
      or act only on what the set holds now, such as a 👍 or 👎 vote.
      `records` also carries the bot's own sets. Skip them.
    - Make the request `id` of an action on a reaction from the message, such
      as `issue-<message_id>`, to act once for each message. Make it from the
      reaction set's `log_id` to act on each change.

    A call to a bot that filters for 🐛, after Carol adds 🐛 to her 👍 on
    Alice's message:

    ```jsonc
    {
      "method": "webhook", "params": {
        "server": "wss://chat.example/ws",
        "you": {"user_id": "bot_ada", "name": "Ada's bot", "roles": ["bot"]},
        "attempt": 1, "since": "1724803200042",
        "first_log_id": "1724803500311", "last_log_id": "1724803500311",
        "token": "apron_webhook_…", "token_expires": "1724804401000",
        "messages": [
          {
            "message_id": "1724803300100", "log_id": "1724803300100", "room_id": "general",
            "from": {"user_id": "alice", "name": "Alice", "roles": ["admin"]},
            "body": {"text": "The deploy button does nothing in Safari."}
          }
        ],
        "reactions": [
          {
            "log_id": "1724803500311", "message_id": "1724803300100", "room_id": "general",
            "reactions": [{"from": {"user_id": "carol", "name": "Carol"}, "emojis": ["👍", "🐛"]}]
          }
        ],
        "rooms": [{"room_id": "general", "log_id": "1724790000000", "title": "General"}],
        "users": [{"user_id": "alice", "name": "Alice", "roles": ["admin"]}, {"user_id": "carol", "name": "Carol"}]
      }
    }
    ```

    - Only the reaction set called the webhook, so the call does not carry
      `matches`. Carol's set holds 🐛, so she added it.
12. A bot that answers at once can answer in the response: frames, one a
    line, that the server runs in order as the bot
    ([§4.9.4](../PROTOCOL.md#494-webhook)). They can be requests, or
    notifications such as `activity` with `typing`
    ([§4.6](../PROTOCOL.md#46-activity)).

    ```http
    HTTP/1.1 200 OK
    Content-Type: application/jsonl

    {"method": "reactions", "id": "react-1724803200042", "params": {"message_id": "1724803200042", "emojis": ["👀"]}}
    {"method": "message", "id": "reply-1724803200042", "params": {"room_id": "general", "reply_to": {"message_id": "1724803200042"}, "body": {"text": "Rain tomorrow, 14°C."}}}
    ```

    - It saves a connection, and the server's wait bounds what it costs the
      server.
    - The bot does its work before it answers, within the 30 seconds.
    - The server sends no results. When a request fails, or a line is not
      a frame, the server sends an error call right after: a `webhook` call
      with `server`, `you`, and the error replies in `errors`. Each reply
      carries the `id` of its request. Telegram, by contrast, reports
      nothing.
    - An error call has `errors`, and no `attempt` or records. Log the
      `errors`, or tell the owner. Answer an error call with a bare `204`. The server ignores its response, and does not retry it.
    - A bot that has to know whether a post worked connects back
      (step 13), and reads the result.
    - Requests are deduplicated as on a connection
      ([§1.2](../PROTOCOL.md#12-retries-and-deduplication)). So a retried
      call that gets the same response posts once.
    - Servers run at least two frames for each record in the call that
      called the webhook, such as a reaction and an answer. They refuse the
      requests past their limit, and report them in the error call. A call
      of 20 mentions runs at least 40. The bot's usual limits still apply to
      each frame.
    - Server: also skip lines that hold only whitespace, such as from `\r\n`
      line ends.
13. A bot that needs more connects back for a short time: for example
    `auth`, then `history` for the thread or the message that was replied
    to, then `message`, then close
    ([Appendix B.2](../PROTOCOL.md#b2-a-bot-connects-posts-once-and-disconnects)).
    - The call's `token` signs in as the bot until `token_expires`. So the
      bot needs no long-lived token of its own. The call's token replaces
      none of the bot's long-lived tokens.
    - The `auth` result has no new `token`, and the server can close the
      connection after `token_expires`. So connect back soon after the
      call.
    - The server calls the webhook while the bot is connected, too. So a bot
      that is connected back answers the calls, and ignores the broadcasts.
    - Server: tokens are opaque ([§3.2.1](../PROTOCOL.md#321-bearer-tokens)),
      so the call's token can be a signed token with an expiry and a prefix,
      and need no storage.
    - Server: let the call's token sign in for 15 minutes. Allow what
      [§4.9.4](../PROTOCOL.md#494-webhook) lists, and no more: post, react,
      show typing, read `history`, and leave, in the bot's rooms and in the
      rooms that the call lists in `rooms`, and list its rooms and read
      `me`. So the bot can answer a mention in a public room that it has not
      joined ([§3.5.1](../PROTOCOL.md#351-creating)). Discord's
      interaction token (15 minutes, follow-ups only) and Slack's
      `response_url` (30 minutes, 5 uses) are similar. A server can revoke
      it earlier, such as when the bot gets a new bearer token.
    - Cloudflare server: a bot that connects for each call opens many
      connections in a busy room. The server allows 8 signed-in connections
      for each account, and the newest signs out the oldest. It also admits
      30 connections a minute for each address. A Worker's address is its
      zone, so all the Workers in one account share it, as in
      `<account>.workers.dev`. Answer in the response where the bot can, or
      send through one connection, such as in a Durable Object
      ([question 3](#open-questions)).
14. The bot catches up when it missed a call.
    - Remember where the bot last read: the `last_log_id` of the last call,
      or its `latest_log_id` for a thin call, or further after a catch-up. Start
      from the greatest `latest_log_id` of the bot's rooms when it registers.
    - A snapshot in a call, such as the message of a reaction set, can have
      a `log_id` past `last_log_id`, when an edit came after the record that
      called. Remember `last_log_id`, not the greatest `log_id` in the call.
    - `since` is where the previous call with records ended. An error call
      carries no records, and does not move it. When it is absent, or is past
      where the bot last read, read `history` from there
      ([§4.3.5](../PROTOCOL.md#435-replay-and-recovery)). A gap in
      `log_id`s cannot show a missed call, because `log_id`s are one
      sequence for the whole server ([§2.1](../PROTOCOL.md#21-log_id)).
    - In a catch-up, pick out the messages that are meant for the bot, as a
      daemon does (step 2). Read `room_list` with the filter `joined` to tell
      which rooms are private. `history` sends
      `reply_to` bare, so read the message that was replied to, to see who
      wrote it.
    - Apron bots can read history, unlike Telegram bots. So a server can
      give up on a call, and needs no long queue for each bot, as Telegram
      keeps for 24 hours.
    - Server: keep `since` in memory if that is simpler, and leave it out
      after a restart. The bot then catches up.

## Open questions

Delivery:

1. **Mentions and reactions outside the bot's rooms.** A webhook bot gets a
   mention in a public room that it has not joined, through `mentions`, and
   a reaction there, through `all_public_rooms`
   ([`ext:push_filters`](../extensions/ext_push_filters.md)). A daemon gets
   no broadcast from that room. `history` with no `room_id` covers only
   joined rooms. So a catch-up, such as after a call without `since`, does
   not find them. How does a bot learn of what it missed? Telegram's Guest
   Mode delivers such a mention, and lets the bot answer once, with no
   history.
2. **Watching without joining.** Can a daemon read every public room
   without joining each one? Joining lists the bot as a member of every
   room, and it misses rooms made after it last joined.
3. **Many calls at once.** A webhook bot that connects for each call opens
   many connections in a busy room (step 13). [Issue #139] tells bots to
   hold one connection, ever. Do bots send through one connection, or does
   question 4 answer this?
4. **Posting over HTTP.** Is there a plain HTTP endpoint for posting later,
   for bots that cannot open a WebSocket? Discord's interaction token posts
   follow-ups for 15 minutes.

Operations:

5. **Test calls.** Can the owner send a test call, or call again for a
   message, as GitHub's redelivery does? [Issue #139] asks bots to prove
   each change against a live server.
6. **Failures that people see.** Who hears that a call, or a frame in a
   response, failed: the asker, the owner, or both? Zulip posts "Failure!
   Bot is unavailable" in the conversation, and sends the owner a direct
   message with the status and the response.
7. **Bot state.** Where does a serverless bot keep its place, its
   `endpoint_id`, and the rooms that it greeted? Cloudflare's KV is
   eventually consistent; a Durable Object is not. Zulip keeps up to
   10,000,000 characters of key and value storage for each bot on the
   server. Does an Apron server offer this?

Beyond messages, popular on other platforms:

8. **Following a conversation.** After a mention, does the bot get the
   follow-ups in that thread without another mention? Slack's assistant
   threads and Discord's threads work this way, and LLM bots depend on it.
   Apron's threads are rooms
   ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)), so the bot could
   join the thread.
9. **Bot commands.** Can a bot offer its own commands, such as `/weather`,
    that [`ext:command_list`](../extensions/ext_command_list.md) lists, and
    that reach the bot as a call? Telegram, Discord, and Slack all do this,
    and Discord and Slack also offer commands on one message. An Apron
    command can already carry `reply_to`
    ([§4.1](../PROTOCOL.md#41-command)). Today only the server defines
    commands.
10. **Buttons.** Can a bot offer choices, whose choice calls the bot, as
    Telegram's inline keyboards, Discord's components, and Slack's Block Kit
    do? Apron's `actions` embed
    ([Appendix C.3](../PROTOCOL.md#c3-actions-embed)) is under
    consideration, and only servers set it. Zulip's button makes a click
    send an ordinary message that mentions the bot. Is that enough?
11. **Private replies.** Can a bot answer only the user who asked, as Slack,
    Discord, and Telegram allow? Apron's `~private` notices
    ([Appendix A.1](../PROTOCOL.md#a1-system-identities-and-scoped-notices))
    go to one connection, and only the server sends them.
12. **Stopping a long answer.** Can a user stop a bot's long answer?
    Telegram streams drafts, and tells the bot when the user presses Stop.
    Slack shows a status such as "is thinking…". Apron streams with `embed:append`
    ([§4.8.5](../PROTOCOL.md#485-embedappend)), and shows typing, but has no
    stop signal.
13. **Incoming webhooks.** Can a script post to a room with one HTTP POST to
    a secret URL, with no bot code and no WebSocket? Discord, Slack, Zulip,
    and Mattermost all offer this, mostly for alerts from CI and monitoring.
14. **Finding and adding bots.** How do people find a bot, and add it to
    their rooms or talk to it alone? Discord has an app directory and invite
    links with permissions, Slack asks for scopes at install, and Telegram
    opens a chat from a link. On the Cloudflare server, an owner adds their
    own bot, and members of a private room can add anyone to it.

## Research notes: prior art

From the official documentation, November 2026. This section goes away when
the recipe is done.

| Platform | How events reach a bot | What a bot gets by default | Verifying the caller | Deadline and retries | Answering |
|---|---|---|---|---|---|
| Telegram | Webhook or long polling (`getUpdates`), not both; up to 100 connections at once | In groups, commands for it and replies to it (privacy mode); admins get everything; other bots' messages only by opt-in | Fixed `X-Telegram-Bot-Api-Secret-Token` header | Kept 24 hours; retried "a reasonable number of attempts"; `update_id` to find duplicates and order | Send API, or one method in the webhook response, with no result |
| Discord | Gateway WebSocket for messages; HTTP only for commands and other interactions | Message text only in DMs and mentions, unless `MESSAGE_CONTENT` is approved | Ed25519 of timestamp and body; probes with bad signatures, and removes URLs that accept them | 3 seconds; webhook events retried for 10 minutes, then disabled | In the response, or deferred, with a token for follow-ups for 15 minutes |
| Slack | Events API over HTTP, or Socket Mode | `app_mention`, or every message where the app is a member with `*:history` scopes | HMAC-SHA256 of `v0:timestamp:body`; 5-minute window | 3 seconds; retried at once, after 1 minute, after 5 minutes; off after more than 95% failures in an hour | Web API; slash commands in the response, or `response_url` 5 times in 30 minutes |
| Matrix application service | Ordered transactions of events, each with a `txnId` | Every event in rooms that its namespaces match | `Authorization: Bearer <hs_token>` | Queued, with exponential backoff; a retry repeats its transaction exactly | Client-server API |
| Zulip | Outgoing webhook, or an event queue with long polling | Mentions and DMs; never other bots' messages | Fixed token in the body, never rotated | 10 seconds; 4 tries on a timeout or a failed connection, none on an error status; then "Failure!" in the conversation and a direct message to the owner | `{"content": …}` in the response, which the server posts in the same topic, or the REST API |
| Teams (Bot Framework) | HTTP POST of Activities | Mentions, unless the install grants permission for all messages; never other bots | JWT from the Bot Connector, checked against its published keys | 15 seconds | Connector REST API |
| GitHub (not chat) | Webhook | What the webhook subscribes to | HMAC-SHA256 (`X-Hub-Signature-256`); a delivery ID | 10 seconds; no automatic retries; manual redelivery for 3 days | Not applicable |

## Limits

- **No server-side filter for bots.** The server does not filter other
  bots' messages. Each bot guards against loops itself. A server can still
  limit calls between bots, as policy.
- **Roles give no permissions.** `roles` are labels
  ([§3.3.4](../PROTOCOL.md#334-roles)). A bot that obeys only some users
  enforces that rule itself. The server still decides what the bot may do.
- **Rooms that the bot has not joined.** A daemon misses mentions and
  reactions there, and no catch-up finds a missed one
  ([question 1](#open-questions)).
- **No streaming without a connection.** An `append` embed's `write_url`
  comes in the `message` result
  ([§4.8.3](../PROTOCOL.md#483-writes)), and frames in a response get no
  results. A bot that streams connects, posts, and then writes to the
  `write_url`.
- **No delivery queue.** A server gives up on a call after a few retries.
  The bot recovers with `history`, which covers only the rooms that it
  joined.
- **Connections on Cloudflare.** The Cloudflare server limits connections
  for each account and for each address (steps 4 and 13). So a bot that
  connects for each call can run out of them in a busy room.
- **Owner controls.** Pausing, seeing, and removing a webhook for its owner
  are server commands, which differ from server to server.

[issue #139]: https://github.com/shazow/apron/issues/139
[Issue #139]: https://github.com/shazow/apron/issues/139
