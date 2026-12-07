#!/usr/bin/env python3
"""Build video.mp4 and keyframes.jpg for "Astral Age Sprint".

Steps, all from this repository's own output:
1. make_image.py renders the eight shots (scenes/scene-0.png .. scene-7.png).
2. This script synthesises the soundtrack: slow synth pads and sparse
   bells, written as a WAV with the standard library only.
3. ffmpeg gives each shot a slow zoom, crossfades the eight shots into
   one 60 second vertical video (720x1280, H.264 + AAC), and writes
   video.mp4.
4. keyframes.jpg is taken from video.mp4 with the exact commands the
   competition kit publishes: eight stills at equal spacing, tiled 4x2.

Run: python3 make_video.py   (needs ffmpeg and ffprobe on PATH)
"""
import math
import os
import random
import struct
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
SHOT_FRAMES = 201          # 8.375 s per shot at 24 fps
XFADE = 1.0                # seconds of crossfade between shots
STEP = (SHOT_FRAMES - FPS * XFADE) / FPS   # 7.375 s between shot starts
DURATION = 60.0            # 8 shots: 8 * 8.375 - 7 * 1.0 = 60.0 s
RATE = 22050


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=HERE)


def render_scenes():
    run([sys.executable, os.path.join(HERE, "make_image.py"), os.path.join(HERE, "scenes")])


def synth_audio(path):
    """Original New Age pads: Am9 - Fmaj9 - Cmaj9 - G6, 15 s each,
    with sparse pentatonic bells. Pure standard library."""
    chords = [
        [110.00, 164.81, 246.94, 261.63, 392.00],   # Am9
        [87.31, 130.81, 220.00, 329.63, 392.00],    # Fmaj9
        [130.81, 196.00, 246.94, 293.66, 329.63],   # Cmaj9
        [98.00, 146.83, 246.94, 329.63, 392.00],    # G6
    ]
    bell_notes = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
    rng = random.Random(20261207)
    bells = []
    t = 2.0
    while t < DURATION - 3.0:
        bells.append((t, rng.choice(bell_notes), rng.uniform(0.10, 0.2)))
        t += rng.uniform(1.6, 3.4)

    total = int(DURATION * RATE)
    left = [0.0] * total
    right = [0.0] * total
    seg = int(15.0 * RATE)
    fade = int(2.0 * RATE)
    for ci, chord in enumerate(chords):
        start = ci * seg
        for pi, freq in enumerate(chord):
            gain = 0.16 / (1 + pi * 0.35)
            lfo_hz = 0.05 + 0.03 * pi
            detune = 1.003 if pi % 2 else 0.997
            for n in range(seg + (fade if ci < 3 else 0)):
                idx = start + n
                if idx >= total:
                    break
                tt = n / RATE
                env = 1.0
                if n < fade:
                    env = n / fade
                tail = seg + (fade if ci < 3 else 0) - n
                if tail < fade:
                    env = min(env, tail / fade)
                trem = 0.75 + 0.25 * math.sin(2 * math.pi * lfo_hz * tt + pi)
                v = gain * env * trem * math.sin(2 * math.pi * freq * tt)
                left[idx] += v
                right[idx] += gain * env * trem * math.sin(2 * math.pi * freq * detune * tt + 0.4)
    for bt, bf, bg in bells:
        start = int(bt * RATE)
        length = int(2.2 * RATE)
        for n in range(length):
            idx = start + n
            if idx >= total:
                break
            tt = n / RATE
            env = math.exp(-3.2 * tt)
            v = bg * env * (math.sin(2 * math.pi * bf * tt) + 0.35 * math.sin(2 * math.pi * bf * 2.76 * tt))
            left[idx] += v
            right[idx] += v * 0.9
    peak = max(0.001, max(max(left), -min(left), max(right), -min(right)))
    scale = 0.82 / peak
    frames = bytearray()
    fade_in = int(1.5 * RATE)
    fade_out = int(3.0 * RATE)
    for i in range(total):
        env = 1.0
        if i < fade_in:
            env = i / fade_in
        if total - i < fade_out:
            env = min(env, (total - i) / fade_out)
        frames += struct.pack("<hh", int(max(-1.0, min(1.0, left[i] * scale * env)) * 32767),
                              int(max(-1.0, min(1.0, right[i] * scale * env)) * 32767))
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))
    print("wrote %s (%d frames)" % (path, total))


def build_video():
    inputs = []
    for i in range(8):
        inputs += ["-i", os.path.join(HERE, "scenes", "scene-%d.png" % i)]
    inputs += ["-i", os.path.join(HERE, "audio.wav")]
    filters = []
    zooms = [
        "1+0.12*on/200", "1.12-0.12*on/200", "1+0.10*on/200", "1.10-0.10*on/200",
        "1+0.12*on/200", "1.12-0.12*on/200", "1+0.14*on/200", "1.08-0.08*on/200",
    ]
    for i in range(8):
        yexpr = "ih/2-(ih/zoom/2)-(on-100)*0.35" if i == 6 else "ih/2-(ih/zoom/2)"
        filters.append(
            "[%d:v]scale=1440:2560,zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='%s':d=%d:s=720x1280:fps=%d,format=yuv420p[v%d]"
            % (i, zooms[i], yexpr, SHOT_FRAMES, FPS, i))
    prev = "v0"
    for i in range(1, 8):
        out = "x%d" % i if i < 7 else "vout"
        filters.append("[%s][v%d]xfade=transition=fade:duration=%.3f:offset=%.3f[%s]"
                       % (prev, i, XFADE, STEP * i, out))
        prev = out
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + [
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", "8:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k",
        "-t", "%.3f" % DURATION, "-movflags", "+faststart",
        os.path.join(HERE, "video.mp4"),
    ]
    run(cmd)


def build_keyframes():
    """The kit's exact stills commands."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
         os.path.join(HERE, "video.mp4")],
        check=True, capture_output=True, text=True, cwd=HERE)
    dur = float(probe.stdout.strip())
    for i in range(8):
        t = (i + 0.5) * dur / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % t, "-i", os.path.join(HERE, "video.mp4"),
             "-frames:v", "1",
             "-vf", "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             os.path.join(HERE, "still-%d.png" % i)])
    sheet = os.path.join(HERE, "keyframes.jpg")
    run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "still-%d.png"),
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3", sheet])
    if os.path.getsize(sheet) > 1048576:
        run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "still-%d.png"),
             "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "8", sheet])
    for i in range(8):
        os.remove(os.path.join(HERE, "still-%d.png" % i))
    print("keyframes.jpg %d bytes" % os.path.getsize(sheet))


def main():
    render_scenes()
    synth_audio(os.path.join(HERE, "audio.wav"))
    build_video()
    build_keyframes()


if __name__ == "__main__":
    main()
