"""
Generates:
  1. renders/trailer/trailer_audio.wav — 15-second haunting Rusty Lake soundtrack:
       - Subtle dark room ambient drone (D1/A1)
       - Mechanical Grandfather Clock tick-tock (every 0.5s)
       - Eerie melancholic solo minor piano notes (D minor — classic Rusty Lake mood!)
       - Dramatic bass swell & eerie high dissonance on Corrupted Soul reveal (10.5s)
       - Final resonant low bell chord on title card (12.2s)
  2. renders/trailer/title_card.png — 1920x1080 iconic Cube Escape: Paradox 3D title card.
"""

import math
import os
import struct
import wave
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.abspath("renders/trailer")
os.makedirs(OUT_DIR, exist_ok=True)


def generate_trailer_audio(out_wav, duration=15.0, sr=44100):
    n = int(duration * sr)
    buf = [0.0] * n

    # 1. Dark atmospheric room drone (D1 = 36.71 Hz, A1 = 55.0 Hz, subtle beating)
    for i in range(n):
        t = i / sr
        env = min(1.0, t / 1.5) * min(1.0, max(0.0, (duration - t) / 1.8))
        drone = (
            0.14 * math.sin(math.tau * 36.71 * t)
            + 0.10 * math.sin(math.tau * 55.00 * t + 0.4)
            + 0.06 * math.sin(math.tau * 73.42 * t + math.sin(t * 0.7) * 0.5)
            + 0.03 * math.sin(math.tau * 110.3 * t)
        )
        buf[i] += drone * env

    # 2. Grandfather Clock rhythmic tick-tock (0.5s intervals from 0.5s to 12.0s)
    tick_t = 0.5
    is_tick = True
    while tick_t < 12.2:
        start_i = int(tick_t * sr)
        freq = 1380.0 if is_tick else 1020.0
        for k in range(int(0.06 * sr)):
            idx = start_i + k
            if idx >= n:
                break
            lt = k / sr
            amp = 0.24 * math.exp(-lt * 65.0)
            buf[idx] += amp * (math.sin(math.tau * freq * lt) + 0.5 * math.sin(math.tau * freq * 2.13 * lt))
        tick_t += 0.5
        is_tick = not is_tick

    # 3. Haunting Rusty Lake solo minor piano arpeggio (D minor: D4, F4, A4, Bb4, A4, G4, E4, D4, C#4, D3)
    notes = [
        (0.8,  293.66, 2.2, 0.22),  # D4
        (2.0,  349.23, 2.0, 0.20),  # F4
        (3.2,  440.00, 2.2, 0.22),  # A4
        (4.5,  466.16, 2.4, 0.23),  # Bb4 (eerie tension)
        (5.9,  440.00, 2.0, 0.20),  # A4
        (7.2,  392.00, 2.2, 0.22),  # G4
        (8.4,  329.63, 2.0, 0.20),  # E4
        (9.6,  277.18, 2.5, 0.24),  # C#4 (harmonic minor dread!)
        (10.6, 146.83, 3.8, 0.34),  # Deep D3 (Corrupted Soul reveal)
        (10.6, 155.56, 3.5, 0.14),  # Eb3 dissonant semitone shudder!
        (12.2, 73.42,  2.8, 0.36),  # Final resonant D2 bell chord on Title Card
        (12.2, 220.00, 2.8, 0.18),  # A3
        (12.2, 293.66, 2.8, 0.16),  # D4
    ]
    for t0, freq, dur, gain in notes:
        si = int(t0 * sr)
        length = int(dur * sr)
        for k in range(length):
            idx = si + k
            if idx >= n:
                break
            lt = k / sr
            att = min(1.0, lt / 0.015)
            dec = math.exp(-lt * (2.6 / dur))
            # Piano-like harmonic overtones
            sig = (
                math.sin(math.tau * freq * lt)
                + 0.38 * math.sin(math.tau * freq * 2.0 * lt) * math.exp(-lt * 2.0)
                + 0.15 * math.sin(math.tau * freq * 3.0 * lt) * math.exp(-lt * 4.0)
            )
            buf[idx] += gain * att * dec * sig

    # 4. Suspense sub-riser leading into 10.6s reveal
    for i in range(int(8.5 * sr), int(10.6 * sr)):
        t = (i / sr - 8.5) / 2.1
        f = 55.0 + 165.0 * (t ** 2)
        buf[i] += 0.22 * (t ** 2.2) * math.sin(math.tau * f * (i / sr))

    # Soft limiter & write 16-bit PCM WAV
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for sample in buf:
            clamped = max(-0.95, min(0.95, math.tanh(sample * 1.1)))
            frames += struct.pack("<h", int(clamped * 32767))
        wf.writeframes(frames)
    print(f"[AUDIO] Generated haunting Rusty Lake soundtrack: {out_wav}")


def generate_title_card(out_png):
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), (8, 10, 9))
    draw = ImageDraw.Draw(img)

    # Subtle dark emerald-slate radial vignette
    cx, cy = w // 2, h // 2
    for r in range(720, 0, -8):
        t = 1.0 - r / 720.0
        col = (int(8 + 14 * t), int(10 + 20 * t), int(9 + 16 * t))
        draw.ellipse((cx - r * 1.4, cy - r, cx + r * 1.4, cy + r), fill=col)

    def font(sz):
        for fp in (r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\arial.ttf"):
            if os.path.exists(fp):
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    t1 = "C U B E   E S C A P E"
    f1 = font(56)
    b1 = draw.textbbox((0, 0), t1, font=f1)
    draw.text((cx - (b1[2] - b1[0]) / 2, cy - 165), t1, fill=(198, 192, 174), font=f1)

    t2 = "P A R A D O X"
    f2 = font(142)
    b2 = draw.textbbox((0, 0), t2, font=f2)
    draw.text((cx - (b2[2] - b2[0]) / 2, cy - 82), t2, fill=(238, 232, 214), font=f2)

    draw.line((cx - 260, cy + 108, cx + 260, cy + 108), fill=(138, 114, 68), width=3)

    t3 = "3D REIMAGINED  •  ANDROID S24 FE"
    f3 = font(34)
    b3 = draw.textbbox((0, 0), t3, font=f3)
    draw.text((cx - (b3[2] - b3[0]) / 2, cy + 138), t3, fill=(154, 172, 160), font=f3)

    img.save(out_png, "PNG")
    print(f"[TITLE] Generated title card: {out_png}")


if __name__ == "__main__":
    generate_trailer_audio(os.path.join(OUT_DIR, "trailer_audio.wav"))
    generate_title_card(os.path.join(OUT_DIR, "title_card.png"))
