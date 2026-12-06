"""Original periodic material maps; generated and packed into the Blender file."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
p=Path(__file__).resolve().parent/'textures';p.mkdir(exist_ok=True)
n=512
y,x=np.mgrid[:n,:n]/n
r=np.random.default_rng(2923)
def field(w,h):
    a=r.random((h+1,w+1)); a[-1]=a[0]; a[:,-1]=a[:,0]
    return np.array(Image.fromarray((a*255).astype(np.uint8)).resize((n,n),Image.Resampling.BICUBIC))/255-.5
def save(name,c,noise):
    rgb=np.clip(np.array(c)[None,None,:]+noise[:,:,None],0,255).astype('uint8')
    Image.fromarray(rgb).save(p/(name+'.jpg'),quality=89)
f=field(18,18)*.4+field(4,4)*.6
g=r.normal(0,1,(n,n))
save('stone',[186,169,144],f*28+g*2.2+2.0*np.sin(np.pi*2*(y*22+f*.75)))
save('brick',[161,114,93],f*39+g*3+field(10,140)*14)
save('plaster',[225,217,199],f*14+g*1.5)
oak=field(10,2)*.7+field(60,4)*.3
save('oak',[156,111,72],oak*43+g*1.5+3.7*np.sin(np.pi*2*(x*39+oak*.9))+3*np.sin(np.pi*2*(x*92+oak)))
save('fabric',[193,178,155],f*13+g*3+2*np.sin(x*np.pi*2*128)*np.sin(y*np.pi*2*128))
save('rug',[176,162,139],f*12+g*4+3*np.sin(x*np.pi*2*128)+2*np.sin(y*np.pi*2*128))
save('tile',[186,173,155],f*21+g*1.2)
save('soil',[113,98,75],f*22+g*4)
