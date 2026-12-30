<div align="center">

<img src="app/bundle/icon.svg" width="160" alt="">

# Artery

**See where code went in a change.**

A Mac app for reading pull requests, filled in by your coding agent.

</div>

![The example change in Artery, with one important change open](example/window.png)

A diff shows moved code as a block of red and a block of green, and leaves you to match them up. Artery draws a ribbon
between the two places instead. Big moves stop looking like big changes, and the change that matters stands out.

- **Start with what matters.** One thing to read first, and up to three more after it.
- **Follow the code.** A ribbon runs from the old lines to the new ones. Wider means more lines. Click it to read them.
- **Talk while you read.** Your agent can change the window as you chat, and can see what you have open.

## Read the ribbons

| Ribbon | Name | Meaning |
|---|---|---|
| <img src="docs/ribbons/moved.svg" alt=""> | **Moved** | The same code in a new place |
| <img src="docs/ribbons/light.svg" alt=""> | **Lightly changed** | Moved, with a few lines different |
| <img src="docs/ribbons/reworked.svg" alt=""> | **Reworked** | Moved, with a lot of lines different |
| <img src="docs/ribbons/edited.svg" alt=""> | **Edited** | Changed where it was |
| <img src="docs/ribbons/new.svg" alt=""> | **New** | Was not there before |
| <img src="docs/ribbons/deleted.svg" alt=""> | **Deleted** | Is not there now |

## Try it

You need an Apple silicon Mac with macOS 15 or later, Git and [Blood](https://blood-lang.org) 0.0.26.

```sh
make
alias artery="$PWD/Artery.app/Contents/MacOS/artery"
artery show example/change.json
```

Start Artery from the terminal or let your agent do it. Opening it from Finder does nothing useful, because it needs a
change to show.

## Give it to your agent

```sh
make skill
```

This writes `dist/artery`, a complete agent skill with the app inside. Copy it into the folder your agent reads skills
from, such as `.github/skills/` in a repository. Then ask:

> Show me this pull request in Artery.

The people using it need the same kind of Mac, but not Blood. Copy the folder with Git or `cp`. The app is not signed by
an Apple developer account, so macOS blocks it if it arrives as a browser download.

[skill/SKILL.md](skill/SKILL.md) is what the agent reads.

## Use it on your own change

`start` writes a change file from Git. You or your agent then say in it what moved and what to read first.

```sh
# A pull request, using a local clone. This needs the gh command, signed in.
artery start https://github.com/owner/repo/pull/1 change.json --repo ~/code/repo

# Everything since main, committed or not
artery start main change.json --repo ~/code/repo

# A run of commits
artery start v1.2..v1.3 change.json --repo ~/code/repo
```

| Then | Run |
|---|---|
| Open the window, or update it | `artery show change.json` |
| Open it at one thing | `artery show change.json --open look:1` |
| See what the reader has open and has reviewed | `artery looking` |
| Make a web page, for places a window cannot go | `artery build change.json page.html` |

[skill/change-file.md](skill/change-file.md) describes the change file.

<details>
<summary><b>Keys and controls</b></summary>

<br>

| Key | What it does |
|---|---|
| `]` `[` | Next and previous, in reading order |
| Cmd+`[` Cmd+`]` | Back and forward through what you opened |
| `1` `2` `3` | Files, Types, Tests |
| `r` `k` `c` | Mark reviewed, keep, copy |
| Esc | Close the code |
| Arrows, Page Up, Page Down, Space, Home, End | Scroll the code |

- **Drag the line** under the map to give the map or the code more room. Drag the gap between before and after to widen
  either side. Double-click to reset. Artery remembers both.
- **Keep** pins up to five things while you look around.
- **Mark reviewed** is remembered. It clears when that code changes.
- **Copy for chat** copies the files, lines and commit. It does not send anything.

</details>

## Your code stays on your machine

Artery sends nothing. It saves the change being shown, including its source code, under `~/.local/state/artery`. Treat
that folder, change files and web pages as you would treat the repository. Delete a change's folder when you no longer
need it.

## Work on Artery

The whole app is written in [Blood](https://blood-lang.org). `make` builds it and `make test` runs the tests.

## License

[MIT](LICENSE)
