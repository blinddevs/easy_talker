EASY TALKER, version 0.13

easy talker is a very easy scripting language for audio games.
Every line is a plain English sentence. One line does one thing.
Groups end with the word done. No brackets, no semicolons, no
symbols to balance. It is made for blind beginners: everything is
meant to be heard, not seen, and mistakes are spoken in full
sentences.

There are two runners:

1. easy_talker.nvgt, the real runner. It builds into one Windows program
   (easy_talker.exe) with speech through your screen reader or SAPI and
   real sound, built with NVGT. The ready-made easy_talker.zip for
   Windows is shared separately on Google Drive.
2. easy_talker.py, a prototype in plain Python. Handy on Linux and Mac
   or for reading the logic; it needs Python 3.8 or newer.

Both run the same .talk programs and speak the same mistakes.


WHAT YOU NEED

On Windows: unzip easy_talker.zip anywhere, keep the lib folder next to
easy_talker.exe. Nothing else to install. On Linux or Mac, or to build
the runner yourself: NVGT 0.90.0-dev or newer, or Python 3.8 or
newer for the prototype runner.


HOW TO RUN A PROGRAM

Programs are plain text files ending in .talk. Write them in
Notepad or any editor.

On Windows:

  easy_talker.exe mygame.talk

or drag your .talk file onto easy_talker.exe. If you just double-click
easy_talker.exe, it asks which file to run. Everything is spoken
through NVDA (or SAPI if no screen reader is running). Questions
pop up a small dialog where you type and press Enter. Menus work
with the up and down arrows and Enter.

With Python instead:

  python easy_talker.py examples/hello.talk

Everything the program says is printed as text, so a screen reader
speaks it. Questions are answered by typing and pressing Enter.


CHECK MODE AND READ ALOUD MODE

  easy_talker.exe --check mygame.talk        (or python easy_talker.py --check mygame.talk)

Check mode finds mistakes without running the game. It speaks
every mistake it finds, one line each, like:
  Line 4: I do not know the word 'sya'. Did you mean 'say'?

  easy_talker.exe --read mygame.talk         (or python easy_talker.py --read mygame.talk)

Read aloud mode reads your program back in plain words, block by
block, so you can check it by ear.

The NVGT runner also has a speech log:

  easy_talker.exe mygame.talk --log speech.txt

Everything the game says is also written into speech.txt, so you
can review it later or share it when asking for help.


WHAT WORKS IN VERSION 0.5

say, set, add, take, lists, ask, ask yes or no, menus with arrow
keys, if / otherwise if / otherwise, repeat, for each, keep going,
stop and skip, your own commands with to and give back, include,
use folder, play sound, stop a looping sound, wait, wait for the
key, when the key is pressed, random numbers, save and load,
the clock, stop every sound, sounds on the left or right, sound
volume and pitch, and wait for a key with or without a time
limit.

Online play: join server ip ... port ... as ..., tell the room,
tell everyone, set shared, keep shared, when the room hears a
message, when a player joins / leaves / sends a message, and
start a server named ... on port ....

The full word list with examples is in language.txt.
A step-by-step beginner course is in tutorial.txt.
How to connect computers for online games is in playing_online.txt.
How your games talk and where to find more voices is in docs/voices.txt.
Sample games are in the examples folder. Start with first_game.talk,
two lines that talk back to you, then hello.talk, then
first_sound.talk to hear a sound, then guess.talk.
examples/tiny holds six complete programs of one to four lines each,
small enough to break on purpose and put right again.

To hear every word you can type, with one example each, run:

  easy_talker.exe --words      (or python easy_talker.py --words)

If you open the Windows runner with no file, typing words does the same. monster_hunt.talk is the biggest demo: a menu-
driven cave battle. memory_keys.talk is a sound-memory game;
echo_shot.talk trains your stereo aim with the arrow keys.
Online examples: chat_server.talk with
chat_client.talk, quiz_server.talk with quiz_client.talk, and speed_duel_server.talk with speed_duel_client.talk.


WHAT IS NOT HERE YET

3D sound positions are planned. Panning, volume, pitch and
steering a looping sound already work in the NVGT runner.
Online play needs one computer to run the server and stay on; over
the internet the host needs a public address - playing_online.txt
shows the free ways. The two runners can't play with each other
online: NVGT with NVGT, Python with Python.
Sound playback in the Python runner uses a free player already on
your computer (ffplay, paplay, afplay, or Windows winsound for .wav
files). If none is found, the game still runs and says so once.
The NVGT runner plays .wav, .ogg and .mp3 itself, no player needed.


TESTED

Both runners compile and pass all checks on Linux, and all example
games pass --check on both runners. Online play is run-tested on
Linux: NVGT server with NVGT client, and Python server with Python
client, including joining, leaving, room messages and shared
scores. Sound, menus, key listening and dialogs still need a real
Windows machine, so those are untested there. Tell us what breaks
and it gets fixed.


WHO MADE IT

Designed by Arvin and Instinct on November 12, 2026. First
working version built November 14, 2026. Free to use, share and
change (MIT license).
