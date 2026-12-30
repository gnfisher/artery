# The change file

`example/change.json` shows every part in use.

| Field | What it is |
|---|---|
| `title` | What the change does, in plain words. Required. |
| `source` | `{repo, base, head}`, or `{before, after}` for two folders. Leave out `head` to include uncommitted work. Required. |
| `link` | `{text, url}` of the pull request. |
| `look` | Up to four things to read first. The first is shown largest. |
| `moves` | Code that went from one place to another, and any new or deleted code worth explaining. |
| `types` | Types before and after, and which members went where. |
| `ignore` | Package names to ignore when comparing lines, such as `orders`. |
| `renames` | Pairs of names that mean the same thing, such as `["Order", "Bill"]`. Lines that differ only by these names do not count as changed. |
| `testPattern` | A regular expression for test files, if the default misses some. |

**A look item** is `{title, short, text, show}`. `show` holds move ids, or `{label, from, to}` line ranges.
Use only `from` for deleted code and only `to` for new code. A range may be in a file the change did not touch.

**A move** is `{id, title, from, to, note, label}`. Write places as `path:first-last`. Leave out `from` for new code and
`to` for deleted code. Use lists when several ranges move between the same two files; they pair up in order.
Ranges may overlap, such as when two functions became one. Each line is counted once, in the narrowest range that holds it.

**A type** is `{name, kind, does, file, rows}`. Each row is `member | note | path:line`; the last two are optional.
**A link** is `["Order", "Bill", "Card; Old=New", "note"]`, using the keys from `old` and `new`.

Text can use `` `code` ``, `**bold**` and line breaks. Anything else is shown as typed.
