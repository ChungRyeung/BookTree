"""녹화 프레임 + 자막을 1920x1080, 1분 이내 mp4로 합친다. 사용: python compose.py <take 폴더> <출력 mp4>"""
import json
import os
import subprocess
import sys

import imageio_ffmpeg

TAKE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
meta = json.load(open(os.path.join(TAKE, 'captions.json'), encoding='utf-8'))
dur, caps = meta['duration'], meta['captions']
TARGET = min(60.0, round(dur + 3.0, 2))  # 1분 이내. 마지막 화면은 3초까지만 더 보여 준다
hold = max(TARGET - dur, 0)  # 마지막 화면을 늘려 60초를 채운다
FONT_B = 'C\\:/Windows/Fonts/malgunbd.ttf'
FONT = 'C\\:/Windows/Fonts/malgun.ttf'

os.makedirs(os.path.join(TAKE, 'txt'), exist_ok=True)
draws = []
n_scenes = len(caps)
for i, c in enumerate(caps):
    start = c['t']
    end = caps[i + 1]['t'] if i + 1 < n_scenes else TARGET + 1
    for kind, text in (('t', c['title']), ('s', c['sub'])):
        with open(os.path.join(TAKE, 'txt', f'{kind}{i}.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    fade = f"alpha='min(1,(t-{start})/0.3)'"
    en = f"enable='between(t,{start},{end})'"
    draws.append(f"drawtext=fontfile='{FONT_B}':textfile='txt/t{i}.txt':fontsize=68:fontcolor=0xF2C14E:x=860:y=430:{fade}:{en}")
    draws.append(f"drawtext=fontfile='{FONT}':textfile='txt/s{i}.txt':fontsize=38:line_spacing=16:fontcolor=white:x=862:y=540:{fade}:{en}")
    if c.get('who'):  # 누구의 화면인지 (보내는 사람 / 받는 사람)
        with open(os.path.join(TAKE, 'txt', f'n{i}.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(c['who'])
        draws.append(f"drawtext=fontfile='{FONT_B}':textfile='txt/n{i}.txt':fontsize=30:fontcolor=0x8FA3C7:x=864:y=375:{en}")

# 진행 막대
draws.append("drawbox=x=0:y=1072:w=1920:h=8:color=0x24345A:t=fill")
draws.append(f"drawbox=x=0:y=1072:w='1920*t/{TARGET}':h=8:color=0xF2C14E:t=fill")

graph = (
    f"[0:v]fps=30,scale=478:1034:flags=lanczos,format=rgba,"
    f"tpad=stop_mode=clone:stop_duration={hold:.2f},trim=duration={TARGET}[ph];"
    f"color=c=0x0F1B33:s=1920x1080:r=30:d={TARGET}[bg];"
    f"[bg]drawbox=x=343:y=15:w=494:h=1050:color=0x2B3B60:t=fill,"
    f"drawtext=fontfile='{FONT_B}':text='BookTree':fontsize=34:fontcolor=0x8FA3C7:x=864:y=60,"
    f"drawtext=fontfile='{FONT}':text='실제 시연 · 127.0.0.1\\:8000':fontsize=26:fontcolor=0x5E7099:x=864:y=108[bg2];"
    f"[bg2][ph]overlay=x=351:y=23:shortest=1," + ','.join(draws) + ",format=yuv420p[v]"
)
with open(os.path.join(TAKE, 'graph.txt'), 'w', encoding='utf-8') as f:
    f.write(graph)

cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error',
       '-f', 'concat', '-safe', '0', '-i', 'frames.txt',
       '-/filter_complex', 'graph.txt', '-map', '[v]',
       '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-movflags', '+faststart', OUT]
subprocess.run(cmd, cwd=TAKE, check=True)
print('ok', OUT, 'scenes', n_scenes, 'hold', round(hold, 2))
