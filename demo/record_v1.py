"""BookTree 1분 시연 자동 녹화. 사용: python record.py <출력 폴더>
demo_elf(요정, 오늘 미출석)로 로그인해 전체 기능을 한 바퀴 돈다.
장면별 자막 시각은 captions.json으로 남긴다 (영상 시작 기준 초).
"""
import json
import sys
import time

from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
B = 'http://127.0.0.1:8000'
USER, PW = 'demo_elf', 'booktree-demo-1'  # seed_demo.py의 DEMO_PASSWORD

CURSOR_JS = """
(() => {
  const add = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElement('div'); c.id = '__cur';
    c.style.cssText = 'position:fixed;z-index:2147483647;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:rgba(255,255,255,.55);border:2px solid rgba(230,160,40,.95);pointer-events:none;left:-50px;top:-50px;transition:transform .12s';
    document.body.appendChild(c);
    const last = JSON.parse(sessionStorage.getItem('__cur') || 'null');
    if (last) { c.style.left = last[0] + 'px'; c.style.top = last[1] + 'px'; }
    addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; sessionStorage.setItem('__cur', JSON.stringify([e.clientX, e.clientY])); }, true);
    addEventListener('mousedown', e => {
      c.style.transform = 'scale(.7)';
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;z-index:2147483646;left:${e.clientX}px;top:${e.clientY}px;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;border:3px solid rgba(230,160,40,.9);pointer-events:none;transition:all .45s ease-out`;
      document.body.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(3.2)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 500);
    }, true);
    addEventListener('mouseup', () => { c.style.transform = ''; }, true);
  };
  if (document.body) add(); else addEventListener('DOMContentLoaded', add);
})();
"""

caps = []


def main():
    with sync_playwright() as p:
        br = p.chromium.launch(channel='msedge')
        ctx = br.new_context(
            viewport={'width': 390, 'height': 844}, device_scale_factor=2,
            locale='ko-KR',
        )
        ctx.add_init_script(CURSOR_JS)
        pg = ctx.new_page()
        pg.set_default_timeout(10000)
        frames = []
        cdp = ctx.new_cdp_session(pg)

        def on_frame(ev):
            frames.append((ev['metadata']['timestamp'], ev['data']))
            cdp.send('Page.screencastFrameAck', {'sessionId': ev['sessionId']})

        cdp.on('Page.screencastFrame', on_frame)
        pg.goto(B + '/')
        cdp.send('Page.startScreencast', {'format': 'jpeg', 'quality': 92, 'maxWidth': 780, 'maxHeight': 1688})
        pg.wait_for_timeout(300)
        t0 = time.time()

        def cap(title, sub=''):
            caps.append({'t': round(time.time() - t0, 2), 'title': title, 'sub': sub})

        def wait(ms):
            pg.wait_for_timeout(ms)

        def click(target, pause=350):
            loc = pg.locator(target).first if isinstance(target, str) else target
            loc.scroll_into_view_if_needed()
            box = loc.bounding_box()
            pg.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2, steps=14)
            wait(pause)
            loc.click()

        def smooth_scroll(y, ms=900):
            pg.evaluate(f"window.scrollTo({{top:{y},behavior:'smooth'}})")
            wait(ms)

        # 1. 시작, 로그인
        pg.goto(B + '/')
        wait(200)
        cap('BookTree', '책 한 권으로 친구의 트리에 마음을 거는\n크리스마스 롤링페이퍼')
        wait(2200)
        click('a.btn-accent:has-text("로그인")')
        pg.wait_for_load_state()
        cap('로그인', '시연 계정: 요정')
        click('#id_username', 150)
        pg.keyboard.type(USER, delay=35)
        click('#id_password', 150)
        pg.keyboard.type(PW, delay=25)
        wait(200)
        click('button[form=login-form]', 200)
        pg.wait_for_load_state()

        # 2. 내 트리 + 출석
        cap('내 트리 · 출석 체크', '오늘 첫 방문이면 자동으로 출석하고\n포인트를 받아요 (+3P)')
        wait(2600)
        click('a.ornament')
        pg.wait_for_load_state()
        cap('받은 메시지 읽기', '오너먼트를 누르면 친구가 고른 책과\n메시지를 볼 수 있어요')
        wait(2300)

        # 3. 친구 찾기
        pg.goto(B + '/users/search/')
        cap('친구 찾기', '닉네임으로 친구의 트리를 찾아요')
        click('input[name=q]', 150)
        pg.keyboard.type('산타', delay=120)
        pg.keyboard.press('Enter')
        pg.wait_for_load_state()
        wait(500)
        click('a.user-row')
        pg.wait_for_load_state()
        cap('친구 트리', '산타님의 트리에 오너먼트를 달아 볼게요')
        wait(1300)
        click('a.btn-accent:has-text("책 뽑고")')
        pg.wait_for_load_state()

        # 4. 랜덤 도서
        cap('랜덤 도서 뽑기', '메시지마다 책 한 권이 무작위로 뽑혀요')
        wait(2000)
        click('a.btn-primary:has-text("이 책으로 쓰기")')
        pg.wait_for_load_state()

        # 5. AI 인용 추천
        cap('AI 인용 문장 추천', 'Claude Haiku 5.5가 이 책에 어울리는\n문장 3개를 이유와 함께 추천해요')
        click('.chips label.chip')
        click('[data-recommend]')
        pg.wait_for_selector('#ai-quotes li button.ai-quote', timeout=15000)
        wait(1400)
        click('#ai-quotes li button.ai-quote')
        wait(700)
        cap('메시지 쓰기', '추천 문장을 고르고 마음을 적은 뒤\n오너먼트 모양을 골라요')
        click('#id_content', 150)
        pg.keyboard.type('올해도 함께해 줘서 고마워! 메리 크리스마스!', delay=30)
        wait(300)
        click(pg.locator('.ornament-option:not(.more)').nth(1))
        wait(500)
        click('button[form=message-form]')
        pg.wait_for_load_state()
        cap('트리에 걸기 완료', '산타님의 트리에 새 오너먼트가 걸렸어요')
        wait(2300)

        # 6. 책장, 도서 상세
        pg.goto(B + '/books/')
        cap('책장', '사람들이 많이 고른 책 TOP과\n전체 도서를 정렬·검색해요')
        wait(1600)
        smooth_scroll(420, 1000)
        click(pg.locator('a[href^="/books/"]').nth(0))
        pg.wait_for_load_state()
        cap('도서 상세 · 리뷰', '평균 별점, 선물된 횟수, 리뷰를 확인하고\n별점과 리뷰를 남겨요')
        wait(1500)
        smooth_scroll(500, 1100)

        # 7. 출석 캘린더
        pg.goto(B + '/attendance/')
        cap('출석 캘린더', '연속 출석과 크리스마스 보너스로\n포인트를 모아요')
        wait(2400)

        # 8. 상점 구매
        pg.goto(B + '/shop/')
        cap('상점', '모은 포인트로 오너먼트와 트리 장식을 사요')
        wait(1200)
        click(pg.locator('.badge-buy').first)
        pg.wait_for_load_state()
        wait(1000)
        click('button.btn-primary:has-text("구매하기")')
        pg.wait_for_load_state()
        wait(1000)

        # 9. 꾸미기
        pg.goto(B + '/decorate/')
        cap('내 트리 꾸미기', '산 장식을 미리 보고 내 트리에 적용해요')
        wait(800)
        click(pg.locator('label.item-card[data-preview=topper]').nth(1))
        wait(1200)
        click('button[form=decorate-form]')
        pg.wait_for_load_state()
        cap('BookTree', '책 한 권으로 전하는 크리스마스 마음')
        wait(3000)

        dur = round(time.time() - t0, 2)
        cdp.send('Page.stopScreencast')
        ctx.close()
        br.close()
        import base64, os
        os.makedirs(OUT + '/frames', exist_ok=True)
        lines = []
        kept = [(ts - t0, d) for ts, d in frames if ts - t0 >= 0]
        for i, (t, d) in enumerate(kept):
            name = f'frames/{i:05d}.jpg'
            with open(f'{OUT}/{name}', 'wb') as f:
                f.write(base64.b64decode(d))
            nxt = kept[i + 1][0] if i + 1 < len(kept) else dur
            lines.append(f"file '{name}'\nduration {max(nxt - t, 0.001):.3f}")
        lines.append(f"file '{name}'")
        with open(OUT + '/frames.txt', 'w') as f:
            f.write('\n'.join(lines))
        with open(OUT + '/captions.json', 'w', encoding='utf-8') as f:
            json.dump({'duration': dur, 'first_frame': kept[0][0], 'captions': caps}, f, ensure_ascii=False, indent=1)
        print('duration', dur, 'frames', len(kept), 'first', round(kept[0][0], 2))


main()
