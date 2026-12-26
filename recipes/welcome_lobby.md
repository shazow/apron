# Welcome lobby

**Can a server keep newcomers in a public lobby until someone welcomes them
in?** Yes. The server shows newcomers one public room, the lobby, and hides
every other room from them. Newcomers introduce themselves there. An admin or
moderator then welcomes them in with a command, and the server shows them the
rest of the server. Clients learn all of this from frames that they already
handle.

## How it works

1. **The server keeps one public room as the lobby,** such as `lobby`, titled
   "Public Lobby". Members join it like any other public room
   ([§4.2.2](../PROTOCOL.md#422-membership)). Admins and moderators join it to
   see introductions. Only they edit its record, because its description
   speaks for the server (step 3).
2. **Newcomers see only the lobby and its threads.** Guests and waiting
   accounts (step 4) are the **restricted users**:
   - Every other room answers as a room that does not exist
     ([§1.1](../PROTOCOL.md#11-envelope-and-replies)), in every request that
     refers to it, such as `history`, `room_join`, or `reply_to`.
     `room_list` never lists it ([§4.2.1](../PROTOCOL.md#421-listing)).
   - The server joins each new restricted user to the lobby, in place of the
     room where members start ([§4.2.2](../PROTOCOL.md#422-membership)).
   - The lobby is their default room
     ([§3.5.1](../PROTOCOL.md#351-creating)). A request without `room_id`
     goes there.
   - They post, edit their own messages, and react in the lobby and its
     threads. They see each other there.
   - They set a display name with `me` ([§3.3.2](../PROTOCOL.md#332-profile)),
     so that their introduction carries a name.
   - They start no room or thread, and nobody adds them to another room. The
     server refuses these requests.
   - They do not register webhooks
     ([§4.9.4](../PROTOCOL.md#494-webhook)).
   - Admins, moderators, and bots are never restricted. But a bot acts for
     its owner ([Bots](bot.md)). While its owner waits, the bot does not sign
     in, and the server does not call its webhooks.
   - The server adds the role `guest` to every guest's current user
     objects ([§3.3.4](../PROTOCOL.md#334-roles)), as it adds `waiting` and
     `welcomed` (step 4). Guests choose their names, so a guest can take a
     member's name. The role shows that it is a guest (Clients, below).
   - When a restricted user joins the lobby or one of its threads, the
     server sends the room's other members a `user` notification whose `new`
     is the user's current object, with its roles
     ([§3.3.3](../PROTOCOL.md#333-changes)), as on a welcome (step 6). So
     others can tell newcomers apart as they arrive.
   - The server logs a guest's joins and leaves of the lobby as memberships
     ([§4.2.2](../PROTOCOL.md#422-membership)), so that moderators see
     newcomers arrive before they post.
   - The server does not share the lobby or its threads with other servers
     ([Trusted federation](trusted_federation.md)), so that what newcomers
     post stays on the server.
   - Nothing in the lobby refers to a room outside it. The server refuses a
     move of a message or a thread into or out of the lobby, and a reply in the
     lobby to a message outside it, with `denied`. A reply in another room can
     quote a message in the lobby.
3. **The lobby's description tells newcomers what to do.** When the server
   sets no `description` of its own, it uses the lobby's description in the
   `server` frame ([§3.1](../PROTOCOL.md#31-server-frame)) for a connection
   that has not signed in, and for a restricted user. When the server sets a
   description of its own, it can use the lobby's description as `welcome`
   instead. Clients show both, so the server does not send the same text
   twice. After an edit of the
   description, or a sign-in that changes which description applies, the
   server sends a new `server` frame. When someone welcomes the newcomer, a
   `~private` notice tells the newcomer what happened and what to do next
   ([Appendix A.1](../PROTOCOL.md#a1-system-identities-and-scoped-notices)).
4. **A newcomer who signs up becomes a waiting account.** Self sign-up makes
   an account that is still restricted
   ([§3.2](../PROTOCOL.md#32-authentication)). Examples are a passkey
   registration, a new email address or external identity, and a guest who
   adds one of these before anyone welcomes it. As in step 6, the guest
   becomes the account, and loses the role `guest`. The account lasts across
   connections, for as long as the server keeps idle accounts, so that
   someone can welcome it later. A server can remove a waiting account that
   only spams, and its records. It then sends a `user` notification whose `new` is `{}`
   ([§3.3.3](../PROTOCOL.md#333-changes)). The server adds the role `waiting`
   to the account's user objects ([§3.3.4](../PROTOCOL.md#334-roles)). The
   server derives `guest`, `waiting`, and `welcomed` (step 6) from the
   user's state, and does not store them. No command, invite, or
   configuration grants any of these roles. An account from an invite, such
   as an invite token
   ([Appendix B.3](../PROTOCOL.md#b3-an-invite-token-signs-up-several-people)),
   is a member at once.
5. **An admin or moderator runs `/welcome`** ([§4.1](../PROTOCOL.md#41-command)).
   The command finds its target in this order:
   1. The command uses the one user in `mentions`
      ([§3.5.5](../PROTOCOL.md#355-mentions)). The text of the mention does
      not matter, such as `@guest_5` or "@Guest 5".
   2. Else, the command uses a `user_id` that is the one word after the
      command, with or without a leading `@`.
   3. Else, the command uses the author of the message in `reply_to`.

   So a moderator can reply `/welcome` to an introduction. With no target, or
   with several mentions, the command is `invalid_params`. An unknown user, or
   a guest who has left, is `invalid_params` too. A sender who is not an
   admin or moderator gets `denied`. Welcoming a member changes nothing.
   Before the result, the welcomer gets a `~private` notice that says what
   happened.
6. **A welcomed guest adds a sign-in to become a member.** The guest gets the
   role `welcomed` in `user` notifications: `you` to its own connections, and
   `new` to the users who share the lobby with it
   ([§3.3.3](../PROTOCOL.md#333-changes)). Its notice says what to do next,
   such as "@grace welcomed you. Add a passkey to finish joining; until you
   do, closing this page ends your visit." The guest is still restricted.
   When it adds a passkey ([§4.10](../PROTOCOL.md#410-webauthn-authentication)),
   an email address ([§4.11](../PROTOCOL.md#411-email-sign-in)), or an
   external identity ([§4.12](../PROTOCOL.md#412-external-sign-in)), the
   guest becomes a member account, not a waiting one. The account is the
   guest, so what the guest posted is the account's. Its user objects lose
   the roles `guest` and `welcomed`. The server can keep the guest's
   `user_id` for the account, or give the account a new `user_id`. With a
   new `user_id`, it sends a `user` notification with `new` and `old`
   ([§3.3.3](../PROTOCOL.md#333-changes)) to the users who share a room with
   the account and to the account's own connections. Clients then treat the
   guest's records as the account's. The account keeps the guest's rooms,
   and joins the room where members start (step 8). When a guest signs in to
   an existing account instead, the server announces that the guest left,
   and does not send `old` (§3.3.3).
7. **A waiting account becomes a member at once.** The server stores the
   change. It sends `user` notifications whose `roles` no longer hold
   `waiting`, and a new `server` frame if the description changes.
8. **The server joins a new member to the room where members start,** such
   as `general`. The member sees that room in `joined` of `room_update`
   ([§4.2.3](../PROTOCOL.md#423-updates)), with its members and the
   membership. The member keeps the lobby. `room_update` does not announce the
   other rooms that the member can now see. So the client lists its rooms
   again (Clients, below), and nothing reconnects. In `room_list`, the server
   ignores a `latest_log_id` from before the welcome. The result is then a
   full listing without `left` ([§4.2.1](../PROTOCOL.md#421-listing)). A
   server can also send the records of the rooms that `room_list` would put
   in `not_joined`, in `updated`. A client that adds them as rooms not joined
   shows them before it lists its rooms. A welcomed guest that becomes an
   account lists its rooms again, as after any sign-in
   ([§3.3.3](../PROTOCOL.md#333-changes)). A waiting account gets the
   `room_update` with the welcome, and then a `~private` notice, such as
   "@grace welcomed you in."

Before sign-in, a newcomer sees the lobby's description:

```jsonc
// <- to a new connection while the lobby is open
{
  "method": "server", "params": {
    "apron": 11,
    "capabilities": ["command", "rooms", "history", "edit", "reactions"],
    "auth": ["webauthn", "token", "guest"], "signup": ["webauthn", "token"],
    "title": "Example Chat",
    "description": "**Public Lobby.** Say hello, and tell us why you came. An admin or moderator will welcome you in. Add a passkey to keep your place while you wait."
  }
}
```

Grace, a moderator, welcomes Ada, a waiting account, by a reply to Ada's
introduction:

```jsonc
// -> from Grace
{
  "method": "command", "id": "c40", "params": {
    "room_id": "lobby", "reply_to": {"message_id": "1724804000000"},
    "body": {"text": "/welcome"}
  }
}
// <- to Ada's connections
{"method": "user", "params": {"you": {"user_id": "ada", "name": "Ada", "roles": []}}}
// <- to the users who share a room with Ada
{"method": "user", "params": {"new": {"user_id": "ada", "name": "Ada", "roles": []}}}
// <- to Ada's connections: the description for members
{
  "method": "server", "params": {
    "apron": 11,
    "capabilities": ["command", "rooms", "history", "edit", "reactions"],
    "auth": ["webauthn", "token", "guest"], "signup": ["webauthn", "token"],
    "title": "Example Chat",
    "description": "A chat for the Example project: releases, help, and *off-topic*."
  }
}
// <- to Ada's connections: the room where members start
{
  "method": "room_update", "params": {
    "joined": [
      {
        "room_id": "general", "log_id": "1724800000000", "title": "General",
        "latest_log_id": "1724804100001", "history_log_id": "1724800000000",
        "members": [{"user_id": "ada"}, {"user_id": "bob"}, {"user_id": "grace"}]
      }
    ],
    "memberships": [
      {"log_id": "1724804100001", "room_id": "general", "members": [{"user": {"user_id": "ada", "name": "Ada"}, "joined": true}]}
    ],
    "users": [
      {"user_id": "ada", "name": "Ada", "roles": []},
      {"user_id": "bob", "name": "Bob", "roles": []},
      {"user_id": "grace", "name": "Grace", "roles": ["moderator"]}
    ]
  }
}
// <- to Ada's connections
{
  "method": "message", "params": {
    "room_id": "lobby",
    "from": {"user_id": "~private", "name": "Only you"},
    "body": {"text": "@grace welcomed you in."}
  }
}
// <- to Grace's connection
{
  "method": "message", "params": {
    "room_id": "lobby",
    "from": {"user_id": "~private", "name": "Only you"},
    "body": {"text": "@ada is in: they are a member now."}
  }
}
// <-
{"id": "c40", "result": {}}
// -> from Ada, after a join that she did not ask for
{"method": "room_list", "id": "a9", "params": {"latest_log_id": "1724804000000"}}
// <- a full listing: the server ignores a latest_log_id from before the welcome
{
  "id": "a9", "result": {
    "joined": [
      {
        "room_id": "general", "log_id": "1724800000000", "title": "General",
        "latest_log_id": "1724804100001", "history_log_id": "1724800000000"
      },
      {
        "room_id": "lobby", "log_id": "1724790000000", "title": "Public Lobby",
        "latest_log_id": "1724804000000", "history_log_id": "1724790000000"
      }
    ],
    "not_joined": [
      {
        "room_id": "1724803399000", "log_id": "1724803399000", "title": "Ops",
        "latest_log_id": "1724803900000", "history_log_id": "1724803399000"
      }
    ]
  }
}
```

A server can send the `server` frame after the rooms instead.

## Closing the lobby

An admin or moderator can close the lobby to newcomers, such as during a
raid, and open it again. Suggested command: `/lobby close` and `/lobby open`,
with `/lobby` alone to show whether it is open. A command that only flips the
state is risky: two moderators who close the lobby at once open it again.
While the lobby is closed:

- A new connection gets a `server` frame without `guest` in `auth`, and
  without the sign-up schemes that work without an invite. `token` stays in
  `signup` when an invite is a bearer token
  ([Appendix B.3](../PROTOCOL.md#b3-an-invite-token-signs-up-several-people)).
  Otherwise `signup` is `[]`. Its description does not come from any room. A
  guest `auth` is `unsupported` ([§3.2](../PROTOCOL.md#32-authentication)).
- Each connected guest, also a welcomed one, gets a `~private` notice that
  the lobby is closed. Then it gets an error without `id`, with the code of
  `denied` ([§1.1](../PROTOCOL.md#11-envelope-and-replies)), and the server
  closes its connection, for example with WebSocket close code 1008 (policy
  violation). Clients do not reconnect automatically after `denied`, so the
  guest does not try a guest `auth` that would fail.
- Waiting accounts still sign in, see the lobby, and can be welcomed.
- Members still see the lobby.

Each change sends every connection a new `server` frame. When the lobby opens
again, all of its history is public again, also what members posted while it
was closed.

```jsonc
// <- to each connected guest
{
  "method": "message", "params": {
    "room_id": "lobby",
    "from": {"user_id": "~private", "name": "Only you"},
    "body": {"text": "The Public Lobby is closed."}
  }
}
// <- then, before the server closes the connection
{"error": {"code": -32001, "message": "The Public Lobby is closed. Ask for an invite link."}}
// <- to a new connection while the lobby is closed
{
  "method": "server", "params": {
    "apron": 11,
    "capabilities": ["command", "rooms", "history", "edit", "reactions"],
    "auth": ["webauthn", "token"], "signup": ["token"],
    "title": "Example Chat"
  }
}
```

## Other modes

A server can offer the lobby as one of three access modes:

- **Public**: guests see every room that is not private
  ([§4.2.4](../PROTOCOL.md#424-creating-and-editing)), as usual. The server
  need not give them the role `guest`.
- **Lobby**: this recipe.
- **Private**: no guests, and no scheme makes an account by itself. New
  people come in with an invite, such as an invite token
  ([Appendix B.3](../PROTOCOL.md#b3-an-invite-token-signs-up-several-people)).
  A server can also let in identities that its configuration lists, such as
  in an allowlist, or with a role such as `admin`. These identities sign in
  with a scheme in `auth`, so `signup` need not list it, also in a closed
  lobby. `/welcome` lets in waiting accounts from an earlier lobby. Before
  sign-in, the `server` frame holds only what signing in needs.

A closed lobby is private for newcomers, while waiting accounts keep their
place. Invites work in every mode, and make members.

## Clients

Clients need little. They already show the server's `description` and
`welcome`, show `~private` notices, merge `user` notifications, and add rooms
from `room_update`. A client can help in these ways:

- The client offers the commands that the server lists for the user
  ([`ext:command_list`](../extensions/ext_command_list.md)). A server lists
  `/welcome` and `/lobby` only to those who may run them.
- The client keeps `reply_to` on a command that the user sends as a reply.
  Then `/welcome` as a reply works.
- The client shows roles as badges ([§3.3.4](../PROTOCOL.md#334-roles)).
  Then moderators see who is `waiting` or `welcomed`.
- The client shows the role `guest` like any other role. Then a guest that
  takes a member's name does not pass for the member (step 2).
- After a `user` notification with `old`, the client treats the records of
  `old.user_id` as those of `new.user_id` (step 6).
- The client offers a restricted guest a way to add a passkey, an email
  address, or an external identity to its account.
- The client lists its rooms again after a join that it did not ask for, or
  when its user's `waiting` role goes away (step 8). It can add the records
  in `updated` of rooms that it does not know as rooms not joined.

## Limits

- **Guests are ephemeral.** A welcome lasts only as long as the guest's
  connection. A welcomed guest who leaves before it signs up loses the
  welcome, and comes back as a new guest. A welcomed guest who signs in to an
  existing account signs in as that account, which stays as it is: a waiting
  account still waits.
- **Logged records keep the guest's `user_id`.** A server that gives the
  account a new `user_id` (step 6) sends `old` only when it makes the
  change. Logged records keep the old `user_id`
  ([§3.3.3](../PROTOCOL.md#333-changes)). A client that misses that `user`
  notification shows the records as the guest's. It shows them as the
  account's only if the server tells it of the change later, such as when
  the client lists its rooms, or if the server logs new snapshots of the
  records under the account.
- **Roles come from current user objects.** A recorded object, such as a
  message's `from`, may also carry roles from the time of the record
  ([§3.3.1](../PROTOCOL.md#331-user-objects)). So a client that never got a
  current object of a guest that has left may show the guest's records
  without the role `guest`.
- **Roles are labels.** `guest`, `waiting`, and `welcomed` are only for
  display ([§3.3.4](../PROTOCOL.md#334-roles)). Clients learn which rooms
  the user sees from `room_list` and `room_update`, not from roles.
- **No signal for the lobby.** No capability or `ext` key says that a server
  has a lobby, which room it is, or whether it is open. Members learn that
  the lobby is public only from its title or description.
- **No notice of rooms that become visible.**
  [§4.2.3](../PROTOCOL.md#423-updates) announces the rooms that the user
  joins, not the rooms that the user can now see. A client that does not list
  its rooms again shows them only after its next `room_list`. Records in
  `updated` for these rooms go past what §4.2.3 lists.
- **One shared lobby.** Every newcomer sees every other newcomer, and what
  they post. Everything in the lobby is public while it is open.
- **No way back.** A member does not become a waiting account again. The
  server's moderation, such as `/kick`, handles a member who misbehaves.
