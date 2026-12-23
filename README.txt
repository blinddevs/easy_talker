EASY TALKER, version 1.0

easy talker is a very easy scripting language for audio games.
Every line is a plain English sentence. One line does one thing.
Groups end with the word done. No brackets, no semicolons, no
symbols to balance. It is made for blind beginners: everything is
meant to be heard, not seen, and mistakes are spoken in full
sentences.

easy talker runs as one Windows program, easy_talker.exe, built from
easy_talker.nvgt with NVGT. It speaks through your screen reader or
SAPI and plays real sound.

Here is a whole program:

  say "Hello, welcome to my game"
  ask "What is your name?" and keep the answer as player name
  say "Nice to meet you, " and player name

Save that as hello.talk and run it. Say something, ask something, use
the answer. That is the idea of the whole language.


GET IT AND RUN IT

1. Download easy_talker-1.0-windows.zip from the Releases page:

     https://github.com/blinddevs/easy_talker/releases

2. Unzip it anywhere, for example your Desktop. It is one folder
   holding easy_talker.exe, the guides and the examples. There is
   nothing to install and no lib folder to keep beside the program.

3. Have NVDA, or another screen reader, running if you can. If none
   is running, easy_talker.exe uses SAPI, the voice built into
   Windows, so it still talks.

4. Press Enter on easy_talker.exe.

The first time you open it with no file, it writes a two line game
called first_game.talk next to itself, reads it out, and runs it when
you press Enter.

To run a program of your own:

  easy_talker.exe mygame.talk

or drag your .talk file onto easy_talker.exe. Everything is spoken
through NVDA (or SAPI if no screen reader is running). Questions pop
up a small dialog where you type and press Enter. Menus work with the
up and down arrows and Enter.

Programs are plain text files ending in .talk. Write them in
Notepad or any editor.


TYPING YOUR ANSWERS

When a game asks a question, every letter is spoken as you type it,
backspace says what it removed, and Enter reads the whole line back.
That is on by default. To type silently, open easy_talker-settings.txt
beside easy_talker.exe and set "echo typing = off", or add --no-echo
for one run.


CHECK MODE AND READ ALOUD MODE

  easy_talker.exe --check mygame.talk

Check mode finds mistakes without running the game. It speaks
every mistake it finds, one line each, like:
  Line 4: I do not know the word 'sya'. Did you mean 'say'?

  easy_talker.exe --read mygame.talk

Read aloud mode reads your program back in plain words, block by
block, so you can check it by ear.

  easy_talker.exe --words

--words lists every word easy talker knows, each with one example
line, so you can hear what you can type.

The runner also has a speech log:

  easy_talker.exe mygame.talk --log speech.txt

Everything the game says is also written into speech.txt, so you
can review it later or share it when asking for help.


WHAT WORKS IN VERSION 1.0

say, set, add, take, lists (item of, pick one of, the count of),
ask, ask yes or no, ask for a password, ask for a number, menus with
arrow keys, if / otherwise if / otherwise, repeat, for each, keep
going, stop and skip, your own commands with to and give back,
include, use folder, play sound, stop a looping sound, wait, wait for
the key, when the key is pressed, random numbers, save and load,
the clock, stop every sound, sounds on the left or right, sound
volume and pitch, steering a looping sound, and wait for a key with
or without a time limit.

Drawing, for anyone watching the screen: clear the screen to a
colour, draw a filled rectangle, a rectangle, a line, a circle, or
text at a position. Positions are pixels on an 800 by 600 window and
colours are named, like draw a circle at 100, 100 with a radius of
40 in green. A game with no drawing lines behaves exactly as before,
and drawing never interrupts speech or takes a key.

Online play: join server ip ... port ... as ..., tell the room,
tell everyone, set shared, keep shared, when the room hears a
message, when a player joins / leaves / sends a message, and
start a server named ... on port ....

The full word list with examples is in language.txt. It is frozen
from version 1.0: new words can be added, but no word changes meaning
or spelling from here.
A step-by-step beginner course is in tutorial.txt.
How to connect computers for online games is in playing_online.txt.
How your games talk and where to find more voices is in docs/voices.txt.
Sample games are in the examples folder. Start with first_game.talk,
two lines that talk back to you, then hello.talk, then
first_sound.talk to hear a sound, then guess.talk.
examples/tiny holds six complete programs of one to four lines each,
small enough to break on purpose and put right again.

monster_hunt.talk is the biggest demo: a menu-driven cave battle.
memory_keys.talk is a sound-memory game; echo_shot.talk trains your
stereo aim with the arrow keys. Online examples: chat_server.talk with
chat_client.talk, quiz_server.talk with quiz_client.talk, and
speed_duel_server.talk with speed_duel_client.talk.


WHAT IS IN THE DOWNLOAD

easy_talker.exe    the runner, this is the program
README-FIRST.txt   a short first look, for Windows
README.txt         this file
tutorial.txt       the beginner course, seventeen parts
language.txt       every word, with examples
playing_online.txt how two people play together over a network
docs/voices.txt    how speech works, and other voices to try
examples           sample games and the nine sounds, smallest first
CHANGELOG.txt      what changed in each version
LICENSE.txt        MIT, free to use, share and change


WHERE THE SOUNDS COME FROM

All nine sounds in examples/sounds are generated, not recorded, and
they belong to this project under its MIT licence. bell, coin, drum,
jump, lose, rattle, step, swoosh and win are made by tools/make_sounds.py
in this repository. Run

  python3 tools/make_sounds.py

to rebuild them, or read the script to see how each one is made: a bell
is two sine partials with an exponential decay, a drum is a low tone
that drops in pitch with a short noise crack, a swoosh is filtered noise
that opens and closes. Change the numbers and you have your own sounds.

The nine files that shipped before version 1.0 came with the project
when the sound examples were first added and the repository never
recorded where they came from. They were replaced by the generated set
above, so nothing of unknown origin ships with this release.


BUILDING IT YOURSELF

You need NVGT 0.90.0-dev or newer from
https://github.com/samtupy/nvgt/releases, then:

  nvgt.exe -c easy_talker.nvgt

That writes easy_talker.exe (and easy_talker.zip on Windows). The
runner builds on Windows, Linux and Mac. GitHub Actions does the same
build on a Windows runner and attaches the result to a release; the
workflow is in .github/workflows/build-windows.yml.


TESTED, AND WHAT IS NOT TESTED

Every check runs in CI on every push:
- All 31 example programs pass --check on both runners.
- All 16 broken scripts in tests/errors are caught, with the line
  number and a did-you-mean hint, on both runners.
- The two runners read every example back word for word the same, so
  they cannot drift apart quietly.
- Every example starts, from a Windows path as well, before the
  Windows zip is packed.
- Every way out of a program waits for the voice, so the last line is
  never cut off.

What is not tested: speech, menus, key presses, dialogs and sound on
Windows have been heard by one person, the author, on his own machine.
Nobody else has run this build yet. If something stays silent, says the
wrong thing, opens no dialog, or reads a key twice, that is exactly what
we need to hear about.

Two implementations: easy_talker.py is the reference implementation and
the test harness. It is not a way to play easy talker; players run
easy_talker.exe. It runs the same .talk programs with plain text output,
needs Python 3.8 or newer and nothing else, and exists so the language
has a second, readable implementation to hold the NVGT runner against.
A language change has to land in both runners in the same commit.

Running the checks from the repo folder:

  sh tests/check_all.sh          every example, with whichever runner is available
  sh tests/check_errors.sh       every broken script must be caught
  sh tests/check_read.sh         the two runners must say the same thing
  sh tests/check_run.sh          every example must start

Each script uses Python when python3 is installed and the NVGT runner
when NVGT points at one, for example:

  NVGT=/path/to/nvgt sh tests/check_all.sh


TELLING US WHAT BROKE

Open an issue at https://github.com/blinddevs/easy_talker/issues and say
what you ran, what you heard and what you expected. A speech log makes a
report much easier to act on:

  easy_talker.exe mygame.talk --log speech.txt

Ideas for words and games are welcome too. The word list is frozen at
1.0, so new words are additions, never changes to what already exists.


WHO MADE IT

Designed by Arvin and Instinct on November 12, 2026. First working
version built November 14, 2026. Version 1.0, December 16, 2026.
Released as 1.0 on December 18, 2026.
Free to use, share and change (MIT license).
