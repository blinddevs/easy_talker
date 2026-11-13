EASYTALK, version 0.1

EasyTalk is a very easy scripting language for audio games.
Every line is a plain English sentence. One line does one thing.
Groups end with the word done. No brackets, no semicolons, no
symbols to balance. It is made for blind beginners: everything is
meant to be heard, not seen, and mistakes are spoken in full
sentences.

This is the first working version. It is a prototype: the language
works, and the plan is to rebuild the runner in NVGT later so it
becomes one Windows program with built-in speech and sound.


WHAT YOU NEED

A computer with Python 3.8 or newer. Nothing else to install.
Python is free from python.org. On Windows, tick "Add Python to
PATH" during setup so the commands below work.


HOW TO RUN A PROGRAM

Programs are plain text files ending in .talk. Write them in
Notepad or any editor. Then, in a terminal or command prompt:

  python easytalk.py examples/hello.talk

Everything the program says is printed as text, so NVDA or any
screen reader speaks it. Questions are answered by typing and
pressing Enter. Menus work with the up and down arrows and Enter.


CHECK MODE AND READ ALOUD MODE

  python easytalk.py --check mygame.talk

Check mode finds mistakes without running the game. It speaks
every mistake it finds, one line each, like:
  Line 4: I do not know the word 'sya'. Did you mean 'say'?

  python easytalk.py --read mygame.talk

Read aloud mode reads your program back in plain words, block by
block, so you can check it by ear.


WHAT WORKS IN VERSION 0.1

say, set, add, take, lists, ask, ask yes or no, menus with arrow
keys, if / otherwise if / otherwise, repeat, for each, keep going,
stop and skip, your own commands with to and give back, include,
use folder, play sound, stop a looping sound, wait, wait for the
key, when the key is pressed, random numbers, save and load.

The full word list with examples is in language.txt.
Sample games are in the examples folder. Start with hello.talk,
then guess.talk.


WHAT IS NOT HERE YET

Online play (join server, rooms) is designed but not built.
Panning sounds left and right, volume and pitch changes, and 3D
positions need a fuller sound engine and are planned.
Sound playback uses a free player already on your computer
(ffplay, paplay, afplay, or Windows winsound for .wav files).
If none is found, the game still runs and says so once.


TESTED

Tested on Linux only, with Python 3. It has not been tried on
Windows or with a screen reader yet. The parts that differ on
Windows (keyboard reading, menus, winsound) are written but
untested. Tell us what breaks and it gets fixed.


WHO MADE IT

Designed by Arvin and Instinct on November 12, 2026. First
working version built November 13, 2026. Free to use, share and
change (MIT license).
