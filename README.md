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
- **Light or dark.** Artery follows your Mac. To pick one yourself, click **Theme** or press `t`.

## Read the ribbons

| Ribbon | Name | Meaning |
|---|---|---|
| <img src="docs/ribbons/moved.svg" alt=""> | **Moved** | The same code in a new place |
| <img src="docs/ribbons/light.svg" alt=""> | **Lightly changed** | Moved, with a few lines different |
| <img src="docs/ribbons/reworked.svg" alt=""> | **Reworked** | Moved, with a lot of lines different |
| <img src="docs/ribbons/edited.svg" alt=""> | **Edited** | Changed where it was |
| <img src="docs/ribbons/new.svg" alt=""> | **New** | Was not there before |
| <img src="docs/ribbons/deleted.svg" alt=""> | **Deleted** | Is not there now |

New and deleted code colors its part of the file's bar, and its ribbon fades out because there is nothing on the other side.

## Get it

You need an Apple silicon Mac with macOS 15 or later, and Git. For pull requests you also need the
[`gh` command](https://cli.github.com), signed in.

Artery comes as a skill for your coding agent, with the app inside. Unzip it into the folder your agent reads skills
from. This uses `~/.agents/skills`:

```sh
curl -fLO https://github.com/gnfisher/artery/releases/latest/download/artery.zip
mkdir -p ~/.agents/skills
unzip artery.zip -d ~/.agents/skills
```

Use the terminal, not a browser. The app is not signed by an Apple developer account, so macOS blocks it if a browser
downloaded it.

To update, delete the `artery` folder and do the same again.

## Ask your agent

> Show me this pull request in Artery.

Your agent reads the change, works out what moved and what to read first, and opens the window. Then ask it about
whatever you have open: "why did this move?" or "is this safe?"

Opening Artery from Finder does nothing useful, because it needs a change to show.

## See the example

```sh
cd ~/.agents/skills/artery
Artery.app/Contents/MacOS/artery show example/change.json
```

## How it works

Your agent writes a **change file**: its notes on one change. The notes say what to read first, what moved and where to.
Artery takes the code and the line counts from Git, so the notes cannot get those wrong.

The agent runs these commands for you. You can also run them yourself.

| To | Run |
|---|---|
| Begin a change file for a pull request | `artery start <link> change.json --repo <local clone>` |
| Begin one for everything since main, committed or not | `artery start main change.json --repo <local clone>` |
| Begin one for a run of commits | `artery start v1.2..v1.3 change.json --repo <local clone>` |
| Open the window, or update it | `artery show change.json` |
| Open it at one thing | `artery show change.json --open look:1` |
| See what the reader has open and has reviewed | `artery looking` |
| Make a web page, for places a window cannot go | `artery build change.json page.html` |

[skill/SKILL.md](skill/SKILL.md) is what the agent reads. [skill/change-file.md](skill/change-file.md) describes the
change file.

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

The whole app is written in [Blood](https://blood-lang.org). You need version 0.0.26.

| Run | To |
|---|---|
| `make` | Build `Artery.app` |
| `make test` | Run the tests |
| `make skill` | Put the skill and the app in `dist/artery` |
| `make release` | Test, zip and publish the version in `app/bundle/Info.plist` |

## License

[MIT](LICENSE)
