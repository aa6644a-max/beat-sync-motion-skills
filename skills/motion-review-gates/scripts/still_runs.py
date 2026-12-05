# 정지 구간 찾기: 화면이 '멈춰 보이는' 구간을 프레임 차이로 측정한다.
# 규칙(기본값): 연속 프레임 평균 밝기 차(0~255)의 0.5초 이동 중앙값이 0.5 미만인 상태가 1초 이상 이어지면 정지 구간.
#   - 필름 그레인처럼 매 프레임 바뀌는 잡음은 축소(320x180)·중앙값으로 대부분 걸러진다.
#   - 그레인이 강하면 --thr를 올린다. 먼저 일부러 멈춘 구간이 있는 시험 영상으로 문턱값을 맞출 것.
# 사용: python still_runs.py <프레임폴더 | 영상.mp4> [--fps 30] [--thr 0.5] [--win 0.5] [--min 1.0] [--csv out.csv]
#   프레임 폴더는 f00000.jpg 처럼 번호순 정렬되는 이름이어야 한다(step 1로 렌더한 것).
import sys, glob, argparse, numpy as np, cv2

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('--fps', type=float, default=30)
ap.add_argument('--thr', type=float, default=0.5); ap.add_argument('--win', type=float, default=0.5)
ap.add_argument('--min', type=float, default=1.0); ap.add_argument('--csv')
a = ap.parse_args()

def frames():
    if a.src.lower().endswith(('.mp4', '.mov', '.webm', '.mkv')):
        cap = cv2.VideoCapture(a.src)
        while True:
            ok, im = cap.read()
            if not ok: return
            yield im
    else:
        for p in sorted(glob.glob(a.src + '/*.jpg') + glob.glob(a.src + '/*.png')):
            yield cv2.imdecode(np.fromfile(p, np.uint8), 1)

prev, d = None, []
for im in frames():
    g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (320, 180), interpolation=cv2.INTER_AREA).astype(np.float32)
    if prev is not None: d.append(float(np.abs(g - prev).mean()))
    prev = g
d = np.array(d)
if len(d) == 0: sys.exit('프레임이 2장 미만')
w = max(1, int(round(a.win * a.fps)))
med = np.array([np.median(d[max(0, i - w // 2): i + w // 2 + 1]) for i in range(len(d))])
still = med < a.thr
runs, i = [], 0
while i < len(still):
    if still[i]:
        j = i
        while j < len(still) and still[j]: j += 1
        if (j - i) / a.fps >= a.min: runs.append((i, j))
        i = j
    else: i += 1

ts = lambda f: f'{int(f / a.fps // 60)}:{f / a.fps % 60:05.2f}'
tot = sum(j - i for i, j in runs) / a.fps
print(f'frames {len(d) + 1}, still runs {len(runs)}, total {tot:.1f}s (thr {a.thr}, win {a.win}s, min {a.min}s)')
for i, j in runs:
    print(f'  {ts(i)} ~ {ts(j)}  ({(j - i) / a.fps:.1f}s)  frames {i}-{j}  median diff {med[i:j].mean():.2f}')
if a.csv:
    with open(a.csv, 'w', encoding='utf-8-sig') as fo:
        fo.write('start_frame,end_frame,start,end,seconds\n')
        for i, j in runs: fo.write(f'{i},{j},{ts(i)},{ts(j)},{(j - i) / a.fps:.2f}\n')
