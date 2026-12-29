# Artery

See where code went in a change.

![The example change in Artery](example/screenshot.png)

Artery turns a pull request or a local change into one web page. Files sit on each side and ribbons show which lines
went where. A wider ribbon means more changed lines. Click a ribbon to read its code.

Git supplies the code. An agent supplies the judgement: what moved, what it means and what to read first.

## Use it

You need Python 3.9 or later and Git. `start` also needs the `gh` command, signed in.

```sh
# Try the example
python3 artery.py build example/change.json /tmp/example.html

# Start on a pull request, using a local clone
python3 artery.py start https://github.com/owner/repo/pull/1 change.json --repo ~/code/repo
python3 artery.py build change.json page.html
```

Open the page in a browser. It is one file and needs no server or network.

The page contains your source code. Treat it, and the change file, as you would treat the repository.

## On the page

- **Look here first** is the one thing to read if you read nothing else.
- **Files, Types, Tests** switch the map.
- **Keep** pins up to five things while you look around.
- **Mark reviewed** is remembered in your browser. It clears when that code changes.
- **Ask about this** writes out the files, lines and commit for you to copy into a chat. It does not send anything.

## For agents

1. Run `start`, or write the change file by hand.
2. Read the diff. Run `build`. It lists the changed lines you have not explained yet, biggest first.
3. Add `moves` for code that went somewhere else, then `look`, then `types` if types were split or joined.
4. Build again. Repeat until the list holds only true edits.

`build` stops with a message if a line range is wrong, a field is unknown or a changed line would be hidden.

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
python3 -m unittest
```
