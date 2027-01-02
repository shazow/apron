# Apron Recipes

Recipes show how to build common things on Apron without changing the
protocol. Each recipe answers "Can Apron do X?" with an outline that stays
within [PROTOCOL.md](PROTOCOL.md) and the [extensions](EXTENSIONS.md).

- Recipes are informative. Where a recipe and PROTOCOL.md disagree,
  PROTOCOL.md wins.
- A recipe changes no rule. A recipe that needs a change to the wire becomes
  a change to PROTOCOL.md, or an extension. Until that change has proved
  itself, a recipe can carry it as a draft extension, which can still change.

Each recipe has its own file in [recipes/](recipes/):

- [Passkeys in native apps](recipes/native_passkeys.md): Can a native app,
  such as one for macOS, iOS, Android, or Linux, sign in with a server's
  passkeys?
- [Welcome lobby](recipes/welcome_lobby.md): Can a server keep newcomers in a
  public lobby until someone welcomes them in?
- [Trusted federation](recipes/trusted_federation.md): Can two Apron servers
  share rooms?
- [Bots](recipes/bot.md): How can a bot run on Apron?
- [Fancy reactions](recipes/fancy_reactions.md) (work in progress): Can
  reactions carry polls, votes, buttons, and free answers, and still work in
  clients that only know emoji?
- [Slack bridge](recipes/slack_bridge.md) (work in progress): Can an Apron
  room and a Slack channel be one conversation, with each person as
  themselves on both sides?
