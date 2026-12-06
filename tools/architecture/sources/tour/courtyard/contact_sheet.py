from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
out=Image.new('RGB',(820,1320),'#0d1715'); d=ImageDraw.Draw(out)
deja='/usr/share/fonts/truetype/dejavu/'
def font(n,b=False):return ImageFont.truetype(deja+('DejaVuSans-Bold.ttf' if b else 'DejaVuSans.ttf'),n)
def text(x,y,s,f,c):d.text((x,y),s,font=f,fill=c)
def cv(path,x,y,w,h):
 p=ImageOps.fit(Image.open(path).convert('RGB'),(w,h),Image.Resampling.LANCZOS,centering=(.5,.52))
 m=Image.new('L',(w,h));ImageDraw.Draw(m).rounded_rectangle((0,0,w,h),radius=13,fill=255)
 out.paste(p,(x,y),m)
def card(n,p,x,y):
 cv(p,x,y,371,234)
 text(x,y+249,n,font(22,True),'#f1eedf')
text(32,28,'MELBOURNE STUDIO · CĂN MẪU M01',font(17,True),'#b0cec0')
text(31,66,'Nhà sân trong',font(49,True),'#f1eedf')
text(33,137,'Một tầng, mở trời ở giữa · Hình dựng Blender',font(21),'#aec0b7')
cv(D/'poster.webp',32,187,756,431)
text(33,630,'01 / NGOẠI THẤT',font(16,True),'#b0cec0')
living=D/'living-context.webp'
if not living.exists():living=D/'living.webp'
card('02 / Phòng khách & ăn',living,32,676)
card('03 / Bếp',D/'renders/kitchen.png',417,676)
card('04 / Phòng ngủ',D/'renders/bedroom.png',32,972)
card('05 / Phòng tắm',D/'renders/bath.png',417,972)
text(32,1273,'THIẾT KẾ MINH HỌA · Không mô phỏng một địa chỉ có thật',font(16),'#aec0b7')
out.save(D/'M01-ngoai-that-noi-that.webp',quality=89)
