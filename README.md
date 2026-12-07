# Astral Age Sprint: One Minute of Star Magic

A 60 second vertical pilot for an 80s New Age space magic fantasy series. A hooded star cartographer crosses a nebula valley, casts a first spell, enters a chrome temple, walks an astral sea, reads a ring of glyphs, rises into the starlight, and lowers the hood in the final shot.

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/khaliefk/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/khaliefk/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Bounty: [Astral Age Sprint: One Minute of Star Magic on make.fun](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

## The video

`video.mp4` runs 60 seconds at 720 by 1280. Eight shots of about 8.4 seconds each crossfade into the next, and each shot carries a slow zoom. The soundtrack holds four synth pad chords (Am9, Fmaj9, Cmaj9, G6) with sparse pentatonic bells over the top.

Every part of the video comes from this repository. The character, the planets, the sigils, the crystals and the music were drawn and synthesised by the programs below. Nothing was sampled, traced or borrowed.

## How it was made

- `make_image.py` draws the eight shots pixel by pixel with the Python standard library. It writes `scenes/scene-0.png` through `scenes/scene-7.png` at 720 by 1280. The output is deterministic.
- `make_video.py` runs `make_image.py`, synthesises `audio.wav`, assembles `video.mp4` with ffmpeg, and takes `keyframes.jpg` from the finished video with the stills commands the competition kit publishes.
- `main.py` copies `keyframes.jpg` to `/output/entry.png` and prints that path. It uses the standard library only.

## Run it

```
python3 make_video.py
python3 main.py
```

The first command needs ffmpeg and ffprobe on the PATH. The second command writes the sheet to `/output/entry.png`, or to `$MAKEFUN_OUTPUT_DIR/entry.png` when that variable is set.
