# Artery

See where code went in a change.

![The example change in Artery](example/window.png)

Artery opens a pull request or a local change in a Mac window. Files sit on each side and ribbons show which lines went
where. A wider ribbon means more changed lines. Click a ribbon to read its code.

Git supplies the code. An agent supplies the judgement: what moved, what it means and what to read first. The agent can
change the window while you read, and see what you have open.

## Set up

You need an Apple silicon Mac with macOS 15 or later, Python 3.9 or later, Git and [Blood](https://blood-lang.org)
0.0.26. `start` also needs the `gh` command, signed in.

```sh
make    # builds app/artery-window
```

## Use it

```sh
# Try the example
python3 artery.py show example/change.json

# Start on a pull request, using a local clone
python3 artery.py start https://github.com/owner/repo/pull/1 change.json --repo ~/code/repo
python3 artery.py show change.json

# Show it again after editing change.json, and open one thing
python3 artery.py show change.json --open look:1

# See what the reader has open and what they have reviewed
python3 artery.py looking
```

Each change has one window. Showing it again updates that window and leaves the reader where they were, unless `--open`
says otherwise.

`python3 artery.py build change.json page.html` makes the same view as one web page. Use it where a window cannot go,
such as an agent's side panel.

## In the window

- **Look here first** is the one thing to read if you read nothing else.
- **Files, Types, Tests** switch the map.
- **Drag the line** under the map to give the map or the code more room. Drag the gap between before and after to widen
  either side. Double-click to reset. Artery remembers both.
- **Keep** pins up to five things while you look around.
- **Mark reviewed** is remembered. It clears when that code changes.
- **Copy for chat** copies the files, lines and commit. It does not send anything.

| Key | What it does |
|---|---|
| `]` `[` | Next and previous, in reading order |
| Cmd+`[` Cmd+`]` | Back and forward through what you opened |
| `1` `2` `3` | Files, Types, Tests |
| `r` `k` `c` | Mark reviewed, keep, copy |
| Esc | Close the code |
| Arrows, Page Up, Page Down, Space, Home, End | Scroll the code |

## Your code stays on your machine

Artery sends nothing. The change being shown is saved under `~/.local/state/artery`, and that includes its source code.
Treat that folder, change files and web pages as you would treat the repository. Delete a change's folder when you no
longer need it.

## For agents

1. Run `start`, or write the change file by hand.
2. Read the diff. Run `build`. It lists the changed lines you have not explained yet, biggest first.
3. Add `moves` for code that went somewhere else, then `look`, then `types` if types were split or joined.
4. Build again. Repeat until the list holds only true edits.
5. Run `show`. It opens a window on the reader's screen, so ask first unless they told you to.

`build` and `show` stop with a message if a line range is wrong, a field is unknown or a changed line would be hidden.

`--open` takes `look:0` for the first look item, a move id such as `refund`, a pair of files such as
`f:orders/order.go>billing/bill.go`, or a pair of types such as `t:Order>Bill`. A wrong name lists close ones.

`example/change.json` shows every part in use.

### The change file

| Field | What it is |
|---|---|
| `title` | What the change does, in plain words. Required. |
| `source` | `{repo, base, head}`, or `{before, after}` for two folders. Leave out `head` to include uncommitted work. Required. |
| `link` | `{text, url}` of the pull request. |
| `look` | Up to four things worth attention. The first is shown largest. |
| `moves` | Code that went from one place to another. |
| `types` | Types before and after, and which members went where. |
| `ignore` | Package names to ignore when comparing lines, such as `orders`. |
| `renames` | Pairs of names that mean the same thing, such as `["Order", "Bill"]`. |
| `testPattern` | A regular expression for test files, if the default misses some. |

**A look item** is `{title, short, text, show}`. `show` holds move ids, or `{label, from, to}` line ranges.

**A move** is `{id, title, from, to, note, label}`. Write places as `path:first-last`. Leave out `from` for new code and
`to` for deleted code. Use lists when several ranges move between the same two files; they pair up in order.

**A type** is `{name, kind, does, file, rows}`. Each row is `member | note | path:line`; the last two are optional.
**A link** is `["Order", "Bill", "Card; Old=New", "note"]`, using the keys from `old` and `new`.

Text can use `` `code` ``, `**bold**` and line breaks. Anything else is shown as typed.

### Writing it well

- Put changes in behaviour in `look`, not large moves. A large move is usually the least interesting part.
- Say what happened before and what happens now.
- Leave `look` empty if nothing needs special attention.
- Do not call something copied or unchanged without checking the lines.

## Test

```sh
make test
```
