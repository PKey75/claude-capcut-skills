# The cut rules

What `reel_cut.py` applies, in plain words. Times are frames at 30 fps (4 frames = 0.13 s).

## Which takes stay (your plan, the user approves it)
- The last complete take of every line wins. A take is complete when its own transcript matches the line with no restart.
- Repeats inside a take go too ("that I'm speaking | that I'm speaking to right now" keeps only the second).
- Whole lines that do not move the reel forward ("So.", "You know.", a second "this is the setup") are proposals to drop.
- Keep the hook in one piece if it is clean. The call to action always stays.
- A weak opening of a line may be cut so the line starts on its strong half. Propose it, do not just do it.
- Pickups: when the speaker resumes mid-sentence on a new take, the pickup's wording wins. End the earlier take at the
  last word it shares with the pickup and keep the pickup whole. Never splice both versions of the phrase together.

## Where a piece starts and ends (trim.py refine)
- Speech level = the loud level of the clip (95th percentile) minus 17 dB. Floor level = quiet level + 35% of the
  way up to the loud level.
- A piece STARTS on the first frame above the speech level: 0 frames early on a hard consonant, 1 frame early on a
  soft start (a vowel, "h", "s").
- A piece ENDS on the last frame above the FLOOR level after its last word, so the word fades out fully. Never end at
  the speech level: that clips word endings.
- A PAUSE is a gap of 4 frames or more between speech. It is cut, even in the middle of a sentence. Shorter gaps stay.
- Pieces shorter than 4 frames are removed. No 1-frame leftovers.
- Splice ends (the next word of a dropped take follows with no pause): the end is moved later until the level is
  6 dB under the speech level (10 frames at most). When in doubt at a splice, end later, never earlier.
- The last piece of the reel rings out a little longer (8 frames at most).

## Restart pass (automatic in reel_cut.py cut)
Every piece is transcribed on its own. A piece is dropped when the next piece says it again: a doubled start
("And I know, and I know..."), a cut-off word, or a half line. The later, complete take wins.
The speech model can merge a back-to-back restart inside one piece into one line, so listen to or re-check long pieces.

## Self-check (trim.py check)
More than 1.5 frames of quiet before the first sound, more than 1.5 frames of silence after the word, a word that
ends while still loud, a pause of 4+ frames inside a piece, a piece under 4 frames.

## J-cuts (--jcuts)
- The sound is separated from the picture and placed on two sound tracks in a checkerboard (piece 1 on track 1,
  piece 2 on track 2, piece 3 on track 1...), so two pieces can overlap without touching.
- Every sound piece keeps its full length. The PICTURE of each piece ends 1 to 4 frames early, so the next shot
  appears while the last syllable is still finishing. The next piece's sound starts exactly with its picture.
- Overlap per join = the quiet tail of the outgoing piece, between 1 and 4 frames. Never more than 4: the two
  voices must not mix. The reel gets a little shorter because the timeline follows the picture.

## Your own rules
(Add one line each time the user fixes a cut by hand: what they changed and the rule it teaches.)
