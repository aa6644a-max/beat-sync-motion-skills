# 메트로놈 확인용 소리 만들기: 박 격자에 클릭(마디 첫 박은 높은 음)을 찍고, 원하면 음악과 섞는다.
# 영상에 붙여 들어 보면 "사건이 박에 떨어지는지"를 귀로 확인할 수 있다.
# 사용: python click_track.py --bpm 120 --offset 0.5 --dur 60 --out click.wav
#         [--beats-per-bar 4] [--delay 0] [--mix music.wav] [--music-db -8] [--sr 48000]
#   --delay : 음악이 영상보다 늦게 시작하면 그 초만큼(영상 시각 = 음원 시각 + delay)
#   --mix   : 음악 파일과 섞은 확인용 wav를 만든다(음악은 --delay만큼 밀어서)
# 영상에 붙이기: ffmpeg -i video.mp4 -i click.wav -map 0:v -map 1:a -c:v copy -c:a aac -shortest check.mp4
import argparse, numpy as np, soundfile as sf

ap = argparse.ArgumentParser()
ap.add_argument('--bpm', type=float, required=True); ap.add_argument('--offset', type=float, required=True)
ap.add_argument('--dur', type=float, required=True); ap.add_argument('--out', required=True)
ap.add_argument('--beats-per-bar', type=int, default=4); ap.add_argument('--delay', type=float, default=0)
ap.add_argument('--mix'); ap.add_argument('--music-db', type=float, default=-8); ap.add_argument('--sr', type=int, default=48000)
a = ap.parse_args()

sr, n = a.sr, int(a.dur * a.sr)
out = np.zeros(n, np.float32)
def click(freq, amp, ms=35):
    t = np.arange(int(sr * ms / 1000)) / sr
    return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 90) * amp).astype(np.float32)
hi, lo = click(1760, .9), click(1175, .6)
per, k = 60 / a.bpm, 0
while True:
    t = a.delay + a.offset + k * per
    if t >= a.dur: break
    if t >= 0:
        c = hi if k % a.beats_per_bar == 0 else lo
        i = int(round(t * sr)); m = min(len(c), n - i); out[i:i + m] += c[:m]
    k += 1
if a.mix:
    x, msr = sf.read(a.mix, dtype='float32', always_2d=True)
    x = x.mean(1)
    if msr != sr:
        import librosa; x = librosa.resample(x, orig_sr=msr, target_sr=sr)
    d = int(round(a.delay * sr)); seg = np.zeros(n, np.float32)
    src = x[max(0, -d):]; dst = max(0, d); m = max(0, min(len(src), n - dst)); seg[dst:dst + m] = src[:m]
    out = out + seg * 10 ** (a.music_db / 20)
peak = np.abs(out).max()
if peak > .98: out *= .98 / peak
sf.write(a.out, out, sr, subtype='PCM_16')
print(f'{a.out}: {k} beats, {a.dur:.1f}s, bpm {a.bpm}, offset {a.offset}, delay {a.delay}')
