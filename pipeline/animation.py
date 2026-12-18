"""Original layered cartoon actors, scenery and audio-driven animation."""
import math
from array import array
from functools import lru_cache
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

WIDTH, HEIGHT = 540, 960
INK = '#26354a'
ART = Path(__file__).resolve().parent.parent / 'assets' / 'animation'


@lru_cache(maxsize=12)
def font(size):
    for name in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                 'C:/Windows/Fonts/arialbd.ttf'):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default(size=size)


def background(setting, mood):
    """Built-in sets keep rendering available when image providers are busy."""
    if setting == 'street' and (ART / 'neighborhood.png').exists():
        with Image.open(ART / 'neighborhood.png') as image:
            return ImageOps.fit(image.convert('RGB'), (WIDTH, HEIGHT))
    image = Image.new('RGB', (WIDTH, HEIGHT), '#f1ddbc')
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 645, WIDTH, HEIGHT), fill='#bc8967')
    for y in range(680, HEIGHT, 65):
        draw.line((0, y, WIDTH, y), fill='#a47559', width=2)
    for x in range(-300, 900, 100):
        draw.line((270, 645, x, HEIGHT), fill='#a47559', width=2)
    if setting in ('street', 'garden'):
        draw.rectangle((0, 0, WIDTH, 645), fill='#9bd0d4')
        draw.ellipse((385, 90, 465, 170), fill='#ffdb87')
        for x, h, color in ((-60, 360, '#d99277'), (180, 280, '#e5b582'), (375, 390, '#739f9d')):
            draw.rectangle((x, 645-h, x+185, 660), fill=color, outline=INK, width=3)
            draw.polygon([(x-15, 645-h), (x+90, 560-h), (x+200, 645-h)], fill='#425d6b')
            for wx in (x+20, x+105):
                draw.rectangle((wx, 680-h, wx+48, 745-h), fill='#c9e4db', outline=INK, width=3)
        draw.rectangle((0, 645, WIDTH, 680), fill='#7d9a79')
    else:
        draw.rectangle((35, 180, 205, 440), fill='#f5f0df', outline=INK, width=5)
        draw.rectangle((48, 193, 192, 427), fill='#a8d5dd')
        draw.line((120, 193, 120, 427), fill='#f5f0df', width=9)
        draw.line((48, 310, 192, 310), fill='#f5f0df', width=9)
        draw.rectangle((350, 235, 510, 650), fill='#90684f', outline=INK, width=5)
        draw.rectangle((365, 250, 495, 635), outline='#b38b63', width=4)
        draw.ellipse((475, 448, 485, 458), fill='#eecf88')
        if setting == 'hospital':
            draw.rectangle((0, 0, WIDTH, 130), fill='#638f94')
            draw.text((35, 50), 'KLINIKA', font=font(28), fill='white')
            draw.rectangle((235, 275, 320, 360), fill='#f5f0df', outline=INK, width=3)
            draw.rectangle((269, 290, 286, 344), fill='#c86b63')
            draw.rectangle((251, 308, 303, 325), fill='#c86b63')
        elif setting == 'school':
            draw.rectangle((220, 175, 510, 370), fill='#426d63', outline='#8e654b', width=10)
            draw.text((245, 225), 'Magandang\numaga!', font=font(26), fill='#e7efce')
        else:
            draw.rounded_rectangle((235, 510, 530, 660), radius=24, fill='#688c8a', outline=INK, width=4)
            draw.rectangle((250, 650, 270, 695), fill=INK)
            draw.rectangle((490, 650, 510, 695), fill=INK)
            draw.rectangle((25, 570, 75, 665), fill='#bc7155')
            for x in (25, 50, 75):
                draw.ellipse((x-24, 510, x+20, 600), fill='#64876b')
    if mood in ('sad', 'rain'):
        image = Image.blend(image, Image.new('RGB', image.size, '#60778e'), .18)
    return image


def actor(character, emotion, gesture, phase, mouth, listening=False):
    """Draw one reusable actor in a transparent local coordinate system."""
    if character.get('rig') == 'worker':
        return worker_actor(emotion, gesture, phase, mouth, listening)
    layer = Image.new('RGBA', (300, 560))
    d = ImageDraw.Draw(layer)
    skin = character.get('skin', '#c88e64')
    shirt = character.get('shirt', '#bf6957')
    hair = character.get('hair', '#302f3a')
    age = character.get('age', 'adult')
    step = math.sin(phase * 8) * 16 if gesture == 'walk' else math.sin(phase * 2) * 2
    d.ellipse((62, 522, 248, 548), fill=(25, 35, 45, 45))
    for x, move in ((112, step), (185, -step)):
        d.line((x, 395, x+move, 510), fill=INK, width=30)
        d.rounded_rectangle((x-20+move, 500, x+23+move, 530), radius=9, fill='#e6c99c', outline=INK, width=3)
    d.rounded_rectangle((80, 240, 218, 419), radius=34, fill=shirt, outline=INK, width=5)
    d.polygon([(132, 246), (150, 268), (169, 246)], fill='#f8e7c6')
    d.line((150, 270, 150, 413), fill='#ffffff55', width=2)
    d.ellipse((144, 293, 152, 301), fill='#e9c78d')
    swing = math.sin(phase * 4) * 10
    left_hand, right_hand = (58, 382+swing), (243, 382-swing)
    if gesture == 'point':
        right_hand = (285, 220+swing)
    elif gesture == 'plead':
        left_hand, right_hand = (140, 302+swing), (165, 302+swing)
    elif gesture == 'wave':
        right_hand = (250+swing, 160)
    elif gesture == 'hands_up':
        left_hand, right_hand = (38, 178+swing), (260, 178-swing)
    elif gesture == 'walk':
        left_hand, right_hand = (60-step, 375), (240+step, 375)
    for shoulder, elbow, hand in (((87, 273), (56, 320), left_hand), ((211, 273), (243, 320), right_hand)):
        d.line([shoulder, elbow, hand], fill=INK, width=26, joint='curve')
        d.line([shoulder, elbow, hand], fill=shirt, width=18, joint='curve')
        d.ellipse((hand[0]-12, hand[1]-12, hand[0]+12, hand[1]+12), fill=skin, outline=INK, width=3)
    d.rounded_rectangle((132, 211, 169, 258), radius=12, fill=skin, outline=INK, width=4)
    d.ellipse((43, 98, 74, 151), fill=skin, outline=INK, width=4)
    d.ellipse((226, 98, 257, 151), fill=skin, outline=INK, width=4)
    d.rounded_rectangle((57, 25, 243, 238), radius=75, fill=skin, outline=INK, width=5)
    d.pieslice((54, 11, 246, 150), 180, 360, fill=hair)
    d.polygon([(58, 84), (77, 45), (185, 30), (240, 72), (237, 107), (203, 67), (104, 89)], fill=hair)
    if character.get('hair_style') == 'long':
        d.rounded_rectangle((45, 80, 66, 249), radius=10, fill=hair)
        d.rounded_rectangle((233, 80, 254, 249), radius=10, fill=hair)
    blink = math.sin(phase * 1.7) > .993
    for x in (111, 190):
        if blink:
            d.arc((x-15, 111, x+15, 128), 0, 180, fill=INK, width=4)
        else:
            d.ellipse((x-16, 107, x+16, 140), fill='#fff8e9', outline=INK, width=2)
            gaze = -3 if listening else 2
            d.ellipse((x-5+gaze, 115, x+5+gaze, 135), fill=INK)
            d.ellipse((x-3+gaze, 116, x+gaze, 121), fill='white')
    tilt = {'angry': 9, 'sad': -8, 'worried': -7, 'surprised': -3}.get(emotion, 0)
    d.line((94, 94-tilt, 126, 94+tilt), fill=hair, width=5)
    d.line((175, 94+tilt, 206, 94-tilt), fill=hair, width=5)
    d.arc((143, 133, 158, 160), 0, 155, fill='#9b604e', width=3)
    if mouth > .08:
        opening = int(7 + mouth * 24)
        d.ellipse((126, 177-opening//2, 176, 184+opening//2), fill='#623740', outline=INK, width=3)
        d.rounded_rectangle((133, 176-opening//2, 169, 182-opening//2), radius=2, fill='#fff4da')
        if mouth > .4:
            d.ellipse((140, 184, 165, 190+opening//3), fill='#df8b84')
    elif emotion in ('sad', 'worried', 'angry'):
        d.arc((129, 179, 173, 204), 195, 345, fill=INK, width=4)
    else:
        d.arc((128, 165, 175, 193), 0, 180, fill=INK, width=4)
    if emotion == 'sad':
        d.ellipse((99, 147, 106, 163), fill='#a5dbe3')
    if age == 'elder':
        for x in (92, 182):
            d.arc((x, 143, x+26, 155), 10, 160, fill='#9b604e', width=2)
        d.arc((120, 206, 181, 222), 0, 180, fill='#9b604e', width=2)
    if character.get('glasses', False):
        for x in (111, 190):
            d.rounded_rectangle((x-23, 103, x+23, 144), radius=13, outline=INK, width=4)
        d.line((134, 118, 167, 118), fill=INK, width=3)
    return layer


@lru_cache(maxsize=1)
def worker_parts():
    with Image.open(ART / 'worker-rig.png') as sheet:
        sheet = sheet.convert('RGBA')
        w, h = sheet.size
        parts = []
        for box in ((0, 0, w//2, h//2), (w//2, 0, w, h//2),
                    (0, h//2, w//2, h), (w//2, h//2, w, h)):
            part = sheet.crop(box)
            bounds = part.getchannel('A').point(lambda value: 255 if value > 64 else 0).getbbox()
            if bounds is None:
                raise ValueError('Character artwork has an empty layer')
            parts.append(part.crop(bounds))
    return tuple(parts)


def worker_actor(emotion, gesture, phase, mouth, listening):
    """Animate the generated cutout rig around its shoulder and neck pivots."""
    head, body, left, right = worker_parts()
    layer = Image.new('RGBA', (300, 560))
    d = ImageDraw.Draw(layer)
    d.ellipse((60, 522, 242, 540), fill=(30, 27, 25, 40))
    stride = math.sin(phase*7)*18 if gesture == 'walk' else 0
    for x, offset in ((119, stride), (179, -stride)):
        d.line((x, 399, x+offset, 511), fill='#302827', width=9)
        d.line((x+offset, 511, x+offset+17, 520), fill='#302827', width=10)
    # Sleeve artwork and forearms rotate together around the shoulder.
    beat = math.sin(phase*4)*7
    angles = (-beat, beat)
    if gesture in ('point', 'wave'):
        angles = (-beat, 166+beat if gesture == 'wave' else 140+beat)
    elif gesture in ('hands_up', 'plead'):
        angles = (-166-beat, 166+beat)
    for part, pivot, angle in zip((left, right), ((92, 267), (207, 267)), angles):
        arm_length = 194
        if abs(angle) > 90:
            arm_length = 110 if gesture == 'point' else 150
        arm = ImageOps.contain(part, (55, arm_length), Image.Resampling.LANCZOS)
        arm_layer = Image.new('RGBA', layer.size)
        arm_layer.alpha_composite(arm, (int(pivot[0]-arm.width/2), pivot[1]-12))
        layer.alpha_composite(arm_layer.rotate(angle, Image.Resampling.BICUBIC, center=pivot))
    torso = ImageOps.fit(body, (153, 185), method=Image.Resampling.LANCZOS)
    layer.alpha_composite(torso, (74, 238))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((134, 213, 167, 253), radius=9, fill='#d6a071', outline='#302827', width=4)
    face = ImageOps.fit(head, (238, 238), method=Image.Resampling.LANCZOS)
    layer.alpha_composite(face, (31, 13))
    features = Image.new('RGBA', layer.size)
    f = ImageDraw.Draw(features)
    eye_y = 167
    blink = math.sin(phase*1.7) > .985
    for x in (109, 184):
        if blink:
            f.line((x-12, eye_y+5, x+12, eye_y+5), fill='#302827', width=4)
        else:
            # Half-lidded eyes follow the graphic character proportions.
            f.ellipse((x-8, eye_y, x+8, eye_y+24), fill='#302827')
            f.line((x-13, eye_y, x+13, eye_y), fill='#302827', width=5)
            if not listening:
                f.ellipse((x-3, eye_y+4, x, eye_y+8), fill='#fff1d7')
    tilt = {'worried': -5, 'sad': -7, 'angry': 7}.get(emotion, 0)
    f.line((93, 152-tilt, 122, 152+tilt), fill='#302827', width=4)
    f.line((171, 152+tilt, 199, 152-tilt), fill='#302827', width=4)
    if mouth > .08:
        opening = int(5+mouth*23)
        f.ellipse((131, 207-opening//2, 163, 211+opening//2), fill='#57312d', outline='#302827', width=2)
        f.rounded_rectangle((136, 207-opening//2, 158, 211-opening//2), radius=1, fill='#fff1dc')
        if mouth > .45:
            f.ellipse((142, 213, 157, 218+opening//4), fill='#ce7c70')
    elif emotion in ('sad', 'worried'):
        f.arc((132, 205, 165, 225), 190, 350, fill='#302827', width=3)
    else:
        f.arc((132, 195, 165, 215), 0, 180, fill='#302827', width=3)
    layer.alpha_composite(features)
    nod = math.sin(phase*2.1)*1.5
    return layer.rotate(nod, Image.Resampling.BICUBIC, center=(150, 420))


def speech_envelope(audio, fps):
    result = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(audio), '-f', 's16le',
                             '-ac', '1', '-ar', '16000', '-'], check=True, capture_output=True)
    samples = array('h')
    samples.frombytes(result.stdout)
    window = max(1, round(16000 / fps))
    energy = []
    for start in range(0, len(samples), window):
        block = samples[start:start+window]
        energy.append(math.sqrt(sum(value*value for value in block) / len(block)) / 32768)
    scale = max(sorted(energy)[int((len(energy)-1)*.9)], .015) if energy else .015
    return [max(0, min(1, (value-.006)/scale)) for value in energy]


def caption_events(narration, seconds, boundaries):
    """Use measured speech boundaries, with proportional timing for older audio."""
    if boundaries:
        if all(len(boundary['text'].split()) == 1 for boundary in boundaries):
            groups = [boundaries[i:i+5] for i in range(0, len(boundaries), 5)]
            return [(group[0]['offset']/10_000_000,
                     (group[-1]['offset']+group[-1]['duration'])/10_000_000,
                     ' '.join(item['text'] for item in group)) for group in groups]
        events = []
        for boundary in boundaries:
            words = boundary['text'].split()
            chunks = [' '.join(words[i:i+5]) for i in range(0, len(words), 5)]
            for i, chunk in enumerate(chunks):
                start = (boundary['offset'] + boundary['duration']*i/len(chunks)) / 10_000_000
                end = (boundary['offset'] + boundary['duration']*(i+1)/len(chunks)) / 10_000_000
                events.append((start, end, chunk))
        return events
    words = narration.split()
    chunks = [' '.join(words[i:i+5]) for i in range(0, len(words), 5)]
    return [(i*seconds/len(chunks), (i+1)*seconds/len(chunks), text) for i, text in enumerate(chunks)]


def draw_caption(image, text, outlined=False):
    d = ImageDraw.Draw(image)
    face = font(29 if outlined else 24)
    lines, line = [], ''
    for word in text.split():
        candidate = f'{line} {word}'.strip()
        if d.textlength(candidate, font=face) > 445 and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    lines.append(line)
    y = 790 - (len(lines)-1)*16
    for line in lines:
        width = d.textlength(line, font=face)
        if not outlined:
            d.rounded_rectangle((260-width/2-14, y-6, 280+width/2+14, y+36), radius=10, fill='#26354a')
        d.text((270, y), line, anchor='mt', fill='#fff4d6', font=face,
               stroke_width=3 if outlined else 0, stroke_fill='#211e21')
        y += 37


def render_clip(scene, cast, audio, output, seconds, fps=24, scenery=None, boundaries=None):
    """Stream frames into FFmpeg without storing thousands of PNG files."""
    frames = math.ceil((seconds + .35) * fps)
    clip_seconds = frames / fps
    setting = scene.get('setting', 'home')
    bg = background(setting, scene['mood']) if scenery is None else ImageOps.fit(
        Image.open(scenery).convert('RGB'), (WIDTH, HEIGHT))
    envelope = speech_envelope(audio, fps)
    events = caption_events(scene['narration'], seconds, boundaries)
    actors = scene.get('actors') or [dict(character=cast[0]['id'], emotion='worried', gesture='talk')]
    people = {person['id']: person for person in cast}
    count = len(actors)
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
               '-pix_fmt', 'rgb24', '-s', f'{WIDTH}x{HEIGHT}', '-r', str(fps), '-i', '-',
               '-i', str(audio), '-vf', 'scale=1080:1920:flags=lanczos', '-c:v', 'libx264',
               '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
               '-ar', '44100', '-ac', '2', '-af', 'apad', '-t', str(clip_seconds),
               '-movflags', '+faststart', str(output)]
    # A file avoids blocking when FFmpeg emits diagnostics while consuming stdin.
    log_path = output.with_suffix('.log')
    with log_path.open('w+b') as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
        try:
            for frame in range(frames):
                t = frame / fps
                image = bg.copy().convert('RGBA')
                if scene.get('camera') == 'push':
                    zoom = 1 + .045 * min(t/seconds, 1)
                    enlarged = image.resize((round(WIDTH*zoom), round(HEIGHT*zoom)), Image.Resampling.BICUBIC)
                    image = ImageOps.fit(enlarged, (WIDTH, HEIGHT))
                # Alternate a group shot and a reaction close-up during longer lines.
                close = scene.get('shot') == 'close' or (seconds > 7 and int(t/4) % 2 == 1)
                for index, action in enumerate(actors):
                    speaker = action['character'] == scene.get('speaker', actors[0]['character'])
                    mouth = float(envelope[frame]) if speaker and frame < len(envelope) else 0
                    phase = t + index*1.3
                    emotion = action.get('emotion', 'neutral')
                    gesture = action.get('gesture', 'talk')
                    person = people[action['character']]
                    layer = actor(person, emotion, gesture, phase, mouth, not speaker)
                    scale = .84 if count == 2 else 1.02
                    if person.get('age') == 'child':
                        scale *= .77
                    if close:
                        if not speaker:
                            continue
                        scale = 1.65
                    layer = layer.resize((int(300*scale), int(560*scale)), Image.Resampling.BICUBIC)
                    x = (270 if close or count == 1 else 145+index*250) - layer.width/2
                    if gesture == 'walk':
                        x += math.sin(t*.9)*28
                    y = 760 - layer.height + math.sin(phase*2.8)*3
                    if close:
                        y = 220
                    image.alpha_composite(layer, (int(x), int(y)))
                if scene['mood'] == 'rain':
                    rain = ImageDraw.Draw(image)
                    for n in range(36):
                        x = (n*83 + frame*5) % WIDTH
                        y = (n*139 + frame*19) % HEIGHT
                        rain.line((x, y, x-7, y+25), fill=(170, 211, 229, 140), width=2)
                # Short fade-in at each scene boundary.
                if frame < 4:
                    image = Image.blend(Image.new('RGBA', image.size, '#26354a'), image, (frame+1)/4)
                for start, end, text in events:
                    if start <= t < end:
                        draw_caption(image, text, outlined=scene.get('caption_style') == 'outline')
                        break
                process.stdin.write(image.convert('RGB').tobytes())
            process.stdin.close()
            result = process.wait()
        except BaseException:
            process.kill()
            process.wait()
            log.seek(0)
            detail = log.read().decode('utf-8', errors='replace')
            if detail:
                raise RuntimeError(detail) from None
            raise
        if result:
            log.seek(0)
            raise RuntimeError(log.read().decode('utf-8', errors='replace'))
    return output, clip_seconds
