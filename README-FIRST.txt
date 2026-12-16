EASY TALKER, version 1.0
A first look on Windows

WHAT THIS IS

easy talker is a very easy scripting language for audio games.
Every line is a plain English sentence. One line does one thing.
Groups end with the word done. No brackets, no semicolons, nothing
to balance. Everything is meant to be heard.


HOW TO START

1. Unzip this whole folder somewhere you can find it, for example
   your Desktop. Unzip all of it, not only the exe: easy_talker.exe
   needs the lib folder that sits beside it.

2. Have NVDA running if you can. If no screen reader is running it
   falls back to SAPI, so it still talks.

3. Press Enter on easy_talker.exe.

   It puts a two line game called first_game.talk next to itself,
   reads it out, and runs it when you press Enter. Type your name
   when it asks.


WHAT TO TRY FIRST, IN ORDER

- Type your name and hear the game answer you. That is a complete
  game, in two lines.

- Open first_game.talk in Notepad, change the words inside the
  quotes, save it, and press Enter on easy_talker.exe again. That
  is the whole idea of easy talker: one line, one thing, in words
  you already know.

- Run easy_talker.exe --words to hear every word the language knows,
  each with one example line.

- Open tutorial.txt and work through Part 1. It takes about ten
  minutes, and by the end you have written a real game.

- The examples folder holds ready made games. Start with hello.talk,
  then guess.talk, then monster_hunt.talk when you want something
  big. Drag a .talk file onto easy_talker.exe to run it.


IF YOU WANT TO CHECK A PROGRAM WITHOUT RUNNING IT

  easy_talker.exe --check mygame.talk

says every mistake it finds, one line each, in plain words, and even
suggests the word you meant.

  easy_talker.exe --read mygame.talk

reads the program back to you in plain words so you can check it by
ear.

  easy_talker.exe mygame.talk --log speech.txt

writes everything the game says into speech.txt.


WHAT TO TELL US

This is the first Windows build anyone has run. The language, both
runners and every example are checked on Linux, but speech, menus,
key presses, dialogs and sound have never been heard on a real
Windows machine. If something stays silent, says the wrong thing,
opens no dialog, or reads a key twice, that is exactly what we need
to know. A speech log makes a report much easier to act on.


THE FILES

easy_talker.exe   the runner, this is the program
lib               what the runner needs, keep it beside the exe
tutorial.txt      the beginner course, seventeen parts
language.txt      every word, with examples
playing_online.txt  how two people play together over a network
docs/voices.txt   how speech works, and other voices to try
examples          sample games, smallest first
CHANGELOG.txt     what changed in each version
LICENSE.txt       MIT, free to use, share and change
