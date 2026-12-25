# 세계대전 : 슈퍼파워 1870

1870년 조선·독일·미국·오스만 등 **37개국** 중 하나를 골라, 정책·외교·전쟁으로
1·2차 세계대전과 냉전을 넘어 **2030년 세계 패권국**까지 키우는 역사 시뮬레이션 웹게임입니다.
브라우저에서 바로 실행되는 단일 HTML 게임입니다.

- 라이브: https://mkkplus1-star.github.io/world-conquest-1870/
- 원스토어 실행 페이지: https://mkkplus1-star.github.io/world-conquest-1870/onestore/
- 웹게임 허브: https://mkkplus1-star.github.io/games/
- 원본: 사용자가 Gemini로 만든 단일 HTML → 2026-12-20 검수·보완 후 이 저장소에서
  GA4·광고 자리·공유 카드·PWA·정밀 세계지도·원스토어 빌드를 입혔습니다.

## 주요 특징

- **시나리오 6종**: 1870 제국주의 · 1914 대전 발발 · 1936 전야 · 1945 광복·냉전 · 1962 쿠바 위기 · 1991 탈냉전
- **플레이 국가 37개국** (+ 대만·북한 등 시점 제한 국가): 독일·영국·프랑스·러시아·미국·일본·조선·청나라·이탈리아·오스만·오스트리아-헝가리·스페인·인도·브라질·캐나다·호주·이란·사우디·이집트·멕시코 + 폴란드·네덜란드·스웨덴·포르투갈·그리스·베트남·인도네시아·아르헨티나·남아프리카·우크라이나 + 에티오피아·태국(시암)·필리핀·칠레·핀란드·뉴질랜드 (2026-12-25 37개국 확장, 국가별 이벤트 321종)
- **정책·외교·전쟁·국가 중점·세계 이벤트**: 역사 분기(70/30)와 대체역사(1914·1939 회피, 임시정부·광복·분단·통일 등)
- **정밀 세계지도**: Natural Earth 110m(world-atlas `countries-110m.json`) 실제 해안선·국경을 인라인 SVG로 투영
  (Equirectangular, viewBox `0 12 1000 478`) · 확대/축소(`+` `−` `초기화`) · 지역 포커스(전세계·유럽·동아시아·아메리카·중동·아프리카) · 드래그/터치 팬
- **엔딩**: 2030년 결산 — 종합 국력 450 문턱(초강대국), 등급 6단계, 결과 공유·결과 카드(1080×1350 PNG)
- **전쟁·외교 심화 (2026-12-23 업그레이드)**: 실시간 월간 진행에서 AI가 매달 반격하고, 전쟁 피로와 열강 개입이 누적됩니다. 지형·계절에 따라 전투 보정이 달라지고, 합병 직후에는 점령지 행정·저항으로 단기 적자가 나다가 안정화 뒤 흑자로 돌아섭니다.
- 진행 저장은 브라우저 `localStorage`(`iron_chronicle_save`)에만, 계정·회원가입 없음

## 폴더 구조

| 경로 | 내용 |
| --- | --- |
| `index.html` | 웹판 (단일 HTML, 외부 런타임 의존 없음 · GA4 제외) |
| `onestore/` | 원스토어 Web 상품 빌드 (`build.py` → `index.html`, `one-bridge.js`, `check_build.py`) |
| `icons/` | PWA 아이콘 세트 (1024·512·192·maskable·apple-touch·favicon) |
| `manifest.webmanifest` · `sw.js` | PWA 매니페스트 · 서비스 워커 |
| `privacy.html` | 개인정보처리방침 |
| `og-image.png` | OG 공유 이미지 (1200×630) |
| `onestore-assets/` · `toss-assets/` · `ms-store/listing/` | 스토어 등록용 아이콘·그래픽 (512·1024×578·600·Poster 720×1080·Box art 1080×1080·타일 300/150/71) |
| `screenshots/` | PWA 매니페스트용 스크린샷 (1920×1080) |
| `map-src/countries-110m.json` | 지도 원천 데이터 (Natural Earth 110m · 퍼블릭 도메인) |
| `make_map.py` · `make_assets.py` | 지도 path 생성 · 아이콘/OG/스토어 그래픽 생성 스크립트 |

## 빌드 · 검증

```bash
python3 make_map.py          # 지도 path 재생성 (index.html 의 지도 데이터 블록 교체)
python3 make_assets.py       # 아이콘·OG·스토어 그래픽 파생 생성
python3 onestore/build.py    # onestore/index.html 생성 (자체 점검 17/17)
python3 onestore/check_build.py <URL> <출력PNG접두>   # 원스토어 빌드 점검 33/33
python3 check_web.py index.html                        # 웹 기능 점검
```

- GA4: `G-NTSP6HP2P4` (`page_view`, `game_start`, `ending_reached`, `ad_reward_click`, `ad_impression`, `ad_reward_granted`)
- 광고: `AD_CONFIG`의 `adsenseClient`·`adsenseSlots`를 채우면 상·하단 애드센스 배너가 표시됩니다(현재 빈 값 → 승인 전 56px 플레이스홀더).
  '개발자 응원' 바는 하루 1회 선택형 광고 시청이며 게임 내 보상·국력·밸런스에 영향이 없습니다(시청 완료 시에만 완료 처리).
- 원스토어: `onestore/one-bridge.js`의 `PLACEMENTS`(support·interstitial)는 지면 발급 후 채웁니다(현재 빈 값).
  전면광고는 연대 마일스톤 1900·1945·1991년에만, 420초(7분) 쿨다운·하루 2회 상한으로 요청합니다.
