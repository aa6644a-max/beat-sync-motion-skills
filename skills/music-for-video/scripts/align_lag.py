# 두 음원의 시차 측정(예: 원곡 vs MR/반주, 원곡 vs 내가 편집한 판).
# 앞부분과 뒷부분에서 따로 재서 드리프트(속도 차이)가 있는지도 본다.
# 사용: python align_lag.py <기준.wav> <비교.wav> [--sr 48000] [--win 30]
# 결과 lag > 0 : 비교 파일이 기준보다 lag 샘플 늦다 → 비교 파일 앞을 lag만큼 잘라내면 맞는다.
import argparse, numpy as np, soundfile as sf

ap = argparse.ArgumentParser()
ap.add_argument('ref'); ap.add_argument('cmp')
ap.add_argument('--sr', type=int, default=48000); ap.add_argument('--win', type=float, default=30)
a = ap.parse_args()

def load(p):
    x, sr = sf.read(p, dtype='float32', always_2d=True); x = x.mean(1)
    if sr != a.sr:
        import librosa; x = librosa.resample(x, orig_sr=sr, target_sr=a.sr)
    return x
r, c = load(a.ref), load(a.cmp)

def lag_at(t0):
    n = int(a.win * a.sr); i = int(t0 * a.sr)
    x, y = r[i:i + n], c[i:i + n]
    if len(x) < n // 2 or len(y) < n // 2: return None
    m = 1 << int(np.ceil(np.log2(len(x) + len(y))))
    cc = np.fft.irfft(np.fft.rfft(y, m) * np.conj(np.fft.rfft(x, m)), m)
    cc = np.concatenate([cc[-len(x) + 1:], cc[:len(y)]])
    k = int(np.argmax(cc)) - (len(x) - 1)
    corr = cc.max() / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9)
    return k, float(corr), float(cc.min() / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))

dur = min(len(r), len(c)) / a.sr
for t0 in (min(10, dur / 4), max(0, dur - a.win - 10)):
    v = lag_at(t0)
    if v is None: continue
    k, corr, neg = v
    print(f'{t0:7.1f}s 부근: lag {k:+d} 샘플 ({k / a.sr * 1000:+.2f} ms), 상관 {corr:.3f}' + ('  (음의 상관이 더 큼 → 극성 반전 의심)' if -neg > corr else ''))
print('앞뒤 lag가 같으면 드리프트 없음. 다르면 길이 비율로 속도 차이를 보정해야 한다.')
