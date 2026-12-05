# beat-sync-motion-skills

노래 박자에 맞춘 모션 영상을 **코드(HTML 캔버스)로 만들고, 렌더하고, 스스로 검토**하기 위한 Claude Code 스킬 4개입니다.
약 8분짜리 행사 식전영상(사진 200여 장, 노래 두 곡)을 여러 차례 수정하며 실제로 쓴 도구와, 클라이언트 피드백에서 정리한 연출 원칙을 일반화했습니다.

| 스킬 | 하는 일 | 들어 있는 도구 |
|---|---|---|
| [`canvas-film-engine`](skills/canvas-film-engine/SKILL.md) | 프레임 번호의 순수 함수로 그리는 캔버스 엔진, 헤드리스 Chrome 병렬 렌더, ffmpeg 인코딩 | `template/engine.js`, `template/index.html`(데모), `scripts/render.mjs` |
| [`beat-sync-motion`](skills/beat-sync-motion/SKILL.md) | 음원의 BPM·첫 박·후반 밀림을 재고, 등장·전환을 박/반 박에 놓고, 메트로놈으로 확인 | `scripts/beat_grid.py`, `scripts/click_track.py` |
| [`motion-review-gates`](skills/motion-review-gates/SKILL.md) | 접촉 시트, 정지 구간 측정, 연출 체크리스트 | `scripts/sheet.py`, `scripts/still_runs.py` |
| [`music-for-video`](skills/music-for-video/SKILL.md) | 곡을 자르지 않고 영상을 맞추는 원칙, 원곡↔MR 정렬, 두 곡 음량 균형·LUFS 마스터링 | `scripts/align_lag.py`, `scripts/master.py` |

## 설치

Claude Code의 스킬 폴더에 복사하면 됩니다.

```sh
git clone https://github.com/aa6644a-max/beat-sync-motion-skills.git
# macOS / Linux / Git Bash
cp -r beat-sync-motion-skills/skills/* ~/.claude/skills/
```
```powershell
# Windows PowerShell
Copy-Item -Recurse beat-sync-motion-skills\skills\* $env:USERPROFILE\.claude\skills\
```
프로젝트에만 쓰려면 `<프로젝트>/.claude/skills/`에 복사합니다. 복사 후 Claude Code를 다시 열면 "박자에 맞춰 영상 만들어줘", "정지 구간 찾아줘" 같은 요청에 스킬이 불립니다.

## 필요한 것
- Node.js 22 이상(렌더러가 전역 `fetch`, `WebSocket`을 씀)
- Google Chrome 또는 Chromium(경로가 다르면 `CHROME` 환경변수)
- ffmpeg 6 이상
- Python 3.10 이상 + `pip install -r requirements.txt`

## 5분 맛보기
```sh
cd skills/canvas-film-engine
node scripts/render.mjs template/index.html out/demo 30 2           # 8초 데모 → 240프레임
python ../motion-review-gates/scripts/still_runs.py out/demo          # 정지 구간 0개여야 정상
mkdir -p out/review && python ../motion-review-gates/scripts/sheet.py out/demo out/review/demo --every 15
python ../beat-sync-motion/scripts/click_track.py --bpm 120 --offset 0.5 --dur 8 --out out/click.wav
ffmpeg -y -framerate 30 -i out/demo/f%05d.jpg -i out/click.wav -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest out/demo.mp4
```
`out/demo.mp4`를 재생하면 낱말·카드가 클릭(박)에 맞춰 들어오는 것을 확인할 수 있습니다. 브라우저에서 `template/index.html?preview`를 열면 실시간 미리보기가 됩니다.

## 검증한 것
| 도구 | 시험 | 결과 |
|---|---|---|
| `render.mjs` | 데모 8초, 작업기 2개 (Windows, Node 24, Chrome) | 240프레임, 약 25~43초 |
| `still_runs.py` | 정상 렌더 / 4~6초를 일부러 멈춘 렌더 | 0구간 / 4.00~5.97초 1구간 |
| `beat_grid.py` | 정답을 아는 합성 드럼(111.98BPM, 후반 +60ms 밀림) | BPM 111.980, 첫 박 −2.5ms, 밀림 +10→+60ms 검출 |
| `align_lag.py` | 1396샘플 늦춘 사본 | 앞·뒤 모두 +1396샘플 |
| `master.py` | 앞 구간 −6dB 낮춘 두 구간 신호 | 균형 +6.00dB 보정, 반복으로 목표 근처 수렴 |

검증하지 않은 것: 실제 상용 곡(보컬·자유 박자 인트로)에서의 `beat_grid.py` 정확도는 곡마다 다르므로 반드시 클릭 트랙으로 귀로 확인하세요. macOS·Linux에서의 렌더러 실행은 시험하지 않았습니다.

## 함께 쓰면 좋은 공개 스킬(이 저장소에 포함하지 않음)
연출 아이디어나 다른 렌더 방식이 필요하면 각 원작 저장소에서 설치하세요: Remotion 기반 `cinetic`, GSAP 기반 `motionmaxxing`, 레퍼런스 복제 `reanimate`, LottieFiles의 `motion-design`, `huashu-art-motion`.

---

## English

Four Claude Code skills for making **music-synced motion films in code** (HTML canvas), rendering them with headless Chrome, and reviewing them with numbers instead of self-certifying. Distilled from producing an ~8-minute event film (≈200 photos, two songs) through many client revisions.

- **canvas-film-engine** — frame-pure canvas engine (motion blur, bloom, vignette, seeded grain), dependency-free parallel CDP renderer (`render.mjs`), ffmpeg encode recipes, memory notes (3 workers on 16 GB).
- **beat-sync-motion** — measure BPM / first beat / late-song drift (`beat_grid.py`, attack-refined, ~2.5 ms on synthetic tests), place *events* (entrances, cuts) on beats rather than pulsing everything, verify by ear with a metronome mix (`click_track.py`).
- **motion-review-gates** — contact sheets, frozen-segment detector (`still_runs.py`), and a checklist of client feedback (never freeze, vary entrance directions, one-take transitions, keep decorations off text, give captions time).
- **music-for-video** — don't jump-cut vocal songs, stretch the picture instead; measure original↔instrumental lag (`align_lag.py`); balance two songs and master to a LUFS target with a true-peak limiter (`master.py`).

Install: copy `skills/*` into `~/.claude/skills/`. Requirements: Node 22+, Chrome/Chromium, ffmpeg, Python 3.10+ with `requirements.txt`. Docs are in Korean.

License: MIT
