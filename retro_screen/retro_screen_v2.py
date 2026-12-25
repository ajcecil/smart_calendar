import datetime
import json
import threading
import tkinter as tk
import urllib.error
import urllib.request
from datetime import date, timedelta
from zoneinfo import ZoneInfo


import openmeteo_requests
import pandas as pd
import requests
import requests_cache
from icalevents.icalevents import events
from retry_requests import retry
from PIL import Image, ImageTk


class RetroScreenApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("RETRO-SCREEN v1.0")

        # --- ICS CALENDAR CONFIGURATION ---
        self.LAB_ICS_URL = "https://outlook.office365.com/owa/calendar/2dfe99eab88049b8a12844ae68b7f804@iastate.edu/53f3b1d0ddc14b9fafa254a4e679987d9960722168469341092/calendar.ics"
        self.LOCAL_TZ = ZoneInfo("America/Chicago")



        # --- BUS CONFIGURATION ---

        # Stop ID Numbers
        self.KILDEE = "5103003"
        self.BESSEY = "5103402"
        self.AGRONOMY = "5103892"


        # Green Routes
        self.BUS_ROUTE_ID_GREEN_WEST = "4530"
        self.BUS_API_URL_GREEN_WEST = f"https://www.mycyride.com/api/rtpi?path=stops/{self.KILDEE}/arrivals?routeId={self.BUS_ROUTE_ID_GREEN_WEST}"
        self.BUS_ROUTE_ID_GREEN_EAST = "4531"
        self.BUS_API_URL_GREEN_EAST = f"https://www.mycyride.com/api/rtpi?path=stops/{self.BESSEY}/arrivals?routeId={self.BUS_ROUTE_ID_GREEN_EAST}"

        # Blue Routes
        self.BUS_ROUTE_ID_BLUE = "4532"
        self.BUS_API_URL_BLUE_AGRON = f"https://www.mycyride.com/api/rtpi?path=stops/{self.AGRONOMY}/arrivals?routeId={self.BUS_ROUTE_ID_BLUE}"
        self.BUS_API_URL_BLUE_BESSEY = f"https://www.mycyride.com/api/rtpi?path=stops/{self.BESSEY}/arrivals?routeId={self.BUS_ROUTE_ID_BLUE}"


        # Brown Routes
        self.BUS_ROUTE_ID_BROWN_SOUTH = "4534"
        self.BUS_API_URL_BROWN_SOUTH = f"https://www.mycyride.com/api/rtpi?path=stops/{self.KILDEE}/arrivals?routeId={self.BUS_ROUTE_ID_BROWN_SOUTH}"
        self.BUS_ROUTE_ID_BROWN_NORTH = "4535"
        self.BUS_API_URL_BROWN_NORTH = f"https://www.mycyride.com/api/rtpi?path=stops/{self.BESSEY}/arrivals?routeId={self.BUS_ROUTE_ID_BROWN_NORTH}"


        # Gold Routes
        self.BUS_ROUTE_ID_GOLD_NORTH = "4543"
        self.BUS_ROUTE_ID_GOLD_SOUTH = "4542"
        self.BUS_API_URL_GOLD_KILDEE = f"https://www.mycyride.com/api/rtpi?path=stops/{self.KILDEE}/arrivals?routeId={self.BUS_ROUTE_ID_GOLD_SOUTH}"
        self.BUS_API_URL_GOLD_BESSEY = f"https://www.mycyride.com/api/rtpi?path=stops/{self.BESSEY}/arrivals?routeId={self.BUS_ROUTE_ID_GOLD_NORTH}"


        # Plum Routes
        self.BUS_ROUTE_ID_PLUM = "4538"
        self.BUS_API_URL_PLUM_KILDEE = f"https://www.mycyride.com/api/rtpi?path=stops/{self.KILDEE}/arrivals?routeId={self.BUS_ROUTE_ID_PLUM}"

        # Peach Routes
        self.BUS_ROUTE_ID_PEACH = "4540"
        self.BUS_API_URL_PEACH_KILDEE = f"https://www.mycyride.com/api/rtpi?path=stops/{self.KILDEE}/arrivals?routeId={self.BUS_ROUTE_ID_PEACH}"

        # Orange Routes
        self.BUS_ROUTE_ID_ORANGE = "4541"
        self.BUS_API_URL_ORANGE_KILDEE = f"https://www.mycyride.com/api/rtpi?path=stops/{self.KILDEE}/arrivals?routeId={self.BUS_ROUTE_ID_ORANGE}"

        # --- FULLSCREEN SETUP ---
        self.attributes('-fullscreen', True)
        self.configure(bg="black")
        self.bind("<Escape>", self.exit_fullscreen)

        # Retro styling constants
        self.BG_COLOR = "black"
        self.FG_COLOR = "#00FF00"  # Phosphor green
        self.LOGO_WIDTH = 260
        self.FONT_FAMILY = "Courier New"
        self.HEADER_TEXT = 24
        self.HEADER_DATE = 20
        self.underline_kildee = 28
        self.underline_bessey = 34
        self.underline_agronomy = 34

        # Dictionary mapping each URL to its respective set of day labels
        self.calendar_widgets = {}

        # Build UI Sections
        self.create_header()
        self.create_bus_boxes_kildee()
        self.create_bus_boxes_bessey()
        
        # Build UI grids for both calendars
        self.create_calendar_grid("GLSI", self.LAB_ICS_URL)
        
        #self.create_footer()
        
        # Start loops
        self.update_clock()
        self.update_bus_loop_kildee()
        self.update_bus_loop_bessey()
        self.update_bus_loop_agronomy()
        self.update_calendar_loop(self.LAB_ICS_URL)
        self.update_weather()

    def create_header(self):
        """Top section: Date and Time Header"""
        self.header_frame = tk.Frame(
            self, 
            bg=self.BG_COLOR, 
            bd=2, 
            relief=tk.SOLID, 
            highlightbackground=self.FG_COLOR, 
            highlightthickness=1
        )
        self.header_frame.pack(fill=tk.X, padx=20, pady=10)

        self.time_label = tk.Label(
            self.header_frame,
            text="12:00:00 AM",
            font=(self.FONT_FAMILY, self.HEADER_TEXT, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR
        )
        self.time_label.pack(side=tk.LEFT, padx=25, pady=10)

        self.lab_name = tk.Label(
            self.header_frame,
            text="             Geospatial Laboratory for Soil Informatics",
            font=(self.FONT_FAMILY, self.HEADER_TEXT, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR
        )
        self.lab_name.pack(side=tk.LEFT, padx=25, pady=10)

        self.date_label = tk.Label(
            self.header_frame,
            text="YYYY-MM-DD",
            font=(self.FONT_FAMILY, self.HEADER_DATE, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR
        )
        self.date_label.pack(side=tk.RIGHT, padx=25, pady=10)

    def create_bus_boxes_kildee(self):
        """Middle section: Future Bus Schedule text box"""
        mid_frame = tk.Frame(self, bg=self.BG_COLOR)
        mid_frame.pack(fill=tk.BOTH, expand=False, padx=20, pady=5)

        west_box_frame = tk.LabelFrame(
            mid_frame,
            text=" KILDEE HALL ",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE
        )
        west_box_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        self.green_bus_label_kildee = tk.Label(
            west_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.green_bus_label_kildee.grid(column = 0, row = 0, sticky = 'n', padx=10, pady=10)

        self.plum_bus_label_kildee = tk.Label(
            west_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.plum_bus_label_kildee.grid(column = 1, row = 0, sticky = 'n', padx=10, pady=10)

        self.peach_bus_label_kildee = tk.Label(
            west_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.peach_bus_label_kildee.grid(column = 2, row = 0, sticky = 'n', padx=10, pady=10)

        self.orange_bus_label_kildee = tk.Label(
            west_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.orange_bus_label_kildee.grid(column = 3, row = 0, sticky = 'n', padx=10, pady=10)

        self.brown_bus_label_kildee = tk.Label(
            west_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.brown_bus_label_kildee.grid(column = 4, row = 0, sticky = 'n', padx=10, pady=10)

        self.gold_bus_label_kildee = tk.Label(
            west_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.gold_bus_label_kildee.grid(column = 5, row = 0, sticky = 'n', padx=10, pady=10)

    def update_bus_loop_kildee(self):
        """Spawns background thread for bus arrivals and reschedules every 30 seconds."""
        threading.Thread(
            target=self.__fetch_and_render_bus_kildee(self.BUS_API_URL_GREEN_WEST, self.BUS_API_URL_PLUM_KILDEE, self.BUS_API_URL_PEACH_KILDEE, self.BUS_API_URL_ORANGE_KILDEE, self.BUS_API_URL_BROWN_SOUTH, self.BUS_API_URL_GOLD_KILDEE),
            daemon=True
        ).start()

        # Refresh bus predictions every 30 seconds (30,000 ms)
        self.after(30000, self.update_bus_loop_kildee)

    def __fetch_and_render_bus_kildee(self, GREEN_URL, PLUM_URL, PEACH_URL, ORANGE_URL, BROWN_URL, GOLD_URL):
        """Fetches CyRide arrivals from MyCyRide API in background thread."""
        import ssl

        now = datetime.datetime.now(self.LOCAL_TZ)
        try:
            req = urllib.request.Request(
                GREEN_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            arrivals = []

            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if arrivals:
                lines = [
                    "> 2 GREEN WEST",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_kildee
                ] + arrivals[:5]
                green_formatted_text = "\n".join(lines)
            else:
                green_formatted_text = (
                    "> 2 GREEN WEST\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_kildee}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            green_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            green_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Plum Route
        try:
            req = urllib.request.Request(
                PLUM_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            plum_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        plum_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        plum_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if plum_arrivals:
                lines = [
                    "> 9 PLUM",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_kildee
                ] + plum_arrivals[:5]
                plum_formatted_text = "\n".join(lines)
            else:
                plum_formatted_text = (
                    "> 9 PLUM\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_kildee}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            plum_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            plum_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )


        # Peach Route
        try:
            req = urllib.request.Request(
                PEACH_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            peach_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        peach_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        peach_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if peach_arrivals:
                lines = [
                    "> 14 PEACH",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_kildee
                ] + peach_arrivals[:5]
                peach_formatted_text = "\n".join(lines)
            else:
                peach_formatted_text = (
                    "> 14 PEACH\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_kildee}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            peach_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            peach_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )


        # Orange Route
        try:
            req = urllib.request.Request(
                ORANGE_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            orange_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        orange_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        orange_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if orange_arrivals:
                lines = [
                    "> 23 ORANGE",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_kildee
                ] + orange_arrivals[:5]
                orange_formatted_text = "\n".join(lines)
            else:
                orange_formatted_text = (
                    "> 23 ORANGE\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_kildee}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            orange_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            orange_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Brown Route
        try:
            req = urllib.request.Request(
                BROWN_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            brown_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        brown_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        brown_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if brown_arrivals:
                lines = [
                    "> 6 BROWN SOUTH",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_kildee
                ] + brown_arrivals[:5]
                brown_formatted_text = "\n".join(lines)
            else:
                brown_formatted_text = (
                    "> 6 BROWN SOUTH\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_kildee}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            brown_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            brown_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )


        # Gold Route
        try:
            req = urllib.request.Request(
                GOLD_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            gold_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        gold_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        gold_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if gold_arrivals:
                lines = [
                    "> 25 GOLD",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_kildee
                ] + gold_arrivals[:5]
                gold_formatted_text = "\n".join(lines)
            else:
                gold_formatted_text = (
                    "> 25 GOLD\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_kildee}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            gold_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            gold_formatted_text = (
                f"> STOP: {self.KILDEE}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Thread-safe GUI update
        self.after(0, lambda: self.green_bus_label_kildee.config(text=green_formatted_text))
        self.after(0, lambda: self.plum_bus_label_kildee.config(text=plum_formatted_text))
        self.after(0, lambda: self.peach_bus_label_kildee.config(text=peach_formatted_text))
        self.after(0, lambda: self.orange_bus_label_kildee.config(text=orange_formatted_text))
        self.after(0, lambda: self.brown_bus_label_kildee.config(text=brown_formatted_text))
        self.after(0, lambda: self.gold_bus_label_kildee.config(text=gold_formatted_text))

    def create_bus_boxes_bessey(self):
        mid_frame = tk.Frame(self, bg=self.BG_COLOR)
        mid_frame.pack(fill=tk.BOTH, expand=False, padx=20, pady=5)

        east_box_frame = tk.LabelFrame(
            mid_frame,
            text=" BESSEY HALL ",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE
        )
        east_box_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        agronomy_box_frame = tk.LabelFrame(
            mid_frame,
            text=" AGRONOMY HALL ",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE
        )
        agronomy_box_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(0, 5))

        self.bus_label_green_bessey = tk.Label(
            east_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.bus_label_green_bessey.grid(column = 0, row = 0, sticky="n", padx=10, pady=10)

        self.bus_label_blue_bessey = tk.Label(
            east_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.bus_label_blue_bessey.grid(column = 1, row = 0, sticky="n", padx=10, pady=10)

        self.bus_label_brown_bessey = tk.Label(
            east_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.bus_label_brown_bessey.grid(column = 2, row = 0, sticky="n", padx=10, pady=10)

        self.bus_label_gold_bessey = tk.Label(
            east_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.bus_label_gold_bessey.grid(column = 3, row = 0, sticky="n", padx=10, pady=10)

        self.bus_label_blue_agronomy = tk.Label(
            agronomy_box_frame,
            text="> FETCHING BUS ARRIVALS...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.bus_label_blue_agronomy.grid(column = 0, row = 0, sticky="n", padx=10, pady=10)

    def update_bus_loop_bessey(self):
        """Spawns background thread for bus arrivals and reschedules every 30 seconds."""
        threading.Thread(
            target=self._fetch_and_render_bus_bessey(self.BUS_API_URL_GREEN_EAST, self.BUS_API_URL_BLUE_BESSEY, self.BUS_API_URL_BROWN_NORTH, self.BUS_API_URL_GOLD_BESSEY),
            daemon=True
        ).start()

        # Refresh bus predictions every 30 seconds (30,000 ms)
        self.after(30000, self.update_bus_loop_bessey)

    def _fetch_and_render_bus_bessey(self, GREEN_URL, BLUE_URL, BROWN_URL, GOLD_URL):
        """Fetches CyRide arrivals from MyCyRide API in background thread."""
        import ssl

        now = datetime.datetime.now(self.LOCAL_TZ)
        try:
            req = urllib.request.Request(
                GREEN_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            green_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        green_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        green_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if green_arrivals:
                lines = [
                    f"> 2 GREEN EAST",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_bessey
                ] + green_arrivals[:5]
                green_formatted_text = "\n".join(lines)
            else:
                green_formatted_text = (
                    f"> 2 GREEN EAST\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_bessey}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            green_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            green_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Blue Route
        try:
            req = urllib.request.Request(
                BLUE_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            blue_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        blue_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        blue_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if blue_arrivals:
                lines = [
                    f"> 3 BLUE",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_bessey
                ] + blue_arrivals[:5]
                blue_formatted_text = "\n".join(lines)
            else:
                blue_formatted_text = (
                    f"> 3 BLUE\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_bessey}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            blue_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            blue_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Brown Route
        try:
            req = urllib.request.Request(
                BROWN_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            brown_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        brown_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        brown_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if brown_arrivals:
                lines = [
                    f"> 6 BROWN NORTH",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_bessey
                ] + brown_arrivals[:5]
                brown_formatted_text = "\n".join(lines)
            else:
                brown_formatted_text = (
                    f"> 6 BROWN NORTH\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_bessey}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            brown_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            brown_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Gold Route
        try:
            req = urllib.request.Request(
                GOLD_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            gold_arrivals = []


            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        gold_arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        gold_arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if gold_arrivals:
                lines = [
                    f"> 25 GOLD",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_bessey
                ] + gold_arrivals[:5]
                gold_formatted_text = "\n".join(lines)
            else:
                gold_formatted_text = (
                    f"> 25 GOLD\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_bessey}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            gold_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            gold_formatted_text = (
                f"> STOP: {self.BESSEY}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Thread-safe GUI update
        self.after(0, lambda: self.bus_label_green_bessey.config(text=green_formatted_text))
        self.after(0, lambda: self.bus_label_blue_bessey.config(text=blue_formatted_text))
        self.after(0, lambda: self.bus_label_brown_bessey.config(text=brown_formatted_text))
        self.after(0, lambda: self.bus_label_gold_bessey.config(text=gold_formatted_text))


    def update_bus_loop_agronomy(self):
        """Spawns background thread for bus arrivals and reschedules every 30 seconds."""
        threading.Thread(
            target=self.__fetch_and_render_bus_agronomy(self.BUS_API_URL_BLUE_AGRON),
            daemon=True
        ).start()

        # Refresh bus predictions every 30 seconds (30,000 ms)
        self.after(30000, self.update_bus_loop_agronomy)

    def __fetch_and_render_bus_agronomy(self, API_URL):
        """Fetches CyRide arrivals from MyCyRide API in background thread."""
        import ssl

        now = datetime.datetime.now(self.LOCAL_TZ)
        try:
            req = urllib.request.Request(
                API_URL, 
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Accept": "application/json"
                }
            )
            
            # Prevent SSL verification drops on Raspberry Pi/Linux
            ssl_context = ssl._create_unverified_context()

            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))

            arrivals = []

            # Response is a list of prediction objects
            if isinstance(data, list):
                for p in data:
                    sec = p.get("secondsToArrival", 0)
                    min_left = max(0, round(sec / 60))
                    arr_time = now + datetime.timedelta(seconds=sec)
                    time_str = arr_time.strftime("%I:%M %p")
                    
                    # Flag whether prediction is real-time GPS vs static schedule
                    is_scheduled = p.get("schedulePrediction", False)
                    tag = " [Sched]" if is_scheduled else ""

                    if min_left <= 0:
                        arrivals.append(f"• {time_str}  [DUE / ARRIVING]")
                    else:
                        arrivals.append(f"• {time_str}  ({min_left} min){tag}")

            if arrivals:
                lines = [
                    "> 3 BLUE",
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}",
                    "-" * self.underline_agronomy
                ] + arrivals[:5]
                formatted_text = "\n".join(lines)
            else:
                formatted_text = (
                    "> 3 BLUE\n"
                    f"> LAST UPDATED: {now.strftime('%I:%M:%S %p')}\n"
                    f"{'-' * self.underline_agronomy}\n"
                    f"> NO UPCOMING ARRIVALS"
                )

        except urllib.error.URLError as e:
            formatted_text = (
                f"> STOP: {self.AGRONOMY}\n"
                f"> MYCYRIDE UNREACHABLE\n"
                f"> ({e.reason})"
            )
        except Exception as e:
            formatted_text = (
                f"> STOP: {self.AGRONOMY}\n"
                f"> ERROR FETCHING ARRIVALS:\n{e}"
            )

        # Thread-safe GUI update
        self.after(0, lambda: self.bus_label_blue_agronomy.config(text=formatted_text))




    def create_calendar_grid(self, owner_name, owner_url):
      """Bottom section: 3-day calendar grid keyed to specific URL + Right-side PNG"""
      # 1. Main container to hold both the calendar frame and the image side-by-side
      container = tk.Frame(self, bg=self.BG_COLOR)
      container.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

      # 2. Calendar Frame (packed to the left inside the container)
      cal_frame = tk.LabelFrame(
          container,
          text=f" {owner_name} CALENDAR ",
          font=(self.FONT_FAMILY, 16, "bold"),
          bg=self.BG_COLOR,
          fg=self.FG_COLOR,
          bd=2,
          relief=tk.GROOVE,
      )
      cal_frame.pack(side="left", fill=tk.BOTH, expand=True)

      # Configure 3 columns
      for i in range(3):
        cal_frame.columnconfigure(i, weight=1)
      cal_frame.rowconfigure(0, weight=1)
      cal_frame.rowconfigure(1, weight=5)

      headers = []
      contents = []

      for i in range(3):
        header_lbl = tk.Label(
            cal_frame,
            text="...",
            font=(self.FONT_FAMILY, 12, "bold"),
            bg="#003300",
            fg=self.FG_COLOR,
            relief=tk.SOLID,
            bd=1,
        )
        header_lbl.grid(row=0, column=i, sticky="nsew", padx=2, pady=2)
        headers.append(header_lbl)

        content_lbl = tk.Label(
            cal_frame,
            text="Loading...",
            font=(self.FONT_FAMILY, 12),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw",
            relief=tk.SOLID,
            bd=1,
            wraplength=400,
        )
        content_lbl.grid(row=1, column=i, sticky="nsew", padx=2, pady=2)
        contents.append(content_lbl)

      # 3. Load, Resize, Tint, and Place the PNG on the Right
      try:
        # Load your image
        img_path = "/home/ajcecil/retro_screen/GLSI_LOGO.png"  # Update with your actual file path
        pil_img = Image.open(img_path).convert("RGBA")

        # Get the main window's current width and calculate 1/4th of it
        window_width = self.winfo_toplevel().winfo_width()
        target_width = self.LOGO_WIDTH  # Fallback minimum width of 100px

        # Maintain aspect ratio to find the proportional height
        orig_width, orig_height = pil_img.size
        target_height = int(target_width * (orig_height / orig_width))

        # Resize the image using high-quality resampling
        pil_img = pil_img.resize((target_width, target_height), Image.Resampling.LANCZOS)

        # Convert self.FG_COLOR to an RGB tuple
        rgb_color = container.winfo_rgb(self.FG_COLOR)
        tint_rgb = tuple(val >> 8 for val in rgb_color)

        # Recolor the image while keeping its transparent background
        data = pil_img.get_flattened_data()
        new_data = []
        for item in data:
          # item is (R, G, B, Alpha)
          if item[3] > 0:
            new_data.append(tint_rgb + (item[3],))
          else:
            new_data.append((0, 0, 0, 0))

        pil_img.putdata(new_data)

        # Convert to Tkinter-compatible image
        self.side_image = ImageTk.PhotoImage(
            pil_img
        )  # Saved to self to prevent garbage collection

        right_content = tk.Frame(container, bg=self.BG_COLOR)
        right_content.pack(side="left", padx=20)


        weather_frame = tk.LabelFrame(
            right_content,
            text=" WEATHER ",
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE
        )
        weather_frame.grid(column = 0, row = 0, sticky = 'n', padx=20),

        self.weather_label = tk.Label(
            weather_frame,
            text="> FETCHING WEATHER...",
            font=(self.FONT_FAMILY, 16),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            justify=tk.LEFT,
            anchor="nw"
        )
        self.weather_label.pack(side='top', fill=tk.BOTH, expand=True, padx=10, pady=10)


        img_lbl = tk.Label(
            right_content, image=self.side_image, bg=self.BG_COLOR, bd=0
        )
        img_lbl.grid(column = 0, row =1, padx=20, pady=10)

      except Exception as e:
        print(f"Could not load or tint image: {e}")

      # Store labels in dict for this specific URL
      self.calendar_widgets[owner_url] = {"headers": headers, "contents": contents}

    def update_calendar_loop(self, owner_url):
        """Spawns background thread and schedules thread repeat safely."""
        threading.Thread(
            target=self._fetch_and_render_events, 
            args=(owner_url,), 
            daemon=True
        ).start()
        
        # Schedule next update in 15 mins (900,000 ms)
        self.after(900000, lambda: self.update_calendar_loop(owner_url))


    def _fetch_and_render_events(self, owner_url):
        """Fetches ICS events for the next 3 days starting today."""
        now = datetime.datetime.now(self.LOCAL_TZ)
        today = now.date()

        start_time = datetime.datetime.combine(today, datetime.time.min, tzinfo=self.LOCAL_TZ)
        end_time = datetime.datetime.combine(today + datetime.timedelta(days=4), datetime.time.max, tzinfo=self.LOCAL_TZ)

        header_updates = []
        for i in range(3):
            day_date = today + datetime.timedelta(days=i)
            day_name = day_date.strftime('%a').upper()
            header_updates.append(f"{day_name}\n({day_date.strftime('%m/%d')})")

        events_by_day = {i: [] for i in range(3)}
        error_msg = None

        try:
            three_day_events = events(url=owner_url, start=start_time, end=end_time)
            three_day_events.sort()

            for ev in three_day_events:
                local_start = ev.start.astimezone(self.LOCAL_TZ)
                local_end = ev.end.astimezone(self.LOCAL_TZ)

                day_idx = (local_start.date() - today).days

                if 0 <= day_idx < 3:
                    start_str = local_start.strftime('%I:%M %p')
                    end_str = local_end.strftime('%I:%M %p')
                    formatted_event = f"• {start_str} - {end_str}\n  {ev.summary}"
                    events_by_day[day_idx].append(formatted_event)

        except urllib.error.URLError:
            error_msg = "Network/DNS Error"
        except Exception as e:  # noqa: BLE001
            error_msg = f"Error loading:\n{e}"

        # Schedule thread-safe GUI updates
        self.after(0, lambda: self._apply_calendar_updates(owner_url, header_updates, events_by_day, error_msg))

    def _apply_calendar_updates(self, owner_url, header_updates, events_by_day, error_msg):
        """Main thread label updates."""
        widgets = self.calendar_widgets.get(owner_url)
        if not widgets:
            return

        for i, text in enumerate(header_updates):
            if i < len(widgets["headers"]):
                widgets["headers"][i].config(text=text)

        if error_msg:
            for lbl in widgets["contents"]:
                lbl.config(text=error_msg)
            return

        for day_idx in range(3):
            if day_idx < len(widgets["contents"]):
                lbl = widgets["contents"][day_idx]
                day_events = events_by_day[day_idx]
                lbl.config(text="\n\n".join(day_events) if day_events else "No events")

    def update_clock(self):
        """Updates live clock in current timezone."""
        now = datetime.datetime.now(self.LOCAL_TZ)
        self.time_label.config(text=now.strftime("%I:%M:%S %p"))
        self.date_label.config(text=now.strftime("%Y-%m-%d (%A)"))
        self.after(1000, self.update_clock)

    def update_weather(self):
        """Spawns a background thread to fetch weather and reschedules every 30 minutes."""
        threading.Thread(
            target=self._fetch_and_render_weather,
            daemon=True
        ).start()

        # Refresh weather every 30 minutes (1,800,000 ms)
        self.after(450000, self.update_weather)

    def _fetch_and_render_weather(self):
        # Setup the Open-Meteo API client with cache and retry on error
        cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
        retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
        openmeteo = openmeteo_requests.Client(session = retry_session)


        today = date.today()  # noqa: DTZ011
        tomorrow = today + timedelta(days=1)



        # Make sure all required weather variables are listed here
        # The order of variables in hourly or daily is important to assign them correctly below
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": 42.028147,
            "longitude": -93.642408,
            "hourly": ["temperature_2m", "relative_humidity_2m", "soil_temperature_0cm", "precipitation_probability", "soil_temperature_54cm"],
            "temperature_unit": "celsius",
            "precipitation_unit": "inch",
            "start_date": today,
            "end_date": tomorrow,
        }
        responses = openmeteo.weather_api(url, params = params)

        # Process first location. Add a for-loop for multiple locations or weather models
        response = responses[0]

        # Process hourly data. The order of variables needs to be the same as requested.
        hourly = response.Hourly()
        hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
        hourly_relative_humidity_2m = hourly.Variables(1).ValuesAsNumpy()
        hourly_soil_temperature_0cm = hourly.Variables(2).ValuesAsNumpy()
        hourly_precipitation_probability = hourly.Variables(3).ValuesAsNumpy()
        hourly_soil_temperature_54cm = hourly.Variables(4).ValuesAsNumpy()

        hourly_data = {
            "date": pd.date_range(
                start = pd.to_datetime(hourly.Time(), unit = "s", utc = False),
                end =  pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = False),
                freq = pd.Timedelta(seconds = hourly.Interval()),
                inclusive = "left"
            )
        }

        hourly_data["temperature_2m"] = hourly_temperature_2m
        hourly_data["relative_humidity"] = hourly_relative_humidity_2m
        hourly_data["soil_temperature_0cm"] = hourly_soil_temperature_0cm
        hourly_data["soil_temperature_54cm"] = hourly_soil_temperature_54cm
        hourly_data["precipitation_probability"] = hourly_precipitation_probability

        hourly_dataframe = pd.DataFrame(data = hourly_data)



        now_utc = pd.Timestamp.now(tz='UTC').tz_localize(None)


        next_hour_row = hourly_dataframe[hourly_dataframe['date'] > now_utc].head(1)

        temp = next_hour_row['temperature_2m'].item()
        precip_prob = next_hour_row['precipitation_probability'].item()
        relative_humidity = next_hour_row['relative_humidity'].item()
        surface_soil_temp = next_hour_row['soil_temperature_0cm'].item()
        depth_soil_temp = next_hour_row['soil_temperature_54cm'].item()

        self.temp = f'{round(temp, 0)} \u00b0C'
        self.precip_prob = f'{round(precip_prob, 0)} %'
        self.surface_soil_temp = f'{round(surface_soil_temp, 0)} \u00b0C'
        self.depth_soil_temp = f'{round(depth_soil_temp, 0)} \u00b0C'
        self.relative_humidity = f'{round(relative_humidity, 0)} %'

        lines = [
            f"> Temperature: \n{self.temp}",
            f"> Relative Humidity: \n{self.relative_humidity}",
            f"> Chance of Precipitation: \n{self.precip_prob}",
            f"> Soil Temperature at Surface (0 cm): \n{self.surface_soil_temp}",
            f"> Soil Temperature at Depth (54 cm): \n{self.depth_soil_temp}",
            ]
        weather_text = "\n".join(lines)

        self.after(0, lambda: self.weather_label.config(text=weather_text))

    def create_footer(self):
        
        self.footer_frame = tk.LabelFrame(
            self,
            font=(self.FONT_FAMILY, 16, "bold"),
            bg=self.BG_COLOR,
            fg=self.FG_COLOR,
            bd=2,
            relief=tk.GROOVE
        )
        self.footer_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Create a Text widget styled to look like a label
        self.display_label = tk.Text(
            self.footer_frame,
            height=2,
            bd=0,
            highlightthickness=0,
            bg=self.BG_COLOR,
            fg=self.FG_COLOR
        )

        # Define fonts
        normal_font = (self.FONT_FAMILY, 20)
        bold_font = (self.FONT_FAMILY, 20, "bold")

        # Configure tags for styling
        self.display_label.tag_configure("normal", font=normal_font)
        self.display_label.tag_configure("bold", font=bold_font)

        # Insert text with respective tags
        self.display_label.insert("1.0", "Connect to display: ", "normal")
        self.display_label.insert("end", "win + k", "bold")

        # Make it read-only and disable user interaction/cursor
        self.display_label.config(state="disabled")

        self.display_label.pack(side=tk.LEFT, padx=25, pady=10)

    def exit_fullscreen(self, event=None):
        self.destroy()

if __name__ == "__main__":
    app = RetroScreenApp()
    app.mainloop()
