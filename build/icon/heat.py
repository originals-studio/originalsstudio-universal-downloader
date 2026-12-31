import numpy as np
from PIL import Image
def hx(s): return np.array([int(s[i:i+2],16) for i in (0,2,4)],float)/255
lin=lambda c:c**2.2
STOPS=[(0,'000000'),(.12,'0d0a1e'),(.28,'4632b0'),(.46,'6a63ea'),(.62,'9cc0ff'),(.74,'86ab4a'),(.82,'a5c878'),(.93,'e6faf5'),(1,'ffffff')]
def ramp(v):
    xs=[a for a,_ in STOPS]; cs=np.array([lin(hx(c)) for _,c in STOPS]); return np.stack([np.interp(v,xs,cs[:,i]) for i in range(3)],-1)
def rr(X,Y,cx,cy,w,h,r): # rounded box distance
    qx=np.abs(X-cx)-w/2+r; qy=np.abs(Y-cy)-h/2+r; return np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
def seg(X,Y,a,b):
    a,b=np.array(a,float),np.array(b,float); d=b-a; t=np.clip(((X-a[0])*d[0]+(Y-a[1])*d[1])/(d@d),0,1); return np.hypot(X-a[0]-t*d[0],Y-a[1]-t*d[1])
def make(kind,n=1024,ss=2,simple=False):
    N=n*ss; y,x=np.mgrid[0:N,0:N]; X=(x+.5)/N*1024; Y=(y+.5)/N*1024
    p=5; b=(np.abs((X-512)/412)**p+np.abs((Y-512)/412)**p)**(1/p); px=1024/N
    mask=np.clip((1-b)*412/px+.5,0,1)
    img=np.zeros((N,N,3))+lin(hx('0a0a0d'))+ (1-Y/1024)[...,None]*lin(hx('26262c'))*.9
    rng=np.random.default_rng(1); grain=(rng.random((n,n)).repeat(ss,0).repeat(ss,1)-.5)*(0 if simple else .05)
    if kind=='E': # the logo's O made of heat
        q=rr(X,Y,512,572,470,322,112); v=np.where(q>0,1-q/168,1+q/112); v=np.clip(v,0,1)**1.25; img=img*(1-np.clip(v*3,0,1))[...,None]+ramp(np.clip(v+grain*(v>.05),0,1))*1.0
        ar=(236,606,104,37)
    if kind=='F': # waves pouring down into a point, as on the start screen
        cy=790; r=np.hypot((X-512)*.82,(Y-cy)); ang=np.clip((cy-Y)/np.maximum(r,1),0,1); w=.5+.5*np.cos((r-60)/98*2*np.pi*.62); v=w*ang**1.3*np.clip(1.15-r/760,0,1)*1.05; img=img*.6+ramp(np.clip(v+grain*(v>.05),0,1)); ar=(300,690,150,40)
    if kind=='G': # nested O's, brightest in the middle
        d=rr(X,Y,512,540,430,300,120); t=d/ 78; w=np.where(d<0,1,.5+.5*np.cos(t*np.pi)); v=w*np.exp(-np.maximum(d,0)/170); v=np.where(d<0,np.clip(.62+(-d)/230,0,1),v); img=img*.6+ramp(np.clip(v+grain*(v>.05),0,1)); ar=(330,640,120,42)
    top,tip,head,sw=ar
    da=np.minimum(np.minimum(seg(X,Y,(512,top),(512,tip)),seg(X,Y,(512-head,tip-head),(512,tip))),seg(X,Y,(512+head,tip-head),(512,tip)))
    sh=np.clip(1-(da-sw)/70,0,1)**2*(.75 if kind!='E' else .85); img*=1-sh[...,None]
    a=np.clip((sw-da)/px+.5,0,1); col=lin(hx('ffffff')) if kind!='G' else lin(hx('ffffff')); img=img*(1-a[...,None])+col*a[...,None]
    edge=np.clip(1-np.abs((1-b)*412-3)/3,0,1)*np.clip(1-Y/700,0,1)*.35; img+=edge[...,None]
    out=np.concatenate([np.clip(img,0,1)**(1/2.2)*255,mask[...,None]*255],-1).astype('uint8')
    return Image.fromarray(out).resize((n,n),Image.LANCZOS)
if __name__=='__main__':
    W=Image.new('RGB',(380,460),(28,28,32)); W.paste((233,233,238),(0,230,380,460))
    for i,k in enumerate('E'):
        im=make(k,512,2)
        for s,(dx,dy) in {220:(0,5),64:(228,20),32:(228,100),20:(270,106)}.items():
            t=im.resize((s,s),Image.LANCZOS)
            for y in (0,230): W.paste(t,(i*380+dx+4,dy+y),t)
    W.save('opt2.png')
