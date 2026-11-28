"""Export real player-eye stills and the current-score review movie."""
from pathlib import Path
import json, os, resource, shutil, subprocess, sys
resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 12 * 1024**3))
from PIL import Image, ImageDraw

out = Path(sys.argv[1])
review = out / 'review'
review.mkdir(exist_ok=True)
probe = Path(json.loads((out / 'CAPTURE-probe.json').read_text())['root'])
names = ['mace', 'model74', 'ergonomic', 'original', 'hook', 'sprite']
sheet = Image.new('RGB', (1920, 800), '#181818')
draw = ImageDraw.Draw(sheet)
for i, name in enumerate(names):
    src = probe / (name + '-ready.png')
    pic = Image.open(src).convert('RGB')
    assert pic.size == (1920, 1080), (name, pic.size)
    shutil.copy2(src, review / ('fork-' + name + '-ready.png'))
    x, y = i % 3 * 640, i // 3 * 400
    draw.text((x + 10, y + 10), name + (' / inherited 2D route' if i > 3 else ' / fixed v3 skin'), fill='white')
    pic.thumbnail((640, 360))
    sheet.paste(pic, (x, y + 35))
sheet.save(review / 'ready-contact-sheet.png')
mac = out / 'heldpose-release-mac'
sheet = Image.new('RGB', (1920, 1500), '#181818')
draw = ImageDraw.Draw(sheet)
for col, name in enumerate(names[:4]):
    draw.text((col * 480 + 10, 10), name + ' / Mac template', fill='white')
    for row in range(3):
        pic = Image.open(mac / (name + f'-turn-{row:02}.png')).convert('RGB')
        pic.thumbnail((480, 480))
        sheet.paste(pic, (col * 480, 40 + row * 480))
sheet.save(review / 'heldpose-mac-sheet.png')
models = review / 'models'
models.mkdir(exist_ok=True)
for name in names[:4]:
    shutil.copy2(out / (name + '-grip.iqm'), models / (name + '-grip.iqm'))
meta = json.loads((out / ('CAPTURE-'+(sys.argv[2] if len(sys.argv)>2 else 'video')+'.json')).read_text())
run = Path(meta['root'])
frames = json.loads((run / 'frames.json').read_text())
first = next(r['frame'] for r in frames if r['tic'] >= meta['first_tic'])
capture=json.loads((run/'capture.json').read_text());start = first / capture['fps']
movie = review / 'arms-r4-current-score-20s.mp4'
stage = movie.with_name(movie.stem + '.stage.mp4')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-i',
                str(run / 'with-audio.mp4'), '-t', '20', '-c:v', 'libx264',
                '-preset', 'fast', '-threads', '2', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                '-movflags', '+faststart', str(stage)], check=True)
os.replace(stage, movie)
music = subprocess.run([sys.executable, '-I',
    '/home/echevarian/dev/shared/claude/tools/demo-gate/clip-music-check.py', str(movie)],
    text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(review / 'clip-music-check.txt').write_text(music.stdout)
print(music.stdout)
assert music.returncode == 0
info = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                               '-of', 'json', str(movie)], text=True)
(review / 'movie-probe.json').write_text(info)
(review / 'PROVENANCE.json').write_text(json.dumps(dict(
    native_probe=str(probe), video_run=str(run), first_frame=first,
    native_resolution='1920x1080', diagnostic_lab=True,
    music='unchanged current merged field61 score; private MAP70 routing only',
    heldpose='Claude heldpose template, full asset framing, rendered on Mac'), indent=2))
