import calendar
import datetime
import os
import threading
import tkinter as tk
from tkinter import font as tkfont
from zoneinfo import ZoneInfo

import qrcode
import requests

# Google API imports
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from PIL import ImageTk

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"

# Optional: Request a free key at https://api-v3.mbta.com/
MBTA_API_KEY = ""


# =========================================================
# CUSTOM ROUNDED UI HELPERS (Pure Tkinter Canvas)
# =========================================================
def draw_rounded_rect(canvas, x1, y1, x2, y2, r=20, **kwargs):
    """Draws a smooth rounded rectangle on a tk.Canvas."""
    r = max(2, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


class RoundedCard(tk.Canvas):
    """A modern rounded card container that hosts an inner tk.Frame."""

    def __init__(
        self,
        parent,
        bg_color="#FFFFFF",
        border_color="#B7D7ED",
        border_width=1,
        radius=22,
        pad=12,
        outer_bg=None,
        height=None,
    ):
        if outer_bg is None:
            outer_bg = parent.cget("bg")
        super().__init__(
            parent,
            bg=outer_bg,
            highlightthickness=0,
            bd=0,
            height=height if height else 10,
        )
        self.bg_color = bg_color
        self.border_color = border_color
        self.border_width = border_width
        self.radius = radius
        self.pad = pad

        self.inner = tk.Frame(self, bg=bg_color)
        self._window_id = self.create_window(
            pad, pad, window=self.inner, anchor="nw"
        )
        self.bind("<Configure>", self._redraw)

    def _redraw(self, event=None):
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 10:
            return
        self.delete("card_bg")
        b = self.border_width
        draw_rounded_rect(
            self,
            b,
            b,
            w - b,
            h - b,
            r=self.radius,
            fill=self.bg_color,
            outline=self.border_color,
            width=b,
            tags="card_bg",
        )
        self.tag_lower("card_bg")
        self.coords(self._window_id, self.pad, self.pad)
        self.itemconfigure(
            self._window_id,
            width=max(1, w - self.pad * 2),
            height=max(1, h - self.pad * 2),
        )


class PillButton(tk.Canvas):
    """A playful, touch-friendly pill-shaped button with hover states."""

    def __init__(
        self,
        parent,
        text,
        command=None,
        bg_color="#4B9CD3",
        fg_color="#FFFFFF",
        hover_bg="#2C5080",
        border_color="",
        font_spec=("Helvetica", 11, "bold"),
        padx=18,
        pady=8,
        radius=18,
    ):
        outer_bg = parent.cget("bg")
        f = tkfont.Font(font=font_spec)
        w = f.measure(text) + padx * 2
        h = f.metrics("linespace") + pady * 2

        super().__init__(
            parent,
            width=w,
            height=h,
            bg=outer_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.text = text
        self.command = command
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.hover_bg = hover_bg
        self.border_color = border_color
        self.font_spec = font_spec
        self.radius = radius
        self._current_bg = bg_color

        self._render()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _render(self):
        self.delete("all")
        w = int(self.cget("width"))
        h = int(self.cget("height"))
        outline = self.border_color if self.border_color else self._current_bg
        draw_rounded_rect(
            self,
            2,
            2,
            w - 2,
            h - 2,
            r=self.radius,
            fill=self._current_bg,
            outline=outline,
            width=1,
        )
        self.create_text(
            w / 2,
            h / 2,
            text=self.text,
            fill=self.fg_color,
            font=self.font_spec,
        )

    def _on_enter(self, _e):
        self._current_bg = self.hover_bg
        self._render()

    def _on_leave(self, _e):
        self._current_bg = self.bg_color
        self._render()

    def _on_click(self, _e):
        if self.command:
            self.command()

    def set_theme(self, bg_color, fg_color, hover_bg, border_color=""):
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.hover_bg = hover_bg
        self.border_color = border_color
        self._current_bg = bg_color
        self._render()


# =========================================================
# MAIN APPLICATION
# =========================================================
class BostonSmartCalendar(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Boston Smart Calendar")

        # --- CUSTOM BLUE PALETTE (Carolina Blue Primary) ---
        self.LOCAL_TZ = ZoneInfo("America/New_York")
        self.CAROLINA_BLUE = "#4B9CD3" # Main color
        self.NAVY = "#13294B"          # Accent (PMS 2767 C)
        self.BOLIN_CREEK = "#2C5080"   # Accent (PMS 2161 C)
        self.FORDHAM = "#B7D7ED"       # Accent (PMS 290 C)
        self.CLOUD = "#EDF5FB"         # Accent (PMS 290 C 30%)
        self.CARD_BG = "#FFFFFF"
        self.TEXT_DARK = "#13294B"
        self.TEXT_MUTED = "#4F6D8A"

        # Official MBTA line colors for transit bubbles
        self.MBTA_LINE_COLORS = {
            "red": ("#DA291C", "#FFFFFF"),
            "orange": ("#ED8B00", "#FFFFFF"),
            "green": ("#00843D", "#FFFFFF"),
            "blue": ("#003DA5", "#FFFFFF"),
            "silver": ("#7C878E", "#FFFFFF"),
            "mattapan": ("#DA291C", "#FFFFFF"),
            "commuter": ("#80276C", "#FFFFFF"),
        }

        # Pick a friendly modern font available on Windows / Raspberry Pi
        available_fonts = set(tkfont.families(self))
        self.FONT_FAMILY = next(
            (
                f
                for f in (
                    "Quicksand",
                    "Nunito",
                    "Segoe UI Rounded",
                    "Segoe UI",
                    "DejaVu Sans",
                    "Helvetica",
                )
                if f in available_fonts
            ),
            "Helvetica",
        )

        # Default fallback: Downtown Boston (Park Street / Downtown Crossing area)
        self.lat = 42.356395
        self.lon = -71.062424
        self.city_name = "Boston, MA"
        self.nearest_stop_id = None
        self.nearest_stop_name = "Locating..."

        # Google Calendar state
        self.creds = None
        self.calendar_service = None
        self.auth_popup = None
        self.current_view = "3 Day"  # Options: "Day", "3 Day", "Week", "Month"
        self.view_buttons = {}

        # --- FULLSCREEN SETUP ---
        self.attributes("-fullscreen", True)
        self.configure(bg=self.CLOUD)
        self.bind("<Escape>", lambda e: self.destroy())

        # --- BUILD UI ---
        self.create_header()
        self.create_top_panels()
        self.create_calendar_section()

        # --- START BACKGROUND LOOPS ---
        self.update_clock()
        self.init_location_and_services()
        self.load_saved_google_creds()

    # =========================================================
    # UI CONSTRUCTION
    # =========================================================
    def create_header(self):
        """Rounded Carolina Blue header bar: Date (left) & Time (right)."""
        header_card = RoundedCard(
            self,
            bg_color=self.CAROLINA_BLUE,
            border_color=self.BOLIN_CREEK,
            border_width=2,
            radius=24,
            pad=14,
            outer_bg=self.CLOUD,
            height=78,
        )
        header_card.pack(fill=tk.X, padx=18, pady=(14, 8))

        inner = header_card.inner
        self.date_label = tk.Label(
            inner,
            text="📅  FRIDAY, DECEMBER 25, 2026",
            font=(self.FONT_FAMILY, 19, "bold"),
            bg=self.CAROLINA_BLUE,
            fg="#FFFFFF",
        )
        self.date_label.pack(side=tk.LEFT, padx=12)

        self.time_label = tk.Label(
            inner,
            text="12:00:00 AM  ⏰",
            font=(self.FONT_FAMILY, 21, "bold"),
            bg=self.CAROLINA_BLUE,
            fg=self.CLOUD,
        )
        self.time_label.pack(side=tk.RIGHT, padx=12)

    def create_top_panels(self):
        """Upper rounded cards: MBTA Transit bubbles (left) and Weather bubbles (right)."""
        top_frame = tk.Frame(self, bg=self.CLOUD)
        top_frame.pack(fill=tk.X, padx=18, pady=6)
        top_frame.columnconfigure(0, weight=3)
        top_frame.columnconfigure(1, weight=2)

        # --- TRANSIT CARD (UPPER LEFT) ---
        self.transit_card = RoundedCard(
            top_frame,
            bg_color=self.CARD_BG,
            border_color=self.CAROLINA_BLUE,
            border_width=2,
            radius=24,
            pad=16,
            outer_bg=self.CLOUD,
            height=245,
        )
        self.transit_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        header_row = tk.Frame(self.transit_card.inner, bg=self.CARD_BG)
        header_row.pack(fill=tk.X, pady=(0, 8))

        self.transit_title = tk.Label(
            header_row,
            text="🚇  Nearest T Station: Locating...",
            font=(self.FONT_FAMILY, 14, "bold"),
            bg=self.CARD_BG,
            fg=self.CAROLINA_BLUE,
            anchor="w",
        )
        self.transit_title.pack(side=tk.LEFT)

        self.transit_updated_lbl = tk.Label(
            header_row,
            text="",
            font=(self.FONT_FAMILY, 10, "italic"),
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
        )
        self.transit_updated_lbl.pack(side=tk.RIGHT)

        self.transit_bubbles_frame = tk.Frame(self.transit_card.inner, bg=self.CARD_BG)
        self.transit_bubbles_frame.pack(fill=tk.BOTH, expand=True)

        self._render_transit_placeholder("Detecting your location...\nChecking MBTA live arrivals ✨")

        # --- WEATHER CARD (UPPER RIGHT) ---
        self.weather_card = RoundedCard(
            top_frame,
            bg_color=self.CARD_BG,
            border_color=self.CAROLINA_BLUE,
            border_width=2,
            radius=24,
            pad=16,
            outer_bg=self.CLOUD,
            height=245,
        )
        self.weather_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.weather_title = tk.Label(
            self.weather_card.inner,
            text="🌤️  Local Weather",
            font=(self.FONT_FAMILY, 14, "bold"),
            bg=self.CARD_BG,
            fg=self.CAROLINA_BLUE,
            anchor="w",
        )
        self.weather_title.pack(fill=tk.X, pady=(0, 8))

        self.weather_bubbles_frame = tk.Frame(self.weather_card.inner, bg=self.CARD_BG)
        self.weather_bubbles_frame.pack(fill=tk.BOTH, expand=True)

        self._render_weather_placeholder("Fetching today's forecast... ☁️")

    def _render_transit_placeholder(self, msg):
        for w in self.transit_bubbles_frame.winfo_children():
            w.destroy()
        bubble = RoundedCard(
            self.transit_bubbles_frame,
            bg_color=self.CLOUD,
            border_color=self.FORDHAM,
            border_width=1,
            radius=16,
            pad=12,
            outer_bg=self.CARD_BG,
        )
        bubble.pack(fill=tk.BOTH, expand=True)
        tk.Label(
            bubble.inner,
            text=msg,
            font=(self.FONT_FAMILY, 12),
            bg=self.CLOUD,
            fg=self.TEXT_MUTED,
            justify=tk.CENTER,
        ).pack(expand=True)

    def _render_weather_placeholder(self, msg):
        for w in self.weather_bubbles_frame.winfo_children():
            w.destroy()
        bubble = RoundedCard(
            self.weather_bubbles_frame,
            bg_color=self.CLOUD,
            border_color=self.FORDHAM,
            border_width=1,
            radius=16,
            pad=12,
            outer_bg=self.CARD_BG,
        )
        bubble.pack(fill=tk.BOTH, expand=True)
        tk.Label(
            bubble.inner,
            text=msg,
            font=(self.FONT_FAMILY, 12),
            bg=self.CLOUD,
            fg=self.TEXT_MUTED,
            justify=tk.CENTER,
        ).pack(expand=True)

    def create_calendar_section(self):
        """Bottom full-width rounded card: Google Calendar + pill view selector."""
        self.cal_card = RoundedCard(
            self,
            bg_color=self.CARD_BG,
            border_color=self.CAROLINA_BLUE,
            border_width=2,
            radius=26,
            pad=16,
            outer_bg=self.CLOUD,
        )
        self.cal_card.pack(fill=tk.BOTH, expand=True, padx=18, pady=(8, 16))

        cal_inner = self.cal_card.inner

        # Touch toolbar
        toolbar = tk.Frame(cal_inner, bg=self.CARD_BG)
        toolbar.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            toolbar,
            text="✨ My Calendar",
            font=(self.FONT_FAMILY, 15, "bold"),
            bg=self.CARD_BG,
            fg=self.NAVY,
        ).pack(side=tk.LEFT, padx=(0, 14))

        view_frame = tk.Frame(toolbar, bg=self.CARD_BG)
        view_frame.pack(side=tk.LEFT)

        for view_name in ("Day", "3 Day", "Week", "Month"):
            btn = PillButton(
                view_frame,
                text=view_name,
                font_spec=(self.FONT_FAMILY, 11, "bold"),
                padx=16,
                pady=7,
                radius=16,
                command=lambda v=view_name: self.set_calendar_view(v),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            self.view_buttons[view_name] = btn

        self.cal_status_label = tk.Label(
            toolbar,
            text="Not signed in",
            font=(self.FONT_FAMILY, 10, "italic"),
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
        )
        self.cal_status_label.pack(side=tk.LEFT, padx=12)

        PillButton(
            toolbar,
            text="Exit",
            command=self.destroy,
            bg_color=self.CLOUD,
            fg_color=self.NAVY,
            hover_bg=self.FORDHAM,
            border_color=self.FORDHAM,
            font_spec=(self.FONT_FAMILY, 11, "bold"),
            padx=16,
            pady=7,
            radius=16,
        ).pack(side=tk.RIGHT, padx=(6, 0))

        PillButton(
            toolbar,
            text="↻ Refresh",
            command=self.refresh_all,
            bg_color=self.BOLIN_CREEK,
            fg_color="#FFFFFF",
            hover_bg=self.NAVY,
            font_spec=(self.FONT_FAMILY, 11, "bold"),
            padx=16,
            pady=7,
            radius=16,
        ).pack(side=tk.RIGHT, padx=6)

        PillButton(
            toolbar,
            text="👤 Sign In",
            command=self.open_google_login_popup,
            bg_color=self.CAROLINA_BLUE,
            fg_color="#FFFFFF",
            hover_bg=self.NAVY,
            font_spec=(self.FONT_FAMILY, 11, "bold"),
            padx=16,
            pady=7,
            radius=16,
        ).pack(side=tk.RIGHT, padx=6)

        self.grid_frame = tk.Frame(cal_inner, bg=self.CARD_BG)
        self.grid_frame.pack(fill=tk.BOTH, expand=True)

        self._update_view_button_styles()
        self._render_empty_calendar_message(
            "Tap '👤 Sign In' above to connect your Google Calendar! 🚀"
        )

    def _update_view_button_styles(self):
        for name, btn in self.view_buttons.items():
            if name == self.current_view:
                btn.set_theme(
                    bg_color=self.CAROLINA_BLUE,
                    fg_color="#FFFFFF",
                    hover_bg=self.BOLIN_CREEK,
                )
            else:
                btn.set_theme(
                    bg_color=self.CLOUD,
                    fg_color=self.NAVY,
                    hover_bg=self.FORDHAM,
                    border_color=self.FORDHAM,
                )

    def set_calendar_view(self, view_name):
        if view_name == self.current_view:
            return
        self.current_view = view_name
        self._update_view_button_styles()
        if self.calendar_service:
            self._render_empty_calendar_message(f"Loading {view_name} view... ✨")
            threading.Thread(target=self._fetch_google_events, daemon=True).start()
        else:
            self._render_empty_calendar_message(
                "Tap '👤 Sign In' above to connect your Google Calendar! 🚀"
            )

    def _clear_grid(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()

    def _render_empty_calendar_message(self, message):
        self._clear_grid()
        empty_card = RoundedCard(
            self.grid_frame,
            bg_color=self.CLOUD,
            border_color=self.FORDHAM,
            border_width=1,
            radius=20,
            pad=16,
            outer_bg=self.CARD_BG,
        )
        empty_card.pack(fill=tk.BOTH, expand=True)
        tk.Label(
            empty_card.inner,
            text=message,
            font=(self.FONT_FAMILY, 14, "bold"),
            bg=self.CLOUD,
            fg=self.TEXT_MUTED,
        ).pack(expand=True)

    # =========================================================
    # CLOCK
    # =========================================================
    def update_clock(self):
        now = datetime.datetime.now(self.LOCAL_TZ)
        self.date_label.config(text=f"📅  {now.strftime('%A, %B %d, %Y')}")
        self.time_label.config(text=f"{now.strftime('%I:%M:%S %p').lstrip('0')}  ⏰")
        self.after(1000, self.update_clock)

    # =========================================================
    # LOCATION, MBTA TRANSIT & WEATHER
    # =========================================================
    def init_location_and_services(self):
        def worker():
            try:
                r = requests.get("http://ip-api.com/json/", timeout=6)
                if r.status_code == 200:
                    data = r.json()
                    if data.get("status") == "success":
                        self.lat = data["lat"]
                        self.lon = data["lon"]
                        self.city_name = f"{data.get('city', 'Boston')}, {data.get('region', 'MA')}"
            except Exception:
                pass

            self._find_nearest_mbta_station()
            self.after(0, self.update_mbta_loop)
            self.after(0, self.update_weather_loop)

        threading.Thread(target=worker, daemon=True).start()

    def _mbta_headers(self):
        headers = {"Accept": "application/vnd.api+json"}
        if MBTA_API_KEY:
            headers["x-api-key"] = MBTA_API_KEY
        return headers

    def _get_mbta_line_style(self, route_name, api_color=None):
        """Returns (bg_hex, fg_hex) matching official MBTA line colors."""
        name_low = route_name.lower()
        for key, colors in self.MBTA_LINE_COLORS.items():
            if key in name_low:
                return colors
        if api_color:
            return (f"#{api_color.lstrip('#')}", "#FFFFFF")
        return (self.CAROLINA_BLUE, "#FFFFFF")

    def _find_nearest_mbta_station(self):
        url = (
            "https://api-v3.mbta.com/stops"
            f"?filter[latitude]={self.lat}&filter[longitude]={self.lon}"
            "&filter[route_type]=0,1&sort=distance&page[limit]=1"
        )
        try:
            r = requests.get(url, headers=self._mbta_headers(), timeout=10)
            r.raise_for_status()
            stops = r.json().get("data", [])
            if stops:
                stop = stops[0]
                self.nearest_stop_id = stop["id"]
                self.nearest_stop_name = stop["attributes"]["name"]
            else:
                self.nearest_stop_id = "place-pktrm"
                self.nearest_stop_name = "Park Street (Fallback)"
        except Exception:
            self.nearest_stop_id = "place-pktrm"
            self.nearest_stop_name = "Park Street (Fallback)"

        self.after(
            0,
            lambda: self.transit_title.config(
                text=f"🚇  Nearest T Station: {self.nearest_stop_name}"
            ),
        )

    def update_mbta_loop(self):
        threading.Thread(target=self._fetch_mbta_predictions, daemon=True).start()
        self.after(30000, self.update_mbta_loop)

    def _fetch_mbta_predictions(self):
        if not self.nearest_stop_id:
            return
        now = datetime.datetime.now(self.LOCAL_TZ)
        url = (
            "https://api-v3.mbta.com/predictions"
            f"?filter[stop]={self.nearest_stop_id}"
            "&include=route,trip&sort=arrival_time"
        )
        grouped = {}
        error_msg = None
        try:
            r = requests.get(url, headers=self._mbta_headers(), timeout=10)
            r.raise_for_status()
            payload = r.json()

            routes = {}
            trips = {}
            for item in payload.get("included", []):
                if item["type"] == "route":
                    attrs = item["attributes"]
                    routes[item["id"]] = (
                        attrs.get("long_name") or item["id"],
                        attrs.get("color"),
                    )
                elif item["type"] == "trip":
                    trips[item["id"]] = item["attributes"].get("headsign", "Unknown")

            for pred in payload.get("data", []):
                attrs = pred.get("attributes", {})
                time_str = attrs.get("arrival_time") or attrs.get("departure_time")
                if not time_str:
                    continue

                arr_dt = datetime.datetime.fromisoformat(time_str).astimezone(self.LOCAL_TZ)
                mins_away = max(0, int((arr_dt - now).total_seconds() // 60))

                route_id = pred["relationships"]["route"]["data"]["id"]
                trip_id = pred["relationships"]["trip"]["data"]["id"]
                route_name, api_color = routes.get(route_id, (route_id, None))
                headsign = trips.get(trip_id, "Inbound/Outbound")

                key = (route_name, headsign, api_color)
                grouped.setdefault(key, [])
                if len(grouped[key]) < 3:
                    label = "NOW!" if mins_away == 0 else f"{mins_away}m"
                    grouped[key].append(label)
        except Exception as e:
            error_msg = f"MBTA API Error:\n{e}"

        self.after(0, lambda: self._render_transit_bubbles(now, grouped, error_msg))

    def _render_transit_bubbles(self, now, grouped, error_msg):
        self.transit_updated_lbl.config(
            text=f"Live • {now.strftime('%I:%M:%S %p').lstrip('0')}"
        )
        if error_msg:
            self._render_transit_placeholder(error_msg)
            return
        if not grouped:
            self._render_transit_placeholder("No live trains arriving right now. 🛤️")
            return

        for w in self.transit_bubbles_frame.winfo_children():
            w.destroy()

        for (route_name, headsign, api_color), times in sorted(grouped.items())[:5]:
            bg_hex, fg_hex = self._get_mbta_line_style(route_name, api_color)
            bubble = RoundedCard(
                self.transit_bubbles_frame,
                bg_color=bg_hex,
                border_color=bg_hex,
                border_width=1,
                radius=15,
                pad=8,
                outer_bg=self.CARD_BG,
                height=38,
            )
            bubble.pack(fill=tk.X, pady=3)

            tk.Label(
                bubble.inner,
                text=f"🚆 {route_name}  →  {headsign}",
                font=(self.FONT_FAMILY, 11, "bold"),
                bg=bg_hex,
                fg=fg_hex,
                anchor="w",
            ).pack(side=tk.LEFT, padx=6)

            tk.Label(
                bubble.inner,
                text="  •  ".join(times),
                font=(self.FONT_FAMILY, 11, "bold"),
                bg=bg_hex,
                fg=fg_hex,
                anchor="e",
            ).pack(side=tk.RIGHT, padx=6)

    def update_weather_loop(self):
        threading.Thread(target=self._fetch_weather, daemon=True).start()
        self.after(600000, self.update_weather_loop)

    def _fetch_weather(self):
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={self.lat}&longitude={self.lon}"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,precipitation_probability"
            "&temperature_unit=fahrenheit&wind_speed_unit=mph"
        )
        cur = None
        error_msg = None
        try:
            r = requests.get(url, timeout=10)
            r.raise_for_status()
            cur = r.json().get("current", {})
        except Exception as e:
            error_msg = f"Weather Error:\n{e}"

        self.after(0, lambda: self._render_weather_bubbles(cur, error_msg))

    def _render_weather_bubbles(self, cur, error_msg):
        if error_msg or not cur:
            self._render_weather_placeholder(error_msg or "Weather unavailable ☁️")
            return

        for w in self.weather_bubbles_frame.winfo_children():
            w.destroy()

        # Top location pill (Carolina Blue primary with Navy text accent)
        loc_bubble = RoundedCard(
            self.weather_bubbles_frame,
            bg_color=self.CAROLINA_BLUE,
            border_color=self.BOLIN_CREEK,
            border_width=1,
            radius=15,
            pad=7,
            outer_bg=self.CARD_BG,
            height=36,
        )
        loc_bubble.pack(fill=tk.X, pady=(0, 6))
        tk.Label(
            loc_bubble.inner,
            text=f"📍 {self.city_name}",
            font=(self.FONT_FAMILY, 11, "bold"),
            bg=self.CAROLINA_BLUE,
            fg="#FFFFFF",
        ).pack()

        # 2x2 grid of stat bubbles using accent blues
        grid = tk.Frame(self.weather_bubbles_frame, bg=self.CARD_BG)
        grid.pack(fill=tk.BOTH, expand=True)
        grid.columnconfigure(0, weight=1, uniform="wcol")
        grid.columnconfigure(1, weight=1, uniform="wcol")
        grid.rowconfigure(0, weight=1)
        grid.rowconfigure(1, weight=1)

        temp = round(cur.get("temperature_2m", 0))
        feels = round(cur.get("apparent_temperature", 0))
        hum = cur.get("relative_humidity_2m", 0)
        precip = cur.get("precipitation_probability", 0)
        wind = round(cur.get("wind_speed_10m", 0))

        stats = [
            (0, 0, "🌡️ Temp", f"{temp}°F", f"Feels {feels}°F", self.FORDHAM, self.NAVY),
            (0, 1, "💧 Humidity", f"{hum}%", "Air moisture", self.CLOUD, self.BOLIN_CREEK),
            (1, 0, "☔ Rain", f"{precip}%", "Precip chance", self.CLOUD, self.BOLIN_CREEK),
            (1, 1, "💨 Wind", f"{wind} mph", "Current breeze", self.FORDHAM, self.NAVY),
        ]

        for r_i, c_i, title, val, sub, bg_c, fg_c in stats:
            b = RoundedCard(
                grid,
                bg_color=bg_c,
                border_color=self.FORDHAM,
                border_width=1,
                radius=16,
                pad=8,
                outer_bg=self.CARD_BG,
            )
            b.grid(row=r_i, column=c_i, sticky="nsew", padx=3, pady=3)
            tk.Label(
                b.inner,
                text=title,
                font=(self.FONT_FAMILY, 9, "bold"),
                bg=bg_c,
                fg=fg_c,
            ).pack(anchor="w")
            tk.Label(
                b.inner,
                text=val,
                font=(self.FONT_FAMILY, 16, "bold"),
                bg=bg_c,
                fg=fg_c,
            ).pack(anchor="w")
            tk.Label(
                b.inner,
                text=sub,
                font=(self.FONT_FAMILY, 8),
                bg=bg_c,
                fg=self.TEXT_MUTED,
            ).pack(anchor="w")

    # =========================================================
    # GOOGLE CALENDAR OAUTH + QR CODE POP-UP
    # =========================================================
    def load_saved_google_creds(self):
        if os.path.exists(TOKEN_FILE):
            try:
                self.creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
                if self.creds and self.creds.expired and self.creds.refresh_token:
                    self.creds.refresh(Request())
                    with open(TOKEN_FILE, "w") as f:
                        f.write(self.creds.to_json())
                if self.creds and self.creds.valid:
                    self.calendar_service = build("calendar", "v3", credentials=self.creds)
                    self.cal_status_label.config(text="● Connected")
                    self.update_calendar_loop()
            except Exception:
                self.cal_status_label.config(text="Session expired — please sign in")

    def open_google_login_popup(self):
        if not os.path.exists(CREDENTIALS_FILE):
            self._show_message_popup(
                "Missing credentials.json",
                "Download your Desktop OAuth client JSON from Google Cloud Console "
                "and save it as 'credentials.json' next to this script.",
            )
            return

        if self.auth_popup and self.auth_popup.winfo_exists():
            self.auth_popup.lift()
            return

        self.auth_popup = tk.Toplevel(self)
        self.auth_popup.title("Sign in to Google Calendar")
        self.auth_popup.configure(bg=self.CLOUD)
        self.auth_popup.geometry("540x480")
        self.auth_popup.transient(self)

        card = RoundedCard(
            self.auth_popup,
            bg_color=self.CARD_BG,
            border_color=self.CAROLINA_BLUE,
            border_width=2,
            radius=24,
            pad=18,
            outer_bg=self.CLOUD,
        )
        card.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)

        tk.Label(
            card.inner,
            text="🔐  Sign in to Google Calendar",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.CARD_BG,
            fg=self.CAROLINA_BLUE,
        ).pack(pady=(6, 6))

        info_lbl = tk.Label(
            card.inner,
            text="Starting sign-in...\nUse the browser window or scan the QR code below!",
            font=(self.FONT_FAMILY, 11),
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            justify=tk.CENTER,
        )
        info_lbl.pack(pady=6)

        qr_label = tk.Label(card.inner, bg=self.CARD_BG)
        qr_label.pack(pady=10)

        def run_oauth():
            try:
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                port = 8080
                flow.redirect_uri = f"http://localhost:{port}/"
                auth_url, _ = flow.authorization_url(prompt="consent")

                qr_img = qrcode.make(auth_url).resize((230, 230))
                tk_qr = ImageTk.PhotoImage(qr_img)

                def show_qr():
                    if self.auth_popup and self.auth_popup.winfo_exists():
                        qr_label.config(image=tk_qr)
                        qr_label.image = tk_qr
                        info_lbl.config(
                            text="Finish signing in on the browser window\n(QR code uses localhost redirect):"
                        )

                self.after(0, show_qr)

                creds = flow.run_local_server(port=port, open_browser=True)
                self.creds = creds
                with open(TOKEN_FILE, "w") as f:
                    f.write(creds.to_json())

                self.calendar_service = build("calendar", "v3", credentials=self.creds)
                self.after(0, self._on_login_success)
            except Exception as e:
                self.after(0, lambda: info_lbl.config(text=f"Sign-in failed:\n{e}"))

        threading.Thread(target=run_oauth, daemon=True).start()

    def _on_login_success(self):
        if self.auth_popup and self.auth_popup.winfo_exists():
            self.auth_popup.destroy()
        self.cal_status_label.config(text="● Connected")
        self.update_calendar_loop()

    def _show_message_popup(self, title, msg):
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=self.CLOUD)
        win.geometry("460x220")
        card = RoundedCard(
            win,
            bg_color=self.CARD_BG,
            border_color=self.CAROLINA_BLUE,
            border_width=2,
            radius=22,
            pad=16,
            outer_bg=self.CLOUD,
        )
        card.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        tk.Label(
            card.inner,
            text=msg,
            font=(self.FONT_FAMILY, 11),
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            wraplength=390,
            justify=tk.CENTER,
        ).pack(expand=True, pady=(4, 10))
        PillButton(
            card.inner,
            text="Got it!",
            command=win.destroy,
            bg_color=self.CAROLINA_BLUE,
            fg_color="#FFFFFF",
            hover_bg=self.BOLIN_CREEK,
            padx=22,
            pady=7,
            radius=16,
        ).pack()

    # =========================================================
    # GOOGLE CALENDAR FETCHING & ROUNDED VIEW RENDERING
    # =========================================================
    def update_calendar_loop(self):
        if not self.calendar_service:
            return
        threading.Thread(target=self._fetch_google_events, daemon=True).start()
        self.after(300000, self.update_calendar_loop)

    def _get_view_date_range(self, today):
        view = self.current_view
        if view == "Day":
            return today, today
        elif view == "3 Day":
            return today, today + datetime.timedelta(days=2)
        elif view == "Week":
            days_since_sunday = (today.weekday() + 1) % 7
            start = today - datetime.timedelta(days=days_since_sunday)
            return start, start + datetime.timedelta(days=6)
        else:  # Month
            start = today.replace(day=1)
            last_day = calendar.monthrange(today.year, today.month)[1]
            end = today.replace(day=last_day)
            return start, end

    def _fetch_google_events(self):
        now = datetime.datetime.now(self.LOCAL_TZ)
        today = now.date()
        start_date, end_date = self._get_view_date_range(today)
        active_view = self.current_view

        time_min = datetime.datetime.combine(
            start_date, datetime.time.min, tzinfo=self.LOCAL_TZ
        ).isoformat()
        time_max = datetime.datetime.combine(
            end_date, datetime.time.max, tzinfo=self.LOCAL_TZ
        ).isoformat()

        events_by_date = {}
        error_msg = None

        try:
            res = (
                self.calendar_service.events()
                .list(
                    calendarId="primary",
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            for ev in res.get("items", []):
                start_raw = ev["start"].get("dateTime") or ev["start"].get("date")
                summary = ev.get("summary", "(No title)")
                if "T" in start_raw:
                    dt = datetime.datetime.fromisoformat(start_raw).astimezone(self.LOCAL_TZ)
                    ev_date = dt.date()
                    time_txt = dt.strftime("%I:%M %p").lstrip("0")
                    events_by_date.setdefault(ev_date, []).append((time_txt, summary))
                else:
                    ev_date = datetime.date.fromisoformat(start_raw)
                    events_by_date.setdefault(ev_date, []).append(("All day", summary))
        except Exception as e:
            error_msg = f"Calendar Error:\n{e}"

        self.after(
            0,
            lambda: self._render_calendar_view(
                active_view, today, start_date, end_date, events_by_date, error_msg
            ),
        )

    def _render_calendar_view(self, view, today, start_date, end_date, events_by_date, error_msg):
        if error_msg:
            self._render_empty_calendar_message(error_msg)
            return

        self._clear_grid()

        if view == "Month":
            self._render_month_grid(today, events_by_date)
        else:
            self._render_column_grid(today, start_date, end_date, events_by_date)

    def _render_column_grid(self, today, start_date, end_date, events_by_date):
        num_days = (end_date - start_date).days + 1
        for i in range(num_days):
            self.grid_frame.columnconfigure(i, weight=1, uniform="calcol")
        self.grid_frame.rowconfigure(0, weight=1)

        wrap = {1: 880, 3: 330, 7: 140}.get(num_days, 230)
        body_font = (self.FONT_FAMILY, 13 if num_days <= 3 else 10)

        for i in range(num_days):
            d = start_date + datetime.timedelta(days=i)
            is_today = d == today

            card_bg = self.CLOUD if is_today else "#F8FBFE"
            card_border = self.CAROLINA_BLUE if is_today else self.FORDHAM
            badge_bg = self.CAROLINA_BLUE if is_today else self.FORDHAM
            badge_fg = "#FFFFFF" if is_today else self.NAVY

            day_card = RoundedCard(
                self.grid_frame,
                bg_color=card_bg,
                border_color=card_border,
                border_width=2 if is_today else 1,
                radius=18,
                pad=10,
                outer_bg=self.CARD_BG,
            )
            day_card.grid(row=0, column=i, sticky="nsew", padx=4, pady=2)

            hdr_text = (
                f"⭐ {d.strftime('%A  •  %B %d, %Y')}"
                if num_days == 1 and is_today
                else d.strftime("%A  •  %B %d, %Y")
                if num_days == 1
                else f"{'⭐ ' if is_today else ''}{d.strftime('%a')}  {d.strftime('%m/%d')}"
            )

            badge = tk.Label(
                day_card.inner,
                text=hdr_text,
                font=(self.FONT_FAMILY, 12 if num_days <= 3 else 10, "bold"),
                bg=badge_bg,
                fg=badge_fg,
                pady=6,
                padx=8,
            )
            badge.pack(fill=tk.X, pady=(0, 8))

            day_events = events_by_date.get(d, [])
            if day_events:
                if num_days == 7:
                    lines = [f"• {t}: {s}" for t, s in day_events]
                else:
                    lines = [f"🕒 {t}\n   {s}" for t, s in day_events]
                txt = "\n\n".join(lines)
                fg = self.TEXT_DARK
            else:
                txt = "Free day! 🎉" if num_days <= 3 else "No events"
                fg = self.TEXT_MUTED

            tk.Label(
                day_card.inner,
                text=txt,
                font=body_font,
                bg=card_bg,
                fg=fg,
                justify=tk.LEFT,
                anchor="nw",
                wraplength=wrap,
            ).pack(fill=tk.BOTH, expand=True, padx=4)

    def _render_month_grid(self, today, events_by_date):
        cal = calendar.Calendar(firstweekday=6)
        weeks = cal.monthdatescalendar(today.year, today.month)

        for col in range(7):
            self.grid_frame.columnconfigure(col, weight=1, uniform="monthcol")
        self.grid_frame.rowconfigure(0, weight=0)
        for row_idx in range(1, len(weeks) + 1):
            self.grid_frame.rowconfigure(row_idx, weight=1)

        day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        for col, name in enumerate(day_names):
            hdr = RoundedCard(
                self.grid_frame,
                bg_color=self.FORDHAM,
                border_color=self.FORDHAM,
                border_width=1,
                radius=12,
                pad=4,
                outer_bg=self.CARD_BG,
                height=30,
            )
            hdr.grid(row=0, column=col, sticky="nsew", padx=2, pady=(0, 3))
            tk.Label(
                hdr.inner,
                text=name,
                font=(self.FONT_FAMILY, 10, "bold"),
                bg=self.FORDHAM,
                fg=self.NAVY,
            ).pack(expand=True)

        for r_idx, week in enumerate(weeks, start=1):
            for c_idx, d in enumerate(week):
                in_month = d.month == today.month
                is_today = d == today

                cell_bg = self.FORDHAM if is_today else (self.CLOUD if in_month else "#F7FAFC")
                cell_border = self.CAROLINA_BLUE if is_today else (self.FORDHAM if in_month else "#E2ECF5")
                num_fg = self.NAVY if is_today else (self.TEXT_DARK if in_month else "#94A8BA")

                cell = RoundedCard(
                    self.grid_frame,
                    bg_color=cell_bg,
                    border_color=cell_border,
                    border_width=2 if is_today else 1,
                    radius=12,
                    pad=5,
                    outer_bg=self.CARD_BG,
                )
                cell.grid(row=r_idx, column=c_idx, sticky="nsew", padx=2, pady=2)

                tk.Label(
                    cell.inner,
                    text=f"{'⭐ ' if is_today else ''}{d.day}",
                    font=(self.FONT_FAMILY, 9, "bold"),
                    bg=cell_bg,
                    fg=num_fg,
                    anchor="w",
                ).pack(fill=tk.X)

                day_events = events_by_date.get(d, [])
                if day_events:
                    shown = day_events[:2]
                    lines = [f"• {s[:16]}" for _, s in shown]
                    if len(day_events) > 2:
                        lines.append(f"+{len(day_events) - 2} more")
                    tk.Label(
                        cell.inner,
                        text="\n".join(lines),
                        font=(self.FONT_FAMILY, 8),
                        bg=cell_bg,
                        fg=self.TEXT_DARK,
                        justify=tk.LEFT,
                        anchor="nw",
                    ).pack(fill=tk.BOTH, expand=True)

    def refresh_all(self):
        threading.Thread(target=self._fetch_mbta_predictions, daemon=True).start()
        threading.Thread(target=self._fetch_weather, daemon=True).start()
        if self.calendar_service:
            threading.Thread(target=self._fetch_google_events, daemon=True).start()


if __name__ == "__main__":
    app = BostonSmartCalendar()
    app.mainloop()