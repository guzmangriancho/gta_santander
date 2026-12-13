"""Reusable court, terrace and timber roof pieces for Cantabrian bolo palma halls.

Local X follows the long axis. The calling project sets site alignment,
roof profile, seating layout, elevations and circulation thresholds.
"""
import math
import numpy as np
from PIL import Image, ImageDraw

from mortera_iglesia import MATS

MATS.update({k:(col,r,me,tex) for k,col,r,me,tex in [
    ('bp_sand','ffffff',.96,0,'bp_sand'),('bp_blue','4083ab',.87,0,None),('bp_white','f0eee1',.84,0,None),
    ('bp_wood','a47240',.91,0,None),('bp_woodshade','825632',.94,0,None),('bp_pin','d0a56d',.88,0,None),
    ('bp_metal','495256',.52,.30,None),('bp_rail','c6cbd0',.55,.28,None),('bp_stake','78766b',.72,.25,None),
    ('bp_stone','bab8aa',.91,0,None),('bp_step','9e9e96',.91,0,None),('bp_dark','515a5d',.88,0,None),
    ('bp_chair','285a82',.71,0,None),('bp_chair_lt','376b93',.70,0,None),('bp_chair_dark','204769',.72,0,None),
    ('bp_underroof','c0b9aa',.92,0,None),('bp_light','ece9d8',.70,0,None)]})


def maps():
    rng=np.random.default_rng(1819);noise=rng.normal(0,3.9,(256,256,1));a=np.clip(np.array([190,154,106])+noise,0,255).astype('uint8');i=Image.fromarray(a); d=ImageDraw.Draw(i)
    for j in range(2000):
        x,z=rng.integers(0,256,2);v=int(rng.integers(-16,13));d.point((int(x),int(z)),fill=(190+v,154+v,106+v))
    return {'bp_sand':i}


def block(m,mat,x0,x1,y0,y1,z0,z1):
    m.box_outward(mat,((x1+x0)/2,(y1+y0)/2,(z1+z0)/2),(x1-x0,y1-y0,z1-z0))


def floor(m,mat,x0,x1,z0,z1,y):
    m.face(mat,[(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)],normal=(0,1,0))


SEGMENTS={'0':'abcfed','1':'bc','2':'abged','3':'abgcd','4':'fgbc','5':'afgcd','6':'afegcd','7':'abc','8':'abcdefg','9':'abfgcd'}
SEGMENT_LINES=dict(a=[(-1,2),(1,2)],b=[(1,2),(1,0)],c=[(1,0),(1,-2)],d=[(1,-2),(-1,-2)],e=[(-1,-2),(-1,0)],f=[(-1,0),(-1,2)],g=[(-1,0),(1,0)])


def digits_on_floor(m, n,x,z,y):
    # Upright when read from the throwing end (local -x), left-to-right toward +z.
    for j,digit in enumerate(str(n)):
        shift=(j-(len(str(n))-1)/2)*.18
        for line in SEGMENTS[digit]:
            (a,b),(u,v)=SEGMENT_LINES[line];coords=(z+shift+a*.053,z+shift+u*.053,x+b*.053,x+v*.053)
            z0,z1=sorted(coords[:2]);x0,x1=sorted(coords[2:]);floor(m,'bp_white',x0-.012,x1+.012,z0-.012,z1+.012,y)


def court(m,c, *, y, x0=-17., length=34., z=0., width=8., birle=12., gaps=()):
    """Dimensions follow FCB 2022, arts. 7-11. Gaps are (side, x, width) for aisle access."""
    x1=x0+length;z0=z-width/2; z1=z+width/2;ba=x1-birle
    floor(m,'bp_sand',x0,x1,z0,z1,y+.012)
    strip_end=ba-6.8
    floor(m,'bp_blue',x0+.05,strip_end,z-.75,z+.75,y+.020)
    for side in (-1,1):
        a=z+side*.75; floor(m,'bp_white',x0+.05,strip_end,a-.024,a+.024,y+.025)
    for j in range(12,21):
        x=ba-j; m.disc('bp_white',(x,y+.026,z),.123,(0,1,0),20);m.disc('bp_blue',(x,y+.029,z),.086,(0,1,0),18)
        m.disc('bp_stake',(x,y+.031,z),.018,(0,1,0),9);digits_on_floor(m,j,x,z+.34,y+.029)
    radius=1.351/2
    for side in (-1,1):
        a=ba+side*radius;floor(m,'bp_white',a-.025,a+.025,z-radius,z+radius,y+.025)
        a=z+side*radius;floor(m,'bp_white',ba-radius,ba+radius,a-.025,a+.025,y+.025)
    for dx in [-.65,0,.65]:
        for dz in [-.65,0,.65]:
            m.disc('bp_stake',(ba+dx,y+.025,z+dz),.049,(0,1,0),16)
            m.lathe('bp_pin',(ba+dx,y+.030,z+dz),.078,.388,[(0,.55),(.07,.63),(.31,.56),(.56,.81),(.78,.68),(.9,.37),(.96,.53),(1,.30)],12)
    for s in [-1,1]:m.disc('bp_stake',(ba,y+.025,z+s*1.15),.048,(0,1,0),14)
    m.lathe('bp_pin',(ba,y+.030,z-1.15),.070,.265,[(0,.60),(.15,.65),(.67,.43),(1,.31)],10)
    for p in [s for s in (-1,1)]:
        f=z0 if p==-1 else z1; cursor=x0
        for _,a,w in sorted((e for e in gaps if e[0]==p),key=lambda e:e[1])+[(p,x1,0.)]:
            if a-w/2>cursor:
                for model,mat in [(m,'bp_white'),(c,'physics')]:block(model,mat,cursor,a-w/2,y,y+.19,f-.10,f+.10)
                block(m,'bp_wood',cursor,a-w/2,y+.17,y+.23,f-.09,f+.09)
            cursor=a+w/2
    for x in (x0,x1):
        for model,mat in [(m,'bp_wood'),(c,'physics')]:block(model,mat,x-.13,x+.13,y,y+.29,z0-.11,z1+.11)


def tiers(m,c, *, x0,x1,z,y,side, rows=7,tread=.74,rise=.31, seats=.56, aisles=(), seat=True):
    """Stepped stands with smooth collision strips on the actual stair aisles."""
    def bounds(a,b):return tuple(sorted((z+side*a,z+side*b)))
    for j in range(rows):
        hh=y+rise*(j+1); a,b=bounds(j*tread,(j+1)*tread)
        block(m,'bp_stone',x0,x1,y-.05,hh,a,b)
        za,zb=bounds(j*tread-.022,j*tread+.12)
        block(m,'bp_step',x0,x1,hh-.11,hh+.012,za,zb)
        cursor=x0
        for axis in (*[a for a in aisles if x0<a<x1], x1+.65):
            start=min(x1,axis-.65);end=min(x1,axis+.65)
            if start>cursor:block(c,'physics',cursor,start,y-.05,hh,a,b)
            if start>=x1:break
            b0,b1=z+side*j*tread,z+side*(j+1)*tread
            # Two real half steps on the tread; continuous slope for capsule traversal.
            for k in range(2):
                u,v=sorted([b0+(b1-b0)*k/2,b0+(b1-b0)*(k+1)/2]);top=hh+.012-(1-k)*rise/2
                block(m,'bp_dark',start,end,top-.08,top+.018,u,v)
            c.face('physics',[(start,hh-rise,b0),(end,hh-rise,b0),(end,hh,b1),(start,hh,b1)],normal=(0,1,-side*rise/tread))
            cursor=end
        if seat:
            zz=z+side*(j*tread+tread*.53)
            for k,x in enumerate(np.arange(x0+seats/2,x1-seats/5,seats)):
                if any(abs(x-a)<.93 for a in aisles):continue
                mat=['bp_chair','bp_chair','bp_chair_lt','bp_chair_dark'][(k+3*j)%4]
                block(m,mat,x-.205,x+.205,hh+.23,hh+.30,zz-.18,zz+.17)
                t=zz+side*.17
                m.box(mat,(x,hh+.42,t),(.402,.28,.058),dy=0)
                block(m,'bp_metal',x-.06,x+.06,hh,hh+.24,zz-.06,zz+.06)
    for a in aisles:
        if not x0<a<x1:continue
        for s in [-1,1]:
            x=a+s*.63; zs=z+side*rows*tread
            m.beam('bp_rail',(x,y+.89,z),(x,y+rows*rise+.89,zs),.043)
            for k in range(0,rows+1,2):
                xx=z+side*tread*k
                m.beam('bp_rail',(x,y+rise*k,xx),(x,y+rise*k+.89,xx),.038)


def timber_ribs(m, profile, *, x0, x1, bays=10, rib_width=.26, rib_depth=.48, purlins=18):
    """Build laminated arches from a venue's (z,y) section; reused with any profile."""
    xs=np.linspace(x0,x1,bays+1)
    for x in xs:
        for (z,y),(zz,yy) in zip(profile,profile[1:]):
            m.beam('bp_wood',(x,y-.28,z),(x,yy-.28,zz),rib_width,rib_depth)
            m.beam('bp_woodshade',(x-.10,y-.43,z),(x-.10,yy-.43,zz),.035,.050)
    zs=np.linspace(profile[0][0],profile[-1][0],purlins);ys=np.interp(zs,*np.asarray(profile).T)
    for z,y in zip(zs,ys):m.beam('bp_woodshade',(x0,y-.085,z),(x1,y-.085,z),.108,.094)
    for x in xs[1::2]:
        for z in (-4.6,5.7):
            y=float(np.interp(z,*np.asarray(profile).T))-.71
            block(m,'bp_dark',x-.68,x+.68,y-.05,y+.047,z-.09,z+.09)
            block(m,'bp_light',x-.60,x+.60,y-.072,y-.048,z-.06,z+.06)
