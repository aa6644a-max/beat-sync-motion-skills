# 음원의 박자 격자 측정: 박 k의 시각 = offset + k * 60/BPM (+ 필요하면 drift(k))
# 1) librosa로 박을 대략 찾고  2) 각 박 ±50ms 안에서 소리 에너지가 가장 가파르게 오르는 순간(어택)으로 다듬은 뒤
# 3) 직선으로 맞춘다. 마지막에 16박마다 남는 오차를 보여 준다(후반에 박이 밀리는지 = drift 확인용).
# 합성 시험(킥·스네어·하이햇)에서 어택 위치 오차는 약 -2.5ms, 표준편차 0.3ms였다. 영상 1프레임(33ms)보다 훨씬 작다.
# 사용: python beat_grid.py <음원> [--bpm 112] [--start 0] [--end 0] [--json grid.json]
#   --bpm         예상 BPM(절반·두 배로 잡히는 것을 막는다). 모르면 생략
#   --start/--end 이 구간의 박으로만 직선을 맞춘다(오차 표는 곡 전체). 인트로가 자유 박자이거나 후반이 밀릴 때
# 박 0 = librosa가 찾은 첫 박. 음악의 실제 첫 강박과 다를 수 있으니 마디 첫 박 위치는 귀로(click_track.py) 확인할 것.
import argparse, json, numpy as np, librosa

ap = argparse.ArgumentParser()
ap.add_argument('audio'); ap.add_argument('--bpm', type=float)
ap.add_argument('--start', type=float, default=0); ap.add_argument('--end', type=float, default=0)
ap.add_argument('--json')
a = ap.parse_args()

y, sr = librosa.load(a.audio, sr=22050, mono=True)
kw = dict(start_bpm=a.bpm, tightness=400) if a.bpm else {}
tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=256, units='time', **kw)
beats = np.asarray(beats)
if len(beats) < 8: raise SystemExit('박을 8개 이상 찾지 못했다. --bpm 힌트를 주거나 구간을 바꿔 볼 것')

# 어택 곡선: 짧은 창(128샘플)의 로그 RMS가 가장 가파르게 오르는 순간
HOP = 16
e = librosa.feature.rms(y=y, frame_length=128, hop_length=HOP, center=True)[0]
rise = np.diff(np.log(e + 1e-5)); t_r = (np.arange(len(rise)) + 0.5) * HOP / sr
def attack(t):
    m = (t_r > t - .05) & (t_r < t + .05)
    return float(t_r[m][np.argmax(rise[m])]) if m.any() else np.nan

def fit(t, k, sel):
    A = np.vstack([np.ones(sel.sum()), k[sel]]).T
    (o, p), *_ = np.linalg.lstsq(A, t[sel], rcond=None); return o, p

# 대략 격자 → 박 번호. 이웃 박 간격을 하나씩 반올림해 누적한다
# ((t-t0)/주기를 통째로 반올림하면 librosa 시각의 양자화(약 12ms) 오차가 쌓여 후반 번호가 어긋난다)
d = np.diff(beats); p0 = float(np.median(d))
k = np.concatenate([[0], np.cumsum(np.maximum(1, np.round(d / p0)))])
off, per = fit(beats, k, np.ones(len(k), bool))
kk = np.arange(int(k.max()) + 1)
# 어택으로 다듬기 → 구간 선택 → 크게 벗어난 것(오검출) 빼고 다시 맞추기
meas = np.array([attack(off + per * i) for i in kk])
win = np.isfinite(meas) & (meas >= a.start) & ((meas <= a.end) if a.end else True)
off, per = fit(meas, kk, win)
for _ in range(2):
    res = meas - (off + per * kk)
    win &= np.abs(res) < max(0.015, 3 * np.nanstd(res[win]))
    off, per = fit(meas, kk, win)
err = (meas - (off + per * kk)) * 1000
bpm = 60 / per

print(f'BPM {bpm:.3f}   offset(박0) {off:.4f}s   박 길이 {per:.5f}s   맞춘 박 {win.sum()}/{len(kk)}개 (librosa 템포 {float(np.atleast_1d(tempo)[0]):.2f})')
print(f'맞춘 구간 오차(ms): 중앙값 {np.nanmedian(err[win]):+.1f}, 최대 |{np.nanmax(np.abs(err[win])):.1f}|')
print('16박 단위 평균 오차(ms, 실측-격자) — 뒤로 갈수록 한쪽으로 커지면 drift(k) 보정 필요:')
for s in range(0, len(kk), 16):
    sg = err[s:s + 16]; sg = sg[np.isfinite(sg)]
    if len(sg): print(f'  박 {s:4d}~ ({off + per * s:7.2f}s): {sg.mean():+6.1f}' + ('' if win[s:s + 16].any() else '   (맞춤 구간 밖)'))
print('\nJS:', f'const G = makeGrid({{ bpm: {bpm:.4f}, offset: {off:.4f} }});')
if a.json:
    with open(a.json, 'w', encoding='utf-8') as fo:
        json.dump({'bpm': bpm, 'offset': off, 'period': per,
                   'attacks': [None if not np.isfinite(v) else float(v) for v in meas],
                   'err_ms': [None if not np.isfinite(v) else float(v) for v in err]}, fo, ensure_ascii=False, indent=1)
