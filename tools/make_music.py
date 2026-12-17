from array import array
from math import cos, exp, pi, sin
from pathlib import Path
from random import Random
import sys
import wave


ASSETS = Path(__file__).resolve().parents[1] / 'CIRCUITPY/robot/speaker/assets'
RATE = 16000
CYCLE = 2*pi
random = Random(6)


# Mix a synthesized note into the score at the requested start time.
def note(score, start, midi, length, level, bell=False):
    frequency = 440 * 2**((midi-69)/12)
    offset = round(start*RATE)
    for index in range(min(round(length*RATE), len(score)-offset)):
        moment = index / RATE
        phase = CYCLE*frequency*moment
        env = (1-exp(-moment*180))*exp(-3.6*moment/length)*min(1, (length-moment)*70)
        tone = sin(phase+.17*sin(phase*2))+.26*sin(phase*2.005)+.09*sin(phase*3)
        if bell:
            tone += .32*sin(phase*2.71)*exp(-moment*6)
        score[offset+index] += level*env*tone


# Normalize the peak and write mono, little-endian 16-bit PCM.
def save(name, samples, volume):
    gain = 32767 * volume / max(map(abs, samples))
    pcm = array('h', (round(sample*gain) for sample in samples))
    if sys.byteorder != 'little':
        pcm.byteswap()
    with wave.open(str(ASSETS/(name+'.wav')), 'wb') as output:
        output.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        output.writeframes(pcm.tobytes())


# Combine melody, bass, percussion, and an ending chord.
def dance():
    score = [0.0]*int(RATE*7.15)
    melody = [76, 79, 81, 79, 74, 76, 72, 76, 79, 83, 81, 76, 74, 72, 69, 74]
    for index, pitch in enumerate(melody):
        start = .08 + index*.39
        note(score, start, pitch, .54, .45, True)
        if index % 4 in (1, 3):
            note(score, start+.218, pitch-2, .22, .13)
        if index % 2 == 0:
            note(score, start, (48, 55, 53, 50)[index//4], .68, .53)
        else:
            note(score, start, (60, 59, 60, 62)[index//4], .37, .24)
        for tick in range(int(.16*RATE)):
            moment = tick/RATE
            noise = random.uniform(-1, 1)*exp(-moment*52)
            kick = sin(CYCLE*(96*moment+1-exp(-moment*48)))*exp(-moment*28)
            score[round(start*RATE)+tick] += .20*noise if index%2 else .28*kick
    for index, pitch in enumerate((60, 64, 67, 84)):
        note(score, 6.32+.045*index, pitch, .68, .26, True)
    save('dance', score, .47)


# Mix filtered noise with a low hum to create two breathing cycles.
def nap():
    score = [0.0]*int(4.88*RATE)
    breath = phase = 0.0
    for index in range(len(score)):
        moment = index/RATE
        cycle = (moment % 2.44)/2.44
        phase += CYCLE*(135+20*sin(CYCLE*cycle)+4*sin(CYCLE*moment*5))/RATE
        breath = .94*breath + .06*random.uniform(-1, 1)
        hum = (.46+.12*sin(CYCLE*moment*13))*(sin(phase)+.23*sin(2*phase))
        score[index] = sin(pi*cycle)**2*(breath*.77+hum*(.5-.5*cos(CYCLE*cycle)))
    save('nap', score, .19)


if __name__ == '__main__':
    dance()
    nap()
