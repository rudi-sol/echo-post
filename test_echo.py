"""Check the answer key and recover the notes from the shipped audio."""
import array
import base64
import io
import re
import sys
import unittest
import wave
from pathlib import Path
from make import CARDS, echoes, RATE, UNIT

class TestPost(unittest.TestCase):
    def test_key(self):
        self.assertEqual([echoes(c[1], c[3]) for c in CARDS], [
            [(0,1,5)], [(1,0,5)], [], [(0,0,3),(0,3,3),(3,0,3),(3,3,3)]
        ])

    def test_recordings(self):
        page = Path(__file__).with_name('index.html').read_text()
        clips = iter(re.findall(r'src="data:audio/wav;base64,([^"]+)',page))
        for _,a,ra,b,rb,_ in CARDS:
            for notes, rhythm in [(a,ra),(b,rb)]:
                with wave.open(io.BytesIO(base64.b64decode(next(clips)))) as w:
                    self.assertEqual((w.getframerate(), w.getsampwidth(), w.getnchannels()),(RATE,2,1))
                    self.assertEqual(w.getnframes(), sum(map(int,rhythm))*UNIT)
                    for n,t in zip(notes,rhythm):
                        samples = array.array('h', w.readframes(int(t)*UNIT))
                        if sys.byteorder != 'little':
                            samples.byteswap()
                        edges = [i for i in range(1,len(samples)) if samples[i-1]<=0<samples[i]]
                        hz = RATE*(len(edges)-1)/(edges[-1]-edges[0])
                        self.assertAlmostEqual(hz/(440*2**((n-69)/12)),1,delta=.003)
            if echoes(a,b):
                next(clips)
        self.assertIsNone(next(clips,None))

if __name__ == '__main__':
    unittest.main()
