import math
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


TEMPO = 0.87
CAPTIONS = (
    (0.23, 2.23, "If your weekly client update starts"),
    (2.23, 5.18, "with a search through chat,\nemail, and files,"),
    (5.45, 7.39, "try starting with the project instead."),
    (7.97, 10.65, "Here is a fictional brand refresh\nin Omako."),
    (11.98, 15.74, "On the project overview, Rohan\nchecks the milestone summary."),
    (16.17, 17.77, "Brand direction is complete."),
    (18.21, 20.65, "Label concepts are still in progress."),
    (20.86, 24.58, "That tells him what moved forward\nand what still needs a closer look."),
    (25.85, 27.66, "Next, he checks approvals."),
    (27.87, 30.76, "There is no approval recorded\nfor label concepts."),
    (30.86, 33.56, "The version he shared for review\nis version two,"),
    (33.61, 36.28, "and Priya is the contact\nhe is waiting to hear from."),
    (37.65, 40.08, "In a separate note, he writes three lines."),
    (40.26, 42.23, "Done: brand direction."),
    (42.42, 45.99, "Waiting: your decision\non label concepts, version two."),
    (46.16, 49.46, "Next: I will confirm the handoff\nafter your approval."),
    (49.81, 53.24, "He can review that recap before\nsharing it in his usual channel."),
    (54.55, 57.30, "Try the same three lines on\nyour next project."),
    (57.33, 59.98, "Download the client kickoff checklist\nfrom the description,"),
    (59.98, 62.65, "so you know who can approve\nthe work from day one."),
)


def captions(destination, script):
    def stamp(at):
        millis = round(at / TEMPO * 1000)
        seconds, millis = divmod(millis, 1000)
        minutes, seconds = divmod(seconds, 60)
        return f"00:{minutes:02}:{seconds:02},{millis:03}"

    spoken = script.read_text(encoding="utf-8").split("```text\n", 1)[1].split("\n```", 1)[0]
    assert spoken.split() == " ".join(text for _, _, text in CAPTIONS).split()
    assert all(len(line) <= 42 for _, _, text in CAPTIONS for line in text.splitlines())
    destination.write_text("\n\n".join(
        f"{i}\n{stamp(start)} --> {stamp(end)}\n{text}"
        for i, (start, end, text) in enumerate(CAPTIONS, 1)
    ) + "\n", encoding="utf-8")


def soundtrack(destination, seconds):
    rate = 48000
    samples = np.arange(round(seconds * rate), dtype=np.float64) / rate
    mix = np.zeros((len(samples), 2))
    chords = (
        (130.81, 196.0, 261.63, 329.63),
        (110.0, 164.81, 261.63, 329.63),
        (87.31, 174.61, 220.0, 329.63),
        (98.0, 146.83, 196.0, 293.66),
    )
    for i, begin in enumerate(np.arange(-4.0, seconds, 8.0)):
        start = max(0, round(begin * rate))
        stop = min(len(samples), round((begin + 12) * rate))
        t = samples[start:stop] - begin
        env = np.sin(np.pi * t / 12) ** 2
        for j, frequency in enumerate(chords[i % len(chords)]):
            signal = (np.sin(math.tau * frequency * t)
                      + 0.12 * np.sin(math.tau * 2 * frequency * t)) * env
            pan = (-0.42, 0.30, -0.23, 0.38)[j]
            amp = (0.019, 0.012, 0.009, 0.006)[j]
            mix[start:stop, 0] += signal * amp * math.sqrt((1 - pan) / 2)
            mix[start:stop, 1] += signal * amp * math.sqrt((1 + pan) / 2)
    mix *= (np.minimum(1, samples / 1.8) * np.minimum(1, (seconds - samples) / 2.6))[:, None]
    with wave.open(str(destination), "wb") as output:
        output.setparams((2, 2, rate, len(samples), "NONE", "not compressed"))
        output.writeframes(np.round(mix * 32767).astype("<i2").tobytes())


def contact_sheet(destination, frames):
    width, height = 1620, 1470
    sheet = Image.new("RGB", (width, height), "#F5F4F0")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype("DejaVuSans-Bold.ttf", 43)
    label = ImageFont.truetype("DejaVuSans-Bold.ttf", 19)
    small = ImageFont.truetype("DejaVuSans.ttf", 17)
    draw.text((44, 29), "OMAKO / HORIZONTAL DEMO", font=label, fill="#AE2A18")
    draw.text((42, 63), "Status updates without the Sunday scramble", font=title, fill="#1A1A18")
    draw.text((1260, 84), "1920 × 1080 / 30 FPS", font=small, fill="#5C5A54")
    draw.line((44, 124, 1576, 124), fill="#D4D1C8", width=2)
    for i, item in enumerate(frames):
        label_text, name = item.split(":", 1)
        x = 44 + (i % 3) * 516
        y = 143 + (i // 3) * 326
        with Image.open(name) as frame:
            sheet.paste(frame.convert("RGB").resize((500, 281), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle((x - 1, y - 1, x + 500, y + 281), outline="#D4D1C8", width=1)
        draw.text((x, y + 287), label_text, font=label, fill="#1A1A18")
    sheet.save(destination, optimize=True)


if __name__ == "__main__":
    action, destination, *args = sys.argv[1:]
    if action == "audio":
        soundtrack(Path(destination), float(args[0]))
    elif action == "captions":
        captions(Path(destination), Path(args[0]))
    elif action == "contact":
        contact_sheet(Path(destination), args)
    else:
        raise SystemExit(f"Unknown action: {action}")
