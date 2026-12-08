import os, wave
import numpy as np
from scipy import signal

out_dir = r"c:\Users\halit\OneDrive\Desktop\Demo\godot_project\assets\audio"
os.makedirs(out_dir, exist_ok=True)
sr = 22050
rng = np.random.default_rng(1972)

def save_wav(name, data, rate=sr):
    data = np.asarray(data, dtype=np.float64)
    pk = max(1e-6, float(np.max(np.abs(data))))
    data = np.clip(data / max(pk, 1.0) * 0.88, -1.0, 1.0)
    pcm = (data * 32767.0).astype(np.int16)
    with wave.open(os.path.join(out_dir, name), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())

# 1. Seamless 8s Rusty Lake Dark Ambient Drone + Distant Rain
dur = 8.0
t = np.linspace(0, dur, int(sr * dur), endpoint=False)
drone = (0.35*np.sin(2*np.pi*73.42*t) + 0.22*np.sin(2*np.pi*110.0*t) + 0.14*np.sin(2*np.pi*174.61*t))
b, a = signal.butter(3, 420.0/(sr*0.5), "low")
drone = signal.lfilter(b, a, drone) * 0.35
rain = rng.standard_normal(len(t))
b2, a2 = signal.butter(2, [200/(sr*0.5), 2200/(sr*0.5)], "band")
rain = signal.lfilter(b2, a2, rain) * 0.045
amb = drone + rain
# Crossfade ends for seamless looping
xf = int(sr * 0.4)
fade = np.linspace(0, 1, xf)
amb[:xf] = amb[:xf] * fade + amb[-xf:] * (1 - fade)
save_wav("ambient_room.wav", amb[:-xf])

# 2. Item pickup metallic chime
t = np.linspace(0, 0.28, int(sr*0.28), endpoint=False)
save_wav("key_pickup.wav", (np.sin(2*np.pi*1480*t)*0.5 + np.sin(2*np.pi*2210*t)*0.35) * np.exp(-t*14))

# 3. Light switch crisp mechanical click
t = np.linspace(0, 0.08, int(sr*0.08), endpoint=False)
save_wav("switch_click.wav", (rng.standard_normal(len(t))*0.6 + np.sin(2*np.pi*980*t)*0.5) * np.exp(-t*70))

# 4. Drawer / cabinet wood slide open
t = np.linspace(0, 0.42, int(sr*0.42), endpoint=False)
n = rng.standard_normal(len(t))
b, a = signal.butter(2, [140/(sr*0.5), 850/(sr*0.5)], "band")
save_wav("drawer_open.wav", signal.lfilter(b, a, n) * np.sin(np.pi*t/0.42) * 1.4)

# 5. Typewriter key strike
t = np.linspace(0, 0.09, int(sr*0.09), endpoint=False)
save_wav("typewriter_key.wav", (rng.standard_normal(len(t))*0.7*np.exp(-t*95) + np.sin(2*np.pi*1850*t)*0.4*np.exp(-t*55)))

# 6. Safe dial tick
t = np.linspace(0, 0.06, int(sr*0.06), endpoint=False)
save_wav("safe_click.wav", (np.sin(2*np.pi*1320*t)*0.6 + np.sin(2*np.pi*2640*t)*0.3) * np.exp(-t*80))

# 7. Rotary phone dial whirr-click
t = np.linspace(0, 0.22, int(sr*0.22), endpoint=False)
pulses = np.sin(2*np.pi*28*t)**6
save_wav("phone_dial.wav", (rng.standard_normal(len(t))*0.4 + np.sin(2*np.pi*900*t)*0.4) * pulses * np.exp(-t*5))

# 8. Match strike hiss
t = np.linspace(0, 0.45, int(sr*0.45), endpoint=False)
n = rng.standard_normal(len(t))
b, a = signal.butter(2, 1800/(sr*0.5), "high")
save_wav("match_strike.wav", signal.lfilter(b, a, n) * np.exp(-t*6) * (1 - np.exp(-t*45)))

# 9. Grandfather clock resonant chime
t = np.linspace(0, 1.8, int(sr*1.8), endpoint=False)
chime = (0.5*np.sin(2*np.pi*220*t)*np.exp(-t*1.6) + 0.35*np.sin(2*np.pi*440*t)*np.exp(-t*2.4) + 0.2*np.sin(2*np.pi*659.25*t)*np.exp(-t*3.2))
save_wav("clock_chime.wav", chime)

# 10. Heavy door / safe unlock clunk
t = np.linspace(0, 0.55, int(sr*0.55), endpoint=False)
clunk = (np.sin(2*np.pi*165*t)*np.exp(-t*12) + 0.5*np.sin(2*np.pi*520*t)*np.exp(-t*28) + 0.35*rng.standard_normal(len(t))*np.exp(-t*40))
save_wav("door_unlock.wav", clunk)

# 11. Puzzle solved Rusty Lake mystery chord
t = np.linspace(0, 1.4, int(sr*1.4), endpoint=False)
chord = (np.sin(2*np.pi*293.66*t) + 0.8*np.sin(2*np.pi*349.23*t) + 0.7*np.sin(2*np.pi*440.0*t) + 0.5*np.sin(2*np.pi*587.33*t)) * np.exp(-t*2.1) * (1 - np.exp(-t*30))
save_wav("puzzle_solved.wav", chord)

# 12. Corrupted Soul / Mr. Crow eerie horror stinger
t = np.linspace(0, 1.5, int(sr*1.5), endpoint=False)
sting = (np.sin(2*np.pi*(92 + 12*np.sin(6*t))*t)*0.55 + np.sin(2*np.pi*277.18*t)*0.35 + rng.standard_normal(len(t))*0.18*np.exp(-t*3)) * np.exp(-t*1.8)
save_wav("corrupted_stinger.wav", sting)

print("AUDIO_PACK_READY:", len(os.listdir(out_dir)), "files")
