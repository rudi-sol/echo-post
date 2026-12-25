"""Echo Post: make a self-contained, no-script listening game. Python 3."""
import base64
from difflib import SequenceMatcher
from html import escape
import io
import math
import struct
import sys
import wave
from pathlib import Path

# Pitches are MIDI note numbers; each digit is a duration in eighth notes.
CARDS = [
    ('Across the yard', (60, 62, 65, 64, 62, 60), '112112',
     (69, 70, 72, 75, 74, 72, 71), '1112112',
     'The reply takes a running start. Listen past its first note.'),
    ('A parcel on the stairs', (64, 67, 65, 65, 62, 64, 60), '2111213',
     (71, 69, 69, 66, 68, 65), '131212',
     'Two knocks on the same step count as two notes, even at a different pace.'),
    ('Wrong address', (60, 64, 67, 65, 62), '11212',
     (68, 70, 71, 66, 65), '11212',
     'A familiar rhythm is not necessarily a familiar tune.'),
    ('Return to sender', (65, 64, 67, 62, 61, 64), '112211',
     (72, 71, 74, 68, 67, 70), '211112',
     'Sometimes more than one stamp fits. Count all the equally long echoes.'),
]

def echoes(a, b):
    steps = lambda ns: [y-x for x,y in zip(ns, ns[1:])]
    x, y = steps(a), steps(b)
    length = SequenceMatcher(None, x, y, autojunk=False).find_longest_match().size
    if not length:
        return []
    return [(i, j, length+1) for i in range(len(x)-length+1)
            for j in range(len(y)-length+1) if x[i:i+length] == y[j:j+length]]

RATE = 16000
UNIT = RATE // 5

def voice(notes, beats, reed):
    assert len(notes) == len(beats)
    pcm = bytearray()
    for note, beat in zip(notes, beats):
        size = int(beat)*UNIT
        sound = size - UNIT//7
        freq = 440 * 2**((note-69)/12)
        for t in range(sound):
            angle = 2*math.pi*t*freq/RATE
            env = min(1, t/160, (sound-1-t)/320)
            tone = math.sin(angle)
            tone += .22*math.sin(3*angle) if reed else .35*math.sin(2*angle)
            pcm.extend(struct.pack('<h', int(10500*env*tone)))
        pcm.extend(bytes((size-sound)*2))
    return pcm

def clip(title, pcm):
    f = io.BytesIO()
    with wave.open(f, 'wb') as w:
        w.setparams((1,2,RATE,0,'NONE','not compressed'))
        w.writeframes(pcm)
    data = base64.b64encode(f.getvalue()).decode('ascii')
    return (f'<p><strong>{escape(title)}</strong><audio aria-label="{escape(title)}" '
            f'controls preload="metadata" src="data:audio/wav;base64,{data}"></audio></p>')

def names(notes):
    return ' · '.join(('C C♯ D E♭ E F F♯ G A♭ A B♭ B'.split()[n%12]+str(n//12-1)) for n in notes)

def strip(notes, label):
    heights = ' · '.join(str(n - notes[0]).replace('-', '−') for n in notes)
    return f'<p><strong>{label} heights:</strong> <samp>{heights}</samp><br><span>{names(notes)}</span></p>'

def page():
    out = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Echo Post</title>
<style>*{box-sizing:border-box}body{max-width:38rem;margin:auto;padding:1.3rem;background:#fff8e6;color:#242c30;font:1.1rem/1.5 Georgia,serif}h1{font-size:3rem;margin-bottom:0}section{border-top:3px double;margin-top:2rem}summary{cursor:pointer;color:#004e59;padding:.4em 0}audio{display:block;width:min(100%,22rem)}small{font: bold .8rem monospace;color:#80462a}strong{font-size:.96em}</style>
<main><h1>Echo Post</h1><p>Four letters sent in music. A phrase leaves home; part of it may come back in another key.</p>
<p>Play the call and the reply, or open the pitch strips to play silently. Which consecutive notes make exactly the same jumps? Hum the longest stretch in both, ignoring speed. You need at least two notes. There may be a tie, or no echo at all.</p>''']
    for number,(title,a,ra,b,rb,hint) in enumerate(CARDS, 1):
        out.extend([f'<section><h2><small>LETTER 0{number}</small><br>{title}</h2>',
                    clip('Call',voice(a,ra,False)), clip('Reply',voice(b,rb,True)),
                    f'<details><summary>Read the pitch strips</summary><p>Each number is a note’s height in half steps relative to that strip’s first note. A move from 2 to 5 is a jump of +3. Match the jumps, not the starting heights.</p>{strip(a, "Call")}{strip(b, "Reply")}</details>',
                    '<details><summary>Open the return envelope</summary>',f'<p>{hint}</p>'])
        hits = echoes(a,b)
        if not hits:
            out.append('<p>No two consecutive notes make the same jump in both letters.</p>')
        for i,j,n in hits:
            delta = b[j]-a[i]
            out.append(f'<p>Call notes {i+1}–{i+n} → reply notes {j+1}–{j+n}; shift {delta:+d} semitones.</p>')
        if hits:
            i,j,n = hits[0]
            comparison = voice(a[i:i+n],ra[i:i+n],False) + bytes(RATE) + voice(b[j:j+n],rb[j:j+n],True)
            out.append(clip('First matching pair, isolated',comparison))
        out.append('</details></section>')
    return '\n'.join(out)+ '</main></html>\n'

if __name__ == '__main__':
    Path(sys.argv[1] if len(sys.argv)>1 else "index.html").write_text(page(),encoding='utf-8')
