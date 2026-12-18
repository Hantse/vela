"""Generate the printable vector targets. Requires reportlab and opencv-python-headless."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
from math import sin,cos,pi
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
import cv2 as cv
cv.setNumThreads(2)
out=Path(__file__).resolve().parent
out.mkdir(exist_ok=True,parents=True)
file=out/'vela-targets-a4.pdf'
c=canvas.Canvas(str(file),pagesize=A4, pageCompression=1, invariant=1)
c.setTitle('Vela | Turntable targets and camera calibration')
c.setAuthor('Vela')
D=cv.aruco.getPredefinedDictionary(cv.aruco.DICT_4X4_50)
def txt(x,y,text,size=10,b=False,col='#162326',align='l'):
    c.setFont('Helvetica-Bold' if b else 'Helvetica',size)
    c.setFillColor(HexColor(col))
    {'l':c.drawString,'r':c.drawRightString,'c':c.drawCentredString}[align](x*mm,(297-y)*mm,text)
def line(x,y,xx,yy,col='#202523',w=.18):
    c.setLineWidth(w*mm)
    c.setStrokeColor(HexColor(col))
    c.line(x*mm,(297-y)*mm,xx*mm,(297-yy)*mm)
def circle(x,y,r,col,w):
    c.setLineWidth(w*mm)
    c.setStrokeColor(HexColor(col))
    c.circle(x*mm,(297-y)*mm,r*mm)
def rect(x,y,w,h):
    c.setFillGray(0)
    c.rect(x*mm,(297-y-h)*mm,w*mm,h*mm,fill=1,stroke=0)
def header(n,title,info):
    txt(15,16,'VELA     /     PHOTOGRAMMETRY',10,True,'#ac3f16')
    txt(195,16,'TARGETS    /    0'+str(n)+'    /    02',9,True,align='r')
    line(15,20,195,20)
    txt(15,31,title,20,True)
    txt(15,39,info)
    line(15,262,195,262,'#959e9e')
    txt(15,269,'A4     /     100 %',10,True)
    txt(15,276,'Turn off fit to page.',9)
    txt(15,281,'Measure the line before cutting.',9)
    line(94,276,194,276)
    for i in range(11):line(94+10*i,276,94+10*i,276-(4 if i%5==0 else 2))
    txt(144,283,'100 mm between the outer marks',9,align='c')
header(1,'Turntable markers','Ø 174 mm disc for the Vela Ø 210 mm turntable     /     Use removable matte stock.')
cx,cy=105,136
circle(cx,cy,87,'#777777',.16)
circle(cx,cy,54,'#cccccc',.18)
circle(cx,cy,11,'#767676',.18)
for dx,dy in [(1,0),(0,1)]:
    line(cx-dx*14,cy-dy*14,cx+dx*14,cy+dy*14,'#848484',.15)
    for f in (1,-1):line(cx+dx*88*f,cy+dy*88*f,cx+dx*91*f,cy+dy*91*f)
for i in range(12):
    a=2*pi*i/12
    x=cx+70*sin(a)
    y=cy-70*cos(a)
    tag=cv.aruco.generateImageMarker(D,i,60).reshape(6,10,6,10)[:,5,:,5]
    rect(x-9,y-9,18,18)
    c.setFillGray(1)
    cells=c.beginPath()
    for j in range(6):
        for k in range(6):
            if tag[j,k]: cells.rect((x-9+3*k)*mm,(297-(y-9+3*j)-3)*mm,3*mm,3*mm)
    c.drawPath(cells,fill=1,stroke=0,fillMode=1)
    txt(cx+48*sin(a),cy-48*cos(a)+1,str(i).zfill(2),7,True,'#898989','c')
txt(15,236,'01    CUT AND FIT',9,True,'#ac3f16')
txt(15,242,'Cut out the disc and Ø 22 mm centre hole. Align it with the centre bolt. Leave an 18 mm margin all around.',9)
txt(15,251,'02    CHECK THE SCALE',9,True,'#ac3f16')
txt(15,257,'ArUco 4x4_50, 18 mm squares. Measure centre to centre from marker 00 to 06. The nominal distance is 140 mm.',9)
c.showPage()
header(2,'Camera calibration','Removable chessboard     /     Mount this page on a flat, rigid backing with a matte surface.')
for j in range(7):
    for k in range(10):
        if (j+k)%2==0:rect(25+16*k,75+16*j,16,16)
txt(105,211,'10 × 7 squares of 16 mm     /     9 × 6 inner corners     /     Pattern size 160 × 112 mm',11,True,align='c')
txt(15,228,'01    CAPTURE',9,True,'#ac3f16')
txt(15,235,'Keep the turntable still. Move and tilt the board, keeping all 54 corners in the frame.',10)
txt(15,242,'Use the same fixed focus and resolution for calibration and scanning.',10)
txt(15,251,'02    DIMENSIONS',9,True,'#ac3f16')
txt(15,257,'Measure the printed pattern. Enter the actual square size in the calibration panel.',10)
c.showPage()
c.save()


# Vector preview in the public build guide. The PDF above is the print master.
preview = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 270 154">',
           '<g fill="white" stroke="#babbb5"><rect x="113" y="12" width="156" height="130"/>'
           '<circle cx="77" cy="77" r="76.5"/><circle cx="77" cy="77" r="10" fill="#f6f5ef"/></g>']
for j in range(7):
    for k in range(10):
        if (j + k) % 2 == 0:
            preview.append(f'<path d="M{161+k*10} {42+j*10}h10v10h-10z"/>')
for i in range(12):
    a=2*pi*i/12
    data=cv.aruco.generateImageMarker(D,i,60).reshape(6,10,6,10)[:,5,:,5]
    preview.append(f'<g transform="translate({69+61*sin(a):.2f} {69-61*cos(a):.2f}) scale(2.667)">')
    preview.append('<path d="M0 0h6v6H0z"/>')
    for j,k in zip(*data.nonzero()):
        preview.append(f'<path fill="white" d="M{k} {j}h1v1h-1z"/>')
    preview.append('</g>')
preview.append('</svg>')
(out.parent/'site/assets').mkdir(exist_ok=True,parents=True)
(out.parent/'site/assets/targets.svg').write_text(''.join(preview)+'\n',encoding='utf-8')
