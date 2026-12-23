"""BookTree 1분 시연 자동 녹화 (사용자 이야기 편). 사용: python record.py <출력 폴더>
요정(demo_elf)이 루돌프에게 책 한 권과 마음을 보내고, 루돌프(demo_rudolph)가 받아 읽은 뒤
같은 책을 산타(demo_santa)에게 보내려고 고른다.
장면별 자막 시각은 captions.json으로 남긴다 (영상 시작 기준 초). 기능 위주 1판은 record_v1.py.
"""
import json
import sys
import time

from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
B = 'http://127.0.0.1:8000'
PW = 'booktree-demo-1'  # seed_demo.py의 DEMO_PASSWORD
SENDER, FRIEND, FRIEND_NICK = 'demo_elf', 'demo_rudolph', '루돌프'
# 영상에 담을 책: 발췌문이 있는 책이어야 AI가 책 속 원문을 골라 준다 (data/excerpts_public_domain.json).
# 책 뽑기는 그대로 무작위다. 이 책이 나올 때까지 녹화를 멈춘 채 다시 뽑고, 나온 장면만 쓴다.
PICK = '하늘과 바람과 별과 시'
MAX_DRAWS = 200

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

        def new_ctx():
            c = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, locale='ko-KR')
            c.add_init_script(CURSOR_JS)
            page = c.new_page()
            page.set_default_timeout(10000)
            return c, page

        def logged_in(username):
            # 로그인은 녹화 전에 끝내고, 첫 화면의 출석 알림도 미리 지나가게 한다.
            c, page = new_ctx()
            page.goto(B + '/')
            page.locator('a.btn-accent:has-text("로그인")').first.click()
            page.fill('#id_username', username)
            page.fill('#id_password', PW)
            page.click('button[form=login-form]')
            page.wait_for_load_state()
            page.goto(B + '/')
            return c, page

        ctx2, pg2 = logged_in(FRIEND)
        ctx, pg1 = logged_in(SENDER)
        frames = []
        state = {'pg': pg1, 'cdp': None, 'paused': False, 'shift': 0.0}

        def record(page):
            if state['cdp']:
                state['cdp'].send('Page.stopScreencast')
            page.bring_to_front()
            cdp = page.context.new_cdp_session(page)

            def on_frame(ev):
                if not state['paused']:
                    frames.append((ev['metadata']['timestamp'] - state['shift'], ev['data']))
                try:
                    cdp.send('Page.screencastFrameAck', {'sessionId': ev['sessionId']})
                except Exception:
                    pass

            cdp.on('Page.screencastFrame', on_frame)
            cdp.send('Page.startScreencast', {'format': 'jpeg', 'quality': 92, 'maxWidth': 780, 'maxHeight': 1688})
            state.update(pg=page, cdp=cdp)

        pg1.goto(B + '/trees/' + FRIEND + '/')
        record(pg1)
        pg1.wait_for_timeout(300)
        t0 = time.time()

        def now():
            return time.time() - state['shift'] - t0

        def cap(title, sub='', who=''):
            caps.append({'t': round(now(), 2), 'title': title, 'sub': sub, 'who': who})

        def wait(ms):
            state['pg'].wait_for_timeout(ms)

        def click(target, pause=350):
            pg = state['pg']
            loc = pg.locator(target).first if isinstance(target, str) else target
            loc.scroll_into_view_if_needed()
            box = loc.bounding_box()
            pg.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2, steps=14)
            wait(pause)
            loc.click()

        def hover(target, ms):
            pg = state['pg']
            loc = pg.locator(target).first
            loc.scroll_into_view_if_needed()
            box = loc.bounding_box()
            pg.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2, steps=18)
            wait(ms)

        def smooth_scroll(y, ms=900):
            state['pg'].evaluate(f"window.scrollTo({{top:{y},behavior:'smooth'}})")
            wait(ms)

        def scroll_to(sel, ms=900):
            state['pg'].evaluate(f"document.querySelector({sel!r}).scrollIntoView({{behavior:'smooth',block:'center'}})")
            wait(ms)

        # 1. 친구 트리에서 시작 (로그인·검색은 녹화 전에 끝냈다)
        wait(200)
        cap('올해 고마웠던 친구에게', f'말로 하긴 쑥스러운 마음,\n{FRIEND_NICK}의 트리에 책 한 권으로 걸어 볼까요?', '요정의 화면')
        wait(3200)
        # 버튼을 누르는 순간 녹화를 멈추고, PICK이 나올 때까지 다시 뽑은 뒤 이어서 녹화한다.
        # 커서가 버튼으로 가는 모습까지 찍고, 누르기 직전에 멈춘다.
        hover('a.btn-accent:has-text("책 뽑고")', 350)
        state['paused'] = True
        cut = time.time()
        pg1.locator('a.btn-accent:has-text("책 뽑고")').first.click()
        pg1.wait_for_load_state()
        for draws in range(1, MAX_DRAWS + 1):
            if pg1.locator('h2.display').first.inner_text().strip() == PICK:
                break
            pg1.goto(B + '/trees/' + FRIEND + '/draw/')
        else:
            raise SystemExit(f'{MAX_DRAWS}번 뽑아도 {PICK}이 안 나왔어요')
        print('draws', draws)
        pg1.wait_for_timeout(400)
        state['shift'] += time.time() - cut
        state['paused'] = False
        # 화면이 바뀌지 않으면 새 프레임이 오지 않으므로, 커서를 살짝 움직여 다시 그리게 한다.
        pg1.mouse.move(200, 600, steps=6)

        # 3. 책 뽑기
        cap('어떤 책이 나올까요?', '무작위로 뽑힌 한 권이\n오늘 친구에게 건넬 선물이 돼요', '요정의 화면')
        wait(3000)
        click('a.btn-primary:has-text("이 책으로 쓰기")')
        pg1.wait_for_load_state()

        # 4. AI 문장 추천
        cap('무슨 말을 써야 할지 막막하다면', 'AI가 이 책에서 친구에게 건넬\n문장을 골라 이유와 함께 보여 줘요', '요정의 화면')
        wait(600)
        click('[data-recommend]')
        pg1.wait_for_selector('#ai-quotes li button.ai-quote', timeout=15000)
        scroll_to('#ai-quotes', 900)
        wait(4000)
        click('#ai-quotes li button.ai-quote')
        wait(900)

        # 5. 한마디 더해 걸기
        cap('내 한마디를 더하면 끝', '고른 문장 아래에 마음을 적고\n오너먼트 모양을 골라 트리에 걸어요', '요정의 화면')
        click('#id_content', 150)
        pg1.keyboard.type('올해 힘들 때마다 옆에 있어 줘서 고마웠어. 메리 크리스마스!', delay=32)
        wait(300)
        click(pg1.locator('.ornament-option:not(.more)').nth(1))
        wait(500)
        click('button[form=message-form]')
        pg1.wait_for_load_state()
        cap('트리에 마음이 걸렸어요', f'내가 쓴 메시지는\n‘나’ 표시로 한눈에 찾아요', '요정의 화면')
        wait(3200)

        # 6. 받는 친구의 화면
        record(pg2)
        pg2.reload()
        pg2.wait_for_load_state()
        cap(f'그리고 {FRIEND_NICK}는', '내 트리에 새로 걸린 오너먼트를\n눌러 열어 봐요', f'{FRIEND_NICK}의 화면')
        wait(2200)
        click(pg2.locator('a.ornament[href]').last)
        pg2.wait_for_load_state()
        cap('책 한 권, 문장 하나, 마음 한 줄', '친구가 고른 책과 문장,\n내게 쓴 메시지를 함께 받아요', f'{FRIEND_NICK}의 화면')
        wait(2400)
        scroll_to('.letter blockquote', 900)
        wait(3400)

        # 7. 답장 버튼을 짚어 주고, 받은 책으로 다른 친구에게도 보낸다
        cap('답장으로 마음을 돌려주고', '답장 오너먼트로\n서로의 트리를 채워 가요', f'{FRIEND_NICK}의 화면')
        hover('.bottom-bar a.btn-primary', 2300)
        click('.bottom-bar a:has-text("책 정보 보기")')
        pg2.wait_for_load_state()
        cap('마음에 든 책은 다른 친구에게도', '책을 직접 골라\n바로 메시지를 보낼 수 있어요', f'{FRIEND_NICK}의 화면')
        wait(2000)
        click('a.btn-primary:has-text("이 책으로 메시지 보내기")')
        pg2.wait_for_load_state()
        wait(400)
        click('input[name=q]', 150)
        pg2.keyboard.type('산타', delay=120)
        pg2.keyboard.press('Enter')
        pg2.wait_for_load_state()
        hover('a.user-row', 600)
        click('a.user-row', 200)
        pg2.wait_for_load_state()
        wait(1800)
        pg2.goto(B + '/')
        pg2.wait_for_load_state()
        cap('BookTree', '책 한 권으로 전하는\n크리스마스 마음', '')
        wait(2200)

        dur = round(now(), 2)
        state['cdp'].send('Page.stopScreencast')
        ctx.close()
        ctx2.close()
        br.close()
        import base64, os
        os.makedirs(OUT + '/frames', exist_ok=True)
        lines = []
        kept = sorted((ts - t0, d) for ts, d in frames if ts - t0 >= 0)
        # 첫 화면이 그대로 멈춰 있으면 프레임이 늦게 온다. 첫 프레임을 0초부터 보여 줘서 자막과 맞춘다.
        kept[0] = (0.0, kept[0][1])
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
