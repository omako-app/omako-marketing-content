import math
import struct
import sys
import wave
from array import array
from pathlib import Path


RATE = 48000
LENGTH = 24
TAU = 2 * math.pi


def soundtrack(path):
    left, right = (array("f", [0]) * (RATE * LENGTH) for _ in range(2))

    def tone(start, frequency, gain, decay, duration, pan=0, overtone=0.12, glide=0):
        offset = round(start * RATE)
        l_gain = gain * math.sqrt((1 - pan) / 2)
        r_gain = gain * math.sqrt((1 + pan) / 2)
        for i in range(min(round(duration * RATE), len(left) - offset)):
            t = i / RATE
            phase = TAU * (frequency * t + glide * t * t / (2 * duration))
            env = min(1, t / 0.012) * math.exp(-t / decay)
            env *= min(1, (duration - t) / 0.05)
            sample = (math.sin(phase) + overtone * math.sin(2 * phase)) * env
            left[offset + i] += l_gain * sample
            right[offset + i] += r_gain * sample

    chords = [
        (65.41, [261.63, 311.13, 392.00, 466.16]),
        (51.91, [261.63, 311.13, 392.00, 523.25]),
        (77.78, [233.08, 311.13, 349.23, 466.16]),
        (58.27, [233.08, 293.66, 349.23, 523.25]),
    ]
    for bar in range(10):
        at = bar * 2.4
        root, notes = chords[bar % 4 if bar < 8 else (3 if bar == 8 else 0)]
        for beat in range(4):
            t = at + beat * 0.6
            tone(t, 78, 0.12 if beat == 0 else 0.067, 0.077, 0.25, glide=-36)
            if beat % 2 == 0:
                tone(t + 0.04, root, 0.088, 0.34, 1.1)
            tone(t + 0.29, notes[beat], 0.044 if beat == 1 else 0.035,
                 0.21, 0.68, (-1 if beat % 2 else 1) * 0.41)
        for i, note in enumerate(notes[:3]):
            tone(at + 0.065 + i * 0.017, note / 2, 0.026, 0.7, 2, (i - 1) * 0.45)

    for at, frequency, pan in [(0.53, 515, .42), (2.2, 475, .42), (4, 315, -.2),
                               (4.48, 284, -.25), (5.1, 312, .28), (5.8, 253, -.33),
                               (8.5, 392, 0), (10.02, 523.25, .18), (10.28, 330, 0),
                               (13.5, 392, 0), (16.6, 523.25, -.25)]:
        tone(at, frequency, 0.068, 0.115, 0.36, pan, glide=-frequency * 0.22)
    for at, notes in [(9.76, [523.25, 659.25]), (16.67, [659.25, 783.99]),
                      (19.5, [392, 523.25, 659.25])]:
        for i, note in enumerate(notes):
            tone(at + i * 0.085, note, 0.061, 0.29, 0.86, (i - 0.5) * 0.4)

    pcm = bytearray(len(left) * 4)
    for i, (l_value, r_value) in enumerate(zip(left, right)):
        fade = min(1, i / (RATE * .12), (len(left) - i - 1) / (RATE * .8))
        struct.pack_into("<hh", pcm, i * 4, round(l_value * fade * 32767),
                         round(r_value * fade * 32767))
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(pcm)


def contact_sheet(path, frame_dir, samples):
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1440, 1950
    sheet = Image.new("RGB", (width, height), "#F5F4F0")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype("DejaVuSans-Bold.ttf", 50)
    tiny = ImageFont.truetype("DejaVuSans.ttf", 19)
    label = ImageFont.truetype("DejaVuSans-Bold.ttf", 19)
    draw.text((67, 48), "OMAKO  /  VERTICAL REEL", font=label, fill="#AE2A18")
    draw.text((63, 78), "The gentle reminder", font=title, fill="#1A1A18")
    draw.text((1014, 107), "1080 × 1920   /   24 SEC   /   30 FPS", font=tiny, fill="#5C5A54")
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
