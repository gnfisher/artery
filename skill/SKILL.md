---
name: artery
description: Show a code change in the Artery window, with ribbons for where code moved and what to read first. Use when the user mentions Artery, for a pull request, commit range or local changes. Not for other reviews or diagrams.
---

# Artery

Artery is a Mac window that shows where code went in a change. You fill it in, and you can change it while the user reads.

Git supplies the code and every count. You supply the judgement: what moved, what it means and what to read first.

Run the commands with `<this folder>/Artery.app/Contents/MacOS/artery`, for example
`<this folder>/Artery.app/Contents/MacOS/artery looking`. It needs an Apple silicon Mac with macOS 15 or later.

Keep change files outside the repository; they are your notes.

## Make a view

1. **Start.** This writes a change file.

   | The user wants | Run |
   |---|---|
   | A pull request | `start <link> change.json --repo <local clone>` |
   | Their own work, committed or not | `start main change.json --repo <local clone>` |
   | One commit | `start <commit>^..<commit> change.json --repo <local clone>` |
   | A run of commits | `start <from>..<to> change.json --repo <local clone>` |

2. **Read the change.** Compare the `base` and `head` in the change file. Read the code around it too.
3. **Fill it in.** Read [change-file.md](change-file.md), then add `moves`, `look`, and `types` if types were split or
   joined. `example/change.json` shows every part.
4. **Check it.** `build change.json <page>.html` lists what is in the view, biggest first. `edit:`, `new:` and
   `gone:` entries are lines no move covers, with their line numbers. A long one may be code that moved: add a move and
   build again. Leave true edits, new code and stray imports as they are. `names` counts lines where only names, imports
   or comments changed.
5. **Show it.** `show change.json --open look:0` opens a window on the user's screen. If they did not ask to see it, ask
   first.

`build` and `show` stop with a message if a line range is wrong or a changed line would be hidden. Fix the change file.

## While the user reads

- **"This", "here" or "that one"** means what they have open. Run `looking` before answering. It prints the item, its files
  and lines, and how much they have reviewed.
- **To point at something,** run `show change.json --open <id>`. Use `look:0` for the first look item, a move id such as
  `refund`, files such as `"f:old/path.go>new/path.go"`, or types such as `"t:Order>Bill"`. Quote ids that contain `>`.
- **To add something,** edit the change file and run `show` again. Without `--open`, the user keeps their place.
- Move the user somewhere new only when they asked a question that needs it.

## What to say

- **`look` is for changes in behaviour.** A large move is usually the least interesting part. If behaviour did not change,
  say so, and use one item for the place most worth checking. Leave `look` empty if there is none.
- **Put the most serious thing first.** Say what happened before and what happens now.
- **Check that a new risk is new.** Read the old code before blaming the change.
- **Do not call code copied or unchanged** without checking the lines.
- **Write plainly.** Short sentences, no jargon, main point first.
- **Assume the reader does not know this code.** Say what a thing does before you use its name.

When the window is open, reply with the main finding in a sentence or two. The window holds the rest.

## Where a window cannot go

`build` also writes the view as one web page. Use it over a remote connection or in an agent's side panel. It
does not update by itself, and `looking` does not see it.

## Keep code private

Change views, web pages and `~/.local/state/artery` contain the user's source. Do not commit, upload or share them.
