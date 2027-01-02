import json
import struct
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def fix_kickoff(destination, source, timing):
    edit = json.loads(timing.read_text(encoding="utf-8"))["kickoffEdit"]
    with wave.open(str(source), "rb") as voice:
        params = voice.getparams()
        if params.nchannels != 1 or params.sampwidth != 2:
            raise ValueError("Expected the original mono 16-bit Kore WAV")
        audio = voice.readframes(params.nframes)

    def sample_offset(seconds):
        return 2 * round(seconds * params.framerate)

    donor_start, donor_end = map(sample_offset, edit["source"])
    start, end = map(sample_offset, edit["target"])
    pcm = ["-f", "s16le", "-ar", str(params.framerate), "-ac", "1"]
    size = end - start
    word = bytearray(subprocess.run(
        ["ffmpeg", "-v", "error", *pcm, "-i", "pipe:0", "-af", f"atempo={edit['tempo']},apad",
         "-t", str(size / (2 * params.framerate)), "-f", "s16le", "pipe:1"],
        input=audio[donor_start:donor_end], capture_output=True, check=True,
    ).stdout)
    if len(word) != size:
        raise ValueError("The pronunciation edit must preserve the narration length")
    fade = round(params.framerate / 240)
    for i in range(fade):
        for offset in (2 * i, size - 2 - 2 * i):
            original = struct.unpack_from("<h", audio, start + offset)[0]
            replacement = struct.unpack_from("<h", word, offset)[0]
            struct.pack_into("<h", word, offset, round((original * (fade - i) + replacement * i) / fade))

    with wave.open(str(destination), "wb") as voice:
        voice.setparams(params)
        voice.writeframes(audio[:start] + word + audio[end:])


def captions(destination, script, timing):
    data = json.loads(timing.read_text(encoding="utf-8"))
    cues = data["captions"]
    tempo = data["tempo"]

    def stamp(at):
        millis = round(at / tempo * 1000)
        seconds, millis = divmod(millis, 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"

    spoken = script.read_text(encoding="utf-8").split("```text\n", 1)[1].split("\n```", 1)[0]
    if spoken.split() != " ".join(text for _, _, text in cues).split():
        raise ValueError("Captions do not match the full narration in SCRIPT.md")
    previous = 0
    for start, end, text in cues:
        if not previous <= start < end <= data["rawDuration"]:
            raise ValueError(f"Invalid or overlapping caption timing at {start}")
        lines = text.splitlines()
        if not 1 <= len(lines) <= 2 or any(not 1 <= len(line) <= 42 for line in lines):
            raise ValueError(f"Caption must fit on at most two 42-character lines: {text!r}")
        previous = end

    destination.write_text("\n\n".join(
        f"{i}\n{stamp(start)} --> {stamp(end)}\n{text}"
        for i, (start, end, text) in enumerate(cues, 1)
    ) + "\n", encoding="utf-8")


def contact_sheet(destination, frames):
    width = 1620
    height = 145 + 326 * ((len(frames) + 2) // 3) + 24
    sheet = Image.new("RGB", (width, height), "#F5F4F0")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype("DejaVuSans-Bold.ttf", 43)
    label = ImageFont.truetype("DejaVuSans-Bold.ttf", 19)
    small = ImageFont.truetype("DejaVuSans.ttf", 17)
    draw.text((44, 29), "OMAKO / HORIZONTAL DOCUMENTATION", font=label, fill="#AE2A18")
    draw.text((42, 63), "Set up a contact and approval owner", font=title, fill="#1A1A18")
    draw.text((1260, 84), "1920 × 1080 / 30 FPS", font=small, fill="#5C5A54")
    draw.line((44, 124, 1576, 124), fill="#D4D1C8", width=2)
    for i, item in enumerate(frames):
        label_text, name = item.split(":", 1)
        x = 44 + (i % 3) * 516
        y = 143 + (i // 3) * 326
        with Image.open(name) as frame:
            thumb = frame.convert("RGB").resize((500, 281), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (x, y))
        draw.rectangle((x - 1, y - 1, x + 500, y + 281), outline="#D4D1C8", width=1)
        draw.text((x, y + 287), label_text, font=label, fill="#1A1A18")
    sheet.save(destination, optimize=True)


if __name__ == "__main__":
    action, destination, *args = sys.argv[1:]
    if action == "fix-kickoff":
        fix_kickoff(Path(destination), *map(Path, args))
    elif action == "captions":
        captions(Path(destination), *map(Path, args))
    elif action == "contact":
        contact_sheet(Path(destination), args)
    else:
        raise SystemExit(f"Unknown action: {action}")
