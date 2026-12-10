"""Original procedural 80s New Age space-magic vertical video generator.
Draws 8 scenes with PIL (nebula, chrome geometry, glowing sigils, a hooded
traveller), animates them with ffmpeg zoom/xfade, and synthesises an original
synth-pad + bell arpeggio soundtrack. No borrowed assets of any kind.
Run: python3 make_video.py   (needs Pillow + ffmpeg/ffprobe)
Outputs: video.mp4, keyframes.jpg
"""
import math, os, random, struct, subprocess, wave
from PIL import Image, ImageDraw, ImageFilter

W,H=720,1280
HERE=os.path.dirname(os.path.abspath(__file__))
rng=random.Random(1986)

def gradient(top,bottom):
    strip=Image.new('RGB',(1,H))
    for y in range(H):
        t=y/(H-1)
        strip.putpixel((0,y),tuple(int(top[i]+(bottom[i]-top[i])*t) for i in range(3)))
    return strip.resize((W,H))

def nebula(img,palette,seed):
    r=random.Random(seed);layer=Image.new('RGB',(W,H),(0,0,0));d=ImageDraw.Draw(layer)
    for _ in range(46):
        x,y=r.uniform(-100,W+100),r.uniform(-100,H+100);rad=r.uniform(90,340)
        c=r.choice(palette);d.ellipse([x-rad,y-rad*0.62,x+rad,y+rad*0.62],fill=c)
    layer=layer.filter(ImageFilter.GaussianBlur(90))
    return Image.blend(img,Image.blend(img,layer,0.85),0.55)

def stars(d,seed,n=420):
    r=random.Random(seed)
    for _ in range(n):
        x,y=r.uniform(0,W),r.uniform(0,H);s=r.choice([1,1,1,2,2,3])
        c=r.choice([(255,255,255),(190,230,255),(255,225,180),(255,190,230)])
        d.ellipse([x,y,x+s,y+s],fill=c)
        if s==3:
            d.line([x-7,y+1,x+9,y+1],fill=c,width=1);d.line([x+1,y-7,x+1,y+9],fill=c,width=1)

def chrome_ring(d,cx,cy,rad,width=10):
    for i in range(width):
        t=i/width;c=(int(120+135*math.sin(t*math.pi)),int(200+55*math.sin(t*math.pi)),255)
        d.ellipse([cx-rad+i,cy-rad+i,cx+rad-i,cy+rad-i],outline=c,width=2)

def sigil(d,cx,cy,rad,color=(120,255,240),rot=0):
    pts=[(cx+rad*math.cos(rot+i*2*math.pi/3-math.pi/2),cy+rad*math.sin(rot+i*2*math.pi/3-math.pi/2)) for i in range(3)]
    d.polygon(pts,outline=color,width=4)
    pts2=[(cx+rad*math.cos(rot+math.pi+i*2*math.pi/3-math.pi/2),cy+rad*math.sin(rot+math.pi+i*2*math.pi/3-math.pi/2)) for i in range(3)]
    d.polygon(pts2,outline=(255,170,240),width=3)
    d.ellipse([cx-rad,cy-rad,cx+rad,cy+rad],outline=color,width=3)
    for i in range(12):
        a=rot+i*math.pi/6
        d.line([cx+rad*0.86*math.cos(a),cy+rad*0.86*math.sin(a),cx+rad*math.cos(a),cy+rad*math.sin(a)],fill=color,width=3)

def traveller(d,cx,base,scale=1.0,glow=(110,255,235)):
    s=scale
    # cloak
    cloak=[(cx-95*s,base),(cx-58*s,base-300*s),(cx-30*s,base-430*s),(cx+30*s,base-430*s),(cx+58*s,base-300*s),(cx+95*s,base)]
    d.polygon(cloak,fill=(16,14,44),outline=glow,width=max(2,int(4*s)))
    # hood + shadowed face
    d.ellipse([cx-62*s,base-560*s,cx+62*s,base-400*s],fill=(24,20,64),outline=glow,width=max(2,int(4*s)))
    d.ellipse([cx-38*s,base-530*s,cx+38*s,base-430*s],fill=(5,4,18))
    for dx in (-17,17):
        d.ellipse([cx+(dx-6)*s,base-492*s,cx+(dx+6)*s,base-480*s],fill=(160,255,245))
    # sash + orb
    d.line([cx-52*s,base-330*s,cx+52*s,base-230*s],fill=(255,110,220),width=max(2,int(10*s)))
    ox,oy=cx+105*s,base-300*s
    for rad,alpha in [(46,(40,90,110)),(32,(70,190,210)),(19,(170,255,250))]:
        d.ellipse([ox-rad*s,oy-rad*s,ox+rad*s,oy+rad*s],fill=alpha)
    d.line([cx+45*s,base-280*s,ox-14*s,oy+8*s],fill=(230,220,255),width=max(2,int(9*s)))
    # staff
    d.line([cx-105*s,base,cx-88*s,base-520*s],fill=(210,190,255),width=max(2,int(7*s)))
    sx,sy=cx-88*s,base-545*s
    for rad in (30,19):
        d.ellipse([sx-rad*s,sy-rad*s,sx+rad*s,sy+rad*s],outline=(255,215,130),width=max(2,int(4*s)))

def planet(d,cx,cy,rad,c1,c2):
    for i in range(rad,0,-4):
        t=i/rad;c=tuple(int(c2[j]+(c1[j]-c2[j])*(1-t)) for j in range(3))
        d.ellipse([cx-i,cy-i,cx+i,cy+i],fill=c)
    d.arc([cx-rad*1.7,cy-rad*0.42,cx+rad*1.7,cy+rad*0.42],0,180,fill=(255,210,240),width=9)
    d.arc([cx-rad*1.85,cy-rad*0.48,cx+rad*1.85,cy+rad*0.48],0,180,fill=(140,230,255),width=4)

def grid_floor(d,horizon,color=(255,80,210)):
    for i in range(13):
        y=horizon+(H-horizon)*(i/12)**2
        d.line([0,y,W,y],fill=color,width=2)
    for i in range(-8,9):
        d.line([W/2+i*36,horizon,W/2+i*150,H],fill=color,width=2)

def mountains(d,base,color,seed):
    r=random.Random(seed);pts=[(0,H)]
    x=0
    while x<W:
        pts.append((x,base-r.uniform(40,240)));x+=r.uniform(70,150)
    pts+=[(W,base-80),(W,H)]
    d.polygon(pts,fill=color)

SCENES=[
    dict(top=(8,4,42),bot=(58,8,86),pal=[(90,20,140),(20,60,160),(160,30,120)]),
    dict(top=(4,10,54),bot=(10,70,110),pal=[(10,90,150),(90,30,170),(20,150,170)]),
    dict(top=(30,4,60),bot=(110,20,90),pal=[(170,40,130),(70,20,160),(220,90,60)]),
    dict(top=(6,24,60),bot=(70,10,110),pal=[(30,120,190),(130,40,200),(40,200,190)]),
    dict(top=(16,4,50),bot=(20,90,90),pal=[(20,160,150),(80,40,180),(200,60,160)]),
    dict(top=(40,8,70),bot=(140,50,30),pal=[(230,110,50),(150,40,150),(60,60,190)]),
    dict(top=(6,8,66),bot=(90,20,130),pal=[(110,50,220),(30,140,220),(240,90,190)]),
    dict(top=(10,6,48),bot=(66,14,96),pal=[(150,40,190),(30,110,210),(255,120,190)]),
]

def scene(i):
    cfg=SCENES[i]
    img=nebula(gradient(cfg['top'],cfg['bot']),cfg['pal'],100+i)
    d=ImageDraw.Draw(img,'RGBA')
    stars(d,200+i)
    # horizon sun / moon disc with retro stripes on several scenes
    if i in (0,2,5,7):
        cx,cy,rad=W//2,430,215
        for k in range(rad,0,-3):
            t=k/rad;c=(int(255-60*t),int(190-110*t),int(120+120*t))
            d.ellipse([cx-k,cy-k,cx+k,cy+k],fill=c)
        y=cy+30
        while y<cy+rad:
            d.rectangle([cx-rad,y,cx+rad,y+7],fill=cfg['bot']);y+=26
    if i==0:
        chrome_ring(d,W//2,430,300,12);sigil(d,W//2,430,255)
        mountains(d,1080,(10,6,36),7);traveller(d,W//2,1245,1.05)
    elif i==1:
        planet(d,470,360,150,(120,230,255),(30,40,150));planet(d,150,700,62,(255,190,230),(110,30,140))
        chrome_ring(d,470,360,225,8);sigil(d,170,300,105,rot=0.4)
        mountains(d,1120,(6,16,44),8);traveller(d,300,1250,0.82)
    elif i==2:
        grid_floor(d,820)
        for k,rad in enumerate((300,240,180)):
            chrome_ring(d,W//2,470,rad,8)
        sigil(d,W//2,470,140,rot=0.2);traveller(d,W//2,1235,0.95)
    elif i==3:
        # crystal spires
        r=random.Random(9)
        for k in range(9):
            x=40+k*82;h=r.uniform(260,560)
            d.polygon([(x,1120),(x+34,1120-h),(x+68,1120)],fill=(28,60,120),outline=(130,240,255),width=3)
        sigil(d,W//2,330,170,rot=0.7);traveller(d,W//2,1255,1.0)
    elif i==4:
        # portal door of light
        for rad in (330,285,240):
            d.arc([W//2-rad,180,W//2+rad,180+2*rad],180,360,fill=(140,255,240),width=8)
            d.line([W//2-rad,180+rad,W//2-rad,1120],fill=(140,255,240),width=8)
            d.line([W//2+rad,180+rad,W//2+rad,1120],fill=(255,150,240),width=8)
        sigil(d,W//2,500,150,rot=1.1);traveller(d,W//2,1240,0.9)
    elif i==5:
        grid_floor(d,860,color=(90,230,255));planet(d,180,300,95,(255,220,170),(160,60,60))
        chrome_ring(d,520,560,190,10);sigil(d,520,560,150,rot=0.5)
        traveller(d,250,1245,0.88)
    elif i==6:
        # orbiting moons + big sigil
        chrome_ring(d,W//2,520,320,10);sigil(d,W//2,520,270,rot=0.9)
        for a in range(6):
            x=W//2+320*math.cos(a*math.pi/3);y=520+320*math.sin(a*math.pi/3)
            d.ellipse([x-26,y-26,x+26,y+26],fill=(235,240,255),outline=(140,230,255),width=3)
        mountains(d,1100,(12,8,40),11);traveller(d,W//2,1250,0.8)
    else:
        chrome_ring(d,W//2,430,310,14);sigil(d,W//2,430,260,rot=0.3)
        grid_floor(d,900)
        traveller(d,W//2,1260,1.18)
    # vignette
    vig=Image.new('L',(W,H),0);vd=ImageDraw.Draw(vig)
    vd.ellipse([-W*0.35,-H*0.18,W*1.35,H*1.18],fill=255)
    vig=vig.filter(ImageFilter.GaussianBlur(160))
    black=Image.new('RGB',(W,H),(0,0,0))
    img=Image.composite(img,Image.blend(img,black,0.55),vig)
    return img

def synth_wav(path,dur=37.0):
    sr=44100;n=int(sr*dur)
    chords=[[220.0,261.63,329.63,440.0],[174.61,220.0,261.63,349.23],
            [196.0,246.94,293.66,392.0],[164.81,220.0,261.63,329.63]]
    bells=[880.0,1046.5,1318.5,1568.0,1318.5,1046.5]
    frames=bytearray()
    for i in range(n):
        t=i/sr;bar=int(t//4.625)%4;ch=chords[bar]
        env=min(1.0,t/2.0,(dur-t)/2.5)
        v=0.0
        for f in ch:
            v+=0.16*math.sin(2*math.pi*f*t)+0.05*math.sin(2*math.pi*f*2*t+0.7)
        # slow bell arpeggio, one note per 0.77s with decay
        step=int(t/0.771);bt=t-step*0.771;bf=bells[step%len(bells)]*(2 if bar==3 else 1)
        v+=0.20*math.exp(-bt*3.2)*math.sin(2*math.pi*bf*t)
        v+=0.05*math.sin(2*math.pi*55*t)  # sub root
        s=int(max(-1,min(1,v*env))*32767)
        frames+=struct.pack('<hh',s,s)
    with wave.open(path,'wb') as wf:
        wf.setnchannels(2);wf.setsampwidth(2);wf.setframerate(sr);wf.writeframes(bytes(frames))

def main():
    tmp=os.path.join(HERE,'_frames');os.makedirs(tmp,exist_ok=True)
    paths=[]
    for i in range(8):
        p=os.path.join(tmp,f'scene{i}.png');scene(i).save(p);paths.append(p)
    wav=os.path.join(tmp,'audio.wav');synth_wav(wav)
    # 8 stills x 5s, slow zoom, 0.5s xfades -> 36.5s
    inputs=[];filters=[]
    for i,p in enumerate(paths):
        inputs+=['-loop','1','-t','5','-i',p]
        filters.append(f"[{i}:v]scale=800:1422,zoompan=z='1+0.10*on/150':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=150:s=720x1280:fps=30,format=yuv420p[v{i}]")
    cur='[v0]';off=4.5
    for i in range(1,8):
        filters.append(f"{cur}[v{i}]xfade=transition=fade:duration=0.5:offset={off:.1f}[x{i}]")
        cur=f'[x{i}]';off+=4.5
    out=os.path.join(HERE,'video.mp4')
    cmd=['ffmpeg','-v','error','-y']+inputs+['-i',wav,'-filter_complex',';'.join(filters),
         '-map',cur,'-map','8:a','-t','36.5','-c:v','libx264','-preset','medium','-crf','20',
         '-c:a','aac','-b:a','128k','-shortest',out]
    subprocess.run(cmd,check=True)
    # keyframes sheet exactly per competition commands
    dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',out]))
    for i in range(8):
        t=(i+0.5)*dur/8
        subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{t:.3f}','-i',out,'-frames:v','1',
                        '-vf','scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black',
                        os.path.join(tmp,f'still-{i}.png')],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',os.path.join(tmp,'still-%d.png'),
                    '-vf','tile=4x2:padding=4:color=black','-frames:v','1','-q:v','3',
                    os.path.join(HERE,'keyframes.jpg')],check=True)
    print('video',out,'duration',dur)

if __name__=='__main__':
    main()
