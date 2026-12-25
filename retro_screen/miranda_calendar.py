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
        self.title("MBTA RETRO-SCREEN v2.0")

        # --- CONFIGURATION ---
        self.LOCAL_TZ = ZoneInfo("America/New_York")
        self.BG_COLOR = "#050505"
        self.CARD_BG = "#0D0D0D"
        self.FG_COLOR = "#00FF00"  # Phosphor green
        self.ACCENT_COLOR = "#003300"
        self.FONT_FAMILY = "Courier New"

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
        header = tk.Frame(
            self,
            bg=self.BG_COLOR,
            bd=2,
            relief=tk.SOLID,
            highlightbackground=self.FG_COLOR,
            highlightthickness=1,
        )
        header.pack(fill=tk.X, padx=16, pady=(12, 6))

        self.date_label = tk.Label(
            header,
            text="YYYY-MM-DD (DAY)",
            font=(self.FONT_FAMILY, 22, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
        )
        self.date_label.pack(side=tk.LEFT, padx=20, pady=10)

        self.time_label = tk.Label(
            header,
            text="12:00:00 AM",
            font=(self.FONT_FAMILY, 24, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
        )
        self.time_label.pack(side=tk.RIGHT, padx=20, pady=10)

    def create_top_panels(self):
        """Upper middle row: MBTA Transit (left) and Weather (right)."""
        top_frame = tk.Frame(self, bg=self.BG_COLOR)
        top_frame.pack(fill=tk.X, padx=16, pady=6)
        top_frame.columnconfigure(0, weight=3)
        top_frame.columnconfigure(1, weight=2)

        # --- TRANSIT PANEL (UPPER LEFT) ---
        self.transit_frame = tk.LabelFrame(
            top_frame,
            text=" NEAREST T STATION: LOCATING... ",
            font=(self.FONT_FAMILY, 15, "bold"),
            bg=self.CARD_BG,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE,
        )
        self.transit_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.transit_label = tk.Label(
            self.transit_frame,
            text="> Detecting device location...\n> Querying MBTA v3 API...",
            font=(self.FONT_FAMILY, 13),
            bg=self.CARD_BG,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw",
            height=9,
        )
        self.transit_label.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

        # --- WEATHER PANEL (UPPER RIGHT) ---
        self.weather_frame = tk.LabelFrame(
            top_frame,
            text=" WEATHER ",
            font=(self.FONT_FAMILY, 15, "bold"),
            bg=self.CARD_BG,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE,
        )
        self.weather_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.weather_label = tk.Label(
            self.weather_frame,
            text="> FETCHING WEATHER...",
            font=(self.FONT_FAMILY, 14),
            bg=self.CARD_BG,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw",
            height=9,
        )
        self.weather_label.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

    def create_calendar_section(self):
        """Bottom full-width section: Google Calendar 3-day grid + touch controls."""
        cal_container = tk.LabelFrame(
            self,
            text=" GOOGLE CALENDAR ",
            font=(self.FONT_FAMILY, 15, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE,
        )
        cal_container.pack(fill=tk.BOTH, expand=True, padx=16, pady=(6, 14))

        # Touch toolbar
        toolbar = tk.Frame(cal_container, bg=self.BG_COLOR)
        toolbar.pack(fill=tk.X, padx=10, pady=(6, 4))

        self.cal_status_label = tk.Label(
            toolbar,
            text="Status: Not signed in",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
        )
        self.cal_status_label.pack(side=tk.LEFT)

        btn_style = dict(
            font=(self.FONT_FAMILY, 12, "bold"),
            bg=self.ACCENT_COLOR,
            fg=self.FG_COLOR,
            activebackground=self.FG_COLOR,
            activeforeground=self.BG_COLOR,
            bd=2,
            relief=tk.RAISED,
            padx=14,
            pady=6,
        )

        tk.Button(toolbar, text="EXIT", command=self.destroy, **btn_style).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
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

        # 3-Day Grid
        grid_frame = tk.Frame(cal_container, bg=self.BG_COLOR)
        grid_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        for i in range(3):
            grid_frame.columnconfigure(i, weight=1)
        grid_frame.rowconfigure(0, weight=0)
        grid_frame.rowconfigure(1, weight=1)

        self.cal_headers = []
        self.cal_contents = []
        for i in range(3):
            hdr = tk.Label(
                grid_frame,
                text="...",
                font=(self.FONT_FAMILY, 14, "bold"),
                bg=self.ACCENT_COLOR,
                fg=self.FG_COLOR,
                relief=tk.SOLID,
                bd=1,
                pady=6,
            )
            hdr.grid(row=0, column=i, sticky="nsew", padx=3, pady=(0, 3))
            self.cal_headers.append(hdr)

            body = tk.Label(
                grid_frame,
                text="Sign in to view your Google Calendar events.",
                font=(self.FONT_FAMILY, 13),
                bg=self.CARD_BG,
                fg=self.FG_COLOR,
                justify=tk.LEFT,
                anchor="nw",
                relief=tk.SOLID,
                bd=1,
                padx=10,
                pady=10,
                wraplength=420,
            )
            body.grid(row=1, column=i, sticky="nsew", padx=3)
            self.cal_contents.append(body)

    # =========================================================
    # CLOCK
    # =========================================================
    def update_clock(self):
        now = datetime.datetime.now(self.LOCAL_TZ)
        self.date_label.config(text=now.strftime("%Y-%m-%d (%A)").upper())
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
                text=f" NEAREST T STATION: {self.nearest_stop_name.upper()} "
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

            # Map included routes & trips by ID
            routes = {}
            trips = {}
            for item in payload.get("included", []):
                if item["type"] == "route":
                    routes[item["id"]] = item["attributes"].get("long_name") or item["id"]
                elif item["type"] == "trip":
                    trips[item["id"]] = item["attributes"].get("headsign", "Unknown")

            # Group predictions by (Route Name, Headsign/Direction)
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
                lines = [f"> Updated: {now.strftime('%I:%M:%S %p')}", "-" * 42]
                for (route_name, headsign), times in sorted(grouped.items()):
                    times_text = ", ".join(times)
                    lines.append(f"• {route_name} -> {headsign}: {times_text}")
                text = "\n".join(lines[:10])
            else:
                text = (
                    f"> Updated: {now.strftime('%I:%M:%S %p')}\n"
                    "> No live train predictions available right now."
                )
        except Exception as e:
            text = f"> MBTA API ERROR:\n  {e}"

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
                f"> Location: {self.city_name}\n"
                f"{'-' * 30}\n"
                f"• Temp:       {round(cur.get('temperature_2m', 0))} °F\n"
                f"• Feels Like: {round(cur.get('apparent_temperature', 0))} °F\n"
                f"• Humidity:   {cur.get('relative_humidity_2m', 0)} %\n"
                f"• Precip:     {cur.get('precipitation_probability', 0)} %\n"
                f"• Wind:       {round(cur.get('wind_speed_10m', 0))} mph"
            )
        except Exception as e:
            text = f"> WEATHER ERROR:\n  {e}"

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
        self.auth_popup.configure(bg=self.BG_COLOR)
        self.auth_popup.geometry("560x500")
        self.auth_popup.transient(self)

        tk.Label(
            self.auth_popup,
            text="GOOGLE CALENDAR SIGN-IN",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
        ).pack(pady=(16, 6))

        info_lbl = tk.Label(
            self.auth_popup,
            text="Starting local OAuth flow...\nA browser window will open for keyboard sign-in,\nor scan the QR code below once ready.",
            font=(self.FONT_FAMILY, 11),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.CENTER,
        )
        info_lbl.pack(pady=6)

        qr_label = tk.Label(self.auth_popup, bg=self.BG_COLOR)
        qr_label.pack(pady=10)

        def run_oauth():
            try:
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                # Also generate a QR code for the authorization URL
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

                # Runs local loopback server and opens browser on Pi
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
        win.configure(bg=self.BG_COLOR)
        win.geometry("460x200")
        tk.Label(
            win,
            text=msg,
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            wraplength=420,
            justify=tk.CENTER,
        ).pack(expand=True, padx=20, pady=20)
        tk.Button(
            win,
            text="OK",
            font=(self.FONT_FAMILY, 12, "bold"),
            bg=self.ACCENT_COLOR,
            fg=self.FG_COLOR,
            command=win.destroy,
        ).pack(pady=(0, 16))

    def update_calendar_loop(self):
        if not self.calendar_service:
            return
        threading.Thread(target=self._fetch_google_events, daemon=True).start()
        self.after(300000, self.update_calendar_loop)  # Refresh every 5 mins

    def _fetch_google_events(self):
        now = datetime.datetime.now(self.LOCAL_TZ)
        today = now.date()
        time_min = datetime.datetime.combine(today, datetime.time.min, tzinfo=self.LOCAL_TZ).isoformat()
        time_max = datetime.datetime.combine(
            today + datetime.timedelta(days=3), datetime.time.max, tzinfo=self.LOCAL_TZ
        ).isoformat()

        headers = [
            f"{(today + datetime.timedelta(days=i)).strftime('%a').upper()}\n"
            f"({(today + datetime.timedelta(days=i)).strftime('%m/%d')})"
            for i in range(3)
        ]
        events_by_day = {0: [], 1: [], 2: []}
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
                    day_idx = (dt.date() - today).days
                    line = f"• {dt.strftime('%I:%M %p')}\n  {summary}"
                else:
                    d = datetime.date.fromisoformat(start_raw)
                    day_idx = (d - today).days
                    line = f"• [ALL DAY]\n  {summary}"

                if 0 <= day_idx < 3:
                    events_by_day[day_idx].append(line)
        except Exception as e:
            error_msg = f"Calendar Error:\n{e}"

        def apply_ui():
            for i in range(3):
                self.cal_headers[i].config(text=headers[i])
                if error_msg:
                    self.cal_contents[i].config(text=error_msg)
                else:
                    txt = "\n\n".join(events_by_day[i]) if events_by_day[i] else "No events"
                    self.cal_contents[i].config(text=txt)

        self.after(0, apply_ui)

    def refresh_all(self):
        threading.Thread(target=self._fetch_mbta_predictions, daemon=True).start()
        threading.Thread(target=self._fetch_weather, daemon=True).start()
        if self.calendar_service:
            threading.Thread(target=self._fetch_google_events, daemon=True).start()


if __name__ == "__main__":
    app = BostonRetroScreen()
    app.mainloop()
