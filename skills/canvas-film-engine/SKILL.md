---
name: canvas-film-engine
description: HTML 캔버스로 영상을 코드로 그리고 헤드리스 Chrome으로 프레임을 병렬 렌더해 mp4로 만드는 방법. 프레임 번호의 순수 함수로 그리는 엔진(모션블러·블룸·비네트·필름 그레인), 박자 격자 makeGrid, 의존성 없는 CDP 렌더러(render.mjs), 구간 렌더·메모리 관리·ffmpeg 인코딩. Use when making a video/motion graphic/식전영상/행사 영상/슬라이드쇼 영상 from code with HTML canvas or JS, rendering HTML to frames or mp4, 캔버스 영상 렌더, 프레임 렌더, headless chrome render.
license: MIT
---

# canvas-film-engine

긴 행사 영상(약 8분, 사진 200장 안팎, 장면 40여 개)을 HTML 캔버스 + 헤드리스 Chrome으로 끝까지 만들면서 굳어진 방법이다.
Remotion 같은 프레임워크 없이 **HTML 한 장 + JS 파일 몇 개 + 렌더 스크립트 하나**로 돌아간다.

## 핵심 원칙: 프레임 = f의 순수 함수
- 화면은 **프레임 번호 f 하나로만** 결정된다. `Date.now()`, `Math.random()`, 프레임 사이에 쌓이는 상태는 쓰지 않는다.
  - 난수는 `rnd(i)`(시드 고정), 그레인도 시드 고정 판 6장을 돌려 쓴다.
- 그래서 워커 여러 개가 아무 프레임이나 따로 그려도 결과가 같고, **바뀐 구간만 다시 렌더**해서 기존 프레임에 덮어쓸 수 있다.
- 시간은 초가 아니라 **박자 격자**로 적는다: `G.N(k)` = 박 k의 프레임. 곡이 바뀌거나 템포를 다시 재도 장면 코드는 그대로 둔다 (→ `beat-sync-motion` 스킬).

## 파일 구성
```
template/engine.js   엔진: makeGrid, 이징 E, seg/lerp, SHOTS, render(f), seek(t), 모션블러·블룸·비네트·그레인, preview()
template/index.html  데모 8초(120BPM): 반 박마다 낱말, 박마다 다른 방향에서 카드, 박마다 튀는 공, 정지 구간 없음
scripts/render.mjs   병렬 프레임 렌더러(Node 22+, 의존성 없음, Chrome DevTools 프로토콜 직접 사용)
```
새 작업은 `template/`를 작업 폴더로 복사해서 시작한다. 장면이 많아지면 장면 파일(`shot01.js` …)을 나누고, 빌드 스크립트로 `<script>` 태그를 이어 붙인 HTML을 만든다.

## 페이지 약속(render.mjs가 기대하는 것)
- `window.READY === true`: 폰트(`document.fonts.load`)와 이미지(`loadImages`) 로딩이 끝났다
- `TOTAL`: 전체 길이(초)
- `seek(t)`: t초 프레임을 그리고 Promise를 돌려준다(rAF 두 번 기다림)
- 미리보기: 브라우저에서 `index.html?preview` 로 열면 실시간 재생(`&t=12` 로 시작 위치 지정)

## 장면 쓰는 법
```js
SHOTS.push({ a: 시작프레임, b: 끝프레임, draw(c, f) { ... }, o: { samples: 3, bloom: .4, vig: .45, grain: .08 } });
```
- `samples`: 서브프레임 수(모션블러). 빠른 움직임만 3~5, 정적인 장면은 1(렌더 시간이 배로 는다).
- 진행률은 `seg(f, a, b)` 에 이징 `E.o3`·`E.spring` 등을 씌워 쓴다. 등장 시작·도착 프레임은 `G.N(k)` / `G.snap(f)` 로 박에 붙인다.
- 사진은 `NEED.push('id')` 후 `IMG.id` 로 쓴다(`assets/id.jpg`).

## 렌더
```sh
# 전체(작업기 3개)
node scripts/render.mjs page.html out/r1 30 3
# 구간만(초): 바뀐 장면만 다시 그려 기존 폴더에 덮어쓰기
T0=42 T1=95 node scripts/render.mjs page.html out/r1 30 3
# 미리 보기용으로 5프레임마다
node scripts/render.mjs page.html out/peek 30 3 5
```
환경변수: `T0 T1`(초), `W H`(기본 1920×1080), `CHROME`(경로, 없으면 OS 기본 위치 탐색), `QUALITY`(JPEG, 기본 93).

**실전에서 배운 것**
- 메모리: 1920×1080 + 블룸 + 사진 200장이면 **16GB RAM에서 작업기 4개 이상은 메모리 부족으로 죽었다. 3개는 완주.** 작업기 하나가 Chrome 하나다.
- 속도: 장면이 무거우면 3~5fps. 8분 영상(약 14,000프레임)은 1시간 남짓.
- 백그라운드로 긴 렌더를 돌리다 죽는 일이 잦았다. **10분 안에 끝나는 구간(약 2,000프레임)씩 나눠 포그라운드로** 돌리면 끊기지 않았다. 죽으면 같은 명령을 바로 다시 돌리지 말고, 원인(메모리)부터 보고한다.
- 바뀌지 않은 구간은 이전 판 폴더에서 프레임 파일을 복사해 쓴다(f의 순수 함수라 결과가 같다).
- 폴더 이름은 판마다 새로 만든다(`out/v18_r1`, `out/v19_r1`). 지우기보다 새 폴더가 안전하다.

## 인코딩(ffmpeg)
```sh
ffmpeg -y -framerate 30 -i out/r1/f%05d.jpg -i music.wav \
  -filter_complex "[1:a]adelay=2000:all=1,afade=t=out:st=478:d=2[a]" \
  -map 0:v -map "[a]" -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p \
  -c:a aac -b:a 256k -shortest -movflags +faststart out.mp4
```
- 영상 앞에 무음 도입이 있으면 `adelay`(ms)로 음악을 민다. 이때 **영상 시각 = 음원 시각 + delay** 를 문서에 적어 둔다.
- 프레임 번호가 0이 아닌 곳에서 시작하면 `-start_number`를 준다. 여러 폴더는 `concat` 필터로 잇는다.

## 검토
렌더 후에는 반드시 `motion-review-gates` 스킬로 접촉 시트를 보고 정지 구간을 잰다. "잘 나왔다"는 프레임을 보고 말한다.
