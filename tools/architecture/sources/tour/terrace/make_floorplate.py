"""Create the labelled editorial floorplate from the actual Blender overhead render."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D=Path(__file__).resolve().parent
W,H=1040,1430
im=Image.new('RGB',(W,H),'#101916')
d=ImageDraw.Draw(im)
fontroot='/usr/share/fonts/truetype/dejavu/'
def font(n,size):return ImageFont.truetype(fontroot+n,size)
small=font('DejaVuSans.ttf',17); tiny=font('DejaVuSans.ttf',14); name=font('DejaVuSans-Bold.ttf',22); heading=font('DejaVuSerif.ttf',55)
bright='#E9E9DE'; sub='#CAD0BE'; accent='#D5AB76'; line='#647969'
d.text((49,26),'M E L B O U R N E   S T U D I O   /   0 2',font=small,fill=accent)
d.text((48,49),'Arden Terrace',font=heading,fill=bright)
d.text((51,120),'MẶT BẰNG CẮT MÁI TỪ MÔ HÌNH BLENDER',font=small,fill=sub)
d.line((48,155,993,155),fill=line,width=2)
base=Image.open(D/'06-cutaway-clean.webp').convert('RGB')
crop=(219,10,543,1208); preview=base.crop(crop)
dx,dy=361,168
im.paste(preview,(dx,dy))
# Attach each text line to the room feature on the original render.
ann=[
 ('right','01','Vườn sau','Bồn rau, cây và hiên gỗ',488,97),
 ('right','02','Phòng khách','Sofa, thảm và cửa kính',475,326),
 ('left','03','Bếp','Đảo bếp và tủ một vế',288,466),
 ('right','04','Bàn ăn','Bốn ghế, đèn treo',433,451),
 ('left','05','Phòng tắm','Bồn, vòi mưa, lavabo',297,600),
 ('left','06','Phòng làm việc','Bàn viết và giường ghế',297,764),
 ('right','07','Hành lang','Trục đi xuyên nhà',479,842),
 ('left','08','Phòng ngủ','Giường đôi, tủ và lò sưởi',300,951),
 ('right','09','Hiên trước','Gạch tessellation và cổng sắt',468,1115),
]
for side,n,title,detail,ox,oy in ann:
 x,y=ox-crop[0]+dx,oy-crop[1]+dy
 if side=='left':
  tx=49;ep=325;inner=dx+14
 else:
  tx=743;ep=719;inner=dx+preview.width-14
 t_y=y-14
 d.line([(ep,y),(inner,y),(x,y)],fill=accent,width=2)
 d.ellipse((x-4,y-4,x+4,y+4),fill=accent)
 d.text((tx,t_y-23),n,font=tiny,fill=accent)
 d.text((tx,t_y),title,font=name,fill=bright)
 d.text((tx,t_y+33),detail,font=tiny,fill=sub)
d.line((48,1380,993,1380),fill=line,width=2)
d.text((51,1393),'Một tầng  •  Tỷ lệ mô hình khoảng 5,5 × 17,6 m  •  Thiết kế minh họa, không phải hồ sơ thi công',font=small,fill=sub)
im.save(D/'arden-mat-bang.jpg',quality=95,subsampling=0)
