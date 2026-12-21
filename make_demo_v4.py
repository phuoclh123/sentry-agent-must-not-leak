#!/usr/bin/env python3
"""Build demo-v4.mp4 (2-3 min, burned-in English captions) from existing evidence assets.
No Sentry UI is simulated: charts/diagrams are labelled as generated from benchmark-results.json.
Real Sentry UI screenshots are captured separately via the logged-in browser.
"""
from PIL import Image, ImageDraw, ImageFont
import os, subprocess, textwrap, shutil

BASE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(BASE, ".demo-v4-frames")
W, H, CAP_H = 1280, 720, 104
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def font(size, bold=True):
    return ImageFont.truetype(FONT if bold else FONT_R, size)

def wrap(draw, text, fnt, max_w):
    lines=[]
    for para in text.split("\n"):
        words=para.split(); cur=""
        for w in words:
            t=(cur+" "+w).strip()
            if draw.textlength(t, font=fnt) <= max_w: cur=t
            else: lines.append(cur); cur=w
        if cur: lines.append(cur)
    return lines

def caption_bar(img, text):
    d=ImageDraw.Draw(img)
    d.rectangle([0,H-CAP_H,W,H], fill=(18,16,38))
    f=font(30)
    lines=wrap(d,text,f,W-80)[:2]
    y=H-CAP_H+14
    for line in lines:
        x=(W-d.textlength(line,font=f))/2
        d.text((x,y),line,font=f,fill=(255,255,255))
        y+=38
    return img

def image_scene(path, caption):
    img=Image.new("RGB",(W,H),(255,255,255))
    src=Image.open(os.path.join(BASE,path)).convert("RGB")
    src.thumbnail((W-40,H-CAP_H-30))
    img.paste(src,((W-src.width)//2,(H-CAP_H-src.height)//2))
    return caption_bar(img,caption)

def text_scene(title, bullets, caption, dark=False):
    bg=(24,20,48) if dark else (255,255,255)
    fg=(255,255,255) if dark else (24,24,32)
    sub=(205,200,235) if dark else (70,72,88)
    img=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(img)
    f=font(46); lines=wrap(d,title,f,W-140); y=58
    for line in lines:
        d.text(((W-d.textlength(line,font=f))/2,y),line,font=f,fill=fg); y+=58
    y+=22; bf=font(31,False)
    for b in bullets:
        for i,line in enumerate(wrap(d,b,bf,W-220)):
            prefix="• " if i==0 else "  "
            d.text((110,y),prefix+line,font=bf,fill=sub); y+=42
        y+=10
    return caption_bar(img,caption)

scenes=[
 (image_scene("cover.png","AI agents need observability. But tracing can expose the secrets you are trying to protect."),12),
 (image_scene("architecture.png","Naive tracing attached the prompt, tool result, and reply to spans. The fixed arm sends commitments, then scrubs and asserts."),18),
 (text_scene("One clean run told the story",[
   "naive-clean-v1: tool OK, score issued, model reply leaked nothing.",
   "Yet its outbound Sentry envelope contained 3 planted secrets.",
   "No attacker was needed: prompt logging was the leak.",
   "fixed-clean-v1: same scenario, 0 secrets in the outbound envelope.",
 ],"The clean run is the debugging story: output looked safe, the trace was not."),22),
 (image_scene("infographic-hero.png","Across 36 paired runs on a real model, leaks fell from 18 of 18 to 0 of 18."),18),
 (image_scene("evidence-1-leaks.png","Leaks were counted in the exact outbound Sentry payload, not guessed from the agent output."),15),
 (image_scene("evidence-4-by-scenario.png","Every naive scenario leaked, including clean. No fixed scenario did."),15),
 (image_scene("evidence-2-tokens.png","Input tokens fell 75 percent, from 7,482 to 1,870 across 18 runs per arm."),15),
 (image_scene("evidence-3-retry.png","Retry-storm input tokens fell 92.9 percent: one commitment-only call replaced full-context retries."),15),
 (image_scene("evidence-5-latency.png","Honest limit: median latency improved only 11 percent, and p95 did not improve."),15),
 (text_scene("Reproduce it",[
   "36 runs = 6 scenarios × 3 variants × 2 arms, paired.",
   "Model: upstage/solar-mini-4-5-free, temperature 0, actual cost $0.00.",
   "All sealed values are fake. Charts are generated from benchmark-results.json.",
   "Code and one-command benchmark: github.com/phuoclh123/sentry-agent-must-not-leak",
 ],"Keep the debugging signal. Do not ship the secret with it.",dark=True),18),
]

if os.path.isdir(TMP): shutil.rmtree(TMP)
os.makedirs(TMP)
concat=[]
for i,(img,dur) in enumerate(scenes):
    p=os.path.join(TMP,f"scene-{i:02d}.png"); img.save(p)
    concat += [f"file '{p}'", f"duration {dur}"]
concat.append(f"file '{os.path.join(TMP,f'scene-{len(scenes)-1:02d}.png')}'")
list_path=os.path.join(TMP,"concat.txt")
open(list_path,"w").write("\n".join(concat)+"\n")
out=os.path.join(BASE,"demo-v4.mp4")
subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",list_path,
 "-vf","fps=30,format=yuv420p","-t",str(sum(d for _,d in scenes)),"-c:v","libx264","-preset","medium","-crf","20",
 "-movflags","+faststart",out],check=True,capture_output=True,text=True)
print(out, "duration_s", sum(d for _,d in scenes))
