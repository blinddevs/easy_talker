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


HOW TO GET IT

Download easy_talker.zip from the Releases page of this repository,
unzip it anywhere, and keep the lib folder next to easy_talker.exe.
Nothing else to install.

To build it yourself you need NVGT 0.90.0-dev or newer. The runner
builds on Windows, Linux and Mac.


HOW TO RUN A PROGRAM

Programs are plain text files ending in .talk. Write them in
Notepad or any editor.

  easy_talker.exe mygame.talk

or drag your .talk file onto easy_talker.exe. If you just double-click
easy_talker.exe the first time, it puts a working two line game called
first_game.talk next to itself, reads it out, and runs it when you press
Enter. Everything is spoken through NVDA (or SAPI if no screen reader is
running). Questions pop up a small dialog where you type and press
Enter. Menus work with the up and down arrows and Enter.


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

To hear every word you can type, with one example each, run:

  easy_talker.exe --words

monster_hunt.talk is the biggest demo: a menu-driven cave battle.
memory_keys.talk is a sound-memory game; echo_shot.talk trains your
stereo aim with the arrow keys. Online examples: chat_server.talk with
chat_client.talk, quiz_server.talk with quiz_client.talk, and
speed_duel_server.talk with speed_duel_client.talk.


FOR TESTERS AND CONTRIBUTORS

easy_talker.py is the reference implementation and the test harness.
It is not a way to play easy talker: players run easy_talker.exe.
It runs the same .talk programs with plain text output, and it exists
so the language has a second, readable implementation to hold the
NVGT runner against. It needs Python 3.8 or newer and nothing else,
and it is handy on Linux or Mac or for reading the logic.

A language change has to land in both runners in the same commit,
easy_talker.nvgt and easy_talker.py. tests/check_read.sh compares what
the two say about every example and fails when they differ, so the
two cannot drift apart quietly.

Running the checks from the repo folder:

  sh tests/check_all.sh          every example, with whichever runner is available
  sh tests/check_errors.sh       every broken script must be caught
  sh tests/check_read.sh         the two runners must say the same thing

Each script uses Python when python3 is installed and the NVGT runner
when NVGT points at one, for example:

  NVGT=/path/to/nvgt sh tests/check_all.sh

check_read.sh needs both runners and says so if one is missing, rather
than passing without comparing anything.


WHERE THE SOUNDS COME FROM

The nine .wav files in examples/sounds came with the project when the
sound examples were added and the repository does not record where they
came from. Treat them as part of the demo, not as licensed assets to
reuse elsewhere.


TESTED

Both runners compile and pass all checks on Linux. All examples and all
broken scripts pass --check on both runners, and the two runners read
every example back word for word the same. Online play is run-tested on
Linux: NVGT server with NVGT client, and Python server with Python
client, including joining, leaving, room messages and shared scores.
Speech, menus, key listening and dialogs still need a real Windows
machine, so those are untested there. Tell us what breaks and it gets
fixed.


WHO MADE IT

Designed by Arvin and Instinct on November 12, 2026. First working
version built November 14, 2026. Version 1.0, December 16, 2026.
Free to use, share and change (MIT license).
