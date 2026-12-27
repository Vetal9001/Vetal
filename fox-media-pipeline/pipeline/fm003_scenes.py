"""FM-003 — D.B. Cooper ransom discovery. Original procedural INK NOIR scenes."""
import numpy as np
from PIL import Image, ImageDraw
from ink import CW, CH, font, paper, charcoal, radial, layer

SZ=(CW,CH)
F_TITLE=font("Oswald.ttf",112,"Bold")
F_LABEL=font("SpecialElite-Regular.ttf",48)
F_SMALL=font("SpecialElite-Regular.ttf",34)

def finish(L,cam):
    return dict(layers=[(layer(L,Image.new("L",SZ,255)),1.0)],cam=cam)

def base(rng,val=28):
    L=charcoal(SZ,rng,val,20)
    a=np.asarray(L,np.float32)
    a += radial(SZ,CW*0.52,CH*0.45,CH*0.72,1.8)*18
    return Image.fromarray(np.clip(a,0,255).astype(np.uint8))

def label(d,main,sub=None):
    d.text((CW/2,CH*0.13),main,font=F_TITLE,fill=218,anchor="mm",stroke_width=2,stroke_fill=24)
    if sub:d.text((CW/2,CH*0.19),sub,font=F_SMALL,fill=155,anchor="mm")

def s01_river_money(rng):
    L=base(rng,25);d=ImageDraw.Draw(L)
    d.polygon([(0,1100),(CW,980),(CW,CH),(0,CH)],fill=72)
    for k in range(10):
        y=1230+k*105;d.line([(0,y+rng.integers(-18,18)),(CW,y+rng.integers(-18,18))],fill=94+k*5,width=3)
    d.polygon([(0,820),(CW,760),(CW,1040),(0,1120)],fill=38)
    for x in range(-100,CW+200,150):
        y=920+rng.integers(-80,80);d.arc((x,y,x+240,y+70),0,180,fill=105,width=4)
    for x,y,ang in [(340,1530,-8),(650,1650,5),(850,1430,-4)]:
        card=Image.new("L",(300,150),155);cd=ImageDraw.Draw(card)
        cd.rectangle((8,8,292,142),outline=30,width=6);cd.ellipse((118,35,182,115),outline=50,width=4)
        cd.text((150,75),"$20",font=F_SMALL,fill=25,anchor="mm")
        card=card.rotate(ang,expand=True,resample=Image.BICUBIC);L.paste(card,(x-card.width//2,y-card.height//2))
    label(d,"THE RANSOM","A discovery on the Columbia River")
    return finish(L,((650,1450,1.0),(660,1300,1.28)))

def s02_serials(rng):
    L=paper(SZ,rng,base=188);d=ImageDraw.Draw(L)
    d.rectangle((115,420,CW-115,1850),fill=206,outline=35,width=9)
    d.text((CW/2,540),"EVIDENCE RECORD",font=F_TITLE,fill=24,anchor="mm")
    d.line((190,650,CW-190,650),fill=70,width=5)
    for i,txt in enumerate(["$20 BANKNOTE","SERIAL NUMBER","MATCHED TO RANSOM","1980 RECOVERY"]):
        y=820+i*205;d.text((210,y),txt,font=F_LABEL,fill=38);d.line((210,y+80,CW-210,y+80),fill=125,width=2)
    d.ellipse((185,965,CW-180,1170),outline=168,width=9)
    d.text((CW/2,1680),"THE SERIALS MATCHED",font=F_TITLE,fill=30,anchor="mm")
    return finish(L,((650,1200,1.0),(650,1120,1.18)))

def s03_ticket(rng):
    L=base(rng,24);d=ImageDraw.Draw(L)
    d.rectangle((180,650,CW-180,1660),fill=196,outline=24,width=10)
    d.text((CW/2,800),"NORTHWEST ORIENT",font=F_TITLE,fill=24,anchor="mm")
    d.text((CW/2,990),"FLIGHT 305",font=F_TITLE,fill=35,anchor="mm")
    d.line((260,1100,CW-260,1100),fill=55,width=5)
    d.text((CW/2,1260),"PORTLAND  →  SEATTLE",font=F_LABEL,fill=35,anchor="mm")
    d.text((CW/2,1450),"PASSENGER: DAN COOPER",font=F_SMALL,fill=45,anchor="mm")
    label(d,"NOVEMBER 1971")
    return finish(L,((650,1180,1.0),(650,1180,1.24)))

def s04_demand(rng):
    L=base(rng,22);d=ImageDraw.Draw(L)
    d.rectangle((120,480,CW-120,1830),outline=95,width=8)
    for x in range(210,CW-150,210):
        d.rectangle((x,650,x+120,940),outline=120,width=6);d.line((x+60,960,x+60,1580),fill=60,width=8)
    d.rectangle((260,1180,CW-260,1510),fill=55,outline=125,width=6)
    d.text((CW/2,1280),"4 PARACHUTES",font=F_TITLE,fill=220,anchor="mm")
    d.text((CW/2,1420),"$200,000",font=F_TITLE,fill=220,anchor="mm")
    label(d,"THE DEMAND")
    return finish(L,((650,1150,1.0),(650,1150,1.15)))

def s05_aircraft(rng):
    L=base(rng,18);d=ImageDraw.Draw(L)
    for _ in range(120):
        x=rng.integers(0,CW);y=rng.integers(250,1450);d.ellipse((x,y,x+3,y+3),fill=130)
    pts=[(170,1050),(380,990),(520,930),(690,930),(850,1010),(1110,1040),(1150,1100),(850,1090),(680,1190),(600,1170),(640,1080),(390,1090),(170,1050)]
    d.polygon(pts,fill=178);d.polygon([(530,980),(420,820),(590,910),(760,940)],fill=125);d.polygon([(790,1010),(910,870),(880,1040)],fill=125)
    d.text((CW/2,1530),"SOMEWHERE BETWEEN SEATTLE AND RENO",font=F_SMALL,fill=170,anchor="mm")
    label(d,"THE JUMP")
    return finish(L,((650,1050,1.0),(650,980,1.22)))

def s06_riverbank(rng):
    L=base(rng,25);d=ImageDraw.Draw(L)
    d.polygon([(0,1000),(CW,920),(CW,CH),(0,CH)],fill=78)
    d.ellipse((600,1550,740,1690),fill=10);d.rectangle((650,1670,690,1970),fill=10)
    d.line((660,1750,520,1870),fill=10,width=35);d.line((685,1750,800,1870),fill=10,width=35)
    d.ellipse((510,1840,840,1910),outline=160,width=6);d.line((150,1990,CW-150,1990),fill=135,width=5)
    label(d,"1980","A family on the Columbia River")
    return finish(L,((650,1500,1.0),(650,1390,1.2)))

def s07_recovered_bills(rng):
    L=paper(SZ,rng,base=184);d=ImageDraw.Draw(L)
    for i in range(4):
        y=670+i*235;d.rectangle((210,y,CW-210,y+145),fill=198,outline=35,width=7)
        d.text((270,y+70),"$20",font=F_TITLE,fill=35,anchor="lm")
        d.text((CW-260,y+70),f"SERIAL  0{i+3}  •  MATCH",font=F_SMALL,fill=50,anchor="rm")
    d.text((CW/2,1750),"ABOUT $5,800 RECOVERED",font=F_TITLE,fill=30,anchor="mm")
    return finish(L,((650,1250,1.0),(650,1350,1.16)))

def s08_missing_money(rng):
    L=base(rng,25);d=ImageDraw.Draw(L)
    d.text((CW/2,700),"$200,000",font=F_TITLE,fill=205,anchor="mm");d.line((260,820,CW-260,820),fill=135,width=6)
    d.text((CW/2,1050),"ABOUT $5,800",font=F_TITLE,fill=210,anchor="mm")
    d.text((CW/2,1210),"RECOVERED",font=F_LABEL,fill=170,anchor="mm")
    d.rectangle((230,1400,CW-230,1650),outline=150,width=7)
    d.text((CW/2,1520),"THE REST: UNACCOUNTED FOR",font=F_SMALL,fill=210,anchor="mm")
    label(d,"ONLY A FRACTION")
    return finish(L,((650,1150,1.0),(650,1150,1.16)))

def s09_casefile(rng):
    L=paper(SZ,rng,base=185);d=ImageDraw.Draw(L)
    d.rectangle((130,350,CW-130,1930),outline=28,width=10)
    d.text((CW/2,500),"NORJAK CASE FILE",font=F_TITLE,fill=25,anchor="mm")
    rows=["IDENTITY: UNKNOWN","RANSOM: PARTIALLY RECOVERED","FATE: UNKNOWN","SERIALS: CONFIRMED"]
    for i,row in enumerate(rows):
        y=780+i*220;d.text((210,y),row,font=F_LABEL,fill=40);d.line((210,y+95,CW-210,y+95),fill=115,width=3)
    d.text((CW/2,1740),"EVIDENCE IS NOT THE ENDING",font=F_SMALL,fill=45,anchor="mm")
    return finish(L,((650,1180,1.0),(650,1180,1.17)))

def s10_end(rng):
    L=charcoal(SZ,rng,18,14);d=ImageDraw.Draw(L)
    d.text((CW/2,850),"DARK",font=F_TITLE,fill=220,anchor="mm")
    d.text((CW/2,1030),"TRACE",font=F_TITLE,fill=190,anchor="mm")
    d.line((280,1160,CW-280,1160),fill=125,width=5)
    d.text((CW/2,1320),"CASE 003  •  D.B. COOPER",font=F_SMALL,fill=155,anchor="mm")
    d.text((CW/2,1500),"FOLLOW THE EVIDENCE",font=F_LABEL,fill=205,anchor="mm")
    return finish(L,((650,1150,1.0),(650,1150,1.02)))

SCENES=[(s01_river_money,None),(s02_serials,None),(s03_ticket,None),(s04_demand,None),(s05_aircraft,None),(s06_riverbank,None),(s07_recovered_bills,None),(s08_missing_money,None),(s09_casefile,None),(s10_end,None)]
STORYBOARD=[
 ("01 Ransom found","Weathered banknotes half-buried in a Columbia River sandbank; camera pushes toward the evidence.","Slow push-in; no title card before the first evidence image."),
 ("02 Serial match","Macro evidence sheet and a serial-number comparison; one red circle marks the match.","Tight push-in and short hold on the matching evidence."),
 ("03 Ticket","Period airline ticket: Northwest Orient, Flight 305, Portland to Seattle, passenger Dan Cooper.","Ticket slides into frame; restrained paper texture."),
 ("04 Demand","Aircraft cabin silhouette; four parachutes and $200,000 appear as evidence labels.","Quick punch-in on the two demands."),
 ("05 The jump","Night sky and aircraft silhouette; no invented landing scene.","Camera tracks past the aircraft then holds on empty darkness."),
 ("06 Discovery","Riverbank reconstruction with a distant family silhouette; no identifiable child depiction.","Slow tilt toward the buried bills."),
 ("07 Recovered amount","Decayed $20 bills with serial labels; amount shown as approximate.","Serial marks appear one by one."),
 ("08 Missing remainder","Comparison of original ransom and small recovered portion.","Hold on the unaccounted-for remainder."),
 ("09 Case file","Evidence board separates confirmed serial match from unknown identity and fate.","Labels type in; do not assert a survival/death theory."),
 ("10 End card","DARK TRACE end card; no NOCT model until the approved current character asset is integrated.","Short settle; no long logo preamble.")
]
