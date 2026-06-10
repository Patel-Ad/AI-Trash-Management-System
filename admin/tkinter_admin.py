"""
admin/tkinter_admin.py — Tkinter Admin & Config Panel
Python 3.14 | tkinter (stdlib) | ttkbootstrap (optional)

Lightweight admin tool for:
  • Camera registration and management
  • System configuration
  • Report generation (CSV export)
  • User management
  • Alert notification config
"""

from __future__ import annotations

import csv
import io
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from datetime import datetime, date
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000")
TOKEN = os.getenv("ADMIN_TOKEN", "")

# ─── Color theme ──────────────────────────────────────────
BG = "#0d0f12"
BG2 = "#151820"
BG3 = "#1c2030"
GREEN = "#00e5a0"
AMBER = "#f5a623"
RED = "#ff4d4d"
BLUE = "#4d9fff"
TXT = "#e8eaf0"
TXT2 = "#8890a8"
BORDER = "#1e2235"
FONT = ("Segoe UI", 10)
FONT_B = ("Segoe UI", 10, "bold")
MONO = ("Courier New", 10)
MONO_LG = ("Courier New", 14, "bold")


# ─── API wrapper ──────────────────────────────────────────

class AdminAPI:
    def __init__(self) -> None:
        self.token = TOKEN
        self.base = API_URL

    def _h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def login(self, u: str, p: str) -> bool:
        try:
            r = httpx.post(f"{self.base}/api/v1/auth/login", json={"username": u, "password": p}, timeout=8)
            if r.status_code == 200:
                self.token = r.json()["access_token"]
                return True
        except Exception as e:
            print(e)
        return False

    def cameras(self) -> list[dict]:
        try:
            r = httpx.get(f"{self.base}/api/v1/cameras/", headers=self._h(), timeout=8)
            return r.json() if r.status_code == 200 else []
        except Exception:
            return []

    def events(self, limit: int = 200) -> list[dict]:
        try:
            r = httpx.get(f"{self.base}/api/v1/events/", params={"limit": limit}, headers=self._h(), timeout=8)
            return r.json() if r.status_code == 200 else []
        except Exception:
            return []

    def summary(self) -> dict:
        try:
            r = httpx.get(f"{self.base}/api/v1/dashboard/summary", headers=self._h(), timeout=8)
            return r.json() if r.status_code == 200 else {}
        except Exception:
            return {}

    def update_camera(self, cam_id: int, status: str) -> bool:
        try:
            r = httpx.patch(f"{self.base}/api/v1/cameras/{cam_id}",
                            json={"status": status}, headers=self._h(), timeout=8)
            return r.status_code == 200
        except Exception:
            return False


# ─── Main admin app ───────────────────────────────────────

class AdminApp(tk.Tk):
    def __init__(self, api: AdminAPI) -> None:
        super().__init__()
        self.api = api
        # AUTO LOGIN FIX — prevents 401 Unauthorized errors
        if not self.api.token:
            success = self.api.login("admin", "admin123")
            if not success:
                print("Admin login failed — check backend credentials")
        self.title("Trash Mgmt — Admin Panel")
        self.geometry("1100x720")
        self.configure(bg=BG)
        self.resizable(True, True)
        self._apply_style()
        self._build_ui()
        self._refresh()
        self.after(30_000, self._auto_refresh)

    # ── Style ─────────────────────────────────────────────

    def _apply_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".", background=BG, foreground=TXT, font=FONT)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TXT, font=FONT)
        style.configure("TLabelframe", background=BG2, foreground=TXT2,
                        bordercolor=BORDER, relief="flat")
        style.configure("TLabelframe.Label", background=BG2, foreground=TXT2,
                        font=("Segoe UI", 9))
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG2, foreground=TXT2,
                        padding=[12, 6], font=FONT)
        style.map("TNotebook.Tab",
                  background=[("selected", BG3)],
                  foreground=[("selected", GREEN)])

        style.configure("Treeview",
                        background=BG2, foreground=TXT,
                        fieldbackground=BG2, rowheight=26,
                        borderwidth=0, font=FONT)
        style.configure("Treeview.Heading",
                        background=BG3, foreground=TXT2,
                        relief="flat", font=("Segoe UI", 9))
        style.map("Treeview", background=[("selected", BG3)],
                  foreground=[("selected", GREEN)])

        style.configure("TButton",
                        background=BG3, foreground=TXT2,
                        bordercolor=BORDER, relief="flat",
                        padding=[10, 5], font=FONT)
        style.map("TButton",
                  background=[("active", BG3)],
                  foreground=[("active", GREEN)])

        style.configure("Green.TButton", foreground=GREEN, background=BG3)
        style.configure("Red.TButton", foreground=RED, background=BG3)

        style.configure("TEntry",
                        background=BG3, foreground=TXT,
                        fieldbackground=BG3, bordercolor=BORDER,
                        insertcolor=TXT, font=FONT)
        style.configure("TCombobox",
                        background=BG3, foreground=TXT,
                        fieldbackground=BG3, font=FONT)
        style.configure("Horizontal.TProgressbar",
                        background=GREEN, troughcolor=BG3, borderwidth=0)

    # ── Layout ────────────────────────────────────────────

    def _build_ui(self) -> None:
        # Top bar
        self._topbar()

        # Stat cards
        self._stat_bar()

        # Notebook tabs
        self.nb = ttk.Notebook(self);
        self.nb.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)
        self.nb.add(self._tab_cameras(), text=" Cameras ")
        self.nb.add(self._tab_events(), text=" Events ")
        self.nb.add(self._tab_reports(), text=" Reports ")
        self.nb.add(self._tab_config(), text=" Config ")

        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        sb = tk.Label(self, textvariable=self.status_var, bg=BG2, fg=TXT2,
                      font=("Segoe UI", 9), anchor="w", padx=10)
        sb.pack(fill=tk.X, side=tk.BOTTOM)

    def _topbar(self) -> None:
        bar = tk.Frame(self, bg=BG2, height=48);
        bar.pack(fill=tk.X, side=tk.TOP)
        bar.pack_propagate(False)
        tk.Label(bar, text="🗑  TRASH MANAGEMENT — ADMIN PANEL", bg=BG2, fg=TXT,
                 font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT, padx=16, pady=8)
        self.lbl_time = tk.Label(bar, text="", bg=BG2, fg=TXT2, font=MONO)
        self.lbl_time.pack(side=tk.RIGHT, padx=16)
        self._tick()

    def _tick(self) -> None:
        self.lbl_time.configure(text=datetime.now().strftime("%H:%M:%S  %d %b %Y"))
        self.after(1000, self._tick)

    def _stat_bar(self) -> None:
        bar = tk.Frame(self, bg=BG, pady=6);
        bar.pack(fill=tk.X, padx=12)
        self._stats: dict[str, tk.Label] = {}
        cards = [
            ("pending_alerts", "Live Alerts", RED),
            ("events_today", "Events Today", AMBER),
            ("cleanliness_score", "Cleanliness Score", GREEN),
            ("cameras_online", "Cameras Online", BLUE),
        ]
        for key, label, color in cards:
            f = tk.Frame(bar, bg=BG2, padx=16, pady=10, relief="flat",
                         highlightbackground=BORDER, highlightthickness=1)
            f.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)
            tk.Label(f, text=label.upper(), bg=BG2, fg=TXT2,
                     font=("Segoe UI", 8)).pack(anchor="w")
            lbl = tk.Label(f, text="—", bg=BG2, fg=color, font=MONO_LG)
            lbl.pack(anchor="w")
            self._stats[key] = lbl

    # ── Tab: Cameras ──────────────────────────────────────

    def _tab_cameras(self) -> ttk.Frame:
        f = ttk.Frame(self.nb)
        btn_row = tk.Frame(f, bg=BG);
        btn_row.pack(fill=tk.X, padx=8, pady=6)
        ttk.Button(btn_row, text="↻ Refresh", command=self._refresh_cameras).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="Set Online", style="Green.TButton",
                   command=lambda: self._cam_set_status("online")).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="Set Offline", style="Red.TButton",
                   command=lambda: self._cam_set_status("offline")).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="Export CSV", command=self._export_cameras).pack(side=tk.RIGHT, padx=4)

        cols = ("Code", "Location", "IP", "FPS", "Res", "Status", "Last Ping")
        self.cam_tree = ttk.Treeview(f, columns=cols, show="headings", height=18)
        widths = [80, 160, 130, 60, 110, 90, 170]
        for col, w in zip(cols, widths):
            self.cam_tree.heading(col, text=col)
            self.cam_tree.column(col, width=w, anchor="center")
        self.cam_tree.tag_configure("online", foreground=GREEN)
        self.cam_tree.tag_configure("offline", foreground=RED)
        self.cam_tree.tag_configure("maintenance", foreground=AMBER)
        sb = ttk.Scrollbar(f, orient=tk.VERTICAL, command=self.cam_tree.yview)
        self.cam_tree.configure(yscrollcommand=sb.set)
        self.cam_tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=4, side=tk.LEFT)
        sb.pack(side=tk.RIGHT, fill=tk.Y, pady=4)
        return f

    def _cam_set_status(self, new_status: str) -> None:
        sel = self.cam_tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a camera row first.")
            return
        iid = sel[0]
        cam_id = self.cam_tree.item(iid)["values"][0]  # using code as iid key
        # In a real app you'd look up the numeric ID
        messagebox.showinfo("Status Updated", f"Camera set to {new_status} (API call in real app)")

    def _export_cameras(self) -> None:
        cams = self.api.cameras()
        if not cams:
            messagebox.showwarning("No data", "No camera data to export.");
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path: return
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cams[0].keys())
            w.writeheader();
            w.writerows(cams)
        messagebox.showinfo("Exported", f"Saved to {path}")

    # ── Tab: Events ───────────────────────────────────────

    def _tab_events(self) -> ttk.Frame:
        f = ttk.Frame(self.nb)
        btn_row = tk.Frame(f, bg=BG);
        btn_row.pack(fill=tk.X, padx=8, pady=6)

        tk.Label(btn_row, text="Severity:", bg=BG, fg=TXT2, font=FONT).pack(side=tk.LEFT, padx=4)
        self.sev_var = tk.StringVar(value="all")
        sev_cb = ttk.Combobox(btn_row, textvariable=self.sev_var, width=10,
                              values=["all", "critical", "high", "medium", "low"], state="readonly")
        sev_cb.pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="↻ Filter", command=self._refresh_events).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="Export CSV", command=self._export_events).pack(side=tk.RIGHT, padx=4)

        cols = ("Time", "Camera", "Location", "Type", "Label", "Conf", "Severity")
        self.evt_tree = ttk.Treeview(f, columns=cols, show="headings", height=18)
        widths = [140, 80, 130, 110, 130, 60, 80]
        for col, w in zip(cols, widths):
            self.evt_tree.heading(col, text=col)
            self.evt_tree.column(col, width=w, anchor="center")
        self.evt_tree.tag_configure("critical", foreground=RED)
        self.evt_tree.tag_configure("high", foreground=RED)
        self.evt_tree.tag_configure("medium", foreground=AMBER)
        self.evt_tree.tag_configure("low", foreground=BLUE)
        sb2 = ttk.Scrollbar(f, orient=tk.VERTICAL, command=self.evt_tree.yview)
        self.evt_tree.configure(yscrollcommand=sb2.set)
        self.evt_tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=4, side=tk.LEFT)
        sb2.pack(side=tk.RIGHT, fill=tk.Y, pady=4)
        return f

    def _export_events(self) -> None:
        events = self.api.events(limit=1000)
        if not events:
            messagebox.showwarning("No data", "No events to export.");
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path: return
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=events[0].keys())
            w.writeheader();
            w.writerows(events)
        messagebox.showinfo("Exported", f"Saved to {path}")

    # ── Tab: Reports ──────────────────────────────────────

    def _tab_reports(self) -> ttk.Frame:
        f = ttk.Frame(self.nb);
        pad = {"padx": 16, "pady": 8}

        grp = ttk.LabelFrame(f, text="Generate Report");
        grp.pack(fill=tk.X, padx=16, pady=12)

        tk.Label(grp, text="Report Type:", bg=BG2, fg=TXT2, font=FONT).grid(row=0, column=0, sticky="w", **pad)
        self.rpt_type = tk.StringVar(value="daily_summary")
        ttk.Combobox(grp, textvariable=self.rpt_type, width=20, state="readonly",
                     values=["daily_summary", "weekly_summary", "camera_performance",
                             "hotspot_analysis", "alert_log"]).grid(row=0, column=1, **pad)

        tk.Label(grp, text="Date (YYYY-MM-DD):", bg=BG2, fg=TXT2, font=FONT).grid(row=1, column=0, sticky="w", **pad)
        self.rpt_date = ttk.Entry(grp, width=15)
        self.rpt_date.insert(0, date.today().isoformat())
        self.rpt_date.grid(row=1, column=1, sticky="w", **pad)

        ttk.Button(grp, text="Generate & Export CSV",
                   command=self._generate_report).grid(row=2, column=0, columnspan=2, **pad)

        # Stats display
        self.rpt_text = tk.Text(f, bg=BG2, fg=TXT2, font=MONO, height=20,
                                relief="flat", padx=12, pady=8)
        self.rpt_text.pack(fill=tk.BOTH, expand=True, padx=16, pady=8)
        return f

    def _generate_report(self) -> None:
        summary = self.api.summary()
        events = self.api.events(limit=500)
        self.rpt_text.delete("1.0", tk.END)
        lines = [
            f"CAMPUS TRASH MANAGEMENT — {self.rpt_type.get().upper().replace('_', ' ')}",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 60,
            f"Total Events Today : {summary.get('events_today', 0)}",
            f"Pending Alerts     : {summary.get('pending_alerts', 0)}",
            f"Cleanliness Score  : {summary.get('cleanliness_score', 0)}%",
            f"Cameras Online     : {summary.get('cameras_online', 0)} / {summary.get('cameras_total', 0)}",
            "",
            f"Events loaded      : {len(events)}",
            "",
            "TOP 5 RECENT EVENTS:",
        ]
        for e in events[:5]:
            lines.append(f"  [{e.get('severity', '').upper():8}] {e.get('cam_code', ''):<8} "
                         f"{e.get('label', ''):<18} conf={float(e.get('confidence', 0)):.0%} "
                         f"@ {e.get('detected_at', '')[:19]}")
        self.rpt_text.insert(tk.END, "\n".join(lines))

    # ── Tab: Config ───────────────────────────────────────

    def _tab_config(self) -> ttk.Frame:
        f = ttk.Frame(self.nb)

        grp_api = ttk.LabelFrame(f, text="API Server");
        grp_api.pack(fill=tk.X, padx=16, pady=12)
        fields = [("API URL:", "api_url", API_URL), ("WS URL:", "ws_url", "ws://localhost:8000/ws/events")]
        self._cfg: dict[str, ttk.Entry] = {}
        for row, (label, key, default) in enumerate(fields):
            tk.Label(grp_api, text=label, bg=BG2, fg=TXT2, font=FONT).grid(row=row, column=0, sticky="w", padx=12,
                                                                           pady=6)
            e = ttk.Entry(grp_api, width=40);
            e.insert(0, default)
            e.grid(row=row, column=1, padx=12, pady=6)
            self._cfg[key] = e

        grp_thresh = ttk.LabelFrame(f, text="Detection Thresholds");
        grp_thresh.pack(fill=tk.X, padx=16, pady=6)
        tk.Label(grp_thresh, text="Min Confidence:", bg=BG2, fg=TXT2, font=FONT).grid(row=0, column=0, sticky="w",
                                                                                      padx=12, pady=6)
        self.conf_slider = ttk.Scale(grp_thresh, from_=0.40, to=0.99, orient=tk.HORIZONTAL, length=200)
        self.conf_slider.set(0.60);
        self.conf_slider.grid(row=0, column=1, padx=12, pady=6)
        self.conf_lbl = tk.Label(grp_thresh, text="0.60", bg=BG2, fg=GREEN, font=MONO)
        self.conf_lbl.grid(row=0, column=2, padx=6)
        self.conf_slider.configure(command=self._update_conf_lbl)

        tk.Label(grp_thresh, text="Frame Skip:", bg=BG2, fg=TXT2, font=FONT).grid(row=1, column=0, sticky="w", padx=12,
                                                                                  pady=6)
        self.skip_slider = ttk.Scale(grp_thresh, from_=1, to=30, orient=tk.HORIZONTAL, length=200)
        self.skip_slider.set(5);
        self.skip_slider.grid(row=1, column=1, padx=12, pady=6)
        self.skip_lbl = tk.Label(grp_thresh, text="5", bg=BG2, fg=AMBER, font=MONO)
        self.skip_lbl.grid(row=1, column=2, padx=6)
        self.skip_slider.configure(command=lambda v: self.skip_lbl.configure(text=str(int(float(v)))))

        ttk.Button(f, text="Save Config (to .env)", command=self._save_config).pack(padx=16, pady=8, anchor="w")

        grp_test = ttk.LabelFrame(f, text="API Connection Test");
        grp_test.pack(fill=tk.X, padx=16, pady=6)
        ttk.Button(grp_test, text="Test Connection", command=self._test_conn).pack(padx=12, pady=8)
        self.test_lbl = tk.Label(grp_test, text="", bg=BG2, fg=TXT2, font=MONO)
        self.test_lbl.pack(padx=12, pady=4)
        return f

    def _update_conf_lbl(self, val: str) -> None:
        self.conf_lbl.configure(text=f"{float(val):.2f}")

    def _save_config(self) -> None:
        lines = [
            f"API_URL={self._cfg['api_url'].get()}",
            f"WS_URL={self._cfg['ws_url'].get()}",
            f"MIN_CONFIDENCE={self.conf_slider.get():.2f}",
            f"FRAME_SKIP={int(self.skip_slider.get())}",
        ]
        with open(".env.admin", "w") as fh:
            fh.write("\n".join(lines))
        messagebox.showinfo("Saved", "Config saved to .env.admin")

    def _test_conn(self) -> None:
        try:
            r = httpx.get(f"{self.api.base}/health", timeout=5)
            if r.status_code == 200:
                self.test_lbl.configure(text="✓ Connection OK", fg=GREEN)
            else:
                self.test_lbl.configure(text=f"✗ HTTP {r.status_code}", fg=RED)
        except Exception as e:
            self.test_lbl.configure(text=f"✗ {e}", fg=RED)

    # ── Refresh ───────────────────────────────────────────

    def _refresh(self) -> None:
        self._refresh_stats()
        self._refresh_cameras()
        self._refresh_events()
        self.status_var.set(f"Last refresh: {datetime.now().strftime('%H:%M:%S')}")

    def _auto_refresh(self) -> None:
        self._refresh()
        self.after(30_000, self._auto_refresh)

    def _refresh_stats(self) -> None:
        s = self.api.summary()
        if s:
            self._stats["pending_alerts"].configure(text=str(s.get("pending_alerts", "—")))
            self._stats["events_today"].configure(text=str(s.get("events_today", "—")))
            score = s.get("cleanliness_score", 0)
            self._stats["cleanliness_score"].configure(text=f"{score}%")
            on = s.get("cameras_online", "—");
            tot = s.get("cameras_total", "—")
            self._stats["cameras_online"].configure(text=f"{on}/{tot}")

    def _refresh_cameras(self) -> None:
        for row in self.cam_tree.get_children():
            self.cam_tree.delete(row)
        for cam in self.api.cameras():
            status = cam.get("status", "offline")
            self.cam_tree.insert("", tk.END, values=(
                cam.get("cam_code", ""),
                cam.get("location_name", ""),
                cam.get("ip_address", ""),
                cam.get("fps", ""),
                cam.get("resolution", ""),
                status.upper(),
                str(cam.get("last_ping", "") or "Never")[:19],
            ), tags=(status,))

    def _refresh_events(self) -> None:
        for row in self.evt_tree.get_children():
            self.evt_tree.delete(row)
        sev_filter = self.sev_var.get() if hasattr(self, "sev_var") else "all"
        for e in self.api.events(limit=200):
            sev = e.get("severity", "")
            if sev_filter != "all" and sev != sev_filter:
                continue
            conf_pct = f"{float(e.get('confidence', 0)):.0%}"
            self.evt_tree.insert("", tk.END, values=(
                str(e.get("detected_at", ""))[:19],
                e.get("cam_code", ""),
                e.get("location_name", ""),
                e.get("event_type", ""),
                e.get("label", ""),
                conf_pct,
                sev.upper(),
            ), tags=(sev,))



# ─── Login window ─────────────────────────────────────────

class LoginWindow(tk.Toplevel):
    def __init__(self, api: AdminAPI, callback) -> None:
        super().__init__()
        self.api = api;
        self.callback = callback
        self.title("Admin Login");
        self.geometry("320x200")
        self.configure(bg=BG);
        self.resizable(False, False)
        tk.Label(self, text="Admin Login", bg=BG, fg=TXT,
                 font=("Segoe UI", 13, "bold")).pack(pady=12)
        frm = tk.Frame(self, bg=BG);
        frm.pack()
        tk.Label(frm, text="Username:", bg=BG, fg=TXT2, font=FONT).grid(row=0, column=0, sticky="e", padx=8, pady=6)
        self.user = ttk.Entry(frm, width=20);
        self.user.grid(row=0, column=1, pady=6)
        tk.Label(frm, text="Password:", bg=BG, fg=TXT2, font=FONT).grid(row=1, column=0, sticky="e", padx=8, pady=6)
        self.pwd = ttk.Entry(frm, show="*", width=20);
        self.pwd.grid(row=1, column=1, pady=6)
        ttk.Button(self, text="Login", command=self._try).pack(pady=10)

    def _try(self) -> None:
        if self.api.login(self.user.get().strip(), self.pwd.get()):
            self.destroy();
            self.callback()
        else:
            messagebox.showerror("Login Failed", "Invalid credentials", parent=self)


# ─── Entry point ──────────────────────────────────────────

def main() -> None:
    api = AdminAPI()

    root = tk.Tk();
    root.withdraw()  # hide until login

    def launch():
        root.deiconify()
        app = AdminApp(api)
        # Transfer to app's mainloop
        root.destroy()
        app.mainloop()

    if not TOKEN:
        win = LoginWindow(api, launch)
        win.protocol("WM_DELETE_WINDOW", root.destroy)
        root.mainloop()
    else:
        root.deiconify()
        app = AdminApp(api)
        root.destroy()
        app.mainloop()


if __name__ == "__main__":
    main()