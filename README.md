# Artery

See where code went in a change.

![The example change in Artery](example/window.png)

Artery opens a pull request or a local change in a Mac window. Files sit on each side and ribbons show which lines went
where. A wider ribbon means more changed lines. Click a ribbon to read its code.

Git supplies the code. An agent supplies the judgement: what moved, what it means and what to read first. The agent can
change the window while you read, and see what you have open.

## Set up

You need an Apple silicon Mac with macOS 15 or later, Git and [Blood](https://blood-lang.org) 0.0.26. Pull requests also
need the `gh` command, signed in.

```sh
make    # builds Artery.app
```

The commands below use the program inside the app:

```sh
alias artery="$PWD/Artery.app/Contents/MacOS/artery"
```

Opening Artery from Finder does nothing useful, because it needs a change to show.

## Use it

```sh
# Try the example
artery show example/change.json

# Start on a pull request, using a local clone
artery start https://github.com/owner/repo/pull/1 change.json --repo ~/code/repo
artery show change.json

# Or on your own work: everything since main, committed or not
artery start main change.json --repo ~/code/repo

# Or on a run of commits
artery start v1.2..v1.3 change.json --repo ~/code/repo

# Show it again after editing change.json, and open one thing
artery show change.json --open look:1

# See what the reader has open and what they have reviewed
artery looking
```

Each change has one window. Showing it again updates that window and leaves the reader where they were, unless `--open`
says otherwise.

`artery build change.json page.html` makes the same view as one web page. Use it where a window cannot go, such as an
agent's side panel.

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

## Give it to an agent

```sh
make skill    # writes dist/artery
```

`dist/artery` is a complete agent skill: the instructions, an example and `Artery.app`. Copy it into the folder your
agent reads skills from, such as `.github/skills/` in a repository. The people using it need an Apple silicon Mac with
macOS 15 or later, but not Blood.

Copy it with Git or `cp`. The app is not signed by an Apple developer account, so macOS blocks it if it arrives as a
browser download.

[skill/SKILL.md](skill/SKILL.md) is what the agent reads. [skill/change-file.md](skill/change-file.md) describes the change
file.

## Test

```sh
make test
```
