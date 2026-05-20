"""
네이버 블로그 자동 발행 스크립트
================================

사용법:
  1. 의존성 설치:
     pip install selenium pyperclip webdriver-manager pillow

  2. 환경변수 설정 (또는 아래 직접 수정):
     export NAVER_ID="your_id"
     export NAVER_PW="your_password"
     export NAVER_BLOG_ID="your_blog_id"   # blog.naver.com/{id} 의 id

  3. 웹앱에서 받은 JSON 파일로 실행:
     python naver_publish.py post_2026-05-21T10-30-00.json

  옵션:
     --draft      임시저장만 (발행 안 함)
     --headless   백그라운드 실행 (단, 첫 실행 시 보안문자 처리 위해 권장 X)
     --delay N    각 단계 사이 대기 시간 (초, 기본 2)

⚠️ 중요한 안내
================
- 네이버는 약관상 자동화를 공식 허용하지 않습니다. 개인용 사용 책임 본인에게.
- 처음 실행 시 새 기기 인증 / 2단계 인증이 필요할 수 있어요.
  → 브라우저를 띄운 채 직접 인증을 마치면 그 이후 자동화가 작동합니다.
- 네이버 에디터(SmartEditor)는 자주 업데이트돼서 셀렉터가 바뀔 수 있어요.
  → 실패하면 브라우저 창을 띄워둔 채 수동으로 마무리하는 것을 권장합니다.
- 단시간에 여러 번 자동 발행하면 계정이 일시 정지될 수 있어요. 사람처럼 천천히.
"""

import argparse
import base64
import json
import os
import sys
import tempfile
import time
from pathlib import Path

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import (
        TimeoutException, NoSuchElementException, NoSuchFrameException
    )
    import pyperclip
except ImportError as e:
    print(f"❌ 필요한 패키지가 없어요: {e}")
    print("   설치: pip install selenium pyperclip webdriver-manager pillow")
    sys.exit(1)


# ============ 설정 ============
NAVER_ID = os.environ.get('NAVER_ID', '')
NAVER_PW = os.environ.get('NAVER_PW', '')
BLOG_ID = os.environ.get('NAVER_BLOG_ID', '')


def log(msg, level='info'):
    icons = {'info': '·', 'ok': '✓', 'warn': '⚠', 'err': '✗'}
    print(f"{icons.get(level, '·')} {msg}")


def make_driver(headless=False):
    """봇 감지 회피 옵션을 적용한 Chrome 드라이버 생성."""
    opts = Options()
    if headless:
        opts.add_argument('--headless=new')
    opts.add_argument('--disable-blink-features=AutomationControlled')
    opts.add_argument('--start-maximized')
    opts.add_argument('--lang=ko-KR')
    opts.add_experimental_option('excludeSwitches', ['enable-automation'])
    opts.add_experimental_option('useAutomationExtension', False)
    opts.add_argument(
        'user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
        'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
    )

    driver = webdriver.Chrome(options=opts)
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    driver.implicitly_wait(3)
    return driver


def login_naver(driver, delay=2):
    """클립보드 붙여넣기로 로그인 (봇 감지 회피)."""
    log("네이버 로그인 시도...")
    driver.get('https://nid.naver.com/nidlogin.login')
    time.sleep(delay)

    # ID 입력 (클립보드 붙여넣기)
    pyperclip.copy(NAVER_ID)
    id_field = driver.find_element(By.ID, 'id')
    id_field.click()
    time.sleep(0.4)
    id_field.send_keys(Keys.CONTROL, 'v')
    time.sleep(0.5)

    # PW 입력
    pyperclip.copy(NAVER_PW)
    pw_field = driver.find_element(By.ID, 'pw')
    pw_field.click()
    time.sleep(0.4)
    pw_field.send_keys(Keys.CONTROL, 'v')
    time.sleep(0.5)

    # 클립보드 비우기 (보안)
    pyperclip.copy('')

    # 로그인 버튼
    driver.find_element(By.ID, 'log.login').click()
    time.sleep(delay + 1)

    # "이 기기 등록" 페이지가 뜨면 등록 안 함
    try:
        skip_btn = driver.find_element(By.ID, 'new.dontsave')
        skip_btn.click()
        time.sleep(delay)
    except NoSuchElementException:
        pass

    # 캡차나 추가 인증이 필요한지 확인
    if 'nidlogin' in driver.current_url:
        log("추가 인증이 필요할 수 있어요. 브라우저에서 직접 처리해주세요.", 'warn')
        input("   인증을 마쳤으면 Enter를 누르세요... ")

    log("로그인 완료", 'ok')


def go_to_writer(driver, delay=2):
    """블로그 글쓰기 페이지로 이동."""
    log("글쓰기 페이지 열기...")
    driver.get(f'https://blog.naver.com/{BLOG_ID}?Redirect=Write&')
    time.sleep(delay + 2)

    # 메인 iframe으로 전환
    try:
        WebDriverWait(driver, 10).until(
            EC.frame_to_be_available_and_switch_to_it((By.ID, 'mainFrame'))
        )
    except TimeoutException:
        log("mainFrame을 찾지 못함. 직접 글쓰기 페이지로 이동 시도...", 'warn')
        driver.get('https://blog.naver.com/PostWriteForm.naver')
        time.sleep(delay + 2)
        try:
            driver.switch_to.frame('mainFrame')
        except NoSuchFrameException:
            pass

    # "이어서 작성하시겠어요?" 팝업이 뜨면 취소(=새 글)
    time.sleep(delay)
    for selector in [
        'button.se-popup-button-cancel',
        '.se-popup-button-cancel',
        'button[data-testid="popup-cancel"]',
    ]:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, selector)
            btn.click()
            log("이전 작성 글 무시", 'info')
            time.sleep(delay)
            break
        except NoSuchElementException:
            continue


def write_title(driver, title, delay=1.5):
    """제목 입력."""
    log("제목 입력...")
    selectors = [
        '.se-section-documentTitle .se-text-paragraph span',
        '.se-section-documentTitle [contenteditable="true"]',
        '.se-documentTitle [contenteditable="true"]',
    ]
    for sel in selectors:
        try:
            el = driver.find_element(By.CSS_SELECTOR, sel)
            el.click()
            time.sleep(0.5)
            # 붙여넣기로 입력 (한글 호환성)
            pyperclip.copy(title)
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('v').key_up(Keys.CONTROL).perform()
            time.sleep(delay)
            log("제목 입력 완료", 'ok')
            return
        except NoSuchElementException:
            continue
    log("제목 입력란을 찾지 못함. 수동 입력 필요.", 'warn')


def write_body(driver, body, delay=1.5):
    """본문 입력."""
    log("본문 입력...")
    selectors = [
        '.se-component-content .se-text-paragraph',
        '.se-main-container .se-text-paragraph',
        '[contenteditable="true"].se-text-paragraph',
    ]
    body_el = None
    for sel in selectors:
        try:
            els = driver.find_elements(By.CSS_SELECTOR, sel)
            # 제목이 아닌 본문 영역의 첫 번째 paragraph
            for el in els:
                parent_html = el.find_element(By.XPATH, './ancestor::section[contains(@class,"se-section")][1]').get_attribute('class')
                if 'documentTitle' not in parent_html:
                    body_el = el
                    break
            if body_el:
                break
        except NoSuchElementException:
            continue

    if not body_el:
        log("본문 입력란을 찾지 못함. 수동 입력 필요.", 'warn')
        return

    body_el.click()
    time.sleep(0.5)

    # 단락 별로 붙여넣기 (한 번에 큰 텍스트 붙여넣으면 깨질 수 있음)
    paragraphs = body.split('\n')
    for i, line in enumerate(paragraphs):
        if line.strip():
            pyperclip.copy(line)
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('v').key_up(Keys.CONTROL).perform()
            time.sleep(0.3)
        if i < len(paragraphs) - 1:
            ActionChains(driver).send_keys(Keys.ENTER).perform()
            time.sleep(0.2)

    pyperclip.copy('')
    time.sleep(delay)
    log("본문 입력 완료", 'ok')


def upload_images(driver, image_paths, delay=2):
    """이미지 업로드. 네이버 에디터의 사진 버튼을 클릭하고 파일 선택."""
    if not image_paths:
        return
    log(f"이미지 {len(image_paths)}장 업로드 시도...")

    selectors = [
        'button.se-image-toolbar-button',
        'button[data-name="image"]',
        '.se-toolbar-item-image button',
    ]
    img_btn = None
    for sel in selectors:
        try:
            img_btn = driver.find_element(By.CSS_SELECTOR, sel)
            break
        except NoSuchElementException:
            continue

    if not img_btn:
        log("이미지 버튼을 찾지 못함. 수동 첨부 필요.", 'warn')
        return

    # 사진 버튼 클릭하면 OS 파일 다이얼로그가 뜸 → 다이얼로그 우회를 위해 input[type=file]을 직접 사용
    try:
        file_input = driver.find_element(By.CSS_SELECTOR, 'input[type="file"][accept*="image"]')
        # 여러 파일 한 번에
        file_input.send_keys('\n'.join(str(Path(p).resolve()) for p in image_paths))
        time.sleep(delay + 2)
        log("이미지 업로드 완료", 'ok')
    except NoSuchElementException:
        log("파일 입력란을 찾지 못함. 수동 첨부 필요.", 'warn')


def add_tags(driver, tags, delay=1):
    """태그 입력. 발행 다이얼로그가 떠야 입력 가능."""
    if not tags:
        return
    log(f"태그 {len(tags)}개 입력...")
    # 발행 다이얼로그에서 태그 입력란을 찾음
    selectors = [
        'input[placeholder*="태그"]',
        '.tag_input__rvUB5',
        'input.tag_input',
    ]
    tag_input = None
    for sel in selectors:
        try:
            tag_input = driver.find_element(By.CSS_SELECTOR, sel)
            break
        except NoSuchElementException:
            continue

    if not tag_input:
        log("태그 입력란을 찾지 못함", 'warn')
        return

    for tag in tags:
        tag_input.click()
        pyperclip.copy(tag)
        ActionChains(driver).key_down(Keys.CONTROL).send_keys('v').key_up(Keys.CONTROL).perform()
        time.sleep(0.3)
        tag_input.send_keys(Keys.ENTER)
        time.sleep(0.4)
    pyperclip.copy('')
    log("태그 입력 완료", 'ok')


def publish(driver, draft=False, delay=2):
    """발행 또는 임시저장."""
    if draft:
        log("임시저장 클릭...")
        for sel in ['button.save_btn__bzc5B', 'button[data-testid="save"]']:
            try:
                driver.find_element(By.CSS_SELECTOR, sel).click()
                time.sleep(delay + 1)
                log("임시저장 완료", 'ok')
                return
            except NoSuchElementException:
                continue
        log("임시저장 버튼을 찾지 못함", 'warn')
        return

    log("발행 버튼 클릭...")
    publish_btn = None
    for sel in [
        'button.publish_btn__m9KHH',
        'button.btn_publish',
        'button[data-testid="publish"]',
    ]:
        try:
            publish_btn = driver.find_element(By.CSS_SELECTOR, sel)
            break
        except NoSuchElementException:
            continue
    if not publish_btn:
        log("발행 버튼을 찾지 못함. 수동 발행 필요.", 'warn')
        return
    publish_btn.click()
    time.sleep(delay + 1)

    # 발행 옵션 패널이 열리면 확인 버튼
    for sel in [
        'button.confirm_btn__WEaBq',
        'button.btn_confirm',
        'button[data-testid="confirm-publish"]',
    ]:
        try:
            driver.find_element(By.CSS_SELECTOR, sel).click()
            time.sleep(delay + 3)
            log("발행 완료", 'ok')
            return
        except NoSuchElementException:
            continue
    log("발행 확인 버튼을 찾지 못함. 브라우저에서 직접 확인.", 'warn')


def main():
    parser = argparse.ArgumentParser(description='네이버 블로그 자동 발행')
    parser.add_argument('json_path', help='웹앱에서 받은 JSON 파일 경로')
    parser.add_argument('--draft', action='store_true', help='임시저장만')
    parser.add_argument('--headless', action='store_true', help='백그라운드 실행')
    parser.add_argument('--delay', type=float, default=2.0, help='단계 사이 대기 시간(초)')
    args = parser.parse_args()

    # 환경변수 체크
    if not (NAVER_ID and NAVER_PW and BLOG_ID):
        log("환경변수 NAVER_ID, NAVER_PW, NAVER_BLOG_ID를 설정해주세요.", 'err')
        sys.exit(1)

    # JSON 로드
    with open(args.json_path, 'r', encoding='utf-8') as f:
        post = json.load(f)

    log(f"제목: {post.get('title', '')}")
    log(f"본문: {len(post.get('body', ''))}자")
    log(f"태그: {post.get('tags', [])}")
    log(f"사진: {len(post.get('images', []))}장")

    # 이미지를 임시파일로 저장
    image_paths = []
    for i, img in enumerate(post.get('images', [])):
        ext = img.get('type', 'image/jpeg').split('/')[-1]
        ext = 'jpg' if ext == 'jpeg' else ext
        path = Path(tempfile.gettempdir()) / f'blog_img_{int(time.time())}_{i}.{ext}'
        with open(path, 'wb') as f:
            f.write(base64.b64decode(img['data']))
        image_paths.append(str(path))

    # 셀레니움 시작
    driver = make_driver(headless=args.headless)
    try:
        login_naver(driver, delay=args.delay)
        go_to_writer(driver, delay=args.delay)
        write_title(driver, post['title'], delay=args.delay)
        write_body(driver, post['body'], delay=args.delay)
        if image_paths:
            upload_images(driver, image_paths, delay=args.delay)
        # 발행/저장
        if args.draft:
            publish(driver, draft=True, delay=args.delay)
        else:
            # 태그는 발행 다이얼로그가 열린 후 입력
            log("발행 다이얼로그 열기...")
            for sel in ['button.publish_btn__m9KHH', 'button.btn_publish']:
                try:
                    driver.find_element(By.CSS_SELECTOR, sel).click()
                    break
                except NoSuchElementException:
                    continue
            time.sleep(args.delay + 1)
            add_tags(driver, post.get('tags', []), delay=args.delay)
            time.sleep(args.delay)
            # 최종 발행
            for sel in ['button.confirm_btn__WEaBq', 'button.btn_confirm']:
                try:
                    driver.find_element(By.CSS_SELECTOR, sel).click()
                    log("발행 완료!", 'ok')
                    time.sleep(args.delay + 3)
                    break
                except NoSuchElementException:
                    continue

        log("브라우저를 30초 후 자동 종료합니다. (Ctrl+C로 즉시 종료)", 'info')
        time.sleep(30)
    except KeyboardInterrupt:
        log("사용자 중단", 'warn')
    except Exception as e:
        log(f"오류: {e}", 'err')
        log("브라우저는 열어둘게요. 직접 마무리해주세요.", 'info')
        input("   완료 후 Enter... ")
    finally:
        # 임시 이미지 정리
        for p in image_paths:
            try:
                os.remove(p)
            except Exception:
                pass
        try:
            driver.quit()
        except Exception:
            pass


if __name__ == '__main__':
    main()
