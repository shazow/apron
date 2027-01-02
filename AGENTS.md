# Agents

## Writing PROTOCOL.md

PROTOCOL.md stands alone. Readers know other protocol specifications; don't
explain conventions, key words, or example arrows. Don't refer to the schema,
fixtures, or implementations from it.

### Structure

- Keep the order: introduction, transport, identifiers, core (§3), then
  capabilities (§4), then security considerations (§5), then appendices. Core sections don't depend on
  capabilities; mention one only to point to it.
- Order §4 by how commonly a capability is implemented, not by when it was
  added.
- A section MAY open with a short paragraph of context and motivation. Write
  it as prose; the rules follow as bullets.
- A short code block MAY show an algorithm that is easier to follow as steps,
  right after the rule that it shows.
- Show a shape that other sections refer to, or a request or result with more
  than a few fields, as a ts class with one-line comments. A shape with one or
  two fields stays inline, such as `{room_id: string}[]`. Rules stay in
  bullets. A comment says in a few words what the field is, links to a rule
  in another section only where that helps, and does not restate the rule.
- Examples show whole objects: a frame, a record, or a push payload, such as a
  full `message` notification rather than only the embed in it. A fragment that
  shows one field starts with its key, such as `"og": {…}`. Any other partial
  example says why in its comment.
- An error `message` that clients show reads as prose, such as "Session
  expired; sign in again". Text that a program reads, such as a push
  registration's `reason`, has the form `<subject>: <reason>`, such as
  "delivery: HTTP 503 from the URL".
- Give a numbered subheading to each topic that readers look up or link to.
  A follow-on within one flow stays in its section, such as move and delete
  after edit. Headings go no deeper than x.y.z.
- A capability's heading is its name. Its first sentence starts with the verb
  of what it adds, such as "Adds the `command` request, which…". This is the
  one exception to an explicit subject.
- Don't open a paragraph with a bold label, such as "**Move.** A save…". A
  sentence MAY emphasize its topic instead: "**Delete** is a save…".
- A line that groups the list after it ends with a colon.
- Link to the subsection that holds the rule, not only its section.

### Sentences

- Lean on Simplified Technical English (ASD-STE100), loosely: one rule per
  sentence, active voice, an explicit subject ("the server", "clients"),
  the same word for the same thing. Introductions can flow more freely.
- Prefer possessives when they read clearly ("the user's connections").
- Write short, whole sentences. Split a sentence that carries several ideas.
- Keep lists in point form: one rule per bullet, as a short standalone
  sentence.
- Use plain terms. If a phrase needs explaining, rewrite it.
- Don't use "names" as a verb. A field "refers to" what it points at, and
  "defines" what it specifies.
- Requirements use capitalized key words. Lowercase "must" is not a rule.
- Negate the verb, not its object: "the server does not send a push" or
  "MUST NOT send", not "the server sends no push". A condition MAY still use
  "no" or "none" where that reads clearest, such as "a list with none that
  the server supports".

### Rules

- State rules, not their consequences. Say what an implementation must do
  and let implementers work out the effects.
- §5 explains the threats that rules guard against, and states no rules of its
  own. A rule whose reason is not obvious MAY end with a short parenthesis
  that states the threat. When a guarding rule changes, update §5 too.
- Prefer less text, but not at the cost of clarity. A change replaces
  wording rather than adding to it, and leaves out what another rule
  implies or what is up to the implementation.
- Generalize rather than enumerate. Before adding a rule, check whether a
  general one already covers it: unknown or hidden IDs, policy refusals,
  unknown names (§1), server normalization (§1.1), ordering (§1), merging
  (§3.3.1), extension names (§4). Don't restate a general rule in a section.
- Merges are one level deep: a field that's present replaces the kept
  value, an empty value clears it, and an absent field stays. `ext` merges
  the same way, one level into its keys.
- A method is a request when its sender needs the reply; otherwise it is a
  notification.
- Before adding a field, check whether its name already holds another kind
  of value elsewhere, such as a list in one object and a single value in
  another. Code that reads `x.name` from different objects would then get
  different shapes. Prefer a distinct name, most of all for the fields of
  records, results, and payloads.
- "Server policy" notes stay only when they're brief and point somewhere
  useful, such as a suggested convention.

### Changes

- The `protocol-editor` agent writes the text of PROTOCOL.md, extensions,
  recipes, and their indexes. It is a subagent whose instructions are in
  [.agents/protocol-editor.md](.agents/protocol-editor.md). Send it each
  change as a change request: what to change and why, its constraints, and
  the files. Send text that was written without it for a style pass. If you
  cannot start a subagent, follow its instructions yourself.
- Review its edits and the concerns that it reports. Send an edit that you
  disagree with, or a concern that you act on, back to it as a new change
  request. The schema, the fixtures, and the front matter stay with you. Do
  this before the HISTORY.md step, so that its fresh agent judges the final
  diff.
- If a change touches the wire, even one called editorial, add it to HISTORY.md
  in the same PR by following the prompt at the top of that file. A breaking
  change also gets a migration guide in [migrations/](migrations/AGENTS.md). If you can
  start a subagent, give the task to a fresh one: pass it the prompt,
  `git diff origin/main -- PROTOCOL.md`, and the PR's description, but not your
  own summary, then review what it writes. A fresh reader judges the change by
  its diff, as implementers will. Moved or renumbered sections alone don't
  touch the wire.
- We squash-merge, so a PR's title and description become its commit on main.
  Keep them true to what the branch does, including changes made in review,
  until it merges.
- PROTOCOL.md's front matter (`version`, `updated`) matches the newest
  HISTORY.md entry (`## vN (YYYY-MM-DD)`); the schema check enforces it.
- When sections are renumbered, update every link, the schema, and the
  fixtures in the same change.
- Keep `schema/apron.schema.json` in step with PROTOCOL.md, and run
  `uv run tests/schema/validate.py` after changing either.
