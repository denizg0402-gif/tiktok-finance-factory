"""Arka plan dongu varyantlarini uretir (assets/bg_loop_N.mp4).
Yerel olarak bir kez calistirilir; ciktilar repoya commit'lenir.
Actions tarafi sadece bu hazir videolari kullanir."""
import numpy as np, cv2, math, os, subprocess, sys
W,H=540,960; FPS=24; SECS=5; N=FPS*SECS
OUT=os.path.join(os.path.dirname(os.path.dirname(__file__)),"assets")

PALETTES=[
    # (grad_top, grad_bot, blobs[(cx,cy,color,rad)], chart_glow(G,R extra), chart_core)
    dict(top=(60,38,16),bot=(26,14,7),
         blobs=[(0.30,0.28,(150,95,35)),(0.72,0.62,(130,80,28)),(0.5,0.9,(90,120,70))],
         cg=(150,70),cc=(210,40),part=(205,195,175)),      # lacivert + yesil grafik
    dict(top=(90,55,22),bot=(40,22,10),
         blobs=[(0.28,0.3,(180,130,50)),(0.7,0.6,(160,120,45)),(0.5,0.88,(150,140,60))],
         cg=(190,160),cc=(240,120),part=(220,210,190)),    # mavi + camgobegi grafik
    dict(top=(44,42,40),bot=(20,19,18),
         blobs=[(0.3,0.28,(70,110,150)),(0.72,0.62,(60,95,140)),(0.5,0.9,(80,120,160))],
         cg=(170,210),cc=(90,240),part=(170,195,220)),     # antrasit + altin grafik
]

def blurred_disk(radius,sigma,color):
    s=int(radius*2+sigma*6); s+=(s%2==0)
    a=np.zeros((s,s),np.float32); cv2.circle(a,(s//2,s//2),radius,1.0,-1)
    a=cv2.GaussianBlur(a,(0,0),sigma)
    return a[:,:,None]*np.array(color,np.float32)[None,None,:]

def add_sprite(img,spr,cx,cy,scale=1.0):
    h,w=spr.shape[:2]; y0=int(cy-h/2); x0=int(cx-w/2)
    ys0=max(0,y0);xs0=max(0,x0);ys1=min(H,y0+h);xs1=min(W,x0+w)
    if ys1<=ys0 or xs1<=xs0: return
    img[ys0:ys1,xs0:xs1]+=spr[ys0-y0:ys0-y0+(ys1-ys0),xs0-x0:xs0-x0+(xs1-xs0)]*scale

def gen(pi,pal,seed):
    rng=np.random.default_rng(seed)
    ygrad=np.linspace(0,1,H)[:,None]
    top=np.array(pal["top"],np.float32);bot=np.array(pal["bot"],np.float32)
    base=np.repeat((top*(1-ygrad)+bot*ygrad)[:,None,:],W,1)
    grid=np.zeros((H,W),np.float32)
    for gx in range(0,W,65): grid[:,gx:gx+1]=1
    for gy in range(0,H,65): grid[gy:gy+1,:]=1
    base+=grid[:,:,None]*np.array([34,28,18])*0.20
    nn=46; xs=np.linspace(35,W-35,nn)
    st=rng.normal(0.6,1.0,nn); st[0]=0
    ys=np.cumsum(st); ys=(ys-ys.min())/(ys.max()-ys.min()+1e-6)
    cys=(H*0.70)-(ys*H*0.16); chart=np.stack([xs,cys],1).astype(np.int32)
    line=np.zeros((H,W),np.float32); cv2.polylines(line,[chart],False,1.0,3,cv2.LINE_AA)
    glow=cv2.GaussianBlur(line,(0,0),7)
    cg=pal["cg"]; cc=pal["cc"]
    base[:,:,1]+=glow*cg[0]+line*cc[0]; base[:,:,2]+=glow*cg[1]+line*cc[1]
    yy,xx=np.mgrid[0:H,0:W]; d=((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2
    vig=np.clip(1-0.40*d,0,1).astype(np.float32)[:,:,None]
    blobs=[blurred_disk(150,75,c[2]) for c in pal["blobs"]]
    pdot=blurred_disk(2,2.0,pal["part"]); scan=blurred_disk(3,8,(255,255,255))
    P=70; px0=rng.random(P)*W; py0=rng.random(P)*H; pz=rng.random(P); pph=rng.random(P)
    fr=f"/tmp/bgv{pi}"; os.makedirs(fr,exist_ok=True)
    for f in range(N):
        ph=f/N; img=base.copy()
        for i,c in enumerate(pal["blobs"]):
            a=2*math.pi*ph+i*2.1
            add_sprite(img,blobs[i],(c[0]+0.05*math.cos(a))*W,(c[1]+0.05*math.sin(a))*H,0.33)
        for p in range(P):
            y2=(py0[p]-(ph+pz[p])*H*0.6)%H; x2=(px0[p]+6*math.sin(2*math.pi*(ph+pph[p])))%W
            tw=0.4+0.6*(0.5+0.5*math.sin(2*math.pi*(ph*2+pph[p])))
            add_sprite(img,pdot,x2,y2,tw*0.7)
        idx=int(ph*(nn-1)); add_sprite(img,scan,chart[idx][0],chart[idx][1],1.0)
        img*=vig
        cv2.imwrite(f"{fr}/{f:04d}.png",np.clip(img,0,255).astype(np.uint8))
    out=os.path.join(OUT,f"bg_loop_{pi+1}.mp4")
    subprocess.run(["ffmpeg","-y","-framerate",str(FPS),"-i",f"{fr}/%04d.png",
        "-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","veryfast",
        "-crf","20","-pix_fmt","yuv420p","-an",out],capture_output=True,check=True)
    print("uretildi:",out)

if __name__=="__main__":
    os.makedirs(OUT,exist_ok=True)
    for i,pal in enumerate(PALETTES): gen(i,pal,7+i*11)
