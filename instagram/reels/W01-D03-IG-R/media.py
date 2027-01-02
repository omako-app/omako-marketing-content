import math
import struct
import sys
import wave
from array import array
from pathlib import Path


RATE = 48000
LENGTH = 28
TAU = 2 * math.pi


def soundtrack(path):
    total = round(RATE * LENGTH)
    left, right = (array("f", [0.0]) * total for _ in range(2))

    def tone(start, frequency, gain, decay, duration_s, pan=0.0, overtone=0.10, glide=0.0):
        offset = round(start * RATE)
        if offset >= total:
            return
        l_gain = gain * math.sqrt((1.0 - pan) / 2.0)
        r_gain = gain * math.sqrt((1.0 + pan) / 2.0)
        count = min(round(duration_s * RATE), total - offset)
        for i in range(count):
            t = i / RATE
            phase = TAU * (frequency * t + glide * t * t / (2.0 * max(duration_s, 0.01)))
            env = min(1.0, t / 0.015) * math.exp(-t / decay)
            env *= min(1.0, (duration_s - t) / 0.06)
            sample = (math.sin(phase) + overtone * math.sin(2.0 * phase)) * env
            left[offset + i] += l_gain * sample
            right[offset + i] += r_gain * sample

    chords = [
        (65.41, [261.63, 329.63, 392.00, 493.88]),
        (55.00, [220.00, 261.63, 329.63, 392.00]),
        (73.42, [220.00, 261.63, 349.23, 440.00]),
        (61.74, [246.94, 293.66, 392.00, 493.88]),
    ]
    bars = math.ceil(LENGTH / 2.8)
    for bar in range(bars):
        at = bar * 2.8
        root, notes = chords[bar % len(chords)]
        for beat in range(4):
            t = at + beat * 0.7
            if beat % 2 == 0:
                tone(t + 0.03, root, 0.032, 0.55, 1.4)
            tone(t + 0.30, notes[beat], 0.016 if beat == 1 else 0.013,
                 0.28, 0.85, (-1 if beat % 2 else 1) * 0.38)
        for i, note in enumerate(notes[:3]):
            tone(at + 0.08 + i * 0.02, note / 2.0, 0.014, 0.95, 2.3, (i - 1) * 0.42)

    for at, freq, pan in [(0.4, 340, -0.3), (1.45, 310, 0.3), (2.6, 280, -0.25), (7.05, 390, 0.0), (11.25, 420, 0.15)]:
        tone(at, freq, 0.038, 0.09, 0.28, pan, glide=-freq * 0.20)
    for at, notes in [(17.4, [523.25, 659.25]), (22.85, [392.0, 523.25, 659.25])]:
        for i, note in enumerate(notes):
            tone(at + i * 0.085, note, 0.036, 0.30, 0.85, (i - 0.5) * 0.35)

    pcm = bytearray(total * 4)
    for i in range(total):
        fade = min(1.0, i / (RATE * 0.25), (total - i - 1) / (RATE * 1.1))
        lv = max(-1.0, min(1.0, left[i] * fade))
        rv = max(-1.0, min(1.0, right[i] * fade))
        struct.pack_into("<hh", pcm, i * 4, round(lv * 32767), round(rv * 32767))
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(pcm)


def contact_sheet(path, frame_dir, samples):
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1440, 1950
    sheet = Image.new("RGB", (width, height), "#F5F4F0")
    draw = ImageDraw.Draw(sheet)
    title_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 48)
    tiny = ImageFont.truetype("DejaVuSans.ttf", 19)
    label = ImageFont.truetype("DejaVuSans-Bold.ttf", 19)
    draw.text((67, 48), "OMAKO  /  VERTICAL REEL", font=label, fill="#AE2A18")
    draw.text((63, 78), 'The kickoff without a brief', font=title_font, fill="#1A1A18")
    draw.text((1000, 107), "1080 × 1920   /   28 SEC   /   30 FPS", font=tiny, fill="#5C5A54")
    draw.line((64, 159, 1376, 159), fill="#D4D1C8", width=2)
    thumb_w, thumb_h = 306, 544
    for i, sample in enumerate(samples):
        frame, beat = sample.split(":", 1)
        x, y = 65 + (i % 4) * 334, 187 + (i // 4) * 580
        with Image.open(frame_dir / f"frame-{i + 1:02}.png") as frame_image:
            sheet.paste(frame_image.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle((x - 1, y - 1, x + thumb_w, y + thumb_h),
                       outline="#D4D1C8", width=1)
        hundredths = round(int(frame) * 100 / 30)
        timestamp = f"00:{hundredths // 100:02}.{hundredths % 100:02}"
        draw.text((x, y + 551), timestamp, font=label, fill="#1A1A18")
        draw.text((x + 110, y + 551), beat, font=tiny, fill="#5C5A54")
    sheet.save(path, optimize=True)


if __name__ == "__main__":
    action, output, *args = sys.argv[1:]
    if action == "audio":
        soundtrack(Path(output))
    elif action == "contact":
        contact_sheet(Path(output), Path(args[0]), args[1:])
    else:
        raise SystemExit(f"Unknown action: {action}")
