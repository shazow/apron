# Trusted federation

**Status**: Under consideration. Implementations interoperate on the
[core](#core-and-variants), where the mirror connects. The owner connecting
is not implemented yet.

**Can two Apron servers share rooms?** Yes, when their operators trust each
other. One server hosts the room, and the other mirrors it: it shows the room
to its own users, and passes their writes to the host. Clients see an
ordinary server. They need no changes, apart from how they read the text of
other servers' users ([reading text](#reading-text)).

The host trusts the mirror to say which of the mirror's users wrote each
request. The mirror trusts the host with the room: its records, their order,
and its moderation. The mirror writes as its own users only what they sent,
and the owner's deletes ([attribution](#attribution)). The two roles also
fit a bridge to a network that does not speak Apron, such as the
[Slack bridge](slack_bridge.md).

## How it works

Two servers share a room. The [owner](#the-owner-role), A, hosts it. The
[mirror](#the-mirror-role), B, shows it to B's users. A gives B a
[link](#the-link): an account on A that reads the room, and writes as B's
users.

1. The admins of both servers [set up](#setting-up) the room's share:
   `/remote invite` in A's room makes an invite, and `/remote connect` on B
   uses it. B makes a mirror room for A's room.
2. B connects to A, and is A's client as the link
   ([link connections](#link-connections)). B
   [reads A's room](#reading-the-room), and writes each record into the
   mirror room, as a copy. Carol's message on A becomes a message in B's
   mirror room from `carol@a.example`, a [remote user](#remote-users).
3. When a user of B writes in the mirror room, B sends the request to A
   [through the link](#act-as-through-a-link), with `ext.remote.user_id`. A
   writes it as a remote user, such as `bob@b.example`. The record then
   reaches B like any other record of the room, and B answers its user.
4. B can stay connected, or close the connection when the room is quiet,
   and connect again when it has something to send. In a variant, A connects
   to B instead ([who connects](#who-connects)).
5. A is the authority for the room: its order, its threads, and its
   [moderation](#moderation). B decides which of its users are in the mirror
   room.

Records flow one way, from the owner to the mirror. Requests flow the other
way, from the mirror to the owner. So the two servers never disagree about
the room, and a delete or an edit on the owner reaches every mirror. Which
server opened the connection does not change the roles.

## Core and variants

This recipe describes more than one server needs. Each server implements the
core, and can add any variant that suits it. A server that implements only
the core works with any other.

| Part | What it covers |
|---|---|
| Core | A link's token. The mirror connects, signs in with the token and its own address, and checks the address in the result ([link connections](#link-connections)). Act-as requests, remote users, and refusals. |
| Binding | The owner binds the link to the mirror's address when it makes the invite, to an address that its admin gives, or at the first sign-in, to the address that the mirror sends ([links](#links)). An owner can offer either, or both. A mirror always sends its address, so it works with both. |
| Variants | The owner connects to the mirror, with an invite that the mirror made ([who connects](#who-connects)). The owner wakes a sleeping mirror with webhook calls ([link webhooks](#appendix-link-webhooks)). |

[trusted_federation.json](trusted_federation.json) holds test vectors for the
rules that both servers compute alike, such as remote users' `user_id`s.
Where it and this recipe disagree, the recipe wins.

## Roles

### The owner role

The **owner** hosts a shared room. The owner:

- keeps the room's log, and decides its order, its threads, and its
  moderation;
- gives each mirror server one [link](#the-link), and joins the link to each
  room that it shares with that server;
- sends the link every record of those rooms, the mirror's users' records
  included, as to any member;
- writes the link's act-as requests as the mirror's users' remote users
  ([acting as remote users](#acting-as-remote-users));
- can connect to the mirror, in a variant ([who connects](#who-connects)).

The owner follows the server rules of
[`ext:remote`](#draft-extension-extremote). Where its records come from is up
to the owner. So a bridge can take the owner role: an Apron server whose
rooms' records come from another network.

### The mirror role

The **mirror** shows a shared room to its own users. The mirror:

- is the owner's client as its link, on a connection that either server
  opened, and [reads the room](#reading-the-room);
- writes each record of the room into its **mirror room**, as a **copy**, with
  the IDs mapped to its own ([Mapping](#mapping));
- sends its users' writes to the owner
  [through the link](#act-as-through-a-link), and answers its users after the
  owner answers;
- decides which of its users are in the mirror room;
- writes as its own users only the records of the requests that it sent, and
  the owner's deletes ([attribution](#attribution)).

Where the mirror shows the room is up to the mirror. So a bridge can take the
mirror role: it posts each record to another network instead of a mirror
room, and sends that network's writes through the link.

### The link

- A **link** writes on one server as the users of one other server, the
  remote server ([links](#links)).
- In trusted federation, the link is an account on the owner, a **link
  account**, which the owner binds to the mirror's address. Both servers keep
  the link's `token` ([§3.2.1](../PROTOCOL.md#321-bearer-tokens)), and the
  server that connects signs in with it.
- The owner keeps one link for each mirror server. One connection of the link
  carries every room that the two servers share.

### Remote users

- A **remote user** is a user of another server, as it appears on this
  server: an ordinary user whose `user_id` ends in `@` and its server's host,
  such as `bob@b.example`
  ([remote user identity](#remote-user-identity)).
- Each server shows the other's users as remote users. The owner writes the
  mirror's users as remote users, and the mirror writes the owner's users as
  remote users.
- A room can have mirrors on several servers. Each mirror shows the other
  mirrors' users as remote users too. The owner **relays** them: their
  `ext.remote` gives the server they are from, with `via` the owner.
- Remote users, copies, and mirror rooms carry `ext.remote`, which says where
  they come from ([the `remote` object](#the-remote-object)):
  - a remote user: its `server`, and its `user_id` there;
  - a copy: the original's `room_id`, `message_id`, and time, `at`;
  - a mirror room or thread: the owner's `server` and `room_id`;
  - a room that links share: their addresses, in `links`;
  - anything that a link relays from another server: `via`, the address of
    that link.
- A mirror's users need no accounts on the owner. People who also want one
  can sign in there with their own server as an OpenID Connect provider
  ([§4.12](../PROTOCOL.md#412-external-sign-in), with
  [`ext:oauth`](../extensions/ext_oauth.md#identity-provider-optional)).
  Such an account is a local user, separate from the remote user of the same
  person.

## Setting up

1. An admin of the owner A runs `/remote invite` in A's room, public or
   private. A replies with an **invite** ([links](#links)).
2. An admin of the mirror B runs `/remote connect` with the invite. B
   connects to A, signs in with the invite's `token` and its own address, and
   checks the address that the link is bound to
   ([link connections](#link-connections)).
3. B reads A's room record ([§4.2.1](../PROTOCOL.md#421-listing)), and makes a
   mirror room for it, with A's title and description. B also makes a mirror
   thread for each thread of the room that the link has joined. The mirror
   room is private exactly when A's room is, so that its lock tells the truth.
4. B joins A's members to the mirror room as remote users
   ([Memberships](#mapping)). B's admin adds B's users to it as to any room,
   and is a member too.

In the variant where the owner connects ([who connects](#who-connects)), the
mirror makes the invite. An admin of B runs `/remote accept`, in any room. An
admin of A runs `/remote connect` with B's invite in the room to share, or
puts the invite in A's configuration. A connects to B, and signs in with the
invite's `token` and its own address. B makes a mirror room for each room
that the link has joined, with the admin who made the invite as the creator.

After that:

- To share another room, the admins run the same two commands for that room.
  With B's invite, A's admin runs `/remote connect` with the same invite in
  that room: the token and A's address already identify the link. B's admin
  can stop sharing any of these rooms with `/remote unshare`.
- To stop sharing a room, the owner's admin removes the link from the room,
  or the mirror's admin runs `/remote unshare` in the mirror room, which makes
  the link leave the room. The mirror room then stays, with its copies, and
  takes no more writes.
- Policies that refuse automated clients, such as other Cloudflare Workers,
  or that remove idle accounts or quiet or empty rooms, need to leave links,
  remote users, shared rooms, and mirror rooms and their threads alone.

## Reading the room

- The mirror reads the owner's records only from the link's connection, so
  it never copies its own copies.
- The mirror reads with `history` from where it stopped, and then live
  ([§4.3.5](../PROTOCOL.md#435-replay-and-recovery)).
- The mirror keeps its place in the owner's log, and reads from there after a
  close, a crash, or an outage: `history` without `room_id`, with `after` one
  past its place. So one place covers every shared room.
- Each mirror room starts at the `latest_log_id` of the owner's room record
  that the mirror read to make it, also when the mirror already reads that
  owner. So older records of the room are not copied. The mirror reads again
  the records of that room that arrived before the mirror room existed, with
  `history` for that room from where the mirror room starts.
- When the owner's effective lower bound of history passes the mirror's
  place ([§4.3.3](../PROTOCOL.md#433-availability-and-retention)), the mirror
  reads from that bound. The records in between are lost.
- `history` without `room_id` leaves out the rooms that the link has left,
  so it never shows the link's own removal. On each connection, the mirror
  lists the link's joined rooms (`room_list`), and stops the mirror rooms
  whose room is not among them. It also stops a mirror room when a
  `room_update` lists the room in `left`, when a membership record shows the
  link's own leave, or when an error carries `not_joined`. When the room in
  question is a thread, the mirror stops only that mirror thread, and its
  threads.
- A copy sends pushes like any message ([§4.9](../PROTOCOL.md#49-push)). After
  a long outage, the mirror can leave old messages out of pushes.

## Act-as through a link

The mirror sends each write of its users to the owner as a request of the
link with `ext.remote.user_id`: an **act-as request**. The owner writes it as
that user's remote user
([acting as remote users](#acting-as-remote-users)). [Mapping](#mapping)
lists the request for each kind of write.

- The mirror gives each act-as request an `id` made from its user's request
  ([deduplication](#deduplication)).
- When the owner refuses a request, the mirror answers its user with the
  owner's error: its `code`, `message`, and `data`. When the owner cannot be
  reached, the mirror answers with an error, such as `retry_after`.
- When the owner accepted a request, the mirror answers with the copy, also
  when the record has not arrived yet, such as just after a new connection.
  It reads until the copy is written, for a limited time. (An error would
  make the user send the message again.) If the time runs out, it answers
  `retry_after`, which is safe: the user's resend has the same request `id`,
  so the owner treats it as a duplicate ([deduplication](#deduplication)).
- For a new thread, the owner's `room_update` with the thread's record comes
  before the result. The mirror makes its mirror thread from it, and answers
  its user with that thread's `room_id`, waiting for it as for a copy.
- The mirror sends its users' joins and leaves in the background. One that
  the owner did not answer, such as when the connection closed, is sent
  again on the next connection.
- An owner can forget remote users ([Profiles](#mapping)). So the mirror
  compares the owner's members of each shared room with its own users there,
  on each connection or now and then, and sends a `room_join` for each user
  whom the owner lacks. After a `removed` error, it can stop sending them for
  that user until the user joins the mirror room again.

## Mapping

| Thing | How the mirror handles it |
|---|---|
| Messages | The mirror writes a copy with its own `message_id` and `log_id`. The copy's `ext.remote` carries the owner's `room_id` and `message_id`. A tombstone drops `ext` ([§4.4](../PROTOCOL.md#44-edit)), so the mirror also keeps this mapping in its own storage, as it does for users ([retention](#retention)). A mirror user's message is a `message` request through the link. The mirror writes the copy when the owner's record arrives, and answers its user with the copy's `message_id`. |
| Users | The mirror maps a user by its `ext.remote`. A user whose `ext.remote.server` is this mirror, with no `via`, is the mirror's own user, `ext.remote.user_id`. One with `via` is not written ([remote user identity](#remote-user-identity)). The owner's users, and other mirrors' users, are written as remote users ([Appendix A.3](../PROTOCOL.md#a3-prefixes-in-text)). The mirror maps by the form of `user_id` only a user object without `ext.remote`, or a `user_id` of the owner's that it has not seen: one that ends in `@` and the mirror's own host is that user of the mirror, one with another `@` stays as it is, and is not written, because the mirror does not know that server's address (the owner sets `ext.remote` on every relayed user's object, so this happens only for IDs in `mentions`), and any other gets `@` and the owner's host. It never adds a host to an ID that already has an `@`. The mirror keeps each user's ID on the owner, to map requests back. Records of the mirror's own users follow [attribution](#attribution). |
| Replies, mentions, and text | The mirror maps `reply_to.message_id` and the IDs in `mentions` both ways, through the copies' `ext.remote` and the users' IDs on the owner. An ID in `mentions` that the mirror has not seen maps by its form, as for users. A mirror user that has no ID on the owner yet is mentioned as its remote user ID, `<user_id>@<mirror host>`. Neither server changes `body.text`. It stays as the author's composer wrote it, with the IDs of the author's server, and clients read it from there ([reading text](#reading-text)). |
| Edits, moves, and deletes | A new snapshot from the owner is a new snapshot of the copy, from the copy's author only ([attribution](#attribution)). A mirror user's save is a `message` request through the link ([§4.4](../PROTOCOL.md#44-edit)). A move out of the shared rooms deletes the copy. For now, the mirror refuses its users' messages and saves that carry `ext.editors`, and their edits of other users' messages ([shared editing](#limits)). |
| Reactions | The owner's reactions record replaces the sets of the users that it carries ([§4.7](../PROTOCOL.md#47-reactions)). A mirror that refuses keys it does not know, such as custom emoji, leaves out only those keys. A mirror user's reaction is a `reactions` request through the link. |
| Memberships | The mirror copies the owner's membership records. When a user of the mirror joins or leaves the mirror room, the mirror sends a `room_join` or `room_leave` through the link. When it makes the mirror room, the mirror joins the owner's members to it as remote users, from the owner's member list ([§4.2.1](../PROTOCOL.md#421-listing)). It then copies each membership record from `history`, also after a close, except those of links and of its own users' remote users. So an owner's removal of a mirror user is not copied: the user stays in the mirror room, and its next write gets `removed`. A member list that the owner cut short only adds members: the mirror cannot tell who left from it. So both servers list the same people, admins included, apart from links and such removals, and show the same joins and leaves. A mirror with limits on accounts or private rooms can seed fewer members, such as those who wrote recently. |
| Profiles | The mirror updates its remote users from the owner's records and `user` notifications ([§3.3.3](../PROTOCOL.md#333-changes)). Each act-as request for one of its own users carries the user's current name in `ext.remote.name` ([acting as remote users](#acting-as-remote-users)). The mirror keeps no record of the names that it sent: an owner can forget a remote user at any time. Avatars are not sent. The mirror can still send a `me` request, such as to learn the user's ID on the owner from the result's `you`. When one of its users renames, it can send a `me` with only `ext.remote`, the user's `user_id` and new `name`, so that the owner shows the name before the user's next request. `roles` stay each server's own. |
| Rooms | The mirror room's `title` and `description` start as the owner's, and are then the mirror's own. Its `private` is set when the mirror makes it. When the owner's room later becomes private, a public mirror room stops mirroring. When it becomes public, a private mirror room stays private. |
| Threads | The mirror makes a thread of the mirror room for each thread that the link has joined, and writes its records there. Each later record of the owner's thread sets the mirror thread's `title` and `description`. Only the mirror room keeps its own. The mirror takes a new thread's first members from the thread's record in a `room_update` `joined`, which carries `members`. It does so also when an earlier `updated` record already made the mirror thread, because the creator joined before the link did. For the threads that exist when the mirror makes the mirror room, it takes them from the member list ([§4.2.1](../PROTOCOL.md#421-listing)). A mirror user's new thread, or save of a thread's `title`, is a `room_set` request through the link, without `private`. Threads of threads are mirrored like threads; a mirror without them leaves them out. |
| System notices | Never copied. `~server` and `~room` speak for one server ([Appendix A.1](../PROTOCOL.md#a1-system-identities-and-scoped-notices)). |
| Custom emoji | Keys in reactions and text belong to the owner's catalog ([`ext:emoji`](../extensions/ext_emoji.md)). The owner can refuse a key that it does not have, which the mirror user sees as an error. |
| Embeds, uploads, avatars, emoji images, and live text | The mirror carries each embed of the owner's message as an embed of the copy, never as text. It keeps `kind`, `title`, `url`, `og`, and the kind's own fields as the owner sent them, so an `upload` links to the owner's file ([§4.8.4](../PROTOCOL.md#484-embedupload)): the one `url` of an upload that is not the mirror's own. Its `og` media is on the owner's origins, which are not the mirror's media origins, so each client decides whether to load it ([§4.8.1](../PROTOCOL.md#481-opengraph-metadata-og), [`ext:media`](../extensions/ext_media.md)). A client can know it from the copy's `remote`, and show a file card or `og`'s text when it does not load the media. A mirror can host or proxy the media instead. The mirror maps the owner's `embed_id`s to its own, so that a save keeps and removes the same embeds ([§4.8.2](../PROTOCOL.md#482-embed-identity)). Live text, and an upload that has no `url` yet, wait until they end, when the snapshot holds the text in `body.text` or `output`, or the upload's `url`. For now, the mirror refuses its users' messages with uploads: an upload is written after the message's result, so the mirror cannot send a link to it with the message. |

## Moderation

- The owner's moderators need to be able to delete any message in the room,
  because that is the only delete that reaches every mirror.
- A mirror's admin or moderator who deletes a copy that they did not write
  hides it for the mirror's users: the mirror does not send the delete to the
  owner, and its later reads leave the copy hidden. The mirror keeps its
  hides apart from the owner's deletes, so that the owner's later save of a
  deleted message, a restore, still reaches the copy.
- A remote user that the mirror's admin removes from the mirror room is left
  out the same way.
- The owner's removal of a mirror user is not copied ([Memberships](#mapping)).

## Who connects

The mirror connects in the core. In a variant, the owner can connect too, so
each pair chooses the side that suits it. An always-on process, such as
ssh-chat, keeps a connection open cheaply. A Cloudflare Durable Object can
sleep while it holds a connection that another server opened, but not one
that it opened. A server behind NAT cannot be reached.

- Whichever server has something to send connects, when no connection is
  open: the owner when it has records of a shared room for the link, and the
  mirror when one of its users writes in a mirror room, or when it needs to
  catch up.
- Each server decides whether to stay connected, or to close the connection
  after a quiet spell. A server that can sleep only on connections that
  others open closes its own after a quiet spell.
- A server that the other cannot reach, such as one behind NAT, stays
  connected, or connects now and then. The server that made an invite waits
  for its first sign-in.
- The server that wanted a connection retries one that fails or closes.
- When both servers connect at once, the mirror keeps the connection that
  the owner opened, and closes its own.

## Reliability

### Deduplication

- The mirror sends each of its users' requests with a request `id` made from
  the user and the user's own request `id`, such as `<user_id>:<id>`. So the
  `id`s of different users never collide, whether the owner deduplicates by
  the link or by the remote user
  ([§1.2](../PROTOCOL.md#12-retries-and-deduplication)). A request sent again
  after a close is then a duplicate.
- The mirror keeps each `id` within 128 bytes: when `<user_id>:<id>` is
  longer, it sends a hash of it, which a resend repeats.
- An owner that forgets request `id`s when it restarts can post a resend
  twice. So the owner keeps a link's `id`s across restarts where it can.

### Attribution

- The mirror always applies a delete of a copy of its own user's message. It
  is the owner's moderation.
- Any other record from the mirror's own user changes the mirror room only
  when the mirror sent the request that made it, such as a new message, an
  edit, a restore, or a move. The mirror leaves out any other, so that an
  owner cannot write as the mirror's users.
- No other case needs its own rule. The owner lets only the author save a
  mirror user's message, and lets moderators only delete it
  ([acting as remote users](#acting-as-remote-users)). So a real edit,
  restore, or move of a mirror user's message starts on the mirror, and comes
  back as the record of a request that it sent.
- Each request that the mirror sent lets one record through, once.
- The mirror keeps the requests that it sent until their records arrive, also
  across a restart. Suggested convention: for a week, and at most the 64
  newest of each user. So a mirror that was away for days still writes what
  its users sent meanwhile.
- The mirror changes a copy only with a snapshot from the copy's author. The
  owner keeps `from` in every snapshot of a message
  ([§4.4](../PROTOCOL.md#44-edit)), a moderator's delete included. The mirror
  leaves out any other snapshot, so that an owner cannot change one user's
  copy as another, such as an admin of the mirror.

### Retention

- The mirror keeps which copy is which original apart from the copies, so
  that it finds them after a delete. When its own history retention
  discards a copy ([§4.3.3](../PROTOCOL.md#433-availability-and-retention)),
  it forgets that copy too.
- The owner's retention can discard records before the mirror reads them
  ([reading the room](#reading-the-room)).

### Order

- The owner sends the record of a request before its result
  ([§1](../PROTOCOL.md#1-transport--framing)). So when the result arrives,
  the mirror has received the record. A mirror that handles notifications
  apart from results first finishes every notification that arrived before
  the result, then answers its user. A `reactions` result carries no ID, so
  only this order ties it to its record.
- The mirror applies the records of a `history` page in `log_id` order across
  its arrays, so that a thread exists before its messages, and a message
  before its reactions. It applies room records whatever their `log_id`,
  because a thread's record in a `room_update` keeps its creation `log_id`.

### Rates

- Write the mirror to fit the owner's limits on frames, requests, and
  `history` pages. A link carries every remote user's writes, and reads the
  whole room after an outage, so an owner can give it larger limits.
  Suggested convention: a mirror sends at most 10 frames a second, and 4
  requests at once, on a link's connection, and an owner allows a link at
  least that, and at least 10 `history` pages and 10 `room_list` requests a
  minute.
- The owner can also limit the new messages that a link posts in a minute,
  for all of its remote users together, in addition to each user's own limit.
  So a mirror that makes a new remote user for each message cannot flood the
  room. Suggested convention: 600 a minute.

## Draft extension: `ext:remote`

This recipe needs one change to the wire, which servers advertise as the
capability `ext:remote`. It is a draft: it can still change, and it moves to
the [extensions](../EXTENSIONS.md) once it has proved itself.

Adds remote users: users of another server, the remote server, who appear
on this server as its own users. A link, an account that the operator binds
to the remote server, writes as them. The remote server can also be a
network that does not speak Apron, such as IRC or Slack, whose address is a
URI, such as `ircs://irc.libera.chat:6697` or `https://slack.com`. Its link
is then a bridge inside the server, not an account that signs in. So the
rules for a link's token, invites, and connections do not apply to it.

```jsonc
// -> from the link that a.example's operator bound to wss://b.example/ws: Bob's message on b.example
{
  "method": "message", "id": "bob:c19", "params": {
    "room_id": "ops",
    "body": {"text": "The deploy is done."},
    "ext": {"remote": {"user_id": "bob", "name": "Bob"}}
  }
}
// <- to the room, the link included: the message, from Bob's remote user
{
  "method": "message", "params": {
    "message_id": "1724803600000", "log_id": "1724803600000", "room_id": "ops",
    "from": {
      "user_id": "bob@b.example", "name": "Bob",
      "ext": {"remote": {"server": "wss://b.example/ws", "user_id": "bob"}}
    },
    "body": {"text": "The deploy is done."},
    "ext": {"remote": {"server": "wss://b.example/ws", "user_id": "bob"}}
  }
}
// <-
{"id": "bob:c19", "result": {"message_id": "1724803600000"}}
```

### The `remote` object

```ts
class Remote {                  // user.ext.remote, message.ext.remote, room.ext.remote
  server?: string;              // the address (§1) of the server or network the user, or the original, is from
  via?: string;                 // the address of the link that wrote it here, when it is not server
  user_id?: string;             // the user on server; absent on a link
  name?: string;                // in a link's request only: the user's current name
  room_id?: string;             // on a copy or a mirror room: its room where it was copied from
  message_id?: string;          // on a copy: its ID where it was copied from
  at?: string;                  // on a copy: the original's time, as a log_id (§2.1)
  links?: string[];             // on a room: the addresses of the links that share it
}
```

- `server` is where the user, or the original, is from, however many
  servers it passed through. An IRC user that a.example bridges, mirrored on
  b.example, has `server` `ircs://irc.libera.chat:6697` on both. `via` is the
  address of the link that wrote it on this server, present only when it is
  not `server`, such as `wss://a.example/ws` on b.example. A copy's
  `room_id` and `message_id` are the IDs on the server it was copied from:
  `via` when present, else `server`.
- The server sets `remote` on every user object of each remote user and
  link, current and recorded, so that a mirror can tell them apart in any
  record. This includes the `new` of a `user` notification
  ([§3.3.3](../PROTOCOL.md#333-changes)), also when only the name changed. A
  link's `remote` carries only `server`. A user object's `remote` never
  carries `name`: the object has its own.
- The server sets `remote` on the messages of remote users, and on copies:
  messages that it writes for messages on the remote server.
- A message's `remote` carries `user_id` when its author is a remote user of
  `server`. It carries `room_id` and `message_id` when it is a copy. A
  message can be both, such as a remote user's message from a bridged
  network. A copy whose author is not a user of `server` has no `user_id`:
  the origin of its author is in `from`.
- A mirror sets `at` to the original's `message_id`
  ([§2.2](../PROTOCOL.md#22-message_id)).
- A mirror room's `remote`, or its thread's, carries `server` and `room_id`,
  and `via` when the room it mirrors is itself a mirror room: `server` is
  then the host of the original room.
- The server sets `remote` on a room that links share, with `links`: the
  address of each link that has joined it, or, for a bridge, that the room
  is bridged through, in either direction. A thread carries its room's
  `links`, unless it is private. A room's `remote` can have `links` alone,
  or `links` with `server` and `room_id` for a mirror room that is also
  shared on.
- The IDs in `remote` are the remote server's. They refer to nothing on this
  server.
- `server` and `user_id` hold the values of the link keys `server` and
  `user` ([Appendix A.4](../PROTOCOL.md#a4-links)). `room_id` and
  `message_id` hold those of `room` and `message`, with `via` as the
  `server` key when present, else `server`.

### Remote user identity

- A remote user is an ordinary user. Its `user_id` is the user's ID on
  `server`, `@`, and the host of `server` with its port, if any, such as
  `carol@a.example` ([Appendix A.3](../PROTOCOL.md#a3-prefixes-in-text)). The
  server never assigns it to another user.
- A remote user belongs to the link that made it, which alone writes as it.
  The `user_id`'s host is where the user is from, not which link writes for
  it. Another link's write for the same `user_id`, such as one over a second
  path to the same network, is `denied`.
- The direct path to a network always wins. The server refuses, with
  `denied`, a relayed user whose `server` it has a link to itself. A mirror
  that copies a record of such a user writes it as its own link's user of
  that network, without `via` on the user. Its link to a network takes over
  a user of that network that another link relayed before the direct link
  existed: the user keeps its `user_id`, and loses `via`.
- A server's own users are never relayed. The server refuses, with `denied`,
  a relayed user whose `server` is the server's own address. A mirror does
  not write a user of the owner's whose `server` is the mirror's own address
  and that has `via`, and leaves out that user's records.
- The part of a remote user's `user_id` before `@` holds only the
  characters that Appendix A.3 allows in an ID, except `@`, at most 256
  bytes. The server derives it from `remote.user_id`, which keeps the user's
  exact ID and identifies the user. The server refuses an exact ID that is
  empty, is longer than 256 bytes, has a control character, or starts with
  `~`, the form of a system identity
  ([Appendix A.1](../PROTOCOL.md#a1-system-identities-and-scoped-notices)).
  An exact ID that already fits keeps its form, such as IRC's `foo_bar`.
  Every other exact ID gets a stable suffix, such as `foo_bar-aahtrx` for
  IRC's `foo[bar`. So the same exact ID always maps
  to the same `user_id` on a server, also after the server forgot the user.
  The one exception is two fitting IDs that differ only in case, on a server
  whose `user_id`s ignore case: the second one that the server sees gets the
  suffix.
- A bridge identifies a user by an ID that the network authenticates, such
  as an IRC account rather than a nick, so that no one becomes another by
  taking their name.
- The server keeps a remote user's `name` as the remote server has it, and
  does not add the origin to it. A server with `ext:remote` gives no local
  user a `user_id` with an `@`, such as an email address, so that only
  remote users have one
  ([Appendix A.3](../PROTOCOL.md#a3-prefixes-in-text)).
- The server can give the role `bot` ([§3.3.4](../PROTOCOL.md#334-roles)) to
  a remote user that the remote server marks as a bot, because
  [bots](bot.md#how-it-works) skip the messages of users with that role.

### Addresses

- Servers normalize an address by lowercasing its scheme and host, and keep
  its port and path as written. They compare addresses, and take the host
  and port for a `user_id`, after this. An address with a default port, such
  as `:443` for `wss`, is another address, so operators write addresses
  without one. This is less than the normalization of
  [§1](../PROTOCOL.md#1-transport--framing), which also drops a default
  port, so that every server derives the same `user_id`.
- The server refuses a link whose host and port are another link's (their
  remote users would get the same `user_id`s). It also refuses a link whose
  host and port Appendix A.3 does not allow in an ID, such as an IPv6
  literal. It checks both when it binds a link to an address
  ([links](#links)).

### Links

- A link is bound to one remote server, and writes only for it: for its
  users, and for the users that it relays from other servers.
- A link has one `token`, which both servers keep. The owner makes it, in an
  **invite**: a link ([Appendix A.4](../PROTOCOL.md#a4-links)) with the
  maker's address as `server`, and `token`. The owner's invite also carries
  `room`. In the variant where the owner connects, the mirror makes the
  invite.
- How operators make and use invites is server policy. Suggested
  convention:
  - An owner's admin runs `/remote invite` in the room to share, with or
    without the mirror's address. The mirror's admin runs
    `/remote connect <invite>`.
  - In the variant where the owner connects, a mirror's admin runs
    `/remote accept`, in any room. The owner's admin runs
    `/remote connect <invite>` in the room to share, or puts the invite in
    the owner's configuration. An invite without `room` shares the room
    that `/remote connect` runs in.
- The owner binds the link to the mirror's address in one of two ways: when
  it makes the invite, to the address that its admin gives, such as
  `/remote invite wss://b.example/ws`, or at the invite's first sign-in, to
  the `auth`'s `ext.remote.server` ([link connections](#link-connections)).
  A mirror that made the invite binds the link at its first sign-in. The
  server makes the link for that address if it has none. An owner joins the
  link to the invite's `room`. Afterwards, the server identifies the link by
  the token and that address.
- Whether one invite can make several links, one for each address, is server
  policy, as for an invite that signs up several people
  ([Appendix B.3](../PROTOCOL.md#b3-an-invite-token-signs-up-several-people)).
- When the link is bound at the first sign-in, whoever holds the invite
  chooses the address, and so the host in its users' `user_id`s, such as
  `bob@b.example`. So an admin gives an invite only to the server that it is
  for. The link already writes as any of that server's
  users.
- The invite comes in a `~private` notice, inside a code span, so that no
  client opens it: a client that opened it would sign in as the link. The
  invite can take the `apron:` form,
  `apron:?server=wss://a.example/ws&room=ops&token=…`, because it goes to
  admins' commands and server configuration, not to apps. A server reads
  either form of Appendix A.4, with or without the backticks.
- The server keeps a link's `token`, and every invite, off user objects.
- A server never rotates a link's token in an `auth` result
  ([§3.2.1](../PROTOCOL.md#321-bearer-tokens)). Each invite can carry a new
  token. Each server keeps the token of the latest invite that it used. The
  server that made the invites connects with the token of the link's latest
  sign-in. Suggested convention: it keeps a few earlier tokens working, for
  invites still on their way.
- A bridge never sends to its network what came from it: a record whose
  `remote.server`, or `remote.via`, is the bridge's address. So two servers
  that both bridge one network, and share a room, do not loop. An owner
  still sends a link every record of the rooms it joined, its mirror's
  users' included, which the mirror recognizes as its own.
- The server supports `history` without `room_id`
  ([§4.3](../PROTOCOL.md#43-history)).
- The server joins the link to each thread of a room that the link has
  joined, when every member of the room can see the thread: to the threads
  that exist when the link joins, and to each new one.
- A link's connection can close at any time. Nothing that the server keeps
  depends on it.
- When a link leaves a room, or another user removes it, the server also
  removes the link's remote users from the room and its threads. These leaves
  are not removals: a remote user joins again with its next write or
  `room_join`.

### Link connections

On a link's connection, the owner acts as the Apron server: it sends
`server`, answers requests, and sends the records of the rooms that the link
has joined. The mirror acts as the link's client: it reads the room, and
sends act-as requests. The mirror opens the connection, or, in a variant, the
owner does.

- The server that connects signs in with the link's token, and gives its own
  address in the `auth`'s `ext.remote.server`. The other server does not
  sign in.
- A mirror sends its address also to an owner that bound the link when it
  made the invite ([links](#links)). Such an owner can refuse an `auth`
  whose `ext.remote.server` is another address.
- A token that the owner no longer takes is `denied`
  ([§3.2.1](../PROTOCOL.md#321-bearer-tokens)). An owner whose `server` frame
  does not offer the `token` scheme can answer `unsupported` instead
  ([§3.2](../PROTOCOL.md#32-authentication)).
- The mirror checks that the result's `you.ext.remote.server`, the address
  that the link is bound to, is its own. It takes any other address as a
  refusal, and any error of its sign-in too, except `retry_after` and
  `internal_error`.
- After a refusal, the mirror stops its mirror rooms, and keeps their
  copies. It does not try the token again until a new invite.
- In the variant where the owner connects, the roles swap after its sign-in:
  1. The mirror sends its `server` frame, as to any client.
  2. The owner signs in.
  3. The mirror answers with `you`, the owner as the mirror knows it:
     `user_id` and `name` the owner's host and port, and `ext.remote.server`
     its address. The mirror needs no account for the owner. The token is one
     that the mirror keeps for an owner, so the mirror then sends nothing, and
     waits.
  4. The owner sends its own `server` frame. From then on, the connection is
     signed in as the link, and the mirror reads as on a connection that it
     opened.
- One sign-in is enough: the token proves the owner, which connected, and
  TLS proves the mirror, which accepted.
- The handshake up to the swap is this extension's own. After it, the core
  rules ([§3.1](../PROTOCOL.md#31-server-frame),
  [§3.2.1](../PROTOCOL.md#321-bearer-tokens)) apply with the roles as
  swapped.

```jsonc
// in the variant: a.example, the owner, connects to b.example, the mirror
// mirror to owner, as to any client
{"method": "server", "params": {"apron": 11, "capabilities": ["rooms", "history", "ext:remote"], "auth": ["token"]}}
// owner to mirror
{"method": "auth", "id": "a1", "params": {"scheme": "token", "token": "lnk_Qm7x…", "ext": {"remote": {"server": "wss://a.example/ws"}}}}
// mirror to owner: the owner as b.example knows it; the mirror then waits
{"id": "a1", "result": {"you": {"user_id": "a.example", "name": "a.example", "ext": {"remote": {"server": "wss://a.example/ws"}}}}}
// owner to mirror: the roles swap, and the connection is signed in as the link
{"method": "server", "params": {"apron": 11, "capabilities": ["rooms", "history", "ext:remote"], "auth": ["token"]}}
// mirror to owner: it reads from its place, as on a connection that it opened
{"method": "history", "id": "b1", "params": {"after": "1724803600001"}}
```

### Acting as remote users

- The server ignores `remote` in requests, except in a link's `auth` and
  requests (otherwise a local user could claim to come from another server).
- A `message`, `reactions`, `me`, `room_join`, `room_leave`, or `room_set`
  request from a link with `ext.remote.user_id` acts as the remote user with
  that `user_id` on the link's server. With `ext.remote.server` too, it acts
  as the remote user with that `user_id` on that server, a user that the
  link's server relays. A link's requests without `ext.remote.user_id` act
  as the link.
- The server makes the remote user if it does not exist. It sets
  `remote.server` to the link's server, or, for a relayed user, to the
  user's own server, with `via` the link's address.
- A link's request with `ext.remote.user_id` can also carry
  `ext.remote.name`, the user's current name as the remote server has it.
  When it is not empty, and differs from the name that the server last took
  from the link for that user (or, when it kept none, from the user's
  `name`), the server takes it before the request, as a `me` with that
  `name` would ([§3.3.2](../PROTOCOL.md#332-profile)). The name never fails
  the request: the server trims or ignores a name that it would refuse. A
  `me` request's own `name` wins.
- Deduplication ([§1.2](../PROTOCOL.md#12-retries-and-deduplication))
  leaves out `ext.remote.name` when it compares params, and a duplicate need
  not apply it.
- `reactions`, `room_join`, and `room_leave` take `ext` for this, as `me`,
  `message`, and `room_set` do ([§4.13](../PROTOCOL.md#413-ext)).
- These requests follow the rules for that user. For example, only the remote
  user who sent a message can edit it ([§4.4](../PROTOCOL.md#44-edit)),
  unless [`ext:editors`](../extensions/ext_editors.md) shares its editing.
- A link acts only in rooms that it has joined, threads included, so never
  in a thread that not every member of its room can see. The error for any
  other room that the link can see, `denied`, carries
  `"data": {"ext": {"remote": "not_joined"}}`. A room that the link cannot
  see gets `invalid_params`, as an unknown room does
  ([§1.1](../PROTOCOL.md#11-envelope-and-replies)).
- A remote user's first write in a room joins it to the room
  ([§4.2.2](../PROTOCOL.md#422-membership)), also after it left. In a thread,
  it also joins the rooms above that the user needs in order to see the
  thread.
- A remote user that another user removed is not joined again. The error for
  its writes and its `room_join` in that room carries
  `"data": {"ext": {"remote": "removed"}}`.
- A `room_set` from a link, with `ext.remote.user_id`, creates or saves a
  thread of a room that the link has joined, and nothing else. Anything else
  is `denied`, as is a link's own `room_set`.
- A thread that a remote user creates is visible to every member of its
  room, whatever `private` says, or the server refuses it. The server joins
  the link to the thread before the result, so that the thread's records
  reach the link from its first one.
- The result of a `me` request from a link carries the remote user as `you`.
- Threads that remote users create count toward the server's limits on
  threads. Suggested convention: a limit for each link, below the server's
  own.

### Reading text

Servers never change `body.text`. A message's text stays as its author's
composer wrote it, with the IDs of the author's server. So clients read the
references in a remote user's text relative to that server, and find the
users that it mentions in `mentions`, which servers map like any other ID.
Other protocols also leave the text as written, and carry mentions beside
it: Matrix in `m.mentions`, ActivityPub in `Mention` tags, and XMPP in
references (XEP-0372). Bridges to other networks, such as mautrix and
matterbridge, do translate text, as the
[Slack bridge](slack_bridge.md#mapping) does.

- A message's **origin** is the server of its author: the `remote.server` of
  the author's user object, or this server for a local author. The **origin
  host** is that address's host and port, as a `user_id` uses it
  ([addresses](#addresses)).
- Clients read the text of a local author as without the extension.
- In a remote author's text:
  - `@x`, where `x` has no `@`, refers to the origin's user `x`, which is
    `x@<origin host>` on this server.
  - `@y@h` refers to this server's user `y` when `h` is this server's host,
    and to the user `y@h` otherwise, because a user of a third server has
    the same `user_id` on every server.
  - Clients find this from `mentions`, without this server's host: `@y@h`
    refers to `y` when `mentions` lists `y` but not `y@h`. A server maps
    `y@<its own host>` in `mentions` to `y` ([Mapping](#mapping)). (Neither
    the `server` frame nor `remote` carries the server's own address, and
    the address that a client connects to can differ from the one that other
    servers use.)
  - `@&role` and `#room` refer to the origin's roles and rooms. Clients show
    them as written, or show `#room` as a link with the origin's address as
    `server` ([Appendix A.4](../PROTOCOL.md#a4-links)).
  - A link without `server` refers to the origin.
- Only the users in `mentions` are mentioned
  ([§3.5.5](../PROTOCOL.md#355-mentions)). A token that refers to no user in
  `mentions` renders as written.
- A bridge inside a server writes its network's users' text in the same way,
  with the network as their origin: `@x` for a user of the network, where
  `x` is the part of its `user_id` before the `@` (a network's own IDs may
  not fit a mention), and `@y@h` for anyone else, this server's users
  included. A network user who
  has claimed a local account posts as that account, so the bridge writes
  this server's IDs for them. The bridge sets `mentions` to match, when it
  knows who is mentioned.
- A bridge reads an Apron message for its network as clients do: relative to
  the author's origin, and against `mentions`.

For example, Bob of b.example mentions Carol of a.example and Dave of
b.example in a room that a.example owns, and c.example mirrors too:

```jsonc
// on b.example, as Bob's composer wrote it
"body": {"text": "Done, @carol@a.example and @dave.", "mentions": ["carol@a.example", "dave"]}
// on a.example, the owner
"body": {"text": "Done, @carol@a.example and @dave.", "mentions": ["carol", "dave@b.example"]}
// on c.example, another mirror
"body": {"text": "Done, @carol@a.example and @dave.", "mentions": ["carol@a.example", "dave@b.example"]}
```

- On b.example, Bob is a local author, so clients read the text as written.
- On a.example, the origin host is `b.example`. `@carol@a.example` refers to
  `carol`, because `mentions` lists `carol` but not `carol@a.example`.
  `@dave` refers to `dave@b.example`.
- On c.example, `@carol@a.example` refers to `carol@a.example`, and `@dave`
  to `dave@b.example`.

A client without the extension shows the text as written. It still notifies
the right users, because notifications come from `mentions` alone.

### Display

- Clients show the host of `server` with the user's name, such as
  "Carol (a.example)". The host keeps its port unless it is the default for
  the scheme, so that two servers on one host stay apart, such as
  "irc.libera.chat" for `ircs://irc.libera.chat:6697`.
- Clients read the origin from `remote`, never from the `user_id`.
- Clients show each room and thread from its own `remote`. Suggested
  wording: a room with `links` alone is a shared host, such as "Shared host
  · with b.example, irc.libera.chat". A room with `server` is a shared
  remote, such as "Shared remote · hosted by a.example", and with `links`
  too, "Shared remote · hosted by a.example, also with irc.libera.chat".
- Clients leave links out of member lists. A room's `links` already say who
  it is shared with.
- `message_id` is opaque. Clients show `at`, when present, as the message's
  time.
- Clients offer a link built from `remote`, such as to the original message,
  only when the scheme of its `server` key is `ws` or `wss`. Otherwise they
  show the host of `server`.

The capability covers the shapes that clients read: `remote` on users,
messages, and rooms, the form of a remote user's `user_id`, how to read a
remote user's text, and the error data. So a server advertises it also when
all of its links are bridges. Without the capability, clients show remote
users and their messages as local ones, told apart only by the `@` in their
`user_id`s, and servers drop `remote` from requests.

## Limits

- **The owner needs to be up.** While the mirror has no connection to the
  owner, its users can read the mirror room, but not write in it.
- **Latency.** A mirror user's write waits for the owner. After a close, it
  also waits for a new connection and sign-in.
- **Times.** A copy's `log_id` is its commit time on the mirror. A record
  that is copied late, such as after an outage, shows the time it arrived, at
  the end of the room. Clients with
  [`ext:remote`](#display) can show the original time.
- **Moderation.** The owner's moderators moderate the room for every server.
  A mirror's admins can hide copies and remove remote users only for their
  own users. A tombstone has no `ext`, so a deleted copy no longer shows its
  origin.
- **Threads.** A thread that only some members of the owner's room can see is
  not mirrored. Some servers make each thread of a private room visible only
  to its members, and some allow no threads in a private room. So the
  threads of a private shared room are mirrored only where the owner makes
  them visible to every member, and the mirror allows them.
- **Text in other clients.** A client without
  [`ext:remote`](#reading-text) reads a remote user's text as a local user's.
  So `@dave` from b.example can show as this server's `dave`. It still
  notifies only the users in `mentions`.
- **Shared editing.** For now, editing that
  [`ext:editors`](../extensions/ext_editors.md) shares does not cross a link.
  The mirror leaves `ext.editors` off its copy. So a shared save on the owner
  shows on mirrors as an edit by the message's author.
- **One owner.** Moving a shared room to another owner means a new room.

## Appendix: Link webhooks

A mirror and an owner can agree to wake the mirror with webhook calls, in
place of the owner connecting. This suits a pair where the owner cannot or
should not connect to the mirror, but can make HTTPS calls to it, such as
when both servers want to sleep, and the owner can make calls but not hold
connections. The mirror then registers a webhook for the link, closes its
connection, and reads again when a call arrives. It also reads after its own
users' requests, and now and then, in case a call was lost.

- A link's webhook is a `push_register` of kind `webhook`, with the trigger
  `records` and the mode `thin` ([§4.9.2](../PROTOCOL.md#492-triggers),
  [§4.9.4](../PROTOCOL.md#494-webhook)). It calls the link for every record
  of the rooms that the link has joined, the link's own included.
- A server that lets only links use `records` need not list it in
  `server.push.webhook` ([§4.9.2](../PROTOCOL.md#492-triggers)), so a mirror
  registers without looking. When the server refuses the registration
  ([§4.9.1](../PROTOCOL.md#491-registration)), the mirror stays connected.
- The server does not send `token` in a link's webhook calls. The link signs
  in with its own token, so every request of the link comes through it: its
  own, such as a `room_leave` that unshares a room, and those with
  `ext.remote.user_id`.
- A thin call covers every record committed before the server sent it, and
  a record after it gets another thin call, so no record waits for the
  mirror's next poll.
- The server accepts a link's webhook only when its `url` is `https`, or
  `http` on a loopback host, on the host and port of the link's server
  (otherwise a link could make the server send requests elsewhere). It
  compares hosts and ports after normalization
  ([§1](../PROTOCOL.md#1-transport--framing)), with `wss` and `https` both
  on port 443 by default, and `ws` and `http` on 80. It also verifies the
  `url`, as for every webhook.
- The mirror serves this URL on the host and port of its own address,
  `https` for `wss` and `http` for `ws`, at a path of its choosing. It
  answers the verification with the owner's `signature_keys` and the
  registration's `endpoint_id`, and checks the signature of each call. It
  answers 204, or 410 for a URL that it no longer serves, which removes the
  registration ([§4.9.1](../PROTOCOL.md#491-registration)).
- A mirror that sleeps registers on each connection. The verification can
  arrive before the `push_register` result, so the mirror expects it from
  when it sends the request. A connected mirror can ignore the calls.
