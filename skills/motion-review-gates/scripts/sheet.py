# 프레임 폴더 → 검토용 접촉 시트(4열 격자, 프레임 번호 표기)
# 사용: python sheet.py <프레임폴더> <출력접두어> [--per 24] [--every 1]
#   --every N : N장마다 한 장만 뽑는다(예: 30fps에서 30 → 1초 간격)
# 출력: <출력접두어>_1.jpg, _2.jpg ... (출력 폴더는 미리 만들어 둘 것)
import argparse, cv2, glob, numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out')
ap.add_argument('--per', type=int, default=24); ap.add_argument('--every', type=int, default=1)
a = ap.parse_args()
fs = sorted(glob.glob(a.src + '/*.jpg') + glob.glob(a.src + '/*.png'))[::a.every]
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), 1)   # 한글 경로 대응
W, H, cols = 640, 360, 4
for n in range(0, len(fs), a.per):
    part = fs[n:n + a.per]; rows = (len(part) + cols - 1) // cols
    sh = np.zeros((rows * H, cols * W, 3), np.uint8)
    for i, p in enumerate(part):
        im = cv2.resize(rd(p), (W, H), interpolation=cv2.INTER_AREA)
        name = p.replace('\\', '/').rsplit('/', 1)[-1].rsplit('.', 1)[0]
        cv2.putText(im, name, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 0, 200), 2)
        r, c = divmod(i, cols); sh[r * H:(r + 1) * H, c * W:(c + 1) * W] = im
    cv2.imencode('.jpg', sh, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tofile('%s_%d.jpg' % (a.out, n // a.per + 1))
print(len(fs), 'frames')
