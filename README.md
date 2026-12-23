# easy talker

A very easy scripting language for audio games.

Every line is a plain English sentence. One line does one thing. Groups end with
the word `done`. No brackets, no semicolons, no symbols to balance. It is made
for blind beginners: everything is meant to be heard, not seen, and mistakes are
spoken out in full sentences.

A whole program:

```text
say "Hello, welcome to my game"
ask "What is your name?" and keep the answer as player name
say "Nice to meet you, " and player name
```

Save that as `hello.talk`, run it, and you have a talking game. Say something,
ask something, use the answer. That is the idea of the whole language.

easy talker runs as one Windows program, `easy_talker.exe`, built from
`easy_talker.nvgt` with [NVGT](https://github.com/samtupy/nvgt). It speaks
through your screen reader or SAPI and plays real sound.

## Get it and run it

1. Download **easy_talker-1.0-windows.zip** from the
   [Releases page](https://github.com/blinddevs/easy_talker/releases).
2. Unzip it anywhere, for example your Desktop. It is one folder holding
   `easy_talker.exe`, the guides and the examples. There is nothing to install
   and no `lib` folder to keep beside the program.
3. Have NVDA, or another screen reader, running if you can. If none is running,
   it uses SAPI, the voice built into Windows, so it still talks.
4. Press Enter on `easy_talker.exe`.

The first time you open it with no file, it writes a two line game called
`first_game.talk` beside itself, reads it out, and runs it when you press Enter.

To run a program of your own:

```text
easy_talker.exe mygame.talk
```

or drag your `.talk` file onto `easy_talker.exe`. Questions pop up a small
dialog where you type and press Enter. Menus work with the up and down arrows
and Enter. Programs are plain text files ending in `.talk`, written in Notepad
or any editor.

When a game asks a question, every letter is spoken as you type it, backspace
says what it removed, and Enter reads the whole line back. That is on by
default; set `echo typing = off` in `easy_talker-settings.txt` beside the
program, or add `--no-echo` for one run, to type silently.

## Check it before you run it

```text
easy_talker.exe --check mygame.talk     find mistakes, spoken one line each
easy_talker.exe --read mygame.talk      read the program back in plain words
easy_talker.exe --words                 every word the language knows, with an example
easy_talker.exe mygame.talk --log speech.txt    write everything the game says to a file
```

`--check` says things like:

```text
Line 4: I do not know the word 'sya'. Did you mean 'say'?
```

## What the language does

`say`, `set`, `add`, `take`, lists (`item of`, `pick one of`, `the count of`),
`ask`, `ask yes or no`, `ask for a password`, `ask for a number`, menus with
arrow keys, `if` / `otherwise if` / `otherwise`, `repeat`, `for each`, `keep
going`, `stop` and `skip`, your own commands with `to` and `give back`,
`include`, `use folder`, `play sound`, `stop a looping sound`, `wait`, `wait for
the key`, `when the key is pressed`, random numbers, save and load, the clock,
`stop every sound`, sounds on the left or right, sound volume and pitch,
steering a looping sound, and waiting for a key with or without a time limit.

Drawing, for anyone watching the screen: `clear the screen to blue`, `draw a
filled rectangle from 10, 10 to 100, 60 in red`, `draw a rectangle ...`, `draw a
line ...`, `draw a circle at 100, 100 with a radius of 40 in green`, and `draw
"Score: " and score at 10, 10 in white`. Positions are pixels on an 800 by 600
window (the Python runner's is 800 by 600) and colours are named. A game with no drawing lines is unchanged, and
drawing never interrupts speech or takes a key.

Online play: `join server ip ... port ... as ...`, `tell the room`, `tell
everyone`, `set shared`, `keep shared`, `when the room hears a message`, `when a
player joins / leaves / sends a message`, and `start a server named ... on port
...`.

The word list is frozen at version 1.0: new words can be added, but no word
changes meaning or spelling from here.

## Where to go next

| File | What it is |
| --- | --- |
| `tutorial.txt` | the beginner course, seventeen parts |
| `language.txt` | every word, with examples |
| `playing_online.txt` | how two people play together over a network |
| `docs/voices.txt` | how speech works, and other voices to try |
| `examples/` | sample games, smallest first |
| `examples/tiny/` | six complete programs of one to four lines each, small enough to break on purpose and put right again |
| `CHANGELOG.txt` | what changed in each version |

Start with `first_game.talk`, then `hello.talk`, then `first_sound.talk` to hear
a sound, then `guess.talk`. `monster_hunt.talk` is the biggest demo, a
menu-driven cave battle; `memory_keys.talk` is a sound memory game;
`echo_shot.talk` trains your stereo aim with the arrow keys. The online examples
come in pairs: `chat_server.talk` with `chat_client.talk`, `quiz_server.talk`
with `quiz_client.talk`, `speed_duel_server.talk` with
`speed_duel_client.talk`.

## The sounds

All nine sounds in `examples/sounds` are generated, not recorded, and they are
part of this project under its MIT licence: `bell`, `coin`, `drum`, `jump`,
`lose`, `rattle`, `step`, `swoosh` and `win`. They are made by
[`tools/make_sounds.py`](tools/make_sounds.py):

```text
python3 tools/make_sounds.py
```

Read the script to see how each one is made. A bell is two sine partials with an
exponential decay, a drum is a low tone that drops in pitch with a short noise
crack, a swoosh is filtered noise that opens and closes. Change the numbers and
you have your own sounds.

The nine files that shipped before version 1.0 came with the project when the
sound examples were first added, and the repository never recorded where they
came from. They were replaced by the generated set, so nothing of unknown origin
ships with this release.

## Tested, and what is not tested

Every push runs the checks in GitHub Actions:

- all 31 example programs pass `--check` on both runners;
- all 16 broken scripts in `tests/errors` are caught, with a line number and a
  did-you-mean hint, on both runners;
- the two runners read every example back word for word the same, so they
  cannot drift apart quietly;
- every example starts, from a Windows path as well, before the Windows zip is
  packed;
- every way out of a program waits for the voice, so the last line is never cut
  off.

What is not tested: speech, menus, key presses, dialogs and sound on Windows
have been heard by one person, the author, on his own machine. Nobody else has
run this build yet. If something stays silent, says the wrong thing, opens no
dialog, or reads a key twice, that is exactly what we need to hear about.

## Building it yourself

You need NVGT 0.90.0-dev or newer, from the
[NVGT releases](https://github.com/samtupy/nvgt/releases), then:

```text
nvgt.exe -c easy_talker.nvgt
```

That writes `easy_talker.exe` (and `easy_talker.zip` on Windows). The runner
builds on Windows, Linux and Mac. GitHub Actions does the same build on a
Windows runner and attaches the result to a release; the workflow is in
`.github/workflows/build-windows.yml`.

## For people who want to work on the language

`easy_talker.py` is the reference implementation and the test harness. It is not
a way to play easy talker; players run `easy_talker.exe`. It runs the same
`.talk` programs with plain text output, needs Python 3.8 or newer and nothing
else, and exists so the language has a second, readable implementation to hold
the NVGT runner against.

A language change has to land in both runners in the same commit. From the repo
folder:

```text
sh tests/check_all.sh          every example, with whichever runner is available
sh tests/check_errors.sh       every broken script must be caught
sh tests/check_read.sh         the two runners must say the same thing
sh tests/check_run.sh          every example must start
NVGT=/path/to/nvgt sh tests/check_all.sh    both runners
```

## Telling us what broke

Open an [issue](https://github.com/blinddevs/easy_talker/issues) and say what you
ran, what you heard and what you expected. A speech log makes a report much
easier to act on:

```text
easy_talker.exe mygame.talk --log speech.txt
```

Ideas for words and games are welcome too. The word list is frozen at 1.0, so
new words are additions, never changes to what already exists.

## Who made it

Designed by Arvin and Instinct on November 12, 2026. First working version built
November 14, 2026. Version 1.0, December 16, 2026. Released as 1.0 on December
18, 2026.

Free to use, share and change, under the MIT licence in
[LICENSE.txt](LICENSE.txt).
