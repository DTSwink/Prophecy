"""Measure the reference wheel's asymmetries: gain map (composite / estimated scene), inner circle and rim lines by angle."""
import numpy as np, json
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, binary_dilation, binary_fill_holes, map_coordinates
rgb=np.array(Image.open('/home/claude/wheel/ref.png').convert('RGB')).astype(float); L=rgb.mean(2); H,W=L.shape; cx,cy,RO=640,360,216.0
yy,xx=np.mgrid[0:H,0:W]; r=np.hypot(xx-cx,yy-cy)
hp=L-gaussian_filter(L,6)
m=(np.abs(hp)>13)&(r>106)&(r<202); m=binary_dilation(m,iterations=3); m=binary_fill_holes(m)
m|=(yy>322)&(yy<388)&(((xx>382)&(xx<502))|((xx>778)&(xx<902)))   # the side guns reach past the rim
m|=(xx>=795)&(yy>=425)                      # the player's gun and hand
m|=(r<104)&(r>84)                            # inner circle + blue arc, handled separately
Image.fromarray((np.where(m[...,None],[255,0,255],rgb)).astype(np.uint8)).crop((300,20,980,700)).save('/home/claude/wheel/ref_mask.png')
TH=np.arange(0,360,2.0); RR=np.arange(20,300,1.0)
A=np.radians(TH); X=cx+np.outer(RR,np.sin(A)); Y=cy-np.outer(RR,np.cos(A))
pol=map_coordinates(L,[Y,X],order=1,mode='nearest'); pm=map_coordinates(m.astype(float),[Y,X],order=1,mode='nearest')>0.02
w=(~pm).astype(float)
def nsm(v,w,sr,st):
    f=lambda a: gaussian_filter(a,[sr,st],mode=['nearest','wrap'])
    return f(v*w)/np.maximum(f(w),1e-3), f(w)
S,ws=nsm(pol,w,4,4)            # smoothed composite luminance (sigma 4 px radial, 8 deg angular)
S2,_=nsm(pol,w,6,10); S=np.where(ws>0.08,S,S2)
ri=lambda a,b:(RR>=a)&(RR<b)
Bin=gaussian_filter1d((pol*w)[ri(35,84)].sum(0)/np.maximum(w[ri(35,84)].sum(0),1),12,mode='wrap')
Bout=gaussian_filter1d((pol*w)[ri(272,299)].sum(0)/np.maximum(w[ri(272,299)].sum(0),1),12,mode='wrap')
print('scene lum inside hole by angle (every 30deg):',Bin[::15].round(0)); print('scene lum outside by angle:',Bout[::15].round(0))
t=np.clip((RR-84)/(272-84),0,1)[:,None]; B=Bin[None,:]*(1-t)+Bout[None,:]*t
G=S/B
print('\nGAIN = composite / scene estimate.  rows r/Ro, cols angle 0..330 step 30')
print('r/Ro  '+' '.join(f'{a:4d}' for a in range(0,360,30)))
for rr in [.50,.55,.60,.65,.70,.75,.80,.85,.90,.94,.97,1.0,1.03,1.06,1.10,1.15,1.20,1.25]:
    i=int(round(rr*RO-20)); print(f'{rr:4.2f}  '+' '.join(f'{G[i,j]:4.2f}' for j in range(0,180,15)))
np.save('/home/claude/icons/out/refG.npy',G)
# inner white circle by angle: peak above local background
print('\ninner circle line: (peak lum - bg) by angle, radius of peak')
for a in range(0,360,20):
    j=a//2; col=pol[(RR>=94)&(RR<=104),j]; bg=(pol[(RR>=86)&(RR<92),j].mean()+pol[(RR>=106)&(RR<112),j].mean())/2
    print(a, round(col.max()-bg), 'r',RR[(RR>=94)&(RR<=104)][col.argmax()], 'bg',round(bg), end=' | ')
img=np.clip(G[84:,:]/1.4,0,1); Image.fromarray((img*255).astype(np.uint8)).resize((1080,648)).save('/home/claude/wheel/ref_gain.png')
