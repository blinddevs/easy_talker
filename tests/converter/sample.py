# A tiny game in Python, to see what the converter makes of it.
import random

def greet(who):
    print("Hello " + who)

def main():
    name = "player"
    score = 0
    beep = "beep.wav"
    print("What is your name?")
    for i in range(3):
        print("Round " + str(i))
        time.sleep(0.5)
        score = score + 1
    if score == 3:
        print("You did it")
    else:
        print("Try again")
    greet(name)

main()
