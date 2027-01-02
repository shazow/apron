# Agents

## Writing migration guides

Each Markdown file is the migration guide for one breaking change in
[HISTORY.md](../HISTORY.md). It tells implementers of the previous version
what to change, and how to keep working with the other side while it
catches up.

- Name the file `v<N>-<short-title>.md`, after the version that makes the
  change and its subject, with `-` between words, such as
  `v11-push-triggers.md`.
- Write one guide for each `### Breaking` entry in HISTORY.md, and link the
  entry to it. Entries that one migration covers, such as a retired kind
  and its replacement, can share a guide.
- Follow [../AGENTS.md](../AGENTS.md), "Writing PROTOCOL.md", for sentences,
  examples, and links. These rules add to it:
  - The heading is the version and the HISTORY.md headline, such as
    `# v11: Push notification interface restructured`. Subsections use `##`.
  - The first paragraph says what changed, who is affected, and what an
    implementation of the previous version sees against one of this
    version. It links to the version in HISTORY.md and to the sections of
    PROTOCOL.md that hold the new rules.
  - `## Clients` and `## Servers` come next, as numbered steps. Leave out a
    side that has nothing to change.
  - A guide with renamed fields, values, or methods MAY add `## Mapping`, a
    table with one row for each, old to new.
  - `## Backward compatibility` comes last. It suggests how each side can
    keep working with the other while it is on the previous version, such
    as a server that also accepts the old names, and how to tell which
    version the other side speaks. Clients read the server's version from
    `apron` in the `server` frame. Servers tell an older client by the old
    form of a request. Say when the old form can go.
  - Guides give advice, and state no rules. They use no capitalized key
    words. Where a guide and PROTOCOL.md disagree, PROTOCOL.md wins.
- Link to PROTOCOL.md as `../PROTOCOL.md#…` while the version is current.
  When the next version starts, move those links to the version's tag, as
  HISTORY.md does, so that section numbers match:
  `https://github.com/shazow/apron/blob/protocol-v11/PROTOCOL.md#492-triggers`.
- Link to the version in HISTORY.md by its heading, such as
  `../HISTORY.md#v11-2026-11-28`, and to the PRs as HISTORY.md does.
