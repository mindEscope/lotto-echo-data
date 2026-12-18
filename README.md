# LottoEcho Public Data (로또에코 공개 당첨번호 창고)

이 저장소는 **로또에코(LottoEcho)** 앱의 **공개 당첨번호 백업 데이터**와 **개인정보처리방침 안내 페이지**만 보관하는 정적 데이터 저장소입니다.  
(앱 소스코드나 개인정보는 포함되지 않습니다.)

## 구성 파일
- `lotto_history.json`: 1회차부터 최신 회차까지의 공개 당첨번호 기록
- `stores/`: 최근 회차 1·2등 당첨 판매점 목록 (`<회차>_r1.json`, `<회차>_r2.json`)
- `privacy.html`: Google Play · App Store 제출용 개인정보처리방침 웹페이지
- `index.html`: 로또에코 안내 메인 페이지
- `scripts/update_lotto.py` & `.github/workflows/update_lotto.yml`: 매주 토요일 추첨 직후 자동 업데이트 로봇

## 웹 주소 (GitHub Pages)
- 메인 안내: https://mindescope.github.io/lotto-echo-data/
- 개인정보처리방침: https://mindescope.github.io/lotto-echo-data/privacy.html
- 당첨번호 JSON: https://mindescope.github.io/lotto-echo-data/lotto_history.json
