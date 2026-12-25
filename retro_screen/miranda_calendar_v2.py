import calendar
import datetime
import json
import os
import threading
import tkinter as tk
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


class BostonRetroScreen(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Boston Transit & Calendar Dashboard")

        # --- MODERN WHITE & BLUE THEME ---
        self.LOCAL_TZ = ZoneInfo("America/New_York")
        self.BG_COLOR = "#F4F7FB"        # Soft cool white background
        self.CARD_BG = "#FFFFFF"         # Pure white card surface
        self.BORDER_COLOR = "#CBD5E1"    # Subtle slate border
        self.HEADER_BG = "#1E3A8A"       # Deep navy blue header
        self.HEADER_FG = "#FFFFFF"       # White text on header
        self.PRIMARY_BLUE = "#2563EB"    # Royal blue accent / active button
        self.LIGHT_BLUE = "#DBEAFE"      # Soft sky blue tint (today / headers)
        self.TEXT_DARK = "#0F172A"       # Slate black body text
        self.TEXT_MUTED = "#475569"      # Muted slate secondary text
        self.FONT_FAMILY = "Helvetica"   # Clean cross-platform sans-serif

        # Default fallback: Downtown Boston (Park Street / Downtown Crossing area)
        self.lat = 42.356395
        self.lon = -71.062424
        self.city_name = "Boston, MA"
        self.nearest_stop_id = None
        self.nearest_stop_name = "LOCATING..."

        # Google Calendar state
        self.creds = None
        self.calendar_service = None
        self.auth_popup = None
        self.current_view = "3 Day"  # Options: "Day", "3 Day", "Week", "Month"
        self.view_buttons = {}

        # --- FULLSCREEN SETUP ---
        self.attributes("-fullscreen", True)
        self.configure(bg=self.BG_COLOR)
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
        """Upper bar: Date on upper left, Time on upper right."""
        header = tk.Frame(self, bg=self.HEADER_BG)
        header.pack(fill=tk.X, padx=16, pady=(12, 6))

        self.date_label = tk.Label(
            header,
            text="FRIDAY, DECEMBER 25, 2026",
            font=(self.FONT_FAMILY, 20, "bold"),
            bg=self.HEADER_BG,
            fg=self.HEADER_FG,
        )
        self.date_label.pack(side=tk.LEFT, padx=20, pady=12)

        self.time_label = tk.Label(
            header,
            text="12:00:00 AM",
            font=(self.FONT_FAMILY, 22, "bold"),
            bg=self.HEADER_BG,
            fg=self.HEADER_FG,
        )
        self.time_label.pack(side=tk.RIGHT, padx=20, pady=12)

    def create_top_panels(self):
        """Upper middle row: MBTA Transit (left) and Weather (right)."""
        top_frame = tk.Frame(self, bg=self.BG_COLOR)
        top_frame.pack(fill=tk.X, padx=16, pady=6)
        top_frame.columnconfigure(0, weight=3)
        top_frame.columnconfigure(1, weight=2)

        # --- TRANSIT PANEL (UPPER LEFT) ---
        self.transit_frame = tk.LabelFrame(
            top_frame,
            text="  NEAREST T STATION: LOCATING...  ",
            font=(self.FONT_FAMILY, 13, "bold"),
            bg=self.CARD_BG,
            fg=self.HEADER_BG,
            bd=1,
            relief=tk.SOLID,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
        )
        self.transit_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.transit_label = tk.Label(
            self.transit_frame,
            text="Detecting device location...\nQuerying MBTA v3 API...",
            font=(self.FONT_FAMILY, 12),
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            justify=tk.LEFT,
            anchor="nw",
            height=8,
        )
        self.transit_label.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

        # --- WEATHER PANEL (UPPER RIGHT) ---
        self.weather_frame = tk.LabelFrame(
            top_frame,
            text="  WEATHER  ",
            font=(self.FONT_FAMILY, 13, "bold"),
            bg=self.CARD_BG,
            fg=self.HEADER_BG,
            bd=1,
            relief=tk.SOLID,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
        )
        self.weather_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.weather_label = tk.Label(
            self.weather_frame,
            text="Fetching weather...",
            font=(self.FONT_FAMILY, 13),
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            justify=tk.LEFT,
            anchor="nw",
            height=8,
        )
        self.weather_label.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

    def create_calendar_section(self):
        """Bottom full-width section: Google Calendar with view switcher + touch controls."""
        cal_container = tk.LabelFrame(
            self,
            text="  GOOGLE CALENDAR  ",
            font=(self.FONT_FAMILY, 13, "bold"),
            bg=self.CARD_BG,
            fg=self.HEADER_BG,
            bd=1,
            relief=tk.SOLID,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
        )
        cal_container.pack(fill=tk.BOTH, expand=True, padx=16, pady=(6, 14))

        # Touch toolbar
        toolbar = tk.Frame(cal_container, bg=self.CARD_BG)
        toolbar.pack(fill=tk.X, padx=12, pady=(8, 6))

        # Left side: View Selector Buttons
        view_frame = tk.Frame(toolbar, bg=self.CARD_BG)
        view_frame.pack(side=tk.LEFT)

        for view_name in ("Day", "3 Day", "Week", "Month"):
            btn = tk.Button(
                view_frame,
                text=view_name.upper(),
                font=(self.FONT_FAMILY, 11, "bold"),
                bd=1,
                relief=tk.SOLID,
                padx=14,
                pady=6,
                cursor="hand2",
                command=lambda v=view_name: self.set_calendar_view(v),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            self.view_buttons[view_name] = btn

        self.cal_status_label = tk.Label(
            toolbar,
            text="Status: Not signed in",
            font=(self.FONT_FAMILY, 11),
            bg=self.CARD_BG,
            fg=self.TEXT_MUTED,
        )
        self.cal_status_label.pack(side=tk.LEFT, padx=16)

        # Right side: Action Buttons
        btn_style = dict(
            font=(self.FONT_FAMILY, 11, "bold"),
            bg=self.PRIMARY_BLUE,
            fg="#FFFFFF",
            activebackground=self.HEADER_BG,
            activeforeground="#FFFFFF",
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
        )

        tk.Button(
            toolbar,
            text="EXIT",
            command=self.destroy,
            font=(self.FONT_FAMILY, 11, "bold"),
            bg="#E2E8F0",
            fg=self.TEXT_DARK,
            activebackground="#CBD5E1",
            activeforeground=self.TEXT_DARK,
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(6, 0))

        tk.Button(
            toolbar,
            text="REFRESH",
            command=self.refresh_all,
            **btn_style,
        ).pack(side=tk.RIGHT, padx=6)

        self.login_btn = tk.Button(
            toolbar,
            text="SIGN IN / SWITCH ACCOUNT",
            command=self.open_google_login_popup,
            **btn_style,
        )
        self.login_btn.pack(side=tk.RIGHT, padx=6)

        # Dynamic Grid Container (rebuilt when view changes)
        self.grid_frame = tk.Frame(cal_container, bg=self.CARD_BG)
        self.grid_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(4, 12))

        self._update_view_button_styles()
        self._render_empty_calendar_message("Sign in to view your Google Calendar events.")

    def _update_view_button_styles(self):
        for name, btn in self.view_buttons.items():
            if name == self.current_view:
                btn.config(
                    bg=self.PRIMARY_BLUE,
                    fg="#FFFFFF",
                    activebackground=self.HEADER_BG,
                    activeforeground="#FFFFFF",
                )
            else:
                btn.config(
                    bg=self.LIGHT_BLUE,
                    fg=self.HEADER_BG,
                    activebackground="#BFDBFE",
                    activeforeground=self.HEADER_BG,
                )

    def set_calendar_view(self, view_name):
        if view_name == self.current_view:
            return
        self.current_view = view_name
        self._update_view_button_styles()
        if self.calendar_service:
            self._render_empty_calendar_message(f"Loading {view_name} view...")
            threading.Thread(target=self._fetch_google_events, daemon=True).start()
        else:
            self._render_empty_calendar_message("Sign in to view your Google Calendar events.")

    def _clear_grid(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()

    def _render_empty_calendar_message(self, message):
        self._clear_grid()
        lbl = tk.Label(
            self.grid_frame,
            text=message,
            font=(self.FONT_FAMILY, 13),
            bg=self.BG_COLOR,
            fg=self.TEXT_MUTED,
            relief=tk.SOLID,
            bd=1,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
        )
        lbl.pack(fill=tk.BOTH, expand=True)

    # =========================================================
    # CLOCK
    # =========================================================
    def update_clock(self):
        now = datetime.datetime.now(self.LOCAL_TZ)
        self.date_label.config(text=now.strftime("%A, %B %d, %Y").upper())
        self.time_label.config(text=now.strftime("%I:%M:%S %p"))
        self.after(1000, self.update_clock)

    # =========================================================
    # LOCATION, MBTA TRANSIT & WEATHER
    # =========================================================
    def init_location_and_services(self):
        """Detects location once at startup, finds nearest T stop, starts loops."""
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
                pass  # Keep default Boston coordinates

            self._find_nearest_mbta_station()
            self.after(0, self.update_mbta_loop)
            self.after(0, self.update_weather_loop)

        threading.Thread(target=worker, daemon=True).start()

    def _mbta_headers(self):
        headers = {"Accept": "application/vnd.api+json"}
        if MBTA_API_KEY:
            headers["x-api-key"] = MBTA_API_KEY
        return headers

    def _find_nearest_mbta_station(self):
        """Finds the nearest subway/light rail T station using MBTA v3 API."""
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
            lambda: self.transit_frame.config(
                text=f"  NEAREST T STATION: {self.nearest_stop_name.upper()}  "
            ),
        )

    def update_mbta_loop(self):
        threading.Thread(target=self._fetch_mbta_predictions, daemon=True).start()
        self.after(30000, self.update_mbta_loop)  # Refresh every 30s

    def _fetch_mbta_predictions(self):
        if not self.nearest_stop_id:
            return
        now = datetime.datetime.now(self.LOCAL_TZ)
        url = (
            "https://api-v3.mbta.com/predictions"
            f"?filter[stop]={self.nearest_stop_id}"
            "&include=route,trip&sort=arrival_time"
        )
        try:
            r = requests.get(url, headers=self._mbta_headers(), timeout=10)
            r.raise_for_status()
            payload = r.json()

            routes = {}
            trips = {}
            for item in payload.get("included", []):
                if item["type"] == "route":
                    routes[item["id"]] = item["attributes"].get("long_name") or item["id"]
                elif item["type"] == "trip":
                    trips[item["id"]] = item["attributes"].get("headsign", "Unknown")

            grouped = {}
            for pred in payload.get("data", []):
                attrs = pred.get("attributes", {})
                time_str = attrs.get("arrival_time") or attrs.get("departure_time")
                if not time_str:
                    continue

                arr_dt = datetime.datetime.fromisoformat(time_str).astimezone(self.LOCAL_TZ)
                mins_away = max(0, int((arr_dt - now).total_seconds() // 60))

                route_id = pred["relationships"]["route"]["data"]["id"]
                trip_id = pred["relationships"]["trip"]["data"]["id"]
                route_name = routes.get(route_id, route_id)
                headsign = trips.get(trip_id, "Inbound/Outbound")

                key = (route_name, headsign)
                grouped.setdefault(key, [])
                if len(grouped[key]) < 3:
                    label = "NOW" if mins_away == 0 else f"{mins_away}m"
                    grouped[key].append(label)

            if grouped:
                lines = [f"Updated: {now.strftime('%I:%M:%S %p')}", "─" * 38]
                for (route_name, headsign), times in sorted(grouped.items()):
                    times_text = ", ".join(times)
                    lines.append(f"• {route_name} → {headsign}: {times_text}")
                text = "\n".join(lines[:9])
            else:
                text = (
                    f"Updated: {now.strftime('%I:%M:%S %p')}\n"
                    "No live train predictions available right now."
                )
        except Exception as e:
            text = f"MBTA API Error:\n{e}"

        self.after(0, lambda: self.transit_label.config(text=text))

    def update_weather_loop(self):
        threading.Thread(target=self._fetch_weather, daemon=True).start()
        self.after(600000, self.update_weather_loop)  # Refresh every 10 mins

    def _fetch_weather(self):
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={self.lat}&longitude={self.lon}"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,precipitation_probability"
            "&temperature_unit=fahrenheit&wind_speed_unit=mph"
        )
        try:
            r = requests.get(url, timeout=10)
            r.raise_for_status()
            cur = r.json().get("current", {})
            text = (
                f"Location: {self.city_name}\n"
                f"{'─' * 28}\n"
                f"• Temp:        {round(cur.get('temperature_2m', 0))} °F\n"
                f"• Feels Like:  {round(cur.get('apparent_temperature', 0))} °F\n"
                f"• Humidity:    {cur.get('relative_humidity_2m', 0)} %\n"
                f"• Precip:      {cur.get('precipitation_probability', 0)} %\n"
                f"• Wind:        {round(cur.get('wind_speed_10m', 0))} mph"
            )
        except Exception as e:
            text = f"Weather Error:\n{e}"

        self.after(0, lambda: self.weather_label.config(text=text))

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
                    self.cal_status_label.config(text="Status: Connected to Google Calendar")
                    self.update_calendar_loop()
            except Exception:
                self.cal_status_label.config(text="Status: Session expired — please sign in")

    def open_google_login_popup(self):
        """Opens a touch-friendly pop-up with a QR code / local login trigger."""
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
        self.auth_popup.configure(bg=self.CARD_BG)
        self.auth_popup.geometry("560x500")
        self.auth_popup.transient(self)

        tk.Label(
            self.auth_popup,
            text="GOOGLE CALENDAR SIGN-IN",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.CARD_BG,
            fg=self.HEADER_BG,
        ).pack(pady=(16, 6))

        info_lbl = tk.Label(
            self.auth_popup,
            text="Starting local OAuth flow...\nA browser window will open for keyboard sign-in,\nor scan the QR code below once ready.",
            font=(self.FONT_FAMILY, 11),
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            justify=tk.CENTER,
        )
        info_lbl.pack(pady=6)

        qr_label = tk.Label(self.auth_popup, bg=self.CARD_BG)
        qr_label.pack(pady=10)

        def run_oauth():
            try:
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                auth_url, _ = flow.authorization_url(prompt="consent")
                qr_img = qrcode.make(auth_url).resize((240, 240))
                tk_qr = ImageTk.PhotoImage(qr_img)

                def show_qr():
                    if self.auth_popup and self.auth_popup.winfo_exists():
                        qr_label.config(image=tk_qr)
                        qr_label.image = tk_qr
                        info_lbl.config(
                            text="Complete sign-in in the browser window\n(or scan this QR code on your phone):"
                        )

                self.after(0, show_qr)

                creds = flow.run_local_server(port=0, open_browser=True)
                self.creds = creds
                with open(TOKEN_FILE, "w") as f:
                    f.write(creds.to_json())

                self.calendar_service = build("calendar", "v3", credentials=self.creds)
                self.after(0, self._on_login_success)
            except Exception as e:
                self.after(
                    0,
                    lambda: info_lbl.config(text=f"Sign-in failed:\n{e}"),
                )

        threading.Thread(target=run_oauth, daemon=True).start()

    def _on_login_success(self):
        if self.auth_popup and self.auth_popup.winfo_exists():
            self.auth_popup.destroy()
        self.cal_status_label.config(text="Status: Connected to Google Calendar")
        self.update_calendar_loop()

    def _show_message_popup(self, title, msg):
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=self.CARD_BG)
        win.geometry("460x200")
        tk.Label(
            win,
            text=msg,
            font=(self.FONT_FAMILY, 12),
            bg=self.CARD_BG,
            fg=self.TEXT_DARK,
            wraplength=420,
            justify=tk.CENTER,
        ).pack(expand=True, padx=20, pady=20)
        tk.Button(
            win,
            text="OK",
            font=(self.FONT_FAMILY, 11, "bold"),
            bg=self.PRIMARY_BLUE,
            fg="#FFFFFF",
            bd=0,
            padx=20,
            pady=6,
            command=win.destroy,
        ).pack(pady=(0, 16))

    # =========================================================
    # GOOGLE CALENDAR FETCHING & DYNAMIC VIEW RENDERING
    # =========================================================
    def update_calendar_loop(self):
        if not self.calendar_service:
            return
        threading.Thread(target=self._fetch_google_events, daemon=True).start()
        self.after(300000, self.update_calendar_loop)  # Refresh every 5 mins

    def _get_view_date_range(self, today):
        view = self.current_view
        if view == "Day":
            return today, today
        elif view == "3 Day":
            return today, today + datetime.timedelta(days=2)
        elif view == "Week":
            # Current week: Sunday through Saturday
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
            self._render_column_grid(view, today, start_date, end_date, events_by_date)

    def _render_column_grid(self, view, today, start_date, end_date, events_by_date):
        num_days = (end_date - start_date).days + 1
        for i in range(num_days):
            self.grid_frame.columnconfigure(i, weight=1, uniform="calcol")
        self.grid_frame.rowconfigure(0, weight=0)
        self.grid_frame.rowconfigure(1, weight=1)

        wrap = {1: 900, 3: 360, 7: 155}.get(num_days, 250)
        body_font = (self.FONT_FAMILY, 13 if num_days <= 3 else 10)

        for i in range(num_days):
            d = start_date + datetime.timedelta(days=i)
            is_today = d == today

            hdr_bg = self.PRIMARY_BLUE if is_today else self.LIGHT_BLUE
            hdr_fg = "#FFFFFF" if is_today else self.HEADER_BG
            cell_bg = "#F8FAFC" if is_today else self.CARD_BG

            hdr_text = (
                d.strftime("%A  •  %B %d, %Y").upper()
                if num_days == 1
                else f"{d.strftime('%a').upper()}\n{d.strftime('%m/%d')}"
            )

            hdr = tk.Label(
                self.grid_frame,
                text=hdr_text,
                font=(self.FONT_FAMILY, 12 if num_days <= 3 else 11, "bold"),
                bg=hdr_bg,
                fg=hdr_fg,
                relief=tk.SOLID,
                bd=1,
                pady=7,
            )
            hdr.grid(row=0, column=i, sticky="nsew", padx=2, pady=(0, 2))

            day_events = events_by_date.get(d, [])
            if day_events:
                if num_days == 7:
                    lines = [f"• {t}: {s}" for t, s in day_events]
                else:
                    lines = [f"• {t}\n  {s}" for t, s in day_events]
                txt = "\n\n".join(lines)
                fg = self.TEXT_DARK
            else:
                txt = "No events"
                fg = self.TEXT_MUTED

            body = tk.Label(
                self.grid_frame,
                text=txt,
                font=body_font,
                bg=cell_bg,
                fg=fg,
                justify=tk.LEFT,
                anchor="nw",
                relief=tk.SOLID,
                bd=1,
                padx=8,
                pady=8,
                wraplength=wrap,
            )
            body.grid(row=1, column=i, sticky="nsew", padx=2)

    def _render_month_grid(self, today, events_by_date):
        cal = calendar.Calendar(firstweekday=6)  # Sunday first
        weeks = cal.monthdatescalendar(today.year, today.month)

        for col in range(7):
            self.grid_frame.columnconfigure(col, weight=1, uniform="monthcol")
        self.grid_frame.rowconfigure(0, weight=0)
        for row_idx in range(1, len(weeks) + 1):
            self.grid_frame.rowconfigure(row_idx, weight=1)

        day_names = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
        for col, name in enumerate(day_names):
            tk.Label(
                self.grid_frame,
                text=name,
                font=(self.FONT_FAMILY, 10, "bold"),
                bg=self.LIGHT_BLUE,
                fg=self.HEADER_BG,
                relief=tk.SOLID,
                bd=1,
                pady=4,
            ).grid(row=0, column=col, sticky="nsew", padx=1, pady=(0, 1))

        for r_idx, week in enumerate(weeks, start=1):
            for c_idx, d in enumerate(week):
                in_month = d.month == today.month
                is_today = d == today

                cell_bg = self.LIGHT_BLUE if is_today else (self.CARD_BG if in_month else "#F1F5F9")
                num_fg = self.PRIMARY_BLUE if is_today else (self.TEXT_DARK if in_month else "#94A3B8")

                cell = tk.Frame(
                    self.grid_frame,
                    bg=cell_bg,
                    relief=tk.SOLID,
                    bd=1,
                )
                cell.grid(row=r_idx, column=c_idx, sticky="nsew", padx=1, pady=1)

                tk.Label(
                    cell,
                    text=str(d.day),
                    font=(self.FONT_FAMILY, 9, "bold"),
                    bg=cell_bg,
                    fg=num_fg,
                    anchor="w",
                ).pack(fill=tk.X, padx=4, pady=(2, 0))

                day_events = events_by_date.get(d, [])
                if day_events:
                    shown = day_events[:2]
                    lines = [f"• {s[:18]}" for _, s in shown]
                    if len(day_events) > 2:
                        lines.append(f"+{len(day_events) - 2} more")
                    tk.Label(
                        cell,
                        text="\n".join(lines),
                        font=(self.FONT_FAMILY, 8),
                        bg=cell_bg,
                        fg=self.TEXT_DARK,
                        justify=tk.LEFT,
                        anchor="nw",
                    ).pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 2))

    def refresh_all(self):
        threading.Thread(target=self._fetch_mbta_predictions, daemon=True).start()
        threading.Thread(target=self._fetch_weather, daemon=True).start()
        if self.calendar_service:
            threading.Thread(target=self._fetch_google_events, daemon=True).start()


if __name__ == "__main__":
    app = BostonRetroScreen()
    app.mainloop()