# itch.io 업로드 키트 — World War: Superpower 1870

**라이브: https://mkkplus1-star.itch.io/world-war-superpower-1870** (2026-12-21 공개, Published · 2026-12-25 37개국 · 2026-12-26 40개국·현대 전쟁 업그레이드 빌드로 갱신: zip·커버·태그라인·설명)

## 올린 것

| 파일 | itch.io 화면에서 |
|---|---|
| `world-war-superpower-1870-itch.zip` (331KB) | Uploads → Game file (Kind: **HTML**, "This file will be played in the browser" 체크) |
| `cover-630x500.png` (1260×1000) | Cover image |
| `screenshots/desktop-01-start.png` | Screenshot 1 — 시작 화면 (6개 시점·40개국) |
| `screenshots/desktop-02-game.png` | Screenshot 2 — 게임 플레이 (정밀 세계지도 + 4개 패널) |
| `screenshots/desktop-03-diplomacy.png` | Screenshot 3 — Diplomacy & War |
| `screenshots/mobile-02-game.png` | Screenshot 4 — 모바일 390×844 |

## 업로드 설정

- Title: `World War: Superpower 1870` · Project URL: `world-war-superpower-1870`
- Kind of project: **HTML** · Release status: Released · Pricing: **$0 or donate**
- Genre: **Strategy** · Tags(10): `historical, alternate-history, world-war-i, cold-war, singleplayer, grand-strategy, military, maps, world-war-ii, political`
- Embed options: **Click to launch in fullscreen** · Mobile friendly 체크 · Scrollbars 체크 안 함
- Community: Comments · Visibility: **Public** ("Disable new downloads & purchases" 체크 해제)
- AI disclosure: **Yes** — Graphics, Text & Dialog, Code / Statement: `Original game created with Gemini (code, event text and illustration) under human direction; reviewed, tested and edited by the developer.`

## 빌드 / 검증 (itch/index.html ← en/index.html)

```bash
python3 itch/build_itch.py      # itch/index.html + world-war-superpower-1870-itch.zip
python3 itch/verify_itch.py     # 데스크톱 1280×800 · 모바일 390×844 → PASS (콘솔/페이지 에러 0, 외부 요청 0)
python3 itch/shoot_cover.py     # cover-630x500.png 렌더
```

itch 빌드에서 바꾼 것(게임 로직·밸런스·localStorage 저장키 무변):
- GA4(`googletagmanager`) 스크립트 제거, PWA head(manifest·`../icons`)·서비스워커(`sw.js`) 제거
- canonical / hreflang / og:url·og:image / twitter:image / JSON-LD 제거
- 상·하단 애드센스 자리(`#ad-top`·`#ad-bottom`)와 개발자 응원 바(`#support-bar`) 제거
- 하단 사이트 내비(외부 포털·타 게임 링크·한국어 전환)와 시작 화면 한국어 전환 버튼 제거
- 결과 공유 문구/카드의 웹 버전 링크(`mkkplus1-star.github.io/world-conquest-1870/en/`)는 유지

## 증빙
- `verify_itch.json` — 로컬 Playwright 검증 결과 (desktop/mobile PASS)
- `evidence/ww1870-itch-live-game.png` — itch 라이브 iframe에서 게임 실행 화면
- `evidence/ww1870-itch-live-page.png` — itch 공개 페이지(게임 실행 화면)


## 2026-12-25 37개국 빌드 갱신 (완료)
- 프로젝트 편집 페이지(`https://itch.io/game/edit/5689481`) → 새 zip `world-war-superpower-1870-itch.zip`(317,567B) 업로드(Success, 310kb) → `This file will be played in the browser` 체크 → Save.
- 태그라인: `Lead 37 playable nations from 1870 through two World Wars and the Cold War to global hegemony by 2030.`
- 설명: 37개국 목록(에티오피아·태국·필리핀·칠레·핀란드·뉴질랜드 추가), 국가별 이벤트 321종(251종 보강), 6 eras × 37 playable nations로 교체.
- 라이브 확인: 공개 페이지 HTML에서 `37 playable nations` 7회·`321 nation-specific` 1회 검출.

## 2026-12-27 41개국(아프가니스탄)·동적 전쟁 시점 빌드 (업로드 대기)
- 로컬 zip `world-war-superpower-1870-itch.zip` (355,075B) 새로 만듦 → itch.io Uploads에 올려 `This file will be played in the browser` 체크 → Save.
- 태그라인(제안): `Lead 41 playable nations from 1870 through two World Wars and the Cold War to global hegemony by 2030.`
- 새 내용:
  - **Afghanistan** added (playable from 1870): Hindu Kush map, capital Kabul, 19 figure events (Second/Third Anglo-Afghan War, Durand Line, Daoud coup, Saur Revolution, Soviet invasion, Geneva Accords, Taliban rise, Bonn Agreement, Doha Agreement, fall of Kabul), era names Emirate → Kingdom → Republic → Democratic Republic → Islamic State → Taliban → Islamic Republic → Taliban.
  - **Ukraine** opened from 1870 (was 1991-only) with era names (Russian-ruled → Ukrainian People's Republic → Ukrainian SSR → Ukraine) and 8 early events (Tsentralna Rada, Brest-Litovsk, Act of Unity, Holodomor, Eastern Front 1941, transfer of Crimea, Chernobyl, Declaration of Sovereignty).
  - **Dynamic war & ceasefire timing**: WWI/WWII outbreak & end, Korean War outbreak & armistice (36 → 22–56 months), Vietnam escalation & Paris peace, Gulf War/Desert Storm, Cold War end, 9/11, Iraq War, Crimea/IS, fall of Kabul, Russia–Ukraine invasion and Israel–Hamas war now shift within allowed windows (±6–36 months) only when world-state conditions (tension, power ratio, arms race, blocs, diplomacy, stability, war support, prior branches, war fatigue) clear a threshold; neutral state stays on the historical date. A one-line amber tag `⏱ Early outbreak (… → 10 months earlier than baseline 1939-9 · triggered 1938-11)` appears in popup, log and chronicle. Follow-on events (Italy 1915, Russian Revolution 1917, Fall of France 1940, Pearl Harbor 1941, Italy 1943, Desert Storm) move with their leader.
  - Copy updates: 41 playable nations; 409 nation-specific events; 76 world events.

## 2026-12-26 40개국·현대 전쟁 빌드 갱신 (완료)
- 새 zip `world-war-superpower-1870-itch.zip` (331,231B) 업로드 → `This file will be played in the browser` 체크 → Save.
- 태그라인: `Lead 40 playable nations from 1870 through two World Wars and the Cold War to global hegemony by 2030.`
- 설명: 40개국 목록(이라크·이스라엘·시리아 추가), 국가별 이벤트 382종, 현대 전쟁·테러 세계 이벤트(걸프전·9·11과 아프가니스탄 전쟁·이라크 전쟁·빈 라덴 사살과 아랍의 봄·크림반도 병합과 IS·카불 함락·러시아-우크라이나 전면 침공·이스라엘-하마스 전쟁) 반영, 6 eras × 40 playable nations.
- 라이브 확인(2026-12-26 10:02 KST): 공개 페이지 HTML(`evidence/itch_live_40nations.html`)에서 `40 playable nations` 6회·`382 nation-specific` 1회·`Gulf War` 1회·`Iraq, Israel or Syria` 검출, `37 playable`·`321 nation` 0회. 업로드 zip `world-war-superpower-1870-itch.zip` Success 323kb(331,231B), `This file will be played in the browser` 체크, `Saved` 확인.

## 2026-12-26 대체역사 동적 조건 엔진 빌드 갱신 (완료)
- 새 zip `world-war-superpower-1870-itch.zip` (340,759B, 333kb) 업로드 → `This file will be played in the browser` 체크 → Save (`Saved` 확인). 업로드 시각 Today at 10:46 AM.
- 라이브 확인(2026-12-26 10:50 KST): 공개 페이지 `Run game` → iframe `https://html-classic.itch.zone/html/21942124/index.html?v=1798249685` 응답(1,254,368B)에서 `computeAltHistoryScore` 2회 · `Basis: ` · `Alt-history triggered` 검출 (`work/wc-alt-20261226/itch_live_index.html`).
- 바뀐 것: 대체역사 37종 발동 확률이 긴장도·국력비·경제·안정도·외교·전쟁·동맹 조건 계산(5~95%)이고 팝업·연대기에 `Basis: … → NN%` 표시. 설명·태그라인·커버는 변경 없음(40개국 그대로).

## 2026-12-26 대체역사 확률 하향·조건 문턱 상향 빌드 갱신 (완료)
- 새 zip `world-war-superpower-1870-itch.zip` (341,831 B) 업로드 → `This file will be played in the browser` 체크 → Save (`Saved` 확인).
- 바뀐 것: 대체역사 엔진 2차 조정 — 기본 30%→**12%**, 범위 5~95%→**3~85%**, 조건 문턱 상향(긴장 20 이하/75 이상, 외교 65 이상, 우호 +55 이상, 전력 1.55배, 안정 80 이상, 산업·경제 90 이상). 설명·태그라인·커버·게임 규칙 나머지는 변경 없음(40개국 그대로).
- 업로드: 12:26 PM Success, **334kb** (`world-war-superpower-1870-itch.zip` 341,831B), `This file will be played in the browser` 체크, Save `Saved` 확인.
- 라이브 확인(2026-12-26 12:30 KST): 공개 페이지 `Run game` → iframe `https://html-classic.itch.zone/html/21945589/index.html?v=1798255609`(1,259,254B)에서 `base: 12, min: 3, max: 85` · `Math.max(hi, 55)` · `strong.includes(x.label)` 검출(`work/wc-alt-1226-rebalance/itch_live_index.html`).

## 2026-12-26 종전 후 외교 탭 '전쟁 중' 잔존·지연 수정 빌드 갱신 (완료)
- 새 zip `world-war-superpower-1870-itch.zip` (343,199 B) 업로드 → `This file will be played in the browser` 체크 → Save (`Saved` 확인). 업로드 12:53 PM, Success **335kb**.
- 바뀐 것: 종전(평화협정·항복 합병·종전 이벤트·월 틱 자동 종전) 직후 `syncWarFlags()`로 실제 `wars`·`aiWars` 기준 `state.inWar` 재계산·유령 전쟁 정리, 외교 탭 전쟁 배너·국가 칩·상단 배지·지도 화살표를 같은 프레임에 갱신. `updateUI()`가 전쟁 편성 서명 변경 시 외교 탭을 다시 그리고, 탭을 열 때마다 최신 상태로 재렌더. 다른 나라끼리의 전쟁은 `Wars between other nations` 접기 · `At war with others` 칩으로 분리. 설명·태그라인·커버는 변경 없음(40개국 그대로).
- 라이브 확인(2026-12-26 12:54 KST): 공개 페이지 `Run game` → iframe `https://html-classic.itch.zone/html/21946432/index.html?v=1798257264`(1,262,720B)에서 `function syncWarFlags` 1회 · `At war with others` · `Wars between other nations` · `Your nation is not at war with anyone` 검출(`work/wc-dip-war-1226/itch_live_index.html`).
