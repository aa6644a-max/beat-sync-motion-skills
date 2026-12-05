# 영상용 음원 마스터링: (선택) 두 곡 구간 음량 맞추기 → 목표 LUFS → 트루피크 리미터
# 사용: python master.py <입력.wav> <출력.wav> [--lufs -14] [--split 210.5] [--limit -1.6]
#   --split : 이 초를 경계로 앞 구간 음량을 뒤 구간(integrated LUFS)에 맞춘다(곡 두 개를 이은 경우)
#   --limit : 리미터 상한(dBFS). 4배 오버샘플로 걸어 트루피크를 잡는다
# ffmpeg(ebur128, alimiter) 필요.
import argparse, re, subprocess, numpy as np, soundfile as sf, tempfile, os

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--lufs', type=float, default=-14); ap.add_argument('--split', type=float)
ap.add_argument('--limit', type=float, default=-1.6)
a = ap.parse_args()

def measure(path, ss=None, to=None):
    cmd = ['ffmpeg', '-nostats', '-hide_banner']
    if ss is not None: cmd += ['-ss', str(ss)]
    if to is not None: cmd += ['-to', str(to)]
    cmd += ['-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-']
    err = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    I = float(re.findall(r'^\s+I:\s+(-?[\d.]+) LUFS', err, re.M)[-1])
    pk = re.findall(r'^\s+Peak:\s+(-?[\d.inf]+) dBFS', err, re.M)
    return I, (pk[-1] if pk else '?')

x, sr = sf.read(a.src, dtype='float32', always_2d=True)
tmp = tempfile.mkdtemp(prefix='master-')
work = os.path.join(tmp, 'balanced.wav')
if a.split:
    I1, _ = measure(a.src, 0, a.split); I2, _ = measure(a.src, a.split)
    g = I2 - I1; x[:int(a.split * sr)] *= 10 ** (g / 20)
    print(f'앞 구간 {I1:.1f} / 뒤 구간 {I2:.1f} LUFS → 앞 구간 {g:+.2f} dB')
sf.write(work, x, sr, subtype='FLOAT')
I, _ = measure(work)
gain = a.lufs - I + 0.1
lim = 10 ** (a.limit / 20)
# 리미터가 깎는 양은 곡마다 달라서, 결과를 재고 이득을 고쳐 최대 4번 다시 건다(±0.3 LU 안이면 멈춤)
for it in range(4):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', work, '-af',
                    f'volume={gain:.2f}dB,aresample={sr * 4},alimiter=limit={lim:.4f}:attack=1:release=60:level=false,aresample={sr}',
                    '-c:a', 'pcm_s24le', a.dst], check=True)
    I3, pk = measure(a.dst)
    print(f'  {it + 1}회: 이득 {gain:+.2f} dB → {I3:.1f} LUFS, true peak {pk} dBFS')
    if abs(I3 - a.lufs) <= 0.3: break
    gain += a.lufs - I3
if gain - (a.lufs - I) > 6:
    print(f'주의: 리미터가 {gain - (a.lufs - I):.1f} dB 넘게 눌렀다. 펌핑·찌그러짐을 귀로 확인하거나 목표 LUFS를 낮출 것')
print(f'입력 {I:.1f} LUFS → 출력 {I3:.1f} LUFS ({a.dst})')
