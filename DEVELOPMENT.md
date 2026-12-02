# Development

This repository holds the protocol ([PROTOCOL.md](PROTOCOL.md)), its
[history](HISTORY.md), the shared wire fixtures in
[`tests/fixtures/wire`](tests/fixtures/wire/README.md), a JSON Schema of the
frames in [`schema`](schema/apron.schema.json), and minimal example servers in
[`servers`](servers). The main implementations live in their own
repositories, each with its own development guide, tests, and CI:

- [apron-chat/apron-server-go](https://github.com/apron-chat/apron-server-go):
  the Go reference server, implementing every capability in PROTOCOL.md, and
  the browser interoperability tests against the web client.
- [apron-chat/apron-web](https://github.com/apron-chat/apron-web): the
  SvelteKit and TypeScript web client, deployed at `https://web.apron.chat`.
- [apron-chat/apron-server-cloudflare](https://github.com/apron-chat/apron-server-cloudflare):
  the public demo backend at `wss://server.apron.chat/`, a TypeScript Worker
  and SQLite Durable Object.

The Go server, the web client and terminal.apron.chat check out this
repository as a submodule to run the fixtures; after a protocol or fixture
change, update the submodule there:

- The session fixtures (`tests/fixtures/wire/session`) run in the Go server's
  `make test-wire`, through `tests/interop/wire.spec.ts`. Each fixture plays
  the server, and the web client is under test.
- The replay fixtures (`tests/fixtures/wire/replay`) run in the web client's
  `npm test`, through `src/lib/protocol/wire-replay.test.ts`, and
  `tests/fixtures/history.json` and `tests/fixtures/webauthn.json` through
  `src/lib/protocol/protocol-fixtures.test.ts`.
- `tests/fixtures/push.json` holds push payloads and registrations that only
  `tests/schema/validate.py` checks.
- `tests/fixtures/terminal.json` holds terminal embed outputs and the screens
  that clients show for them ([PROTOCOL.md §4.8.6](PROTOCOL.md#486-embedterminal)).
  They run in
  [apron-chat/terminal.apron.chat](https://github.com/apron-chat/terminal.apron.chat)'s
  `npm test`, through `test/fixtures.test.mjs`, in a headless xterm.js. Each
  case has a `level`, so a client with a smaller renderer can run only the
  `MUST` and `SHOULD` cases.

## Conformance

`tests/conformance/conform.py` checks a running server against PROTOCOL.md:
the core checklist (§3.6), each capability and sign-in scheme that the server
advertises, and the schema for every frame it sends. CI runs it against the
minimal servers:

```sh
uv run servers/python-minimal/apron_server.py &
uv run tests/conformance/conform.py ws://127.0.0.1:8765
```

It prints one line per check, with a stable ID and the section that it checks:
PASS, FAIL on a broken rule, WARN on a SHOULD, SKIP with the reason, or MANUAL
for a rule that only a person can check, such as what a sign-in page shows.
MANUAL items are listed again at the end, and never fail a run. An ID is
`<scheme or area>.<area>.<name>`, where the middle part is the attacker that the
rule guards against (`A1` to `A5`) or a plain area, such as `shape`:
`external.A3.verifier`, `core.shape.server-frame`. `--list` prints every check.
A refusal by the server's policy, such as a guest who may only read, skips the
check with the server's message. A check that skips because a setup check, such
as the one that finds the default room, did not pass gives that check's ID and
result. A failed check can print hints under its line: which connection waited,
for what, and what it received instead, whether another connection of the check
received it, and what the rule asks for.

Each check opens its own connections, often several, and each connection waits
for its `server` frame. A server sends that frame immediately (§3.1), so build
it from state that the server already holds, not from a request it makes per
connection. `core.shape.server-frame-prompt` fails if a frame took more than 2
seconds, and says which check waited longest. A connection waits up to 10
seconds before its check fails.

- `--only PATTERN` runs the checks whose IDs match a glob, such as
  `'external.A3.*'`. It repeats.
- `--exclude PATTERN` leaves out the checks whose IDs match a glob, such as
  `'push.*'`. It repeats, and wins over `--only`. A setup check that it
  leaves out does not run, and the checks that need it skip.
- `--scheme NAME` runs one sign-in scheme's profile, and the core checks. It
  repeats.
- `--trace` prints the frames that each connection of a failed check sent and
  received, with the time since the connection opened.
- `--repeat N` runs the checks N times, and lists the checks whose results
  differ between the runs. A timing or concurrency bug often fails only some
  of the time.
- `--wait SECONDS` sets how long a check waits for an expected frame (default
  2), such as for a server across a slow link. Longer waits scale with it. A
  server frame that comes after 2 seconds still fails
  `core.shape.server-frame-prompt`.
- `--require NAMES` fails the run unless the server advertises these
  capabilities or sign-in schemes, such as `history,rooms`. Without it, a
  capability that a server stops advertising only turns its checks into SKIPs.
  It repeats.
- `--strict` exits 1 on a WARN, as on a FAIL.
- `--hide-skips` prints no SKIP lines, and counts the skips by reason and area
  at the end, such as `22  not advertised (webauthn)`.
- `--junit PATH` writes JUnit XML for CI: a FAIL is a failure, a SKIP or MANUAL
  is skipped, and a WARN passes with its message in `system-out`.
- `--json PATH` writes a report: `{"tool", "version", "target", "started",
  "runs", "server", "results": [{"id", "section", "status", "run", "message",
  "notes", "hints", "seconds"}], "summary"}`, with a count for each status in
  `summary`. `server` is the server frame's `params`. `run` counts from 1.
  `hints` is empty unless the check failed. With `--trace`, each result also
  has `trace`, its lines.
- `--token` signs in with a token instead of as a guest. It posts messages and
  creates users, so point it at a test server.
- `--webhook` and `--webpush` serve a webhook and a Web Push endpoint on a
  loopback address, and check the server's deliveries to them (see
  [Push and webhooks](#push-and-webhooks)).
- `--origin` sets the `Origin` of a WebAuthn ceremony that conform.py runs
  itself, with a software authenticator. It defaults to the server's own origin.

Some checks, such as `core.shape.schema`, judge every frame of the checks that
ran before them. They say how many they judged, and skip if there were none, so
with `--only` they cover only the frames of the chosen checks and of the setup
checks those need. A violation names the check where it first came.

Most sign-in checks need no one to sign in: begins, the sign-in pages' answers
and headers, made-up codes and tokens, and `ext:oauth`'s endpoints. With
`--sign-in`, someone signs in on the server's pages, and conform.py catches each
redirect on a loopback address. It checks the redirect, the code's bindings, the
token, an addition, and a switch to another account. Without `--portal`, a
person signs in in a browser:

```sh
uv run tests/conformance/conform.py wss://chat.example/ws --sign-in
```

### Portals

`--portal COMMAND` signs in with a program instead of a person. conform.py
runs `COMMAND <authorization URL>` once for each sign-in, with these
environment variables:

- `APRON_PORTAL_REDIRECT_URI`: the request's `redirect_uri`. The sign-in ends
  when the browser is sent there.
- `APRON_PORTAL_DECISION`: `allow`, or `decline`.
- `APRON_PORTAL_IDENTITY`: who signs in, such as `default`. The same name is the
  same account. The portal makes a new identity for a name that it has not
  seen, such as a new passkey or another test subject.
- `APRON_PORTAL_STATE`: a directory that lasts for the run, for the portal's
  own state.

The portal prints the URL that the page redirected to as its last line of
output, and exits 0. Otherwise it exits non-zero, with the reason as its last
line on standard error, and the checks that needed the sign-in skip with it.

`tests/conformance/portals/passkey.cjs` drives a page in Chromium with a
virtual passkey authenticator, which keeps each identity's passkeys for the
run. It finds buttons by what their text means, so it works on most passkey
pages, on external pages that sign in with a passkey, and on a test identity
provider's form. It needs Node.js and Playwright with Chromium. Write a portal
of the same shape for another kind of sign-in page.

### In an implementation's CI

Start the server on `localhost` with a fresh store, then run conform.py with
the passkey portal. It exits 1 on a FAIL. A portal that cannot run, such as one
without Playwright, skips the sign-in checks instead, so read the SKIPs in the
report too. For apron-server-go, with this repository checked out in `apron`:

```sh
go run ./cmd/aprond --addr 127.0.0.1:8080 --store memory --upload.dir "$(mktemp -d)" \
  --webauthn.origin http://localhost:8080 --email.enable --email.sender log &
uv run apron/tests/conformance/conform.py ws://localhost:8080/ws \
  --portal "node apron/tests/conformance/portals/passkey.cjs" --json conformance.json
```

aprond offers `external` only with an extension that signs users in on a page,
and the external checks skip without one. For apron-server-cloudflare:

```sh
npx wrangler dev --port 8787 --var EXTERNAL_SIGN_IN:true --var PUBLIC_ORIGIN:http://localhost:8787 \
  --var RP_ORIGINS:http://localhost:8787 --var ALLOWED_ORIGINS:http://localhost:8787 &
uv run apron/tests/conformance/conform.py ws://localhost:8787/ \
  --portal "node apron/tests/conformance/portals/passkey.cjs" --json conformance.json
```

### Push and webhooks

The `push.*` checks run over a connection: `server.push`, the `state` of
`push_register`, a registration for the trigger `unread` where
`server.push.webpush` lists it, triggers that the server does not support, and
kinds that it does not offer, such as version 10's `relay`. They also
unregister by `kind`, which removes all of the user's registrations of each
kind, and with neither `url` nor `kind`, which is `invalid_params`. A server
without `server.push` skips them all, and one without a kind skips that kind's
checks. A guest that the server's policy does not let register a kind skips
its checks.
`--exclude 'push.*'` leaves them out on a server whose push isn't ready.

With `--webhook`, conform.py also serves a webhook (§4.9.4) at
`http://127.0.0.1:<free port>/conformance/…`, or on the `HOST:PORT` that
follows the flag. It answers the endpoint verification, then checks the
signature and fields of the calls that the account's own join and a mention
make, signs in with a call's `token`, answers a call with frames between empty
lines, answers another with a request that fails, for an error call, and
answers another with 503, then waits up to 10 seconds for its retry, which
repeats the call's `webhook-id`, records, and `since` (a server that retries
later skips the check). The
server must accept the loopback URL, which a deployment SHOULD refuse, and the
account must be allowed a webhook: `--bot-token TOKEN` signs in the webhook
checks as such an account, and the other checks as before. Without
`--webhook`, or when the server refuses the account or the URL, those checks
skip. conform.py checks its own signing code against §4.9.4's example call
and the example of Standard Webhooks' endpoint verification before it starts
the webhook.

For apron-server-go, give the role `bot` to an email address, and allow
loopback URLs. aprond writes each email sign-in code to its log: propose a
sign-in to the address with a `state`, then approve it with the code and the
`state` (§4.11), and pass the token of the result:

```sh
go run ./cmd/aprond --addr 127.0.0.1:8080 --store memory --upload.dir "$(mktemp -d)" \
  --email.enable --email.sender log --push.allow-insecure --role bot=bot@conformance.invalid &
uv run apron/tests/conformance/conform.py ws://localhost:8080/ws --webhook --bot-token "$TOKEN"
```

For apron-server-cloudflare, listen on a fixed port that `WEBHOOK_DEV_URLS`
allows, such as `--webhook 127.0.0.1:8790` with
`--var WEBHOOK_DEV_URLS:http://127.0.0.1:8790/`, and a bot's token.

With `--webpush`, conform.py also serves a Web Push endpoint (§4.9.3) at
`http://127.0.0.1:<free port>/conformance/push/…`, or on the `HOST:PORT` that
follows the flag. It registers subscriptions there with its own P-256 key
pair and auth secret, answers each push with 201, and decrypts it. Each push
must carry `TTL`, `Urgency`, and a VAPID token for the endpoint's origin,
signed with `vapid_key`, and a payload of at most 2048 bytes that matches the
schema's `PushPayload`, with the registration's `push_id`. The checks:

- A mention of the user, while the user is idle (`status` with `idle`), is
  pushed with the `message`, `unread`, and `Urgency: high`.
- A new message in a room that the user joined is pushed to a registration
  for `unread` alone, with `unread`, without `message`, and with
  `Urgency: normal`.
- A read on another connection of the user (`activity` with
  `read_message_id`) is pushed with `read`, `unread`, and `Urgency: normal`.
  A server that pushes no read, and relays the read to no connection, may
  ignore read cursors, and skips the check.

Each check waits up to 15 times `--wait`, 30 seconds by default, for its push,
since a server may coalesce pushes of the unread count. Each skips without
`unread` in `server.push.webpush.triggers`, and when the server refuses the
loopback URL. The user registers as the other checks sign in, as a guest or
with `--token`; another user posts: another guest, or with `--token`, a guest
or the account of `--bot-token`. The read check signs in a second connection
of the user with the guest's token, or with `--token`, and skips if a guest
sign-in returns none. Without `status`, the mention check closes the user's
connection instead, which needs `--token`. conform.py checks its decryption
against RFC 8291's example, and its VAPID check against RFC 8292's, before it
starts the endpoint.

aprond's guests may register `webpush`, but get no token, so the read check
needs `--token`, such as an email account's, signed in as above:

```sh
go run ./cmd/aprond --addr 127.0.0.1:8080 --store memory --upload.dir "$(mktemp -d)" \
  --email.enable --email.sender log --push.allow-insecure &
uv run apron/tests/conformance/conform.py ws://localhost:8080/ws --webpush --token "$TOKEN"
```

### Client driver

`tests/conformance/conform_client.py` checks a client's sign-in. It plays two
Apron servers, on two ports and so two origins, with their sign-in pages, and
an issuer with a token endpoint on a third port. It runs normal and hostile
scenarios, such as a redirect with another `state`, a begin `url` that is
`javascript:`, a passkey ceremony for another RP ID, and an email link that
names the other server. It checks what the client sends, such as whether one
server's token reaches the other. It prints and writes results like conform.py, with
`--only`, `--list`, and `--json`.

An adapter drives the client. It is a program that the client's author
writes: the driver sends it commands as JSON lines on standard input
(`reset`, `connect`, `sign_in`, `open_link`, and `redirect`), and it reports
events on standard output, such as `open_url` when the client wants a
browser. The script's docstring defines the protocol. Without an adapter,
`--interactive` tells a person what to do in the client, and its sign-in page
shows Approve and Decline buttons:

```sh
uv run tests/conformance/conform_client.py --adapter "node my-client/conformance-adapter.js"
uv run tests/conformance/conform_client.py --interactive
```

## Schema

`schema/apron.schema.json` describes every frame in PROTOCOL.md. A protocol
change updates it in the same pull request. `tests/schema/validate.py` checks
the fixtures and the examples in PROTOCOL.md against it, and CI runs it:

```sh
uv run tests/schema/validate.py
```

Results carry no `method`, so the schema defines them as `<Method>Result`
(such as `HistoryResult`), for tools that know which request was sent. Frames
the fixtures send on purpose to test rejection are listed in the validator.
