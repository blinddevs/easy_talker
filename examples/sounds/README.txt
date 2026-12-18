THE NINE EXAMPLE SOUNDS

bell, coin, drum, jump, lose, rattle, step, swoosh and win are made by
tools/make_sounds.py at the top of the repository. They are generated,
not recorded, so they are this project's own work and share its MIT
licence: use them, change them, or replace them with your own.

To rebuild all nine:

  python3 tools/make_sounds.py

Each one is a few lines of maths in that script:

  bell     two sine partials, the higher ones quieter and dying faster
  coin     two short bright notes, the second one higher
  drum     a low tone that drops in pitch, with a noise crack on top
  jump     a quick sweep upward
  lose     two falling notes, the second one lower
  rattle   six short noise shakes
  step     a soft low thud of filtered noise
  swoosh   noise that opens up and closes again
  win      four rising notes

Every file is mono 16 bit at 22050 Hz, about -3 dB at its loudest, with a
short fade at each end so it never clicks. Change the numbers in the
script and run it again to hear the difference.

These replace the nine files that shipped before version 1.0. Those came
with the project when the sound examples were first added and the
repository never recorded where they came from, so they were replaced
rather than shipped with an unknown origin.
