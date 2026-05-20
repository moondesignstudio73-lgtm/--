# 연대일지 — 블로그 자동화 도구

매일 3번 사진과 메모를 입력하면 AI가 글을 써주고, 네이버 블로그에 올려주는 도구.

## 구성

```
blog_assistant.html   ← 웹 앱 (사진 업로드 + AI 글생성 + 검토)
naver_publish.py      ← Python 자동 발행 (Selenium 기반)
```

## 두 가지 사용 방식

### 🎯 방식 1: 빠른 반자동 (추천, 안정적)

1. Claude 채팅에서 `blog_assistant.html` 열기 (또는 첨부된 아티팩트 그대로 사용)
2. 사진 업로드 + 한 줄 메모 입력
3. 분위기 선택 → **"글 만들어줘"**
4. AI가 쓴 글 검토/수정
5. **"📋 복사 + 네이버 글쓰기 열기"** 클릭
   - 클립보드에 자동 복사됨
   - 네이버 블로그 글쓰기 페이지가 새 탭에서 열림
6. 붙여넣기 (Ctrl+V) → 사진 첨부 → 발행 ✅

**소요시간: 약 30초**

### ⚙️ 방식 2: 완전 자동 (Selenium)

1. 웹앱에서 글 생성 후 **"💾 자동발행용 저장"** 클릭
2. `post_xxx.json` 파일 다운로드됨
3. 터미널에서:
   ```bash
   python naver_publish.py post_xxx.json
   ```
4. 셀레니움이 로그인 → 글쓰기 → 발행 자동 처리

**⚠️ 주의사항:**
- 네이버는 약관상 자동화를 공식 허용하지 않음 (개인 책임)
- 첫 실행 시 새 기기 인증 / 2단계 인증을 직접 처리해야 할 수 있음
- 단시간 반복 시 계정 일시정지 위험 → 하루 3번 정도면 안전권
- 네이버 에디터(SmartEditor) DOM이 자주 바뀌어서 작동 안 할 수도 있음

## 자동 발행 셋업

### 1. Python 환경

```bash
pip install selenium pyperclip webdriver-manager pillow
```

### 2. Chrome 드라이버

Chrome 브라우저가 설치되어 있으면 `selenium 4.6+`가 자동 다운로드함.
구버전이면:
```bash
brew install chromedriver        # macOS
# 또는 https://chromedriver.chromium.org/ 에서 받기
```

### 3. 환경변수 설정

`.zshrc` 또는 `.bashrc`에 추가:
```bash
export NAVER_ID="your_naver_id"
export NAVER_PW="your_password"
export NAVER_BLOG_ID="your_blog_url_id"   # blog.naver.com/{여기}
```

또는 임시로:
```bash
NAVER_ID=foo NAVER_PW=bar NAVER_BLOG_ID=baz python naver_publish.py post.json
```

### 4. 실행 옵션

```bash
# 일반 발행
python naver_publish.py post.json

# 임시저장만 (안전 테스트용)
python naver_publish.py post.json --draft

# 단계 사이 대기 늘리기 (안전성 ↑)
python naver_publish.py post.json --delay 3
```

## 매일 자동 실행 (선택)

cron으로 하루 3번 자동 발행:
```bash
crontab -e
```

```
0 9 * * *  cd ~/blog_tool && python naver_publish.py $(ls -t inbox/*.json | head -1)
0 13 * * * cd ~/blog_tool && python naver_publish.py $(ls -t inbox/*.json | head -1)
0 19 * * * cd ~/blog_tool && python naver_publish.py $(ls -t inbox/*.json | head -1)
```

대신 사진+메모를 미리 `inbox/` 폴더에 시간순으로 준비해둬야 해요.

## 문제 해결

**Q. 로그인 후 캡차/이메일 인증이 떠요**
A. 브라우저가 열려있는 상태에서 직접 인증하세요. 한 번 인증하면 그 기기에서는 한동안 자동 통과.

**Q. "본문 입력란을 찾지 못함" 에러**
A. 네이버 에디터가 업데이트된 것. 브라우저를 열어둔 채 수동으로 마무리하거나, `naver_publish.py`의 셀렉터를 최신 DOM에 맞게 수정 필요.

**Q. 헤드리스 모드로 돌리고 싶어요**
A. `--headless` 옵션. 단, 첫 실행 시 2FA 처리 불가하므로 비추.

**Q. 글이 너무 짧아요 / 길어요**
A. `blog_assistant.html`의 systemPrompt에서 `300-500자` 부분을 수정.

## 라이선스

자유롭게 수정/사용. 네이버 약관 준수는 본인 책임.
