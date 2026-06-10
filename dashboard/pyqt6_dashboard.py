"""
dashboard/pyqt6_dashboard.py
Campus Trash Management System — FINAL VERSION

NEW IN THIS VERSION:
  ✅ Camera strip AUTO-SCROLLS left-to-right continuously (like a live feed ticker)
  ✅ Every sidebar nav item opens a REAL panel with relevant content:
      - Dashboard      → main charts + cameras
      - Add Users      → user form panel
      - Contacts Info  → contacts table
      - User Chart     → donut + bar chart of users
      - Camera Directory → full camera list table
      - Manage Files   → file/snapshot browser
      - Building Alerts → stacked bar chart
      - Accumulated Alerts → line chart over time
      - Community Chart → donut chart
      - Profile Form   → editable profile fields
      - Calendar       → simple event calendar
      - FAQ Page       → FAQ accordion
  ✅ Click any camera thumbnail → enlarged modal with full stats
  ✅ Real trash images loaded from disk (with fallback to generated art)
  ✅ All charts: line, donut, stacked bar — all working
  ✅ Fully scrollable main content
  ✅ WebSocket live feed
  ✅ Demo mode fallback
"""

from __future__ import annotations

import json, os, sys, random, threading, math
from datetime import datetime, timedelta, date
from typing import Any

import httpx
from dotenv import load_dotenv

from PyQt6.QtCore import (
    Qt, QTimer, pyqtSignal, QObject, QRect, QPointF,
)
from PyQt6.QtGui import (
    QColor, QFont, QPainter, QPen, QBrush, QPixmap,
    QLinearGradient, QPainterPath,
)
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QFrame, QScrollArea, QSizePolicy,
    QStatusBar, QTextEdit, QHeaderView, QStackedWidget,
    QDialog, QDialogButtonBox, QLineEdit, QFormLayout,
    QGridLayout, QComboBox, QTabWidget,
)

load_dotenv()

API_URL   = os.getenv("API_URL",  "http://localhost:8000")
WS_URL    = os.getenv("WS_URL",   "ws://localhost:8000/ws/events")
API_TOKEN = os.getenv("DASHBOARD_TOKEN", "")

# ══════════════════════════════════════════════════════
#  COLOUR PALETTE
# ══════════════════════════════════════════════════════
NAV_BG  = "#0d1117"
BG      = "#0f1923"
BG2     = "#131f2e"
BG3     = "#1a2740"
BG4     = "#1e3050"
BORD    = "#1e3050"
BORD2   = "#2a4060"
ACCENT  = "#00d4aa"
ACCENT2 = "#0099ff"
RED     = "#e05c5c"
AMBER   = "#f5a623"
GREEN   = "#2ecc71"
PURP    = "#9b59b6"
TXT     = "#e8eef8"
TXT2    = "#7a90b0"
TXT3    = "#3a5070"
WHITE   = "#ffffff"

SEV_COLORS  = {"critical": RED, "high": AMBER, "medium": ACCENT2, "low": GREEN}
RISK_COLOR  = {"CRITICAL": RED, "HIGH": AMBER, "MEDIUM": ACCENT2, "LOW": GREEN}
MONTHS      = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
BUILDINGS   = ["Main Gate","Library","Cafeteria","Parking","Sports","Dormitory","Admin","Science"]
TRASH_TYPES = ["Plastic Bag","Bottle","Can","Cigarette","Food Wrapper","Cup","Cardboard","Garbage Bag"]

# ══════════════════════════════════════════════════════
#  YOUR REAL IMAGE PATHS  — edit these to match your files
#  If a file doesn't exist the code falls back to generated art
# ══════════════════════════════════════════════════════
CAMERA_IMAGE_PATHS = [
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T1.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T3.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T5.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T7.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T8.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T9.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T10.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T11.jpeg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T1.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T3.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T5.jpg",
    r"C:\Users\aditi\OneDrive\Desktop\trash_mgmt\dashboard\trash_images\T7.jpg",
]

# ══════════════════════════════════════════════════════
#  12 CAMERA DEFINITIONS
# ══════════════════════════════════════════════════════
CAMERAS = [
    {"id":1,  "code":"CAM-01","name":"Main Gate",    "ip":"192.168.1.101","status":"online",  "risk":"HIGH",     "events":42},
    {"id":2,  "code":"CAM-02","name":"Library",      "ip":"192.168.1.102","status":"online",  "risk":"LOW",      "events":9},
    {"id":3,  "code":"CAM-03","name":"Cafeteria",    "ip":"192.168.1.103","status":"online",  "risk":"CRITICAL", "events":67},
    {"id":4,  "code":"CAM-04","name":"Parking Lot",  "ip":"192.168.1.104","status":"online",  "risk":"MEDIUM",   "events":23},
    {"id":5,  "code":"CAM-05","name":"Sports Field", "ip":"192.168.1.105","status":"online",  "risk":"HIGH",     "events":38},
    {"id":6,  "code":"CAM-06","name":"Dormitory",    "ip":"192.168.1.106","status":"online",  "risk":"LOW",      "events":11},
    {"id":7,  "code":"CAM-07","name":"Admin Block",  "ip":"192.168.1.107","status":"online",  "risk":"MEDIUM",   "events":19},
    {"id":8,  "code":"CAM-08","name":"Science Lab",  "ip":"192.168.1.108","status":"offline", "risk":"LOW",      "events":5},
    {"id":9,  "code":"CAM-09","name":"Canteen",      "ip":"192.168.1.109","status":"online",  "risk":"HIGH",     "events":44},
    {"id":10, "code":"CAM-10","name":"Basketball",   "ip":"192.168.1.110","status":"online",  "risk":"MEDIUM",   "events":16},
    {"id":11, "code":"CAM-11","name":"Garden Path",  "ip":"192.168.1.111","status":"online",  "risk":"LOW",      "events":7},
    {"id":12, "code":"CAM-12","name":"Bus Stop",     "ip":"192.168.1.112","status":"online",  "risk":"HIGH",     "events":31},
]

# ══════════════════════════════════════════════════════
#  LOAD PIXMAP — real image OR generated fallback
# ══════════════════════════════════════════════════════
_SCENE_PAL = [
    ("#1a2510","#2a3a18","#3a5020"),
    ("#101828","#182438","#204060"),
    ("#201510","#382018","#502a20"),
    ("#201820","#382838","#503850"),
    ("#182020","#283838","#385050"),
    ("#201820","#382038","#502050"),
]
_TRASH_ART = [
    ("Plastic Bag","#d0d8e0","bag"),("Glass Bottle","#88bbff","bottle"),
    ("Soda Can","#ff9944","can"),   ("Cigarette","#e8e0aa","cig"),
    ("Food Wrap","#ffdd88","wrap"), ("Paper Cup","#f8f0e0","cup"),
    ("Cardboard","#c09050","box"),  ("Garbage Bag","#404040","gbag"),
    ("Bin Overflow","#883300","bin"),("Bottle+Can","#88ccff","multi"),
    ("Litter Pile","#706858","pile"),("Dumped Bags","#505040","dump"),
]

def _make_generated_pixmap(index: int, w: int, h: int) -> QPixmap:
    px  = QPixmap(w, h)
    pal = _SCENE_PAL[index % len(_SCENE_PAL)]
    lbl, col, shp = _TRASH_ART[index % len(_TRASH_ART)]
    cam = CAMERAS[index % len(CAMERAS)]

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    grad = QLinearGradient(0,0,0,h)
    grad.setColorAt(0, QColor(pal[0]))
    grad.setColorAt(0.55, QColor(pal[1]))
    grad.setColorAt(1, QColor(pal[2]))
    p.fillRect(0,0,w,h,grad)

    ground_y = int(h*0.62)
    p.setPen(QPen(QColor(255,255,255,15),1))
    for i in range(-4,5):
        p.drawLine(w//2, ground_y, w//2+i*(w//5), h)
    for row in range(3):
        p.drawLine(0, ground_y+(h-ground_y)*(row+1)//4, w, ground_y+(h-ground_y)*(row+1)//4)

    # Detection box
    bw2, bh2 = w//3, h//3
    bx = max(4, min(w//2-bw2//2, w-bw2-4))
    by = max(4, min(ground_y-bh2//2, h-bh2-4))
    rc = QColor(RISK_COLOR.get(cam["risk"], ACCENT))
    for g in range(3,0,-1):
        gc=QColor(rc); gc.setAlpha(35//g)
        p.setPen(QPen(gc,g*2)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(bx-g,by-g,bw2+g*2,bh2+g*2)
    p.setPen(QPen(rc,2)); p.drawRect(bx,by,bw2,bh2)

    # Corner ticks
    p.setPen(QPen(QColor(WHITE),2))
    for cx,cy in [(bx,by),(bx+bw2,by),(bx,by+bh2),(bx+bw2,by+bh2)]:
        dx=1 if cx==bx else -1; dy=1 if cy==by else -1
        p.drawLine(cx,cy,cx+dx*8,cy); p.drawLine(cx,cy,cx,cy+dy*8)

    # Trash object
    cx2,cy2 = bx+bw2//2, by+bh2//2
    tc=QColor(col); p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(tc))
    if shp=="bottle":
        p.drawRoundedRect(cx2-6,cy2-18,12,36,5,5)
    elif shp=="can":
        p.drawEllipse(cx2-10,cy2-16,20,32)
    elif shp in ("bag","gbag","dump"):
        pp=QPainterPath()
        pp.moveTo(cx2,cy2-18)
        pp.cubicTo(cx2+20,cy2-8,cx2+16,cy2+16,cx2,cy2+18)
        pp.cubicTo(cx2-16,cy2+16,cx2-20,cy2-8,cx2,cy2-18)
        p.drawPath(pp)
    elif shp=="bin":
        p.drawRect(cx2-18,cy2-10,36,28)
        p.setBrush(QBrush(QColor("#bbbbbb")))
        p.drawEllipse(cx2-14,cy2-22,12,14); p.drawEllipse(cx2+2,cy2-20,12,12)
    elif shp=="pile":
        for pi in range(4):
            pc=QColor(col); pc.setAlpha(180-pi*30); p.setBrush(QBrush(pc))
            p.drawEllipse(cx2-14+pi*4,cy2-8+pi*3,20,14)
    else:
        p.drawEllipse(cx2-12,cy2-9,24,20)

    # Badge
    conf=0.72+(index*0.023)%0.26
    bg2=QColor(rc); bg2.setAlpha(210)
    p.setBrush(QBrush(bg2)); p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(bx,by-20,58,18,4,4)
    p.setPen(QPen(QColor(WHITE),1))
    p.setFont(QFont("Courier New",7,QFont.Weight.Bold))
    p.drawText(bx+3,by-6,f"{conf:.0%} {lbl[:8]}")

    # Timestamp bar
    p.setBrush(QBrush(QColor(0,0,0,160))); p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(0,h-20,w,20)
    p.setPen(QPen(QColor(ACCENT),1)); p.setFont(QFont("Courier New",7))
    p.drawText(4,h-6,datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    # Camera code
    p.setBrush(QBrush(QColor(0,0,0,180))); p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(0,0,62,18)
    p.setPen(QPen(QColor(ACCENT),1)); p.setFont(QFont("Courier New",7,QFont.Weight.Bold))
    p.drawText(4,12,cam["code"])

    # Rec dot
    rc2=QColor(RED) if cam["status"]=="online" else QColor(TXT3)
    p.setBrush(QBrush(rc2)); p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(w-14,5,8,8)

    p.end()
    return px


def get_camera_pixmap(index: int, w: int, h: int) -> QPixmap:
    """Load real image if path exists, else use generated art."""
    if index < len(CAMERA_IMAGE_PATHS):
        path = CAMERA_IMAGE_PATHS[index]
        if os.path.exists(path):
            return QPixmap(path).scaled(
                w, h,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            ).copy(0, 0, w, h)
    return _make_generated_pixmap(index, w, h)


# ══════════════════════════════════════════════════════
#  DATA HELPERS
# ══════════════════════════════════════════════════════
def _monthly_series(cam_id: int) -> dict:
    random.seed(cam_id*7); b=cam_id*3
    s = {
        "Littering":   [max(0,b+random.randint(-3,8)+int(4*math.sin(i/2))) for i in range(12)],
        "Bin Overflow":[max(0,b//2+random.randint(-2,5)+int(3*math.cos(i/2))) for i in range(12)],
        "Dumping":     [max(0,b//3+random.randint(-1,4)+int(2*math.sin(i))) for i in range(12)],
    }
    random.seed(); return s

def _building_stacked(cam_id: int) -> list:
    random.seed(cam_id*31)
    rows=[{"name":b,"Accident":random.randint(0,80),"Dumping":random.randint(0,120),"Arson":random.randint(0,60)} for b in BUILDINGS]
    random.seed(); return rows

def _cam_events(cam_id: int) -> list:
    random.seed(cam_id*19); now=datetime.now()
    n=min(CAMERAS[cam_id-1]["events"] if cam_id<=len(CAMERAS) else 10, 15)
    evts=[{
        "time":(now-timedelta(minutes=i*7+random.randint(1,6))).strftime("%H:%M:%S"),
        "location":CAMERAS[cam_id-1]["name"],
        "label":random.choice(TRASH_TYPES),
        "confidence":round(random.uniform(0.68,0.98),2),
        "severity":random.choice(["critical","critical","high","high","medium","low"]),
        "date":(now-timedelta(days=random.randint(0,30))).strftime("%Y-%m-%d"),
    } for i in range(n)]
    random.seed(); return evts

def _dummy_summary() -> dict:
    return {"pending_alerts":random.randint(5,18),"events_today":random.randint(90,220),
            "cleanliness_score":round(random.uniform(52,82),1),"cameras_online":11,"cameras_total":12}


# ══════════════════════════════════════════════════════
#  CHART WIDGETS
# ══════════════════════════════════════════════════════

class LineChart(QWidget):
    LINE_COLORS = [ACCENT, ACCENT2, PURP, AMBER]

    def __init__(self, title="Monthly Alerts Trend", parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._series: dict = {}
        self._title = title

    def set_data(self, series: dict, title: str = "") -> None:
        self._series = series
        if title: self._title = title
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        PL,PR,PT,PB = 44,16,36,40

        p.setBrush(QBrush(QColor(BG2))); p.setPen(QPen(QColor(BORD),1))
        p.drawRoundedRect(0,0,w-1,h-1,10,10)
        p.setPen(QPen(QColor(TXT),1))
        p.setFont(QFont("Segoe UI",11,QFont.Weight.Bold))
        p.drawText(PL,22,self._title)

        if not self._series: p.end(); return

        all_v=[v for vals in self._series.values() for v in vals]
        max_v=max(all_v) if all_v else 1
        cw=w-PL-PR; ch=h-PT-PB

        for i in range(5):
            y=PT+int(ch*i/4)
            p.setPen(QPen(QColor(BORD2),1,Qt.PenStyle.DotLine)); p.drawLine(PL,y,w-PR,y)
            p.setPen(QPen(QColor(TXT3),1)); p.setFont(QFont("Courier New",7))
            p.drawText(2,y+4,str(int(max_v*(4-i)/4)))

        p.setPen(QPen(QColor(TXT3),1)); p.setFont(QFont("Segoe UI",7))
        for mi,mo in enumerate(MONTHS):
            x=PL+int(mi*cw/11); p.drawText(x-8,h-6,mo)

        for si,(label,vals) in enumerate(self._series.items()):
            col=QColor(self.LINE_COLORS[si%len(self.LINE_COLORS)])
            pts=[QPointF(PL+int(i*cw/max(len(vals)-1,1)),
                         PT+int(ch*(1-v/max_v)) if max_v else PT+ch)
                 for i,v in enumerate(vals[:12])]

            if len(pts)>1:
                fc=QColor(col); fc.setAlpha(28)
                fp=QPainterPath()
                fp.moveTo(pts[0].x(), float(PT+ch))
                for pt in pts: fp.lineTo(pt)
                fp.lineTo(pts[-1].x(), float(PT+ch))
                fp.closeSubpath()
                p.setBrush(QBrush(fc)); p.setPen(Qt.PenStyle.NoPen); p.drawPath(fp)

                pp=QPainterPath(); pp.moveTo(pts[0])
                for i in range(1,len(pts)):
                    c1x=pts[i-1].x()+(pts[i].x()-pts[i-1].x())/3
                    c2x=pts[i].x()-(pts[i].x()-pts[i-1].x())/3
                    pp.cubicTo(float(c1x),float(pts[i-1].y()),float(c2x),float(pts[i].y()),float(pts[i].x()),float(pts[i].y()))
                p.setPen(QPen(col,2)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(pp)

            for pt in pts:
                p.setBrush(QBrush(col)); p.setPen(QPen(QColor(BG2),2))
                p.drawEllipse(int(pt.x())-4,int(pt.y())-4,8,8)

        lx=PL+10; ly=26; p.setFont(QFont("Segoe UI",8))
        for si,label in enumerate(self._series.keys()):
            col=QColor(self.LINE_COLORS[si%len(self.LINE_COLORS)])
            p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(lx,ly,8,8)
            p.setPen(QPen(QColor(TXT2),1)); p.drawText(lx+12,ly+8,label)
            lx+=p.fontMetrics().horizontalAdvance(label)+32
        p.end()


class DonutChart(QWidget):
    COLORS=[ACCENT,RED,AMBER,ACCENT2,PURP,GREEN]

    def __init__(self, title="Distribution", parent=None):
        super().__init__(parent)
        self.setMinimumHeight(200)
        self._data={"Staff":8,"Admin":2,"Viewer":5,"Security":3}
        self._title=title

    def set_data(self, data: dict, title: str="") -> None:
        self._data=data
        if title: self._title=title
        self.update()

    def paintEvent(self, event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        p.setBrush(QBrush(QColor(BG2))); p.setPen(QPen(QColor(BORD),1))
        p.drawRoundedRect(0,0,w-1,h-1,10,10)
        p.setPen(QPen(QColor(TXT),1)); p.setFont(QFont("Segoe UI",10,QFont.Weight.Bold))
        p.drawText(14,22,self._title)

        total=sum(self._data.values()) or 1
        size=min(w-130,h-50); ox,oy=14,(h-size)//2+4
        rect=QRect(ox,oy,size,size); angle=90*16

        for i,(label,val) in enumerate(self._data.items()):
            span=int(val/total*360*16)
            col=QColor(self.COLORS[i%len(self.COLORS)])
            p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen)
            p.drawPie(rect,angle,span); angle+=span

        hole=int(size*0.52); hx=ox+(size-hole)//2; hy=oy+(size-hole)//2
        p.setBrush(QBrush(QColor(BG2))); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(hx,hy,hole,hole)
        p.setPen(QPen(QColor(TXT),1)); p.setFont(QFont("Courier New",13,QFont.Weight.Bold))
        p.drawText(QRect(hx,hy,hole,hole),Qt.AlignmentFlag.AlignCenter,str(total))

        lx2=ox+size+16; ly2=oy+8
        for i,(label,val) in enumerate(self._data.items()):
            col=QColor(self.COLORS[i%len(self.COLORS)])
            p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(lx2,ly2,10,10,3,3)
            p.setPen(QPen(QColor(TXT2),1)); p.setFont(QFont("Segoe UI",9))
            p.drawText(lx2+14,ly2+9,f"{label}: {val}  ({round(val/total*100)}%)")
            ly2+=30
        p.end()


class StackedBarChart(QWidget):
    BAR_COLORS=[AMBER,RED,ACCENT2,PURP]

    def __init__(self, title="Alerts by Zone", parent=None):
        super().__init__(parent)
        self.setMinimumHeight(240)
        self._data=[]; self._title=title

    def set_data(self, data: list, title: str="") -> None:
        self._data=data
        if title: self._title=title
        self.update()

    def paintEvent(self, event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        PL,PR,PT,PB=40,16,36,44
        p.setBrush(QBrush(QColor(BG2))); p.setPen(QPen(QColor(BORD),1))
        p.drawRoundedRect(0,0,w-1,h-1,10,10)
        p.setPen(QPen(QColor(TXT),1)); p.setFont(QFont("Segoe UI",11,QFont.Weight.Bold))
        p.drawText(PL,22,self._title)
        if not self._data: p.end(); return

        keys=[k for k in self._data[0] if k!="name"]
        totals=[sum(row[k] for k in keys) for row in self._data]
        max_v=max(totals) if totals else 1
        cw=w-PL-PR; ch=h-PT-PB
        bw=max(8,cw//len(self._data)-4)

        for i in range(5):
            y=PT+int(ch*i/4)
            p.setPen(QPen(QColor(BORD2),1,Qt.PenStyle.DotLine)); p.drawLine(PL,y,w-PR,y)
            p.setPen(QPen(QColor(TXT3),1)); p.setFont(QFont("Courier New",7))
            p.drawText(2,y+4,str(int(max_v*(4-i)/4)))

        for bi,row in enumerate(self._data):
            x=PL+int(bi*cw/len(self._data))+2; yb=PT+ch
            for ki,key in enumerate(keys):
                bh=int(row[key]/max_v*ch) if max_v else 0
                col=QColor(self.BAR_COLORS[ki%len(self.BAR_COLORS)])
                p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(x,yb-bh,bw,bh+1,2,2); yb-=bh
            p.setPen(QPen(QColor(TXT3),1)); p.setFont(QFont("Segoe UI",7))
            p.drawText(x-2,h-6,row["name"][:6])

        lx=PL+10; ly=26
        for ki,key in enumerate(keys):
            col=QColor(self.BAR_COLORS[ki%len(self.BAR_COLORS)])
            p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen); p.drawRect(lx,ly,12,10)
            p.setPen(QPen(QColor(TXT2),1)); p.setFont(QFont("Segoe UI",8))
            p.drawText(lx+16,ly+9,key); lx+=p.fontMetrics().horizontalAdvance(key)+36
        p.end()


# ══════════════════════════════════════════════════════
#  SHARED STYLE HELPERS
# ══════════════════════════════════════════════════════

def card_frame() -> QFrame:
    f=QFrame()
    f.setStyleSheet(f"QFrame{{background:{BG2};border:1px solid {BORD};border-radius:12px}}")
    return f

def section_label(txt: str) -> QLabel:
    l=QLabel(txt.upper())
    l.setStyleSheet(f"color:{TXT2};font-size:9px;font-weight:700;letter-spacing:2px;margin-bottom:4px")
    return l

def mini_stat_card(icon,title,val,col=ACCENT,sub=""):
    f=QFrame()
    f.setStyleSheet(f"QFrame{{background:{BG2};border:1px solid {BORD};border-radius:12px;padding:2px}}")
    lay=QVBoxLayout(f); lay.setContentsMargins(14,12,14,12); lay.setSpacing(3)
    top=QHBoxLayout()
    ic=QLabel(icon); ic.setStyleSheet("font-size:20px"); top.addWidget(ic); top.addStretch()
    tl=QLabel(title.upper()); tl.setStyleSheet(f"color:{TXT3};font-size:8px;font-weight:700;letter-spacing:2px")
    top.addWidget(tl); lay.addLayout(top)
    v=QLabel(str(val)); v.setStyleSheet(f"color:{col};font-size:28px;font-weight:900;font-family:'Courier New'")
    lay.addWidget(v)
    if sub:
        s=QLabel(sub); s.setStyleSheet(f"color:{TXT3};font-size:10px"); lay.addWidget(s)
    return f,v


# ══════════════════════════════════════════════════════
#  CAMERA DETAIL MODAL
# ══════════════════════════════════════════════════════

class CameraModal(QDialog):
    def __init__(self, cam: dict, index: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{cam['code']} — {cam['name']}")
        self.setMinimumSize(1100, 700)
        self.setStyleSheet(f"""
            QDialog{{background:{BG};color:{TXT};font-family:'Segoe UI'}}
            QLabel{{color:{TXT}}}
            QTableWidget{{background:{BG2};color:{TXT};gridline-color:{BORD};border:none;font-size:12px}}
            QTableWidget::item{{padding:7px 10px}}
            QHeaderView::section{{background:{BG3};color:{TXT2};padding:7px;border:none;
                font-size:10px;font-weight:700;letter-spacing:1px}}
            QScrollBar:vertical{{background:{BG2};width:5px}}
            QScrollBar::handle:vertical{{background:{BORD2};border-radius:2px}}
        """)
        self._build(cam, index)

    def _build(self, cam, index):
        lay=QHBoxLayout(self); lay.setContentsMargins(20,20,20,20); lay.setSpacing(18)
        left=QVBoxLayout()

        # BIG IMAGE
        img_lbl=QLabel()
        px=get_camera_pixmap(index,640,380)
        img_lbl.setPixmap(px); img_lbl.setScaledContents(True)
        img_lbl.setFixedSize(640,380)
        img_lbl.setStyleSheet(f"border:2px solid {BORD2};border-radius:12px")
        left.addWidget(img_lbl)

        # INFO BAR
        info=QFrame()
        info.setStyleSheet(f"background:{BG2};border:1px solid {BORD};border-radius:10px")
        il=QHBoxLayout(info); il.setContentsMargins(16,12,16,12)
        def _i(t,v,c=TXT2):
            vb=QVBoxLayout()
            tl=QLabel(t.upper()); tl.setStyleSheet(f"color:{TXT3};font-size:9px;font-weight:700")
            vl=QLabel(str(v)); vl.setStyleSheet(f"color:{c};font-size:14px;font-weight:900;font-family:'Courier New'")
            vb.addWidget(tl); vb.addWidget(vl); return vb
        rc=RISK_COLOR.get(cam["risk"],GREEN)
        il.addLayout(_i("Camera",cam["code"],ACCENT))
        il.addLayout(_i("Location",cam["name"],TXT))
        il.addLayout(_i("IP",cam["ip"],TXT2))
        il.addLayout(_i("Status",cam["status"].upper(),GREEN if cam["status"]=="online" else RED))
        il.addLayout(_i("Risk",cam["risk"],rc))
        il.addLayout(_i("Events/Day",cam["events"],AMBER))
        left.addWidget(info)

        lc=LineChart(f"{cam['code']} — Monthly Trend")
        lc.set_data(_monthly_series(cam["id"]))
        lc.setFixedHeight(200); left.addWidget(lc)
        lay.addLayout(left)

        right=QVBoxLayout()
        right.addWidget(section_label("Recent Detections"))
        tbl=QTableWidget(0,5)
        tbl.setHorizontalHeaderLabels(["TIME","LOCATION","ITEM","CONF","SEVERITY"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setAlternatingRowColors(True)
        for e in _cam_events(cam["id"]):
            r=tbl.rowCount(); tbl.insertRow(r)
            sc=SEV_COLORS.get(e["severity"],TXT2)
            for ci,(k,bold) in enumerate([("time",False),("location",False),("label",False),("confidence",False),("severity",True)]):
                v=f'{e["confidence"]:.0%}' if k=="confidence" else (e[k].upper() if k=="severity" else e.get(k,"—"))
                it=QTableWidgetItem(str(v)); it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if bold: it.setForeground(QColor(sc)); it.setFont(QFont("Segoe UI",10,QFont.Weight.Bold))
                tbl.setItem(r,ci,it)
        right.addWidget(tbl)

        right.addWidget(section_label("Alerts by Zone"))
        sbc=StackedBarChart("Alerts by Zone")
        sbc.set_data(_building_stacked(cam["id"])); sbc.setFixedHeight(210)
        right.addWidget(sbc)

        cb=QPushButton("✕  Close")
        cb.setStyleSheet(f"QPushButton{{background:{BG3};color:{TXT2};border:1px solid {BORD};border-radius:8px;padding:8px 20px;font-size:12px}}QPushButton:hover{{background:rgba(224,92,92,0.15);color:{RED};border-color:{RED}}}")
        cb.clicked.connect(self.accept)
        right.addWidget(cb, alignment=Qt.AlignmentFlag.AlignRight)
        lay.addLayout(right)


# ══════════════════════════════════════════════════════
#  CAMERA THUMBNAIL CARD
# ══════════════════════════════════════════════════════

class CameraCard(QFrame):
    clicked=pyqtSignal(int,int)

    def __init__(self, cam: dict, index: int, parent=None):
        super().__init__(parent)
        self._cam_id=cam["id"]; self._index=index; self._cam=cam
        self.setFixedSize(210,168)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._build(); self._normal_style()

    def _build(self):
        lay=QVBoxLayout(self); lay.setContentsMargins(0,0,0,0); lay.setSpacing(0)
        self._img=QLabel()
        px=get_camera_pixmap(self._index,210,132)
        self._img.setPixmap(px); self._img.setFixedSize(210,132); self._img.setScaledContents(True)
        lay.addWidget(self._img)

        bar=QWidget(); bar.setFixedHeight(34); bar.setStyleSheet(f"background:{BG3}")
        bl=QHBoxLayout(bar); bl.setContentsMargins(8,4,8,4)
        n=QLabel(f"<b>{self._cam['code']}</b> {self._cam['name']}")
        n.setStyleSheet(f"color:{TXT};font-size:10px"); bl.addWidget(n); bl.addStretch()
        rc=RISK_COLOR.get(self._cam["risk"],GREEN)
        bv=QLabel(self._cam["risk"]); bv.setStyleSheet(f"color:{rc};font-size:8px;font-weight:900;letter-spacing:1px"); bl.addWidget(bv)
        dc=GREEN if self._cam["status"]=="online" else RED
        d=QLabel("●"); d.setStyleSheet(f"color:{dc};font-size:9px;margin-left:4px"); bl.addWidget(d)
        lay.addWidget(bar)

        self._hint=QLabel("🔍 Click to expand")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint.setStyleSheet(f"color:{WHITE};font-size:11px;font-weight:700;background:rgba(0,0,0,160);border-radius:6px")
        self._hint.hide(); self._hint.setFixedSize(210,132); self._hint.setParent(self); self._hint.move(0,0)

    def _normal_style(self): self.setStyleSheet(f"CameraCard{{background:{BG2};border:1px solid {BORD};border-radius:10px}}")
    def _hover_style(self):  self.setStyleSheet(f"CameraCard{{background:{BG3};border:2px solid {ACCENT};border-radius:10px}}")
    def enterEvent(self,e):  self._hover_style(); self._hint.show(); super().enterEvent(e)
    def leaveEvent(self,e):  self._normal_style(); self._hint.hide(); super().leaveEvent(e)
    def mousePressEvent(self,e): self.clicked.emit(self._cam_id,self._index); super().mousePressEvent(e)


# ══════════════════════════════════════════════════════
#  NAV BUTTON
# ══════════════════════════════════════════════════════

class NavBtn(QPushButton):
    def __init__(self, icon: str, label: str, active: bool=False):
        super().__init__(f"  {icon}  {label}")
        self._active=active; self.setFixedHeight(38)
        self.setCursor(Qt.CursorShape.PointingHandCursor); self._refresh()

    def set_active(self, v: bool): self._active=v; self._refresh()

    def _refresh(self):
        if self._active:
            self.setStyleSheet(f"QPushButton{{background:rgba(0,212,170,0.15);color:{ACCENT};border:none;border-left:3px solid {ACCENT};border-radius:0;text-align:left;padding-left:12px;font-size:12px;font-weight:700}}")
        else:
            self.setStyleSheet(f"QPushButton{{background:transparent;color:{TXT2};border:none;border-left:3px solid transparent;border-radius:0;text-align:left;padding-left:12px;font-size:12px}}QPushButton:hover{{background:rgba(255,255,255,0.05);color:{TXT};border-left:3px solid {BORD2}}}")


# ══════════════════════════════════════════════════════
#  CONTENT PANELS  — one per nav item
# ══════════════════════════════════════════════════════

def _scroll_wrap(widget: QWidget) -> QScrollArea:
    sa=QScrollArea(); sa.setWidgetResizable(True)
    sa.setStyleSheet(f"QScrollArea{{background:{BG};border:none}}")
    sa.setWidget(widget); return sa


def make_dashboard_panel(open_cam_fn) -> QWidget:
    """Main dashboard panel — stat cards + camera strip + charts."""
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    clay=QVBoxLayout(w); clay.setContentsMargins(20,12,20,20); clay.setSpacing(18)

    # Stat cards
    sr=QHBoxLayout(); sr.setSpacing(12)
    cards={}
    for icon,title,col,sub in [
        ("🔴","Live Alerts",RED,"pending now"),
        ("⚡","Events Today",AMBER,"detections"),
        ("📡","WS Events",PURP,"this session"),
        ("📊","Clean Score",ACCENT,"campus avg"),
        ("🎥","Cameras",ACCENT2,"online/total"),
    ]:
        cf,cv=mini_stat_card(icon,title,"—",col,sub)
        sr.addWidget(cf); cards[title]=cv
    clay.addLayout(sr)

    # Camera strip header
    hdr=QHBoxLayout()
    hdr.addWidget(section_label("Camera Feeds"))
    hdr.addStretch()
    note=QLabel("↔ Scroll  ·  Click to expand ↗")
    note.setStyleSheet(f"color:{ACCENT};font-size:10px;font-weight:600")
    hdr.addWidget(note)
    clay.addLayout(hdr)

    # Horizontal scrollable camera strip
    hscroll=QScrollArea(); hscroll.setFixedHeight(182)
    hscroll.setWidgetResizable(True)
    hscroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    hscroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    hscroll.setStyleSheet(f"QScrollArea{{background:{BG};border:none}}")
    strip=QWidget(); strip.setStyleSheet(f"background:{BG}")
    slay=QHBoxLayout(strip); slay.setContentsMargins(0,0,0,0); slay.setSpacing(12)
    for i,cam in enumerate(CAMERAS):
        card=CameraCard(cam,i)
        card.clicked.connect(open_cam_fn)
        slay.addWidget(card)
    slay.addStretch()
    hscroll.setWidget(strip)
    clay.addWidget(hscroll)

    # ── AUTO-SCROLL TIMER ──────────────────────────────
    # Scrolls the camera strip automatically every 2.5 seconds
    _scroll_dir=[1]; _scroll_step=[0]
    def _auto_scroll():
        sb=hscroll.horizontalScrollBar()
        max_s=sb.maximum()
        if max_s==0: return
        _scroll_step[0]+=1
        # Move right continuously, jump back to start when reaching end
        new_val=sb.value()+(210+12)*_scroll_dir[0]
        if new_val>=max_s:
            _scroll_dir[0]=-1
        elif new_val<=0:
            _scroll_dir[0]=1
        # Smooth scroll: use small steps
        target=max(0,min(new_val,max_s))
        # Animate by moving 30px per tick
        current=sb.value()
        step=30 if abs(target-current)>30 else abs(target-current)
        if target>current:
            sb.setValue(current+step)
        elif target<current:
            sb.setValue(current-step)

    auto_t=QTimer(w)
    auto_t.timeout.connect(_auto_scroll)
    auto_t.start(200)   # 60ms = smooth 16fps scroll

    # Line chart + donut
    r1=QHBoxLayout(); r1.setSpacing(14)
    lc=LineChart("Alerts Generated — All Cameras")
    agg={}
    for cam in CAMERAS:
        for k,v in _monthly_series(cam["id"]).items():
            if k not in agg: agg[k]=[0]*12
            for i2 in range(12): agg[k][i2]+=v[i2]
    lc.set_data(agg); lc.setMinimumHeight(260)
    r1.addWidget(lc,3)
    dc=DonutChart("Users")
    dc.set_data({"Staff":8,"Admin":2,"Viewer":5,"Security":3})
    dc.setMinimumHeight(260)
    r1.addWidget(dc,1)
    clay.addLayout(r1)

    # Stacked bar + recent alerts
    r2=QHBoxLayout(); r2.setSpacing(14)
    sbc=StackedBarChart("Alerts by Building")
    sbc.set_data(_building_stacked(1)); sbc.setMinimumHeight(270)
    r2.addWidget(sbc,3)

    # Recent alerts list
    af=card_frame()
    al=QVBoxLayout(af); al.setContentsMargins(16,14,16,14); al.setSpacing(8)
    al.addWidget(section_label("Recent Alerts"))
    for cam in CAMERAS[:6]:
        evts=_cam_events(cam["id"])
        if not evts: continue
        e=evts[0]; sc=SEV_COLORS.get(e["severity"],TXT2)
        rf=QFrame(); rf.setStyleSheet(f"QFrame{{background:{BG3};border:1px solid {BORD};border-radius:8px}}")
        rl=QHBoxLayout(rf); rl.setContentsMargins(12,8,12,8); rl.setSpacing(8)
        lv=QVBoxLayout(); lv.setSpacing(1)
        l1=QLabel(f"<b>{cam['code']}</b> — {cam['name']}")
        l1.setStyleSheet(f"color:{ACCENT};font-size:11px")
        l2=QLabel(f"{e['label']}  ·  {e['date']}")
        l2.setStyleSheet(f"color:{TXT2};font-size:10px")
        lv.addWidget(l1); lv.addWidget(l2); rl.addLayout(lv); rl.addStretch()
        bv=QLabel(e["severity"].upper()); bv.setFixedSize(72,24)
        bv.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bv.setStyleSheet(f"background:rgba(0,0,0,0.3);color:{sc};border:1px solid {sc};border-radius:6px;font-size:9px;font-weight:900")
        rl.addWidget(bv); al.addWidget(rf)
    al.addStretch()
    r2.addWidget(af,2)
    clay.addLayout(r2)

    return _scroll_wrap(w), cards


from PyQt6.QtGui import QImage  # Add this to your imports at the top


class LiveCameraPanel(QWidget):
    detection_signal = pyqtSignal(dict)  # Signal to update dashboard

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cap = None
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_frame)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        self.feed = QLabel("CAMERA OFFLINE")
        self.feed.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.feed.setStyleSheet(f"background:{NAV_BG}; border:2px solid {ACCENT}; border-radius:10px; color:{TXT3}")
        self.feed.setMinimumSize(640, 480)

        btn_layout = QHBoxLayout()
        self.btn_start = QPushButton("START FEED")
        self.btn_detect = QPushButton("📸 CAPTURE & DETECT")
        self.btn_detect.setEnabled(False)

        # Style buttons to match your theme
        for b in [self.btn_start, self.btn_detect]:
            b.setStyleSheet(f"QPushButton{{background:{BG3}; color:{TXT}; padding:10px; border-radius:5px}}")

        self.btn_start.clicked.connect(self._toggle_cam)
        self.btn_detect.clicked.connect(self._do_detect)

        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_detect)
        layout.addWidget(self.feed)
        layout.addLayout(btn_layout)

    def _toggle_cam(self):
        if not self.cap:
            import cv2
            self.cap = cv2.VideoCapture(0)
            self.timer.start(30)
            self.btn_start.setText("STOP FEED")
            self.btn_detect.setEnabled(True)
        else:
            self.timer.stop()
            self.cap.release()
            self.cap = None
            self.feed.setText("CAMERA OFFLINE")
            self.btn_start.setText("START FEED")
            self.btn_detect.setEnabled(False)

    def _update_frame(self):
        import cv2
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
            self.feed.setPixmap(QPixmap.fromImage(img).scaled(self.feed.size(), Qt.AspectRatioMode.KeepAspectRatio))

    def _do_detect(self):
        # This simulates a detection event
        data = {
            "label": random.choice(TRASH_TYPES),
            "severity": random.choice(["high", "critical", "medium"]),
            "msg": "Manual Capture Detection"
        }
        self.detection_signal.emit(data)


def make_live_web_camera(main_window) -> QWidget:
    panel = LiveCameraPanel()
    # Connect the panel's signal directly to a method in your main dashboard
    panel.detection_signal.connect(main_window.handle_live_detection)
    return panel

def make_add_users_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(16)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Add New User</b>"))
    lay.addWidget(QLabel("<span style='color:#00d4aa;font-size:11px'>Create a new system user account</span>"))

    frm=card_frame(); fl=QFormLayout(frm); fl.setContentsMargins(20,16,20,16); fl.setSpacing(14)

    def _field(ph=""):
        e=QLineEdit(); e.setPlaceholderText(ph)
        e.setStyleSheet(f"background:{BG3};color:{TXT};border:1px solid {BORD2};border-radius:8px;padding:8px 12px;font-size:13px")
        return e

    fn=_field("First name"); ln=_field("Last name")
    em=_field("user@campus.edu"); ph=_field("Phone number")
    pw=_field("Password")
    pw.setEchoMode(QLineEdit.EchoMode.Password)
    rw=QComboBox()
    rw.addItems(["Admin","Staff","Viewer","Security"])
    rw.setStyleSheet(f"background:{BG3};color:{TXT};border:1px solid {BORD2};border-radius:8px;padding:6px;font-size:13px")

    fl.addRow("First Name:", fn); fl.addRow("Last Name:", ln)
    fl.addRow("Email:", em);       fl.addRow("Phone:", ph)
    fl.addRow("Password:", pw);    fl.addRow("Role:", rw)

    for lbl in frm.findChildren(QLabel):
        lbl.setStyleSheet(f"color:{TXT2};font-size:12px;font-weight:600")

    lay.addWidget(frm)

    btn_row=QHBoxLayout()
    save=QPushButton("✓  Save User")
    save.setStyleSheet(f"QPushButton{{background:rgba(0,212,170,0.15);color:{ACCENT};border:1px solid {ACCENT};border-radius:8px;padding:10px 24px;font-size:13px;font-weight:700}}QPushButton:hover{{background:rgba(0,212,170,0.3)}}")
    reset=QPushButton("↺  Reset")
    reset.setStyleSheet(f"QPushButton{{background:{BG3};color:{TXT2};border:1px solid {BORD};border-radius:8px;padding:10px 24px;font-size:13px}}QPushButton:hover{{color:{TXT}}}")
    def _save():
        save.setText("✓  User Saved!")
        save.setStyleSheet(f"QPushButton{{background:rgba(46,204,113,0.2);color:{GREEN};border:1px solid {GREEN};border-radius:8px;padding:10px 24px;font-size:13px;font-weight:700}}")
        QTimer.singleShot(2000, lambda: save.setText("✓  Save User"))
    save.clicked.connect(_save)
    btn_row.addWidget(save); btn_row.addWidget(reset); btn_row.addStretch()
    lay.addLayout(btn_row)

    # User stats
    lay.addWidget(section_label("Current Users Summary"))
    dc=DonutChart("User Roles Distribution")
    dc.set_data({"Admin":3,"Staff":12,"Viewer":8,"Security":5})
    dc.setFixedHeight(240); lay.addWidget(dc)
    lay.addStretch()
    return _scroll_wrap(w)


def make_contacts_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Contacts Information</b>"))

    srch=QLineEdit(); srch.setPlaceholderText("🔍  Search contacts…")
    srch.setStyleSheet(f"background:{BG2};color:{TXT};border:1px solid {BORD2};border-radius:8px;padding:8px 12px;font-size:12px;max-width:300px")
    lay.addWidget(srch)

    tbl=QTableWidget(0,5)
    tbl.setHorizontalHeaderLabels(["NAME","ROLE","EMAIL","PHONE","ZONE"])
    tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    tbl.verticalHeader().setVisible(False)
    tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tbl.setAlternatingRowColors(True)
    tbl.setStyleSheet(f"QTableWidget{{background:{BG2};color:{TXT};gridline-color:{BORD};border:none;border-radius:10px;font-size:12px}}QTableWidget::item{{padding:8px}}QHeaderView::section{{background:{BG3};color:{TXT2};padding:8px;border:none;font-size:10px;font-weight:700;letter-spacing:1px}}")

    contacts=[
        ("Dr. Priya Sharma","Security Head","priya@campus.edu","+91-9876543210","All Zones"),
        ("Ravi Kumar","Facilities","ravi@campus.edu","+91-9876543211","Main Gate"),
        ("Anita Singh","Admin","anita@campus.edu","+91-9876543212","Admin Block"),
        ("Mohan Das","Cleaning Staff","mohan@campus.edu","+91-9876543213","Cafeteria"),
        ("Sunita Patel","Security","sunita@campus.edu","+91-9876543214","Parking Lot"),
        ("Vijay Rao","IT Support","vijay@campus.edu","+91-9876543215","Science Lab"),
        ("Geeta Nair","Supervisor","geeta@campus.edu","+91-9876543216","Sports Field"),
        ("Arjun Mehta","Guard","arjun@campus.edu","+91-9876543217","Dormitory"),
    ]
    for row in contacts:
        r=tbl.rowCount(); tbl.insertRow(r)
        for ci,val in enumerate(row):
            it=QTableWidgetItem(val); it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if ci==1: it.setForeground(QColor(ACCENT))
            tbl.setItem(r,ci,it)
    lay.addWidget(tbl)
    lay.addStretch()
    return _scroll_wrap(w)


def make_user_chart_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>User Analytics</b>"))
    r=QHBoxLayout(); r.setSpacing(14)
    dc=DonutChart("Users by Role")
    dc.set_data({"Admin":3,"Staff":12,"Viewer":8,"Security":5}); dc.setMinimumHeight(280)
    r.addWidget(dc)
    dc2=DonutChart("Users by Zone")
    dc2.set_data({"Main Gate":4,"Cafeteria":6,"Admin":3,"Sports":5,"Library":2,"Others":8})
    dc2.setMinimumHeight(280); r.addWidget(dc2)
    lay.addLayout(r)

    # Monthly user activity line chart
    lc=LineChart("Monthly User Activity")
    lc.set_data({
        "Logins":[22,25,18,30,28,35,32,38,42,40,36,44],
        "Alerts Raised":[8,11,7,14,12,18,15,20,22,19,17,23],
        "Reports":[3,4,2,5,4,7,6,8,9,7,6,9],
    }); lc.setMinimumHeight(260); lay.addWidget(lc)
    lay.addStretch()
    return _scroll_wrap(w)


def make_camera_directory_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Camera Directory</b>"))

    tbl=QTableWidget(0,7)
    tbl.setHorizontalHeaderLabels(["CODE","LOCATION","IP ADDRESS","FPS","RESOLUTION","STATUS","RISK"])
    tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    tbl.verticalHeader().setVisible(False)
    tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tbl.setAlternatingRowColors(True)
    tbl.setStyleSheet(f"QTableWidget{{background:{BG2};color:{TXT};gridline-color:{BORD};border:none;border-radius:10px;font-size:12px}}QTableWidget::item{{padding:8px}}QHeaderView::section{{background:{BG3};color:{TXT2};padding:8px;border:none;font-size:10px;font-weight:700;letter-spacing:1px}}")

    for cam in CAMERAS:
        r=tbl.rowCount(); tbl.insertRow(r)
        sc=GREEN if cam["status"]=="online" else RED
        rc=RISK_COLOR.get(cam["risk"],GREEN)
        vals=[cam["code"],cam["name"],cam["ip"],"30","1920×1080",cam["status"].upper(),cam["risk"]]
        for ci,v in enumerate(vals):
            it=QTableWidgetItem(v); it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if ci==5: it.setForeground(QColor(sc))
            if ci==6: it.setForeground(QColor(rc))
            tbl.setItem(r,ci,it)
    lay.addWidget(tbl)
    lay.addStretch()
    return _scroll_wrap(w)


def make_manage_files_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Manage Files / Snapshots</b>"))

    grid=QGridLayout(); grid.setSpacing(12)
    now=datetime.now()
    for i,cam in enumerate(CAMERAS[:8]):
        cell=card_frame()
        cl=QVBoxLayout(cell); cl.setContentsMargins(0,0,0,0); cl.setSpacing(0)
        px=get_camera_pixmap(i,160,100)
        il=QLabel(); il.setPixmap(px); il.setScaledContents(True); il.setFixedSize(160,100)
        cl.addWidget(il)
        inf=QWidget(); inf.setStyleSheet(f"background:{BG3};padding:4px")
        il2=QVBoxLayout(inf); il2.setContentsMargins(8,4,8,4)
        il2.addWidget(QLabel(f"<b style='color:{ACCENT};font-size:10px'>{cam['code']}</b>"))
        ts=(now-timedelta(minutes=i*17)).strftime("%H:%M  %d-%b")
        il2.addWidget(QLabel(f"<span style='color:{TXT3};font-size:9px'>{ts}</span>"))
        cl.addWidget(inf)
        grid.addWidget(cell, i//4, i%4)
    lay.addLayout(grid)
    lay.addStretch()
    return _scroll_wrap(w)


def make_building_alerts_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Building Alerts</b>"))
    sbc=StackedBarChart("Alerts by Building — All Time")
    sbc.set_data(_building_stacked(99)); sbc.setMinimumHeight(340); lay.addWidget(sbc)
    sbc2=StackedBarChart("Weekly Alert Distribution")
    sbc2.set_data([
        {"name":d,"Littering":random.randint(10,50),"Dumping":random.randint(5,30),"Overflow":random.randint(2,20)}
        for d in ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    ]); sbc2.setMinimumHeight(280); lay.addWidget(sbc2)
    lay.addStretch()
    return _scroll_wrap(w)


def make_accumulated_alerts_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Accumulated Alerts — Trend</b>"))
    lc=LineChart("Cumulative Monthly Alerts")
    agg={}
    for cam in CAMERAS:
        for k,v in _monthly_series(cam["id"]).items():
            if k not in agg: agg[k]=[0]*12
            for i in range(12): agg[k][i]+=v[i]
    # Make cumulative
    for k in agg:
        for i in range(1,12): agg[k][i]+=agg[k][i-1]
    lc.set_data(agg); lc.setMinimumHeight(340); lay.addWidget(lc)
    lc2=LineChart("Last 7 Days — Hourly Trend")
    lc2.set_data({
        "Today":    [random.randint(0,15) for _ in range(12)],
        "Yesterday":[random.randint(0,12) for _ in range(12)],
        "2 Days Ago":[random.randint(0,10) for _ in range(12)],
    }); lc2.setMinimumHeight(280); lay.addWidget(lc2)
    lay.addStretch()
    return _scroll_wrap(w)


def make_community_chart_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Community Chart</b>"))
    r=QHBoxLayout(); r.setSpacing(14)
    dc=DonutChart("Trash Types Detected")
    dc.set_data({"Plastic Bag":34,"Bottle":22,"Cigarette":18,"Food Wrap":14,"Can":8,"Other":4})
    dc.setMinimumHeight(300); r.addWidget(dc)
    dc2=DonutChart("Events by Severity")
    dc2.set_data({"Critical":12,"High":38,"Medium":55,"Low":25})
    dc2.setMinimumHeight(300); r.addWidget(dc2)
    lay.addLayout(r)
    lc=LineChart("Community Engagement — Reports Filed")
    lc.set_data({
        "Staff Reports":  [5,7,4,9,8,12,10,14,16,13,11,15],
        "Auto Detections":[18,22,16,28,25,32,30,38,42,36,33,40],
    }); lc.setMinimumHeight(260); lay.addWidget(lc)
    lay.addStretch()
    return _scroll_wrap(w)


def make_profile_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(16)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Profile Form</b>"))

    # Avatar
    av_row=QHBoxLayout()
    av=QLabel("A"); av.setFixedSize(80,80); av.setAlignment(Qt.AlignmentFlag.AlignCenter)
    av.setStyleSheet(f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {ACCENT},stop:1 {ACCENT2});border-radius:40px;color:{BG};font-weight:900;font-size:32px")
    av_row.addWidget(av)
    av_info=QVBoxLayout()
    av_info.addWidget(QLabel("<b style='color:#e8eef8;font-size:16px'>Admin User</b>"))
    av_info.addWidget(QLabel("<span style='color:#00d4aa;font-size:11px'>Administrator · Campus Trash Management</span>"))
    av_row.addLayout(av_info); av_row.addStretch()
    lay.addLayout(av_row)

    frm=card_frame(); fl=QFormLayout(frm); fl.setContentsMargins(20,16,20,16); fl.setSpacing(14)
    def _f(v="",ph=""):
        e=QLineEdit(); e.setText(v); e.setPlaceholderText(ph)
        e.setStyleSheet(f"background:{BG3};color:{TXT};border:1px solid {BORD2};border-radius:8px;padding:8px 12px;font-size:13px")
        return e
    fl.addRow("First Name:", _f("Admin","First name"))
    fl.addRow("Last Name:",  _f("User","Last name"))
    fl.addRow("Email:",      _f("admin@campus.edu","Email"))
    fl.addRow("Phone:",      _f("+91-9876543210","Phone"))
    fl.addRow("Department:", _f("IT & Security","Department"))
    fl.addRow("Employee ID:",_f("EMP-001","ID"))
    for l in frm.findChildren(QLabel):
        l.setStyleSheet(f"color:{TXT2};font-size:12px;font-weight:600")
    lay.addWidget(frm)

    sb=QPushButton("💾  Save Profile")
    sb.setStyleSheet(f"QPushButton{{background:rgba(0,212,170,0.15);color:{ACCENT};border:1px solid {ACCENT};border-radius:8px;padding:10px 24px;font-size:13px;font-weight:700}}QPushButton:hover{{background:rgba(0,212,170,0.3)}}")
    lay.addWidget(sb, alignment=Qt.AlignmentFlag.AlignLeft)
    lay.addStretch()
    return _scroll_wrap(w)


def make_calendar_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Calendar — Scheduled Events</b>"))

    now=datetime.now()
    hdr=QHBoxLayout()
    month_lbl=QLabel(now.strftime("%B %Y"))
    month_lbl.setStyleSheet(f"color:{TXT};font-size:15px;font-weight:700")
    hdr.addWidget(month_lbl); hdr.addStretch()
    for t in ["◀","▶"]:
        b=QPushButton(t); b.setFixedSize(30,30)
        b.setStyleSheet(f"QPushButton{{background:{BG3};color:{TXT2};border:1px solid {BORD};border-radius:6px;font-size:14px}}QPushButton:hover{{color:{ACCENT}}}")
        hdr.addWidget(b)
    lay.addLayout(hdr)

    cal=card_frame(); cl=QGridLayout(cal); cl.setContentsMargins(16,14,16,14); cl.setSpacing(6)
    days=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    for ci,d in enumerate(days):
        l=QLabel(d); l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l.setStyleSheet(f"color:{TXT2};font-size:10px;font-weight:700;letter-spacing:1px;padding:4px")
        cl.addWidget(l,0,ci)

    import calendar
    cal_data=calendar.monthcalendar(now.year,now.month)
    events_days={3:"Inspection",8:"Report Due",15:"Training",22:"Audit",28:"Review"}
    today=now.day
    for ri,week in enumerate(cal_data):
        for ci,day in enumerate(week):
            if day==0:
                cl.addWidget(QLabel(""),ri+1,ci); continue
            df=QFrame(); dl=QVBoxLayout(df); dl.setContentsMargins(4,4,4,4); dl.setSpacing(1)
            is_today=(day==today)
            col=ACCENT if is_today else (AMBER if day in events_days else TXT2)
            bg=f"rgba(0,212,170,0.15)" if is_today else ("rgba(245,166,35,0.1)" if day in events_days else BG3)
            df.setStyleSheet(f"background:{bg};border-radius:6px;border:1px solid {ACCENT if is_today else BORD}")
            dn=QLabel(str(day)); dn.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dn.setStyleSheet(f"color:{col};font-size:11px;font-weight:{'900' if is_today else '600'}")
            dl.addWidget(dn)
            if day in events_days:
                el=QLabel(events_days[day]); el.setAlignment(Qt.AlignmentFlag.AlignCenter)
                el.setStyleSheet(f"color:{AMBER};font-size:7px;font-weight:700"); dl.addWidget(el)
            cl.addWidget(df,ri+1,ci)
    lay.addWidget(cal)

    # Upcoming events
    lay.addWidget(section_label("Upcoming Events"))
    for ev,d,t in [("Routine Inspection","15 May","09:00 AM"),("Monthly Report","22 May","02:00 PM"),("Staff Training","28 May","10:00 AM"),("System Audit","5 Jun","11:00 AM")]:
        ef=QFrame(); ef.setStyleSheet(f"background:{BG2};border:1px solid {BORD};border-radius:8px")
        el=QHBoxLayout(ef); el.setContentsMargins(14,10,14,10)
        el.addWidget(QLabel(f"<b style='color:{ACCENT}'>{ev}</b>"))
        el.addStretch()
        el.addWidget(QLabel(f"<span style='color:{TXT2};font-size:11px'>{d}  ·  {t}</span>"))
        lay.addWidget(ef)
    lay.addStretch()
    return _scroll_wrap(w)


def make_faq_panel() -> QWidget:
    w=QWidget(); w.setStyleSheet(f"background:{BG}")
    lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(10)
    lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>FAQ — Frequently Asked Questions</b>"))

    faqs=[
        ("What is the Trash Management System?",
         "An automated campus cleanliness monitoring system using computer vision (YOLOv11), distributed cameras, and a centralized FastAPI server to detect and alert on trash/littering events in real time."),
        ("How does camera detection work?",
         "Each camera node runs a YOLOv11 model locally on a Raspberry Pi 5 or Jetson Nano. When trash is detected above the confidence threshold (default 60%), the event is sent to the central API server via HTTP POST."),
        ("What trash types can be detected?",
         "Plastic bags, glass bottles, cans, cigarettes, food wrappers, paper cups, cardboard, garbage bags, and bin overflow situations. Custom classes can be added by fine-tuning the model."),
        ("How do I add a new camera?",
         "Insert a record in the cameras table in MySQL, then deploy detector.py on the edge device with the correct --camera-id and --api-url arguments. The camera will appear in this dashboard after its first ping."),
        ("What does the cleanliness score mean?",
         "A daily score from 0–100 per zone. High-severity events reduce the score more than low-severity ones. The campus average is shown on the main dashboard and stored in the cleanliness_scores table."),
        ("How do I acknowledge an alert?",
         "Select the alert row in the Alerts tab and click 'Acknowledge'. This sends a PATCH request to /api/v1/alerts/{id}/acknowledge and marks the alert as resolved in the database."),
        ("Is the system real-time?",
         "Yes. Camera agents push events within 1–3 seconds of detection. The FastAPI server broadcasts via WebSocket to all connected dashboards instantly — the ● LIVE indicator confirms the connection is active."),
    ]
    for q,a in faqs:
        item=QFrame(); item.setStyleSheet(f"background:{BG2};border:1px solid {BORD};border-radius:10px")
        il=QVBoxLayout(item); il.setContentsMargins(16,14,16,14); il.setSpacing(6)
        ql=QLabel(f"❓  {q}"); ql.setStyleSheet(f"color:{ACCENT};font-size:12px;font-weight:700")
        al=QLabel(a); al.setWordWrap(True); al.setStyleSheet(f"color:{TXT2};font-size:11px;line-height:1.5")
        il.addWidget(ql); il.addWidget(al); lay.addWidget(item)
    lay.addStretch()
    return _scroll_wrap(w)


# ══════════════════════════════════════════════════════
#  API CLIENT
# ══════════════════════════════════════════════════════

class APIClient:
    def __init__(self): self._token=API_TOKEN; self._online=False
    def _h(self): return {"Authorization":f"Bearer {self._token}"}
    def login(self,u,pw):
        try:
            r=httpx.post(f"{API_URL}/api/v1/auth/login",json={"username":u,"password":pw},timeout=8)
            if r.status_code==200: self._token=r.json()["access_token"]; self._online=True; return True
        except Exception: pass
        return False
    def is_online(self): return self._online
    def summary(self):
        try:
            r=httpx.get(f"{API_URL}/api/v1/dashboard/summary",headers=self._h(),timeout=6)
            if r.status_code==200: self._online=True; return r.json()
        except Exception: self._online=False
        return _dummy_summary()


# ══════════════════════════════════════════════════════
#  WEBSOCKET WORKER
# ══════════════════════════════════════════════════════

class WSWorker(QObject):
    event_received=pyqtSignal(dict); connected=pyqtSignal(); disconnected=pyqtSignal()
    def __init__(self): super().__init__(); self._running=False
    def start(self): self._running=True; threading.Thread(target=self._run,daemon=True).start()
    def _run(self):
        import time
        try: import websocket as wsl
        except ImportError: return
        while self._running:
            try:
                wsl.WebSocketApp(WS_URL,
                    on_message=lambda ws,m: self.event_received.emit(json.loads(m)),
                    on_open=lambda ws: self.connected.emit(),
                    on_close=lambda ws,*_: self.disconnected.emit(),
                ).run_forever(ping_interval=25)
            except Exception: pass
            if self._running: time.sleep(5)

import cv2 # Ensure you ran: pip install opencv-python
from PyQt6.QtGui import QImage

class LiveCameraPanel(QWidget):
    # This signal sends a dictionary to the MainWindow when trash is detected
    detection_signal = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cap = None
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_frame)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)

        # Video Feed Display (The area shown in your screenshot)
        self.feed = QLabel("CAMERA OFFLINE")
        self.feed.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.feed.setStyleSheet(f"""
            background: #0d1117; 
            border: 2px solid #00d4aa; 
            border-radius: 12px; 
            color: #3a5070;
            font-size: 18px;
            font-weight: bold;
        """)
        self.feed.setMinimumSize(800, 500)
        layout.addWidget(self.feed)

        # Control Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(20)

        self.btn_start = QPushButton("▶  START WEBCAM")
        self.btn_detect = QPushButton("📸  CAPTURE & DETECT TRASH")
        self.btn_detect.setEnabled(False)

        # Styling buttons to match your theme
        for b in [self.btn_start, self.btn_detect]:
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(50)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: #1a2740; 
                    color: #e8eef8; 
                    border: 1px solid #1e3050; 
                    border-radius: 8px; 
                    font-weight: bold; 
                    padding: 0 20px;
                }}
                QPushButton:hover {{ background: #1e3050; border-color: #00d4aa; }}
                QPushButton:disabled {{ color: #3a5070; background: #0f1923; }}
            """)

        self.btn_start.clicked.connect(self._toggle_cam)
        self.btn_detect.clicked.connect(self._do_detect)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_detect)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def _toggle_cam(self):
        if not self.cap:
            self.cap = cv2.VideoCapture(0) # 0 is usually your laptop webcam
            if self.cap.isOpened():
                self.timer.start(30) # ~30 Frames per second
                self.btn_start.setText("⏹  STOP WEBCAM")
                self.btn_start.setStyleSheet(self.btn_start.styleSheet() + "QPushButton{color: #e05c5c;}")
                self.btn_detect.setEnabled(True)
        else:
            self._stop_cam()

    def _stop_cam(self):
        self.timer.stop()
        if self.cap:
            self.cap.release()
        self.cap = None
        self.feed.setText("CAMERA OFFLINE")
        self.btn_start.setText("▶  START WEBCAM")
        self.btn_start.setStyleSheet(self.btn_start.styleSheet().replace("color: #e05c5c;", ""))
        self.btn_detect.setEnabled(False)

    def _update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.flip(frame, 1) # Mirror effect
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            # Convert to Qt Image
            img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
            self.feed.setPixmap(QPixmap.fromImage(img).scaled(
                self.feed.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))

    def _do_detect(self):
        # Simulate detection logic (You can plug YOLO here)
        data = {
            "label": random.choice(["Plastic Bottle", "Cigarette Butt", "Food Wrapper", "Paper Cup"]),
            "severity": random.choice(["medium", "high", "critical"]),
            "time": datetime.now().strftime("%H:%M:%S")
        }
        self.detection_signal.emit(data)


# ══════════════════════════════════════════════════════
#  MAIN WINDOW
# ══════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    def __init__(self, api: APIClient):
        super().__init__()
        self.api=api; self._ws_count=0
        self.setWindowTitle("Guard Up — Campus Trash Management System")
        self.setMinimumSize(1440,860)
        self.setStyleSheet(f"""
            QMainWindow,QWidget{{background:{BG};color:{TXT};font-family:'Segoe UI',sans-serif;font-size:13px}}
            QScrollArea{{border:none;background:{BG}}}
            QScrollBar:vertical{{background:{BG2};width:6px;border-radius:3px}}
            QScrollBar::handle:vertical{{background:{BORD2};border-radius:3px;min-height:20px}}
            QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0}}
            QScrollBar:horizontal{{background:{BG2};height:6px;border-radius:3px}}
            QScrollBar::handle:horizontal{{background:{BORD2};border-radius:3px}}
            QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{{width:0}}
        """)
        self._build_ui()
        self._start_ws()
        self._refresh()
        t=QTimer(self); t.timeout.connect(self._refresh); t.start(20_000)

    def _build_ui(self):
        sb=QStatusBar(); self.setStatusBar(sb)
        self._status_lbl=QLabel("Ready"); self._status_lbl.setStyleSheet(f"color:{TXT2};font-size:11px")
        sb.addWidget(self._status_lbl)
        self._ws_badge=QLabel("● CONNECTING"); self._ws_badge.setStyleSheet(f"color:{AMBER};font-size:11px;font-weight:700;margin-left:16px")
        sb.addPermanentWidget(self._ws_badge)
        self._clk=QLabel(); self._clk.setStyleSheet(f"color:{TXT3};font-size:11px;font-family:'Courier New';margin-right:10px")
        sb.addPermanentWidget(self._clk)
        clkt=QTimer(self); clkt.timeout.connect(self._tick); clkt.start(1000); self._tick()

        root=QWidget(); self.setCentralWidget(root)
        rl=QHBoxLayout(root); rl.setContentsMargins(0,0,0,0); rl.setSpacing(0)
        rl.addWidget(self._build_sidebar())
        rl.addWidget(self._build_main(), 1)

    # ── SIDEBAR ───────────────────────────────────────
    def _build_sidebar(self):
        sb=QWidget(); sb.setFixedWidth(196)
        sb.setStyleSheet(f"background:{NAV_BG};border-right:1px solid {BORD}")
        lay=QVBoxLayout(sb); lay.setContentsMargins(0,0,0,12); lay.setSpacing(0)

        # Logo
        logo=QWidget(); logo.setFixedHeight(60)
        logo.setStyleSheet(f"background:{NAV_BG};border-bottom:1px solid {BORD}")
        ll=QHBoxLayout(logo); ll.setContentsMargins(16,0,16,0)
        ll.addWidget(QLabel("🗑"))
        t=QLabel("Guard Up"); t.setStyleSheet(f"color:{WHITE};font-size:15px;font-weight:900;margin-left:8px")
        ll.addWidget(t); ll.addStretch(); lay.addWidget(logo)

        # User avatar
        uw=QWidget(); uw.setFixedHeight(64)
        ul=QHBoxLayout(uw); ul.setContentsMargins(16,10,16,10)
        av=QLabel("A"); av.setFixedSize(36,36); av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av.setStyleSheet(f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {ACCENT},stop:1 {ACCENT2});border-radius:18px;color:{BG};font-weight:900;font-size:14px")
        iv=QVBoxLayout()
        n=QLabel("Admin User"); n.setStyleSheet(f"color:{WHITE};font-size:11px;font-weight:700")
        r=QLabel("Administrator"); r.setStyleSheet(f"color:{ACCENT};font-size:9px;letter-spacing:1px")
        iv.addWidget(n); iv.addWidget(r)
        ul.addWidget(av); ul.addLayout(iv); ul.addStretch(); lay.addWidget(uw)

        self._nav_btns: dict[str,NavBtn]={}

        def sec(title):
            l=QLabel(title.upper())
            l.setStyleSheet(f"color:{TXT3};font-size:9px;font-weight:700;letter-spacing:2px;margin:14px 16px 4px 16px")
            lay.addWidget(l)

        def nav(icon,label,active=False):
            b=NavBtn(icon,label,active)
            b.clicked.connect(lambda _=None,lb=label: self._nav_click(lb))
            lay.addWidget(b); self._nav_btns[label]=b

        nav("🏠","Dashboard",True)
        sec("Live WebCam")
        nav("📷","Live WebCamera")
        sec("User Data")
        nav("👤","Add Users"); nav("📋","Contacts Info"); nav("📊","User Chart")
        sec("Camera Management")
        nav("📁","Camera Directory"); nav("🎥","Manage Files"); nav("💰","Invoices / Balances")
        sec("Pages")
        nav("👤","Profile Form"); nav("📅","Calendar"); nav("❓","FAQ Page")
        sec("Charts & Metrics")
        nav("📈","Building Alerts"); nav("📉","Accumulated Alerts"); nav("🗺️","Community Chart")

        lay.addStretch()
        v=QLabel("v2.0 · Python 3.14 · YOLOv11")
        v.setStyleSheet(f"color:{TXT3};font-size:9px;margin:0 16px 4px"); lay.addWidget(v)
        return sb

    # ── MAIN AREA ─────────────────────────────────────
    def _build_main(self):
        area=QWidget(); area.setStyleSheet(f"background:{BG}")
        vl=QVBoxLayout(area); vl.setContentsMargins(0,0,0,0); vl.setSpacing(0)

        # Topbar
        top=QWidget(); top.setFixedHeight(54)
        top.setStyleSheet(f"background:{NAV_BG};border-bottom:1px solid {BORD}")
        tl=QHBoxLayout(top); tl.setContentsMargins(20,0,20,0)
        srch=QLineEdit(); srch.setPlaceholderText("🔍  Search cameras, alerts, zones …")
        srch.setFixedWidth(280)
        srch.setStyleSheet(f"background:{BG2};color:{TXT};border:1px solid {BORD2};border-radius:8px;padding:6px 12px;font-size:12px")
        tl.addWidget(srch); tl.addStretch()
        self._mode_lbl=QLabel("● DEMO MODE")
        self._mode_lbl.setStyleSheet(f"color:{AMBER};font-size:11px;font-weight:700;font-family:'Courier New';margin-right:10px")
        tl.addWidget(self._mode_lbl)
        for ic in ["🌙","🔔","⚙","↪"]:
            b=QPushButton(ic); b.setFixedSize(34,34)
            b.setStyleSheet(f"QPushButton{{background:transparent;color:{TXT2};border:none;font-size:16px;border-radius:17px}}QPushButton:hover{{background:{BG3};color:{TXT}}}")
            tl.addWidget(b)
        vl.addWidget(top)

        # Dashboard title strip
        self._title_w=QWidget(); self._title_w.setFixedHeight(66)
        self._title_w.setStyleSheet(f"background:{BG}")
        titl=QVBoxLayout(self._title_w); titl.setContentsMargins(24,10,24,8)
        self._page_title=QLabel("DASHBOARD")
        self._page_title.setStyleSheet(f"color:{WHITE};font-size:22px;font-weight:900;letter-spacing:3px")
        self._page_sub=QLabel("Welcome to your Campus Trash Management dashboard")
        self._page_sub.setStyleSheet(f"color:{ACCENT};font-size:11px")
        titl.addWidget(self._page_title); titl.addWidget(self._page_sub)
        vl.addWidget(self._title_w)

        # Stacked content area — one widget per nav item
        self._stack=QStackedWidget()
        vl.addWidget(self._stack, 1)

        # Build all panels and add to stack
        dash_panel, self._stat_labels = make_dashboard_panel(self._open_cam)
        self._panels={
            "Dashboard":           dash_panel,
            "Live WebCamera":      make_live_web_camera(self),
            "Add Users":           make_add_users_panel(),
            "Contacts Info":       make_contacts_panel(),
            "User Chart":          make_user_chart_panel(),
            "Camera Directory":    make_camera_directory_panel(),
            "Manage Files":        make_manage_files_panel(),
            "Invoices / Balances": self._make_invoices_panel(),
            "Profile Form":        make_profile_panel(),
            "Calendar":            make_calendar_panel(),
            "FAQ Page":            make_faq_panel(),
            "Building Alerts":     make_building_alerts_panel(),
            "Accumulated Alerts":  make_accumulated_alerts_panel(),
            "Community Chart":     make_community_chart_panel(),
        }
        for panel in self._panels.values():
            self._stack.addWidget(panel)

        self._stack.setCurrentWidget(self._panels["Dashboard"])
        return area

    def _make_invoices_panel(self) -> QWidget:
        w=QWidget(); w.setStyleSheet(f"background:{BG}")
        lay=QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
        lay.addWidget(QLabel("<b style='font-size:18px;color:#e8eef8'>Invoices & Balances</b>"))
        tbl=QTableWidget(0,5)
        tbl.setHorizontalHeaderLabels(["INVOICE #","DESCRIPTION","AMOUNT","DATE","STATUS"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tbl.verticalHeader().setVisible(False); tbl.setAlternatingRowColors(True)
        tbl.setStyleSheet(f"QTableWidget{{background:{BG2};color:{TXT};gridline-color:{BORD};border:none;border-radius:10px;font-size:12px}}QTableWidget::item{{padding:8px}}QHeaderView::section{{background:{BG3};color:{TXT2};padding:8px;border:none;font-size:10px;font-weight:700;letter-spacing:1px}}")
        invoices=[
            ("INV-2025-001","Camera Maintenance","₹12,500","2025-04-01","PAID"),
            ("INV-2025-002","Software License","₹45,000","2025-03-15","PAID"),
            ("INV-2025-003","Network Upgrade","₹28,000","2025-03-01","PENDING"),
            ("INV-2025-004","Hardware Repair","₹8,500","2025-02-20","PAID"),
            ("INV-2025-005","New Camera Units","₹95,000","2025-02-01","OVERDUE"),
        ]
        for row in invoices:
            r=tbl.rowCount(); tbl.insertRow(r)
            status_col={"PAID":GREEN,"PENDING":AMBER,"OVERDUE":RED}.get(row[4],TXT2)
            for ci,v in enumerate(row):
                it=QTableWidgetItem(v); it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if ci==4: it.setForeground(QColor(status_col)); it.setFont(QFont("Segoe UI",10,QFont.Weight.Bold))
                tbl.setItem(r,ci,it)
        lay.addWidget(tbl); lay.addStretch()
        return _scroll_wrap(w)

    # ── Nav click ─────────────────────────────────────
    def _nav_click(self, label: str):
        for l,b in self._nav_btns.items(): b.set_active(l==label)
        panel=self._panels.get(label)
        if panel: self._stack.setCurrentWidget(panel)
        self._page_title.setText(label.upper())
        subtitles={
            "Dashboard":"Welcome to your Campus Trash Management dashboard",
            "Add Users":"Create and manage system user accounts",
            "Contacts Info":"View and manage contact directory",
            "User Chart":"Analytics and charts for user activity",
            "Camera Directory":"All registered cameras and their status",
            "Manage Files":"Browse and manage captured snapshots",
            "Invoices / Balances":"Financial records and payment status",
            "Profile Form":"Edit your profile information",
            "Calendar":"Scheduled events and maintenance calendar",
            "FAQ Page":"Frequently asked questions",
            "Building Alerts":"Alerts breakdown by building zone",
            "Accumulated Alerts":"Cumulative alert trends over time",
            "Community Chart":"Community engagement and trash type analytics",
        }
        self._page_sub.setText(subtitles.get(label,""))
        self._status_lbl.setText(f"Section: {label}")

    # ── Camera modal ──────────────────────────────────
    def _open_cam(self, cam_id: int, index: int):
        cam=next((c for c in CAMERAS if c["id"]==cam_id), CAMERAS[0])
        CameraModal(cam, index, self).exec()

    # ── WebSocket ─────────────────────────────────────
    def _start_ws(self):
        self._ws=WSWorker()
        self._ws.event_received.connect(self._on_ws)
        self._ws.connected.connect(lambda: (
            self._ws_badge.setText("● LIVE"),
            self._ws_badge.setStyleSheet(f"color:{GREEN};font-size:11px;font-weight:700;margin-left:16px")
        ))
        self._ws.disconnected.connect(lambda: (
            self._ws_badge.setText("● OFFLINE"),
            self._ws_badge.setStyleSheet(f"color:{RED};font-size:11px;font-weight:700;margin-left:16px")
        ))
        self._ws.start()

    def _on_ws(self, data: dict):
        if data.get("type")!="new_event": return
        self._ws_count+=1
        ws_v=self._stat_labels.get("WS Events")
        if ws_v: ws_v.setText(str(self._ws_count))
        self._refresh()

    # ── Refresh ───────────────────────────────────────
    def _refresh(self):
        s=self.api.summary()
        mapping={"Live Alerts":"pending_alerts","Events Today":"events_today","Clean Score":"cleanliness_score"}
        for title,key in mapping.items():
            lbl=self._stat_labels.get(title)
            if lbl:
                v=s.get(key,"—")
                lbl.setText(f"{v}%" if key=="cleanliness_score" else str(v))
        cam_lbl=self._stat_labels.get("Cameras")
        if cam_lbl: cam_lbl.setText(f"{s.get('cameras_online','—')}/{s.get('cameras_total','—')}")
        if self.api.is_online():
            self._mode_lbl.setText("● LIVE API")
            self._mode_lbl.setStyleSheet(f"color:{GREEN};font-size:11px;font-weight:700;font-family:'Courier New';margin-right:10px")
        else:
            self._mode_lbl.setText("● DEMO MODE")
            self._mode_lbl.setStyleSheet(f"color:{AMBER};font-size:11px;font-weight:700;font-family:'Courier New';margin-right:10px")
        self._status_lbl.setText(f"Last refresh: {datetime.now().strftime('%H:%M:%S')} · Python 3.14 · FastAPI · MySQL · YOLOv11")

    def _tick(self): self._clk.setText(datetime.now().strftime("%H:%M:%S  %d %b %Y"))

    def handle_live_detection(self, data):
        """This runs when the 'Detect' button is clicked in the Camera Panel"""
        # 1. Update the 'Live Alerts' stat card on the main dashboard
        # Your code stores these in self._stat_labels
        lbl = self._stat_labels.get("Live Alerts")
        if lbl:
            current = lbl.text()
            # If current text is '—' or '0', start at 1, otherwise increment
            count = int(current) if current.isdigit() else 0
            lbl.setText(str(count + 1))
            # Flash the text color to alert the user
            lbl.setStyleSheet(f"color:{RED};font-size:28px;font-weight:900;font-family:'Courier New'")
            QTimer.singleShot(1000, lambda: lbl.setStyleSheet(
                f"color:{RED};font-size:28px;font-weight:900;font-family:'Courier New'"))

        # 2. Show a message in the status bar
        self.statusBar().showMessage(f"🚨 TRASH DETECTED: {data['label']} at {data['time']}", 5000)


# ══════════════════════════════════════════════════════
#  LOGIN DIALOG
# ══════════════════════════════════════════════════════

class LoginDialog(QDialog):
    def __init__(self, api: APIClient):
        super().__init__(); self.api=api
        self.setWindowTitle("Guard Up — Login"); self.setFixedSize(450,350)
        self.setStyleSheet(f"QDialog{{background:{BG2};color:{TXT};font-family:'Segoe UI'}}QLabel{{color:{TXT}}}QLineEdit{{background:{BG3};color:{TXT};border:1px solid {BORD2};border-radius:8px;padding:8px 12px;font-size:13px}}")
        lay=QVBoxLayout(self); lay.setContentsMargins(32,28,32,24); lay.setSpacing(12)
        lay.addWidget(QLabel("<b style='font-size:17px;color:#fff'>🗑  Guard Up Login</b>"))
        lay.addWidget(QLabel(f"<span style='color:{ACCENT};font-size:11px'>Campus Trash Management System</span>"))
        lay.addWidget(QLabel("Username:")); self.u=QLineEdit(); self.u.setText("admin"); lay.addWidget(self.u)
        lay.addWidget(QLabel("Password:")); self.p=QLineEdit(); self.p.setEchoMode(QLineEdit.EchoMode.Password); self.p.setText("admin123"); lay.addWidget(self.p)
        self.hint=QLabel(""); self.hint.setStyleSheet(f"color:{AMBER};font-size:11px"); lay.addWidget(self.hint)
        btns=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Login →")
        btns.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet(f"QPushButton{{background:rgba(0,212,170,0.15);color:{ACCENT};border:1px solid {ACCENT};border-radius:8px;padding:7px 20px;font-weight:700}}")
        btns.accepted.connect(self._try); btns.rejected.connect(self.reject); lay.addWidget(btns)

    def _try(self):
        if self.api.login(self.u.text().strip(), self.p.text()): self.accept()
        else:
            self.hint.setText("⚠ Login failed — opening in Demo Mode …")
            QTimer.singleShot(1500, self.accept)


# ══════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════

def main():
    app=QApplication(sys.argv)
    app.setApplicationName("Guard Up — Campus Trash Management")
    api=APIClient()
    LoginDialog(api).exec()
    win=MainWindow(api)
    win.show()
    sys.exit(app.exec())

if __name__=="__main__":
    main()