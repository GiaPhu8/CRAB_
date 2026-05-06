from tkinter import *
import customtkinter as ctk, time, numpy as np, skfuzzy as fuzz, random, osmnx as ox, networkx as nx, threading, folium, webbrowser, os, requests
from skfuzzy import control as ctrl
import tkintermapview
import math
from PIL import ImageTk, Image, ImageDraw
from geopy.geocoders import Nominatim
from tkinter import messagebox
from geopy.distance import geodesic

drivers_data = []
location_cache = {}
booking_data = {"booked": False, "state": "idle", "vehicle": None, "driver": None, "driver_current": None, "driver_route": None, "driver_step": 0, "driver_arrived": False, "user_current": None, "trip_route": None, "user_step": 0, "trip_finished": False, "start": None, "end": None, "crowd_text": None, "crowd_value": None, "has_total_price": False, "auto_moving": False}
G = None
map_instance = {"opened": False}
animation_lock = threading.Lock()
home_widgets = {"time": None, "app_time": None}

def load_map():
    global G
    print("Đang load bản đồ...")
    G = ox.graph_from_point((10.7769, 106.7009), dist=5000, network_type="drive")
    print("Load xong!")

weather = ctrl.Antecedent(np.arange(0, 5.1, 0.1), 'weather')
crowd = ctrl.Antecedent(np.arange(0, 11, 1), 'crowd')
time_day = ctrl.Antecedent(np.arange(0, 25, 1), 'time_day')
distance = ctrl.Antecedent(np.arange(0, 21, 1), 'distance')
multiplier = ctrl.Consequent(np.arange(1.0, 1.6, 0.1), 'multiplier')

# ===== MEMBERSHIP =====
weather['rain'] = fuzz.trimf(weather.universe, [0, 0.1, 2])
weather['normal'] = fuzz.trimf(weather.universe, [2, 3, 4])
weather['hot'] = fuzz.trimf(weather.universe, [4, 5, 5])

crowd['low'] = fuzz.trimf(crowd.universe, [0, 0, 3])
crowd['medium'] = fuzz.trimf(crowd.universe, [2.8, 5, 8])
crowd['high'] = fuzz.trimf(crowd.universe, [7.5, 10, 10])

time_day['normal'] = fuzz.trimf(time_day.universe, [0, 10, 24])
time_day['rush'] = fuzz.trimf(time_day.universe, [7, 9, 11])
time_day['night'] = fuzz.trimf(time_day.universe, [21, 23, 24])

distance['short'] = fuzz.trimf(distance.universe, [0, 0, 3])
distance['medium'] = fuzz.trimf(distance.universe, [3, 5, 10])
distance['long'] = fuzz.trimf(distance.universe, [10, 20, 20])

multiplier['low'] = fuzz.trimf(multiplier.universe, [1.0, 1.0, 1.1])
multiplier['medium'] = fuzz.trimf(multiplier.universe, [1.1, 1.2, 1.3])
multiplier['high'] = fuzz.trimf(multiplier.universe, [1.3, 1.4, 1.5])

# ===== RULE =====
rule1 = ctrl.Rule(weather['rain'] & time_day['rush'], multiplier['high'])
rule2 = ctrl.Rule(weather['rain'], multiplier['medium'])
rule3 = ctrl.Rule(time_day['rush'], multiplier['medium'])
rule4 = ctrl.Rule(crowd['high'], multiplier['medium'])
rule5 = ctrl.Rule(weather['hot'] & distance['long'], multiplier['medium'])
rule6 = ctrl.Rule(time_day['night'], multiplier['medium'])

pricing_ctrl = ctrl.ControlSystem([rule1, rule2, rule3, rule4, rule5, rule6])
pricing_sim = ctrl.ControlSystemSimulation(pricing_ctrl)

def update_time():
    current = time.strftime("%H:%M")
    label_thoigian.configure(text=current)
    if home_widgets["time"] is not None:
        home_widgets["time"].configure(text=current)
    if home_widgets["app_time"] is not None:
        home_widgets["app_time"].configure(text=current)
    weekdays = {
    "Monday": "Thứ Hai",
    "Tuesday": "Thứ Ba",
    "Wednesday": "Thứ Tư",
    "Thursday": "Thứ Năm",
    "Friday": "Thứ Sáu",
    "Saturday": "Thứ Bảy",
    "Sunday": "Chủ Nhật"
}
    weekday_en = time.strftime("%A")
    weekday_vi = weekdays.get(weekday_en, weekday_en)
    date_text = time.strftime(f"{weekday_vi}, ngày %d tháng %m")   
    try:
        label_ngay.configure(text=date_text)
    except:
        pass
    window.after(1000, update_time)

def init_drivers():
            global drivers_data
            if drivers_data:
                return
            center = (10.7769, 106.7009)
            def random_nearby(lat, lon, radius_km):
                delta_lat = random.uniform(-radius_km/111, radius_km/111)
                delta_lon = random.uniform(-radius_km/111, radius_km/111)
                return (lat + delta_lat, lon + delta_lon)
            for _ in range(8):
                drivers_data.append(("Xe máy", random_nearby(*center, 5)))
            for _ in range(5):
                drivers_data.append(("4 chỗ", random_nearby(*center, 5)))
            for _ in range(3):
                drivers_data.append(("7 chỗ", random_nearby(*center, 5)))

def unlock(e):
    def open_app():
        def go_home(e=None):
            manhinh_app.place_forget()
            manhinh_chinh.place(relx=0.5, rely=0.5, anchor="center")
        selected_vehicle = {"type": None}
        map_screen = {"frame": None}
        current_location_cache = {"coord": None, "time": 0}
        MOVE_STEP = 4

        def random_plate():
            letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
            return f"{random.randint(50, 99)}{random.choice(letters)}-{random.randint(100, 999)}.{random.randint(10, 99)}"

        def create_random_driver_profile(vehicle_type):
            driver_names = ["Linh Nguyen", "Minh Tran", "Hoang Pham", "Anh Le", "Quoc Vo", "Gia Bao", "Thanh Nguyen", "Duy Pham", "Tuan Kiet", "Nam Tran"]
            avatar_icons = ["👨🏻", "👩🏻", "👨‍🦱", "👩‍🦰", "🧑🏻", "👨‍🦰", "👩‍🦱"]
            return {"name": random.choice(driver_names), "avatar": random.choice(avatar_icons), "plate": random_plate(), "vehicle": vehicle_type, "rating": round(random.uniform(4.6, 5.0), 1)}
        

        def vehicle_style(vehicle_type):
            if vehicle_type == "Xe máy":
                return "green", "motorcycle"
            elif vehicle_type == "4 chỗ":
                return "orange", "car"
            elif vehicle_type == "7 chỗ":
                return "red", "shuttle-van"
            return "blue", "car"
        
        def crowd_style(crowd_text):
            if crowd_text == "low":
                return "green", "Thông thoáng"
            elif crowd_text == "medium":
                return "orange", "Đông vừa"
            elif crowd_text == "high":
                return "red", "Kẹt xe"
            return "blue", "Chưa xác định"
        
        def draw_traffic_segments(m, coords, crowd_text, crowd_value):
            if not coords or len(coords) < 8:
                return
            traffic_color, traffic_label = crowd_style(crowd_text)
            if crowd_text == "low":
                return
            if crowd_text == "medium":
                segment_count = 2
                segment_len = 4
            elif crowd_text == "high":
                segment_count = 3
                segment_len = 6
            else:
                segment_count = 1
                segment_len = 4
            max_start = max(1, len(coords) - segment_len - 1)
            positions = []
            for i in range(segment_count):
                pos = int((i + 1) * max_start / (segment_count + 1))
                positions.append(pos)
            for pos in positions:
                small_segment = coords[pos:pos + segment_len]
                if len(small_segment) >= 2:
                    folium.PolyLine(small_segment, color=traffic_color, weight=9, opacity=0.9, tooltip=f"Đoạn giao thông: {traffic_label} ({crowd_value}/10)").add_to(m)

        def is_in_crowd_zone(current_step, total_len, crowd_text):
            if crowd_text == "low":
                return False
            if total_len < 8:
                return False
            if crowd_text == "medium":
                segment_count = 2
                segment_len = 4
            elif crowd_text == "high":
                segment_count = 3
                segment_len = 6
            else:
                segment_count = 1
                segment_len = 4
            max_start = max(1, total_len - segment_len - 1)
            positions = []
            for i in range(segment_count):
                pos = int((i + 1) * max_start / (segment_count + 1))
                positions.append(pos)
            for pos in positions:
                if pos <= current_step <= pos + segment_len:
                    return True
            return False
        
        def get_move_step_by_crowd(current_step, total_len):
            crowd_text = booking_data.get("crowd_text")
            if is_in_crowd_zone(current_step, total_len, crowd_text):
                if crowd_text == "high":
                    return 1 
                elif crowd_text == "medium":
                    return 1    
            return MOVE_STEP 
            
        def get_delay_by_crowd(current_step, total_len):
            crowd_text = booking_data.get("crowd_text")
            if is_in_crowd_zone(current_step, total_len, crowd_text):
                if crowd_text == "high":
                    return 7000   
                elif crowd_text == "medium":
                    return 3500
            return 1500              
        
        def route_to_coords(route):
            if not route:
                return []
            return [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in route]

        def advance_driver():
            route = booking_data.get("driver_route")
            if not route:
                return
            coords = route_to_coords(route)
            if not coords:
                return
            move_step = get_move_step_by_crowd(booking_data["driver_step"], len(coords))
            booking_data["driver_step"] += move_step
            if booking_data["driver_step"] >= len(coords) - 1:
                booking_data["driver_step"] = len(coords) - 1
                booking_data["driver_current"] = coords[-1]
                if not booking_data["driver_arrived"]:
                    booking_data["driver_arrived"] = True
                    booking_data["state"] = "picked"
                    booking_data["picked"] = True
                    messagebox.showinfo("Thông báo", "Tài xế đã đón bạn thành công!")
            else:
                booking_data["driver_current"] = coords[booking_data["driver_step"]]

        def advance_user():
            route = booking_data.get("trip_route")
            if not route:
                return
            coords = route_to_coords(route)
            if not coords:
                return
            move_step = get_move_step_by_crowd(booking_data["user_step"], len(coords))
            booking_data["user_step"] += move_step
            if booking_data["user_step"] >= len(coords) - 1:
                booking_data["user_step"] = len(coords) - 1
                booking_data["user_current"] = coords[-1]
                if not booking_data["trip_finished"]:
                    booking_data["trip_finished"] = True
                    booking_data["state"] = "completed"
                    booking_data["auto_moving"] = False
                    booking_data["has_total_price"] = False
                    label4_2.configure(text="-- VND", text_color="#007AFF")
                    label7.configure(text="-- km")
                    label9.configure(text="-- phút")
                    label13.configure(text="-- VND", text_color="#111827")
                    entry1.delete(0, END)
                    entry2.delete(0, END)
                    messagebox.showinfo("Thông báo", "Đã đưa khách đến nơi thành công!")
            else:
                booking_data["user_current"] = coords[booking_data["user_step"]]
        def auto_move():
            state = booking_data.get("state")
            if not booking_data.get("auto_moving", False):
                return
            delay = 1500
            if state == "waiting_driver":
                route = booking_data.get("driver_route")
                coords = route_to_coords(route)
                if coords:
                    delay = get_delay_by_crowd(booking_data["driver_step"], len(coords))
                advance_driver()
            elif state == "picked":
                route = booking_data.get("trip_route")
                coords = route_to_coords(route)
                if coords:
                    delay = get_delay_by_crowd(booking_data["user_step"], len(coords))
                advance_user()
            elif state == "completed":
                booking_data["auto_moving"] = False
                return
            window.after(delay, auto_move)
        
        def create_circle_coords(center, radius_km=5, points=48):
            lat, lon = center
            circle_coords = []

            for i in range(points + 1):
                angle = 2 * math.pi * i / points

                delta_lat = (radius_km / 111) * math.cos(angle)
                delta_lon = (radius_km / (111 * math.cos(math.radians(lat)))) * math.sin(angle)

                circle_coords.append((lat + delta_lat, lon + delta_lon))

            return circle_coords


        def count_drivers_in_radius(center, radius_km=5):
            total = 0
            bike = 0
            car4 = 0
            car7 = 0

            for d_type, coord in drivers_data:
                try:
                    dist = geodesic(center, coord).km

                    if dist <= radius_km:
                        total += 1

                        if d_type == "Xe máy":
                            bike += 1
                        elif d_type == "4 chỗ":
                            car4 += 1
                        elif d_type == "7 chỗ":
                            car7 += 1
                except:
                    pass

            return total, bike, car4, car7
        def create_marker_icon(color="#007AFF", emoji="📍", size=34):
            img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # Thân marker dạng giọt nước
            draw.ellipse((6, 3, size - 6, size - 15), fill=color, outline="white", width=3)
            draw.polygon(
                [
                    (size // 2 - 8, size - 17),
                    (size // 2 + 8, size - 17),
                    (size // 2, size - 2)
                ],
                fill=color,
                outline="white"
            )

            # Vòng trắng ở giữa
            draw.ellipse((14, 11, size - 14, size - 19), fill="white")

            return ImageTk.PhotoImage(img)
        def generate_drivers_around_location(center, radius_km=5):
            global drivers_data
            drivers_data.clear()

            lat, lon = center

            def random_nearby(lat, lon, radius_km):
                # Random theo hình tròn, không bị vuông quá
                r = radius_km * math.sqrt(random.random())
                angle = random.uniform(0, 2 * math.pi)

                delta_lat = (r / 111) * math.cos(angle)
                delta_lon = (r / (111 * math.cos(math.radians(lat)))) * math.sin(angle)

                return (lat + delta_lat, lon + delta_lon)

            for _ in range(8):
                drivers_data.append(("Xe máy", random_nearby(lat, lon, radius_km)))

            for _ in range(5):
                drivers_data.append(("4 chỗ", random_nearby(lat, lon, radius_km)))

            for _ in range(3):
                drivers_data.append(("7 chỗ", random_nearby(lat, lon, radius_km)))
        def draw_crowd_segments_on_map(map_widget, coords, crowd_text, crowd_value):
            if not coords or len(coords) < 4:
                print("Không đủ điểm route để vẽ crowd")
                return

            # Nếu chưa có crowd thì tự random để map vẫn có dữ liệu
            if crowd_text is None:
                crowd_text, crowd_value = get_crowd()
                booking_data["crowd_text"] = crowd_text
                booking_data["crowd_value"] = crowd_value

            print("CROWD MAP:", crowd_text, crowd_value)

            # Nếu low thì vẫn vẽ một đoạn xanh lá nhạt để biết crowd đang hoạt động
            if crowd_text == "low":
                segment_count = 1
                segment_color = "#22C55E"   # xanh lá
            elif crowd_text == "medium":
                segment_count = 2
                segment_color = "#F59E0B"   # cam
            elif crowd_text == "high":
                segment_count = 3
                segment_color = "#EF4444"   # đỏ
            else:
                segment_count = 1
                segment_color = "#F59E0B"

            total_len = len(coords)

            for i in range(segment_count):
                start_index = int((i + 1) * total_len / (segment_count + 2))
                end_index = min(start_index + max(3, total_len // 8), total_len)

                small_segment = coords[start_index:end_index]

                if len(small_segment) >= 2:
                    map_widget.set_path(
                        small_segment,
                        color=segment_color,
                        width=8
                    )
        def close_map_screen():
            if map_screen["frame"] is not None:
                map_screen["frame"].destroy()
                map_screen["frame"] = None

            manhinh_app.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)


        def clear_map_screen():
            if map_screen["frame"] is not None:
                map_screen["frame"].destroy()
                map_screen["frame"] = None
        def open_map_screen(
            current_location,
            start=None,
            end=None,
            route_coords=None,
            show_drivers=True,
            driver_location=None,
            driver_profile=None,
            vehicle=None
        ):
            clear_map_screen()

            # Ẩn app đặt xe hiện tại
            manhinh_app.place_forget()

            # Màn hình map nằm trong màn hình điện thoại
            map_frame = ctk.CTkFrame(
                man_hinh,
                width=350,
                height=680,
                corner_radius=40,
                fg_color="black",
                bg_color="black"
            )
            map_frame.place(x=0, y=0, relwidth=1, relheight=1)
            map_screen["frame"] = map_frame

            # =========================
            # MAP FULL MÀN HÌNH
            # =========================
            try:
                map_widget = tkintermapview.TkinterMapView(
                    map_frame,
                    width=350,
                    height=680,
                    corner_radius=38,
                    database_path="crab_map_cache.db"
                )
            except TypeError:
                map_widget = tkintermapview.TkinterMapView(
                    map_frame,
                    width=350,
                    height=680,
                    corner_radius=38
                )
            map_widget.place(x=0, y=0, relwidth=1, relheight=1)
            

            map_widget.set_position(current_location[0], current_location[1])
            map_widget.set_zoom(14)

            map_frame.marker_icons = {
                "current": create_marker_icon("#007AFF"),
                "start": create_marker_icon("#34C759"),
                "end": create_marker_icon("#FF3B30"),
                "bike": create_marker_icon("#22C55E"),
                "car4": create_marker_icon("#F59E0B"),
                "car7": create_marker_icon("#EF4444"),
                "driver": create_marker_icon("#8B5CF6")
            }

            # Marker vị trí hiện tại
            map_widget.set_marker(
                current_location[0],
                current_location[1],
                text="Vị trí hiện tại",
                icon=map_frame.marker_icons["current"]
            )

            # Chưa đặt xe: vòng tròn 5km + tài xế random
            if show_drivers:
                circle_coords = create_circle_coords(current_location, radius_km=5)
                map_widget.set_path(circle_coords, color="#007AFF", width=2)

                for d_type, coord in drivers_data:
                    try:
                        dist = geodesic(current_location, coord).km
                    except:
                        continue

                    if dist > 5:
                        continue

                    if d_type == "Xe máy":
                        marker_text = "🏍"
                        marker_icon = map_frame.marker_icons["bike"]
                    elif d_type == "4 chỗ":
                        marker_text = "🚗"
                        marker_icon = map_frame.marker_icons["car4"]
                    elif d_type == "7 chỗ":
                        marker_text = "🚐"
                        marker_icon = map_frame.marker_icons["car7"]
                    else:
                        marker_text = ""
                        marker_icon = map_frame.marker_icons["driver"]

                    map_widget.set_marker(
                        coord[0],
                        coord[1],
                        text=marker_text,
                        icon=marker_icon
                    )

            # Đã đặt xe: marker tài xế gần nhất
            if driver_location is not None:
                if driver_profile:
                    driver_text = f"{driver_profile['name']} • {driver_profile['vehicle']}"
                else:
                    driver_text = "Tài xế gần nhất"

                map_widget.set_marker(
                    driver_location[0],
                    driver_location[1],
                    text=driver_text,
                    icon=map_frame.marker_icons["driver"]
                )

            # Điểm đến
            if end is not None:
                map_widget.set_marker(
                    end[0],
                    end[1],
                    text="Điểm đến",
                    icon=map_frame.marker_icons["end"]
                )

            # Route + crowd
            if route_coords and len(route_coords) >= 2:
                map_widget.set_path(
                    route_coords,
                    color="#0A84FF",
                    width=5
                )

                crowd_text = booking_data.get("crowd_text")
                crowd_value = booking_data.get("crowd_value")

                draw_crowd_segments_on_map(
                    map_widget,
                    route_coords,
                    crowd_text,
                    crowd_value
                )
            state = booking_data.get("state", "idle")

            if show_drivers:
                total, bike, car4, car7 = count_drivers_in_radius(current_location, radius_km=5)
                info_text = f"{total} tài xế:   🏍 {bike}   🚗 {car4}   🚐 {car7}"
            elif state == "waiting_driver":
                info_text = "Tài xế gần nhất đang đến đón bạn"
            elif state == "picked":
                info_text = "Bạn đang di chuyển đến điểm đến"
            else:
                info_text = "Đang theo dõi chuyến đi"

            # =========================
            # INFO PILL - BO GÓC MỀM
            # =========================
            info_frame = ctk.CTkFrame(
                map_frame,
                width=250,
                height=52,
                corner_radius=26,
                fg_color="#111827"
            )
            info_frame.place(x=60, y=15)

            ctk.CTkLabel(
                info_frame,
                text=info_text,
                font=("Arial", 13, "bold"),
                text_color="white"
            ).place(x=38, y=13)

            # Nút quay lại riêng, bo tròn mềm
            back_btn = ctk.CTkButton(
                info_frame,
                text="‹",
                width=28,
                height=20,
                corner_radius=25,
                fg_color="#111827",
                hover_color="#1F2937",
                text_color="white",
                font=("Arial", 34, "bold"),
                command=close_map_screen
            )
            back_btn.place(x=0, y=1)

            # =========================
            # CARD PROFILE TÀI XẾ
            # =========================
            if driver_profile is not None:
                # Bóng giả phía sau card để nhìn nổi hơn
                profile_shadow = ctk.CTkFrame(
                    map_frame,
                    width=314,
                    height=174,
                    corner_radius=36,
                    fg_color="#000000"
                )
                profile_shadow.place(x=18, y=494)

                profile_card = ctk.CTkFrame(
                    map_frame,
                    width=314,
                    height=174,
                    corner_radius=36,
                    fg_color="#FFFFFF"
                )
                profile_card.place(x=18, y=488)
                ctk.CTkLabel(
                    profile_card,
                    text="Your driver is coming",
                    font=("Arial", 21, "bold"),
                    text_color="#111827"
                ).place(x=22, y=18)

                ctk.CTkFrame(
                    profile_card,
                    width=270,
                    height=2,
                    corner_radius=1,
                    fg_color="#E5E7EB"
                ).place(x=22, y=61)

                ctk.CTkLabel(
                    profile_card,
                    text=driver_profile["name"],
                    font=("Arial", 17, "bold"),
                    text_color="#111827"
                ).place(x=22, y=84)

                ctk.CTkLabel(
                    profile_card,
                    text=driver_profile["vehicle"],
                    font=("Arial", 12, "bold"),
                    text_color="#6B7280"
                ).place(x=22, y=111)

                plate_box = ctk.CTkFrame(
                    profile_card,
                    width=106,
                    height=30,
                    corner_radius=15,
                    fg_color="#E8F3FF"
                )
                plate_box.place(x=22, y=136)

                ctk.CTkLabel(
                    plate_box,
                    text=driver_profile["plate"],
                    font=("Arial", 12, "bold"),
                    text_color="#111827"
                ).place(relx=0.5, rely=0.5, anchor="center")

                avatar_box = ctk.CTkFrame(
                    profile_card,
                    width=78,
                    height=78,
                    corner_radius=39,
                    fg_color="#E8F3FF"
                )
                avatar_box.place(x=218, y=82)

                ctk.CTkLabel(
                    avatar_box,
                    text=driver_profile["avatar"],
                    font=("Segoe UI Emoji", 35),
                    text_color="#111827"
                ).place(relx=0.5, rely=0.42, anchor="center")

                rating_box = ctk.CTkFrame(
                    profile_card,
                    width=68,
                    height=27,
                    corner_radius=14,
                    fg_color="#4B5563"
                )
                rating_box.place(x=223, y=136)

                ctk.CTkLabel(
                    rating_box,
                    text=f"★ {driver_profile['rating']}",
                    font=("Arial", 11, "bold"),
                    text_color="white"
                ).place(relx=0.5, rely=0.5, anchor="center")
        def show_map():
            if G is None:
                messagebox.showwarning("Thông báo", "Bản đồ chưa load xong, vui lòng thử lại sau!")
                return

            try:
                state = booking_data.get("state", "idle")

                route_coords = []
                show_drivers = True
                driver_location = None
                driver_profile = None
                vehicle = None
                end = None

                # =========================
                # 1. TRƯỚC KHI ĐẶT XE
                # GPS là vị trí hiện tại thật
                # =========================
                if state == "idle":
                    current_location = get_current_location()

                    start_text = entry1.get().strip()
                    end_text = entry2.get().strip()

                    if start_text:
                        start = get_coord(start_text)
                    else:
                        start = current_location

                    if end_text:
                        end = get_coord(end_text)
                    else:
                        end = None

                    show_drivers = True

                    # Random tài xế quanh GPS hiện tại trước khi đặt xe
                    generate_drivers_around_location(current_location, radius_km=5)

                    if start is not None and end is not None and start != end:
                        try:
                            vehicle = selected_vehicle["type"]
                            _, _, route = get_route_distance_time(start, end, vehicle)
                            route_coords = route_to_coords(route)
                        except Exception as e:
                            print("Chưa vẽ được route:", e)

                # =========================
                # 2. SAU KHI BẤM ĐẶT XE
                # GPS tracking chuyển thành tọa độ điểm đi entry1
                # =========================
                elif state == "waiting_driver":
                    show_drivers = False

                    current_location = booking_data.get("start")
                    start = booking_data.get("start")
                    end = None

                    driver_location = booking_data.get("driver_current", booking_data.get("driver"))
                    driver_profile = booking_data.get("driver_profile")
                    vehicle = booking_data.get("vehicle")

                    route_coords = route_to_coords(booking_data.get("driver_route"))

                # =========================
                # 3. ĐÃ ĐÓN KHÁCH
                # Vị trí hiện tại chuyển sang user_current đang chạy
                # =========================
                elif state == "picked":
                    show_drivers = False

                    current_location = booking_data.get("user_current", booking_data.get("start"))
                    start = current_location
                    end = booking_data.get("end")

                    driver_location = None
                    driver_profile = booking_data.get("driver_profile")
                    vehicle = booking_data.get("vehicle")

                    route_coords = route_to_coords(booking_data.get("trip_route"))

                # =========================
                # 4. HOÀN THÀNH
                # =========================
                elif state == "completed":
                    show_drivers = False

                    current_location = booking_data.get("start")
                    start = booking_data.get("start")
                    end = booking_data.get("end")

                    driver_location = None
                    driver_profile = booking_data.get("driver_profile")
                    vehicle = booking_data.get("vehicle")

                    route_coords = route_to_coords(booking_data.get("trip_route"))

                if current_location is None:
                    current_location = get_current_location()

                open_map_screen(
                    current_location=current_location,
                    start=start,
                    end=end,
                    route_coords=route_coords,
                    show_drivers=show_drivers,
                    driver_location=driver_location,
                    driver_profile=driver_profile,
                    vehicle=vehicle
                )

            except Exception as e:
                print("Lỗi map:", e)
                messagebox.showerror("Lỗi map", str(e))
                
        def get_current_location():
            now = time.time()

            if current_location_cache["coord"] is not None:
                if now - current_location_cache["time"] < 60:
                    return current_location_cache["coord"]

            try:
                res = requests.get("http://ip-api.com/json/", timeout=2)
                data = res.json()

                coord = (data["lat"], data["lon"])

                current_location_cache["coord"] = coord
                current_location_cache["time"] = now

                return coord
            except:
                return current_location_cache["coord"] or (10.7769, 106.7009)
            
        def find_nearest_driver(user_location, vehicle_type):
            min_dist = float('inf')
            nearest_driver = None
            try:
                user_node = ox.distance.nearest_nodes(G, user_location[1], user_location[0])
            except:
                return None, None
            for d_type, coord in drivers_data:
                if d_type != vehicle_type:
                    continue
                if geodesic(user_location, coord).km > 5:
                    continue
                try:
                    driver_node = ox.distance.nearest_nodes(G, coord[1], coord[0])
                    if user_node == driver_node:
                        return (coord, []), 0
                    route = nx.shortest_path(G, driver_node, user_node, weight='length')
                    dist = nx.shortest_path_length(G, driver_node, user_node, weight='length')
                    if dist < min_dist:
                        min_dist = dist
                        nearest_driver = (coord, route)
                except:
                    continue
            print("Đã chọn xe:", vehicle_type)
            print("Driver gần nhất:", nearest_driver)
            return nearest_driver, min_dist
        
        def route_to_coords(route):
            return [(G.nodes[n]['y'], G.nodes[n]['x']) for n in route]
        
        def create_circle(parent, text, img):
            frame = ctk.CTkFrame(parent, width=88, height=62, corner_radius=20, fg_color="#F3F7FF")
            frame.pack(side="left", padx=4, pady=4)
            frame.pack_propagate(False)
            def select():
                selected_vehicle["type"] = text
                for w in parent.winfo_children():
                    w.configure(fg_color="#F3F7FF")
                frame.configure(fg_color="#DFF0FF")
                print("Selected:", text)
                threading.Thread(target=cap_nhat_uoc_tinh, daemon=True).start()
            lbl_img = ctk.CTkLabel(frame, image=img, text="")
            lbl_img.place(relx=0.5, y=20, anchor="center")
            lbl_text = ctk.CTkLabel(frame, text=text, font=("Arial", 12, "bold"), text_color="#111827")
            lbl_text.place(relx=0.5, y=48, anchor="center")
            frame.bind("<Button-1>", lambda e: select())
            lbl_img.bind("<Button-1>", lambda e: select())
            lbl_text.bind("<Button-1>", lambda e: select())

        def calc_base_price(vehicle, distance_km):
            if vehicle == "Xe máy":
                base = 10000
                if distance_km <= 1:
                    return 10000
                elif distance_km <= 3:
                    return base + distance_km * 6000
                elif distance_km <= 10:
                    return base + distance_km * 5500
                else:
                    return base + distance_km * 5000
            elif vehicle == "4 chỗ":
                base = 20000
                if distance_km <= 1:
                    return 20000
                elif distance_km <= 3:
                    return base + distance_km * 8000
                elif distance_km <= 10:
                    return base + distance_km * 7200
                else:
                    return base + distance_km * 6500
            elif vehicle == "7 chỗ":
                base = 25000
                if distance_km <= 1:
                    return 25000
                elif distance_km <= 3:
                    return base + distance_km * 10000
                elif distance_km <= 10:
                    return base + distance_km * 9000
                else:
                    return base + distance_km * 8000
            return 0

        def apply_surge(vehicle, weather_text, crowd_level, time_value, distance_km):
            multiplier = 1.0
            rush = (6.5 <= time_value <= 9) or (11 <= time_value <= 13) or (16.5 <= time_value <= 19)
            out_time = (time_value >= 21 or time_value <= 5)
            hot_rush_11_13 = (11 <= time_value <= 13)
            hot = weather_text == "Hot"
            rain = weather_text == "Rain"
            has_crowd = crowd_level in ["medium", "high"]
            if vehicle == "Xe máy":
                if rain:
                    multiplier += 0.2
                if rain and rush:
                    multiplier += 0.4
                if rain and out_time:
                    multiplier += 0.4
                if rain and has_crowd:
                    multiplier += 0.4
                if rain and distance_km > 10:
                    multiplier += 0.3
                if rush or out_time:
                    multiplier += 0.2
                if hot and distance_km > 10:
                    multiplier += 0.2
                if hot and hot_rush_11_13:
                    multiplier += 0.2
                if hot and has_crowd:
                    multiplier += 0.2
            else:
                if has_crowd or rush or out_time:
                    multiplier += 0.2
            return multiplier
        
        def get_vehicle_multiplier(vehicle):
            if vehicle == "Xe máy":
                return 1.0
            elif vehicle == "4 chỗ":
                return 1.6
            elif vehicle == "7 chỗ":
                return 2.2
            return 1.0
        app_weather = {"text": None, "value": None}

        def get_random_weather():
            weather_list = ["rain", "normal", "hot"]
            weather_value = random.uniform(0, 5)
            if weather_value < 2:
                return "Rain", weather_value
            elif weather_value < 4:
                return "Normal", weather_value
            else:
                return "Hot", weather_value
        app_weather = {}
        app_weather["text"], app_weather["value"] = get_random_weather()

        def get_crowd():
            crowd_value = random.randint(0, 10)
            if crowd_value <= 3:
                return "low", crowd_value
            elif crowd_value <= 7:
                return "medium", crowd_value
            else:
                return "high", crowd_value
        def check_trip_has_traffic(route):
            coords = route_to_coords(route)
            if not coords or len(coords) < 8:
                return "low", 0, False

            crowd_text, crowd_value = get_crowd()

            # Chỉ cần biết CÓ kẹt trên tuyến hay KHÔNG
            has_traffic = crowd_text in ["medium", "high"]

            if has_traffic:
                return crowd_text, crowd_value, True
            else:
                return "low", 0, False
        def cap_nhat_uoc_tinh(event=None):
            if G is None:
                return
            if selected_vehicle["type"] is None:
                return
            if not entry1.get().strip() or not entry2.get().strip():
                return
            try:
                start = get_coord(entry1.get().strip())
                end = get_coord(entry2.get().strip())
                distance, duration, route = get_route_distance_time(start, end, selected_vehicle["type"])
                weather_text = app_weather["text"]
                weather_value = app_weather["value"]
                crowd_text, crowd_value = get_crowd()
                hour = int(time.strftime("%H"))
                minute = int(time.strftime("%M"))
                time_value = hour + minute / 60
                pricing_sim.input["weather"] = weather_value
                pricing_sim.input["crowd"] = crowd_value
                pricing_sim.input["time_day"] = time_value
                pricing_sim.input["distance"] = distance
                pricing_sim.compute()
                vehicle = selected_vehicle["type"]
                base_price = calc_base_price(vehicle, distance)
                fuzzy_multiplier = pricing_sim.output.get("multiplier", 1.2)
                surge_multiplier = apply_surge(vehicle, weather_text, crowd_text, time_value, distance)
                vehicle_multiplier = get_vehicle_multiplier(vehicle)
                estimated_price = base_price * fuzzy_multiplier * surge_multiplier * vehicle_multiplier
                def update_estimate_ui():
                    label4_2.configure(text=f"{int(estimated_price)} VND", text_color="#007AFF")
                    label7.configure(text=f"{distance:.2f} km")
                    label9.configure(text=f"{max(1, round(duration))} phút")
                    label11.configure(text=weather_text)
                    if not booking_data.get("has_total_price", False):
                        label13.configure(text="-- VND")
                window.after(0, update_estimate_ui)
            except Exception as e:
                print("Lỗi cập nhật ước tính:", e)
        print("RUNNING TINH_GIA")
        def show_warning(title, content):
            window.after(0, lambda: messagebox.showwarning(title, content))


        def show_info(title, content):
            window.after(0, lambda: messagebox.showinfo(title, content))
        def tinh_gia():
            if G is None:
                show_warning("Thông báo", "Bản đồ chưa load xong, vui lòng thử lại sau!")
                return

            diem_di = entry1.get().strip()
            diem_den = entry2.get().strip()

            if not diem_di and not diem_den:
                show_warning("Thông báo", "Bạn chưa nhập điểm đi và điểm đến!")
                return

            if not diem_di:
                show_warning("Thông báo", "Bạn chưa nhập điểm đi!")
                return

            if not diem_den:
                show_warning("Thông báo", "Bạn chưa nhập điểm đến!")
                return

            if selected_vehicle["type"] is None:
                show_warning("Thông báo", "Bạn chưa chọn xe!")
                return
            # Sau khi bấm ĐẶT XE, tọa độ GPS tracking sẽ chuyển thành tọa độ điểm đi
            start = get_coord(diem_di)
            end = get_coord(diem_den)

            # Random lại tài xế quanh điểm đi, không random quanh GPS ban đầu nữa
            generate_drivers_around_location(start, radius_km=5)

            # Tìm tài xế gần nhất đúng loại xe đã chọn quanh điểm đi
            nearest_driver, driver_distance = find_nearest_driver(start, selected_vehicle["type"])

            if nearest_driver is None:
                messagebox.showwarning("Thông báo", "Không tìm thấy tài xế phù hợp gần điểm đi!")
                return

            driver_coord, driver_route = nearest_driver
            print("Tài xế gần nhất:", driver_coord)
            print("Khoảng cách tài xế tới bạn:", driver_distance / 1000, "km")
            print("Route tài xế:", len(driver_route))

            _, _, trip_route = get_route_distance_time(start, end, selected_vehicle["type"])
            booking_data["booked"] = True
            booking_data["state"] = "waiting_driver"
            booking_data["vehicle"] = selected_vehicle["type"]
            booking_data["start"] = start
            booking_data["end"] = end
            booking_data["driver"] = driver_coord
            booking_data["driver_current"] = driver_coord
            booking_data["driver_route"] = driver_route
            booking_data["driver_step"] = 0
            booking_data["driver_arrived"] = False
            booking_data["user_current"] = start
            booking_data["trip_route"] = trip_route
            booking_data["user_step"] = 0
            booking_data["trip_finished"] = False
            booking_data["picked"] = False
            driver_profile = create_random_driver_profile(selected_vehicle["type"])
            booking_data["driver_profile"] = driver_profile
            booking_data["auto_moving"] = True
            show_info("Thông báo", "Đặt xe thành công!")
            window.after(1500, auto_move)
            
            try:
                if selected_vehicle["type"] is None:
                    print("Chưa chọn xe!")
                    return
                start = booking_data["start"]
                end = booking_data["end"]
                distance, duration, route = get_route_distance_time(start, end, selected_vehicle["type"])
                weather_text = app_weather["text"]
                weather_value = app_weather["value"]
                crowd_text, crowd_value, has_traffic = check_trip_has_traffic(trip_route)
                booking_data["crowd_text"] = crowd_text
                booking_data["crowd_value"] = crowd_value
                booking_data["has_traffic"] = has_traffic
                hour = int(time.strftime("%H"))
                minute = int(time.strftime("%M"))
                time_value = hour + minute/60
                pricing_sim.input['weather'] = weather_value
                pricing_sim.input['crowd'] = 8 if has_traffic else 0
                pricing_sim.input['time_day'] = time_value
                pricing_sim.input['distance'] = distance
                pricing_sim.compute()
                price = pricing_sim.output.get('multiplier', 1.2)
                vehicle = selected_vehicle["type"]
                base_price = calc_base_price(vehicle, distance)
                fuzzy_multiplier = pricing_sim.output.get('multiplier', 1.2)
                surge_multiplier = apply_surge(vehicle, weather_text, crowd_text, time_value, distance)
                vehicle_multiplier = get_vehicle_multiplier(vehicle)
                final_price = base_price * fuzzy_multiplier * surge_multiplier * vehicle_multiplier
                booking_data["has_total_price"] = True
                def update_ui(weather_text, distance, duration, final_price):
                    label11.configure(text=weather_text)
                    label7.configure(text=f"{distance:.2f} km")
                    label9.configure(text=f"{max(1, round(duration))} phút")
                    label13.configure(text=f"{int(final_price)} VND", text_color="#FF6A00")
                window.after(0, lambda: update_ui(weather_text, distance, duration, final_price))
            except Exception as e:
                print("ERROR:", e)
            print("START COMPUTE")
            print("RESULT:", pricing_sim.output)

        def get_coord(place):
            if place in location_cache:
                return location_cache[place]
            location = geolocator.geocode(place)
            if location is None:
                return (10.7769, 106.7009)
            coord = (location.latitude, location.longitude)
            location_cache[place] = coord
            return coord
    
        def get_route_distance_time(start, end, vehicle_type=None):
            orig = ox.distance.nearest_nodes(G, start[1], start[0])
            dest = ox.distance.nearest_nodes(G, end[1], end[0])
            if orig == dest:
                return 0, 0, []
            route = nx.shortest_path(G, orig, dest, weight="length")
            distance = nx.path_weight(G, route, weight="length") / 1000
            if vehicle_type == "Xe máy":
                speed_kmh = 22
            elif vehicle_type == "4 chỗ":
                speed_kmh = 18
            elif vehicle_type == "7 chỗ":
                speed_kmh = 16
            else:
                speed_kmh = 18
            duration = (distance / speed_kmh) * 60
            if distance > 0 and duration < 1:
                duration = 1
            return distance, duration, route

        manhinh_chinh.place_forget()
        manhinh_app = ctk.CTkFrame(man_hinh, width=350, height=680, corner_radius=40, fg_color="#F7FAFF", bg_color="transparent")
        manhinh_app.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)
        app_time = ctk.CTkLabel(manhinh_app, text=time.strftime("%H:%M"), font=("Arial", 16, "bold"), text_color="#111827")
        app_time.place(x=28, y=10)
        home_widgets["app_time"] = app_time
        app_status = ctk.CTkLabel(manhinh_app, text="▮▮▮  WiFi  🔋 35%", font=("Arial", 12, "bold"), text_color="#111827")
        app_status.place(x=205, y=11)
        header = ctk.CTkFrame(manhinh_app, width=315, height=88, corner_radius=26, fg_color="#FFFFFF")
        header.place(x=18, y=42)
        back_btn = ctk.CTkButton(header, text="←", width=42, height=42, corner_radius=21, fg_color="#EEF4FF", hover_color="#DCEBFF", text_color="#1D4ED8", font=("Arial", 22, "bold"), command=go_home)
        back_btn.place(x=12, y=23)
        title_box = ctk.CTkFrame(header, width=130, height=62, corner_radius=22, fg_color="#FFF7E6")
        title_box.place(x=92, y=13)

        ctk.CTkLabel(title_box, text="CRAB", font=("Arial", 22, "bold"), text_color="#FF9500").place(relx=0.5, rely=0.36, anchor="center")
        ctk.CTkLabel(title_box, text="Ride Booking", font=("Arial", 9, "bold"), text_color="#B7791F").place(relx=0.5, rely=0.70, anchor="center")
        btn_gps = ctk.CTkButton(header, text="📍",width=42, height=42, corner_radius=21, fg_color="#34C759", hover_color="#2FB350", text_color="white", font=("Segoe UI Emoji", 18), command=show_map)
        btn_gps.place(x=235, y=23)
        ctk.CTkLabel(manhinh_app, text="Bạn muốn đi đâu hôm nay?", font=("Arial", 14, "bold"), text_color="#1F2937").place(x=80, y=140)
        input_card = ctk.CTkFrame(manhinh_app, width=315, height=112, corner_radius=24, fg_color="#FFFFFF")
        input_card.place(x=18, y=172)
        ctk.CTkLabel(input_card, text="●", font=("Arial", 16, "bold"), text_color="#34C759").place(x=18, y=20)
        entry1 = ctk.CTkEntry(input_card, width=245, height=38, corner_radius=14, placeholder_text="Điểm đi", fg_color="#F3F7FF", border_width=0, text_color="#111827", placeholder_text_color="#9CA3AF")
        entry1.place(x=50, y=12)
        ctk.CTkLabel(input_card, text="●", font=("Arial", 16, "bold"), text_color="#FF3B30").place(x=18, y=68)
        entry2 = ctk.CTkEntry(input_card, width=245, height=38, corner_radius=14, placeholder_text="Điểm đến", fg_color="#F3F7FF", border_width=0, text_color="#111827", placeholder_text_color="#9CA3AF")
        entry2.place(x=50, y=60)

        entry1.bind("<FocusOut>", lambda e: threading.Thread(target=cap_nhat_uoc_tinh, daemon=True).start())
        entry2.bind("<FocusOut>", lambda e: threading.Thread(target=cap_nhat_uoc_tinh, daemon=True).start())
        entry1.bind("<Return>", lambda e: threading.Thread(target=cap_nhat_uoc_tinh, daemon=True).start())
        entry2.bind("<Return>", lambda e: threading.Thread(target=cap_nhat_uoc_tinh, daemon=True).start())
        geolocator = Nominatim(user_agent="crab_app", timeout=3)
        bike_img = ctk.CTkImage(Image.open(r"C:\Users\ASUS\Downloads\download.jpg"), size=(40,40))
        car_img = ctk.CTkImage(Image.open(r"C:\Users\ASUS\Downloads\DgT6-uCXcAsDovH.jpg"), size=(40,40))
        bus_img = ctk.CTkImage(Image.open(r"C:\Users\ASUS\Downloads\download (1).jpg"), size=(40,40))
        
        vehicle_card = ctk.CTkFrame(manhinh_app, width=315, height=112, corner_radius=24, fg_color="#FFFFFF")
        vehicle_card.place(x=18, y=294)

        ctk.CTkLabel(vehicle_card, text="Chọn loại xe", font=("Arial", 13, "bold"), text_color="#1F2937").place(x=117, y=1)

        frame1 = ctk.CTkFrame(vehicle_card, width=300, height=75, fg_color="transparent")
        frame1.place(x=8, y=32)

        create_circle(frame1, "Xe máy", bike_img)
        create_circle(frame1, "4 chỗ", car_img)
        create_circle(frame1, "7 chỗ", bus_img)
        hour = int(time.strftime("%H"))
        minute = int(time.strftime("%M"))
        current_time= hour + minute/60
        if 6.5 <= current_time <= 9 or 11 <= current_time <= 13 or 16.5 <= current_time <= 19:
            time_text = "Rush"
            color= 'red'
        elif current_time >= 21 or current_time <= 5:
            time_text = "Night"
            color= 'yellow'
        else:
            time_text = "Normal"
            color= 'green'

        frame2 = ctk.CTkFrame(manhinh_app, width=315, height=220, corner_radius=26, fg_color="#EEF4FF")
        frame2.place(x=18, y=415)
        label4_1 = ctk.CTkLabel(frame2, text="Số tiền ước tính", font=("Arial", 15, "bold"), text_color="#007AFF")
        label4_1.place(x=18, y=18)
        label4_2 = ctk.CTkLabel(frame2, text="-- VND", font=("Arial", 14, "bold"), text_color="#007AFF")
        label4_2.place(x=205, y=18)
        label5_2 = ctk.CTkLabel(frame2, text="Giờ cao điểm", font=("Arial", 14, "bold"), text_color="#FF6A00")
        label5_2.place(x=18, y=50)
        label6_1 = ctk.CTkLabel(frame2, text=time_text, font=("Arial", 13, "bold"), text_color=color)
        label6_1.place(x=220, y=50)
        label6 = ctk.CTkLabel(frame2, text="Khoảng cách", font=("Arial", 13), text_color="#111827")
        label6.place(x=18, y=88)
        label7 = ctk.CTkLabel(frame2, text="-- km", font=("Arial", 13, "bold"), text_color="#111827")
        label7.place(x=220, y=88)
        label8 = ctk.CTkLabel(frame2, text="Thời gian", font=("Arial", 13), text_color="#111827")
        label8.place(x=18, y=118)
        label9 = ctk.CTkLabel(frame2, text="-- phút", font=("Arial", 13, "bold"), text_color="#111827")
        label9.place(x=220, y=118)

        app_weather["text"], app_weather["value"] = get_random_weather()
        label10 = ctk.CTkLabel(frame2, text="Thời tiết", font=("Arial", 13), text_color="#111827")
        label10.place(x=18, y=148)
        label11 = ctk.CTkLabel(frame2, text=app_weather["text"], font=("Arial", 13, "bold"), text_color="#111827")
        label11.place(x=220, y=148)
        label12 = ctk.CTkLabel(frame2, text="Tổng cộng", font=("Arial", 16, "bold"), text_color="#111827")
        label12.place(x=18, y=180)
        label13 = ctk.CTkLabel(frame2, text="-- VND", font=("Arial", 15, "bold"), text_color="#111827")
        label13.place(x=205, y=180)
        datxe = ctk.CTkButton(manhinh_app, text="ĐẶT XE", width=150, height=38, corner_radius=24, fg_color="#FF9500", hover_color="#F59E0B", text_color="white", font=("Arial", 15, "bold"), command=lambda: threading.Thread(target=tinh_gia).start())
        datxe.place(x=100, y=640)

    manhinh_khoa.place_forget()
    manhinh_chinh = ctk.CTkFrame(man_hinh, width=350, height=680, corner_radius=40, fg_color="#7DB7E8", bg_color='transparent')
    manhinh_chinh.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)

    home_time = ctk.CTkLabel(manhinh_chinh, text=time.strftime("%H:%M"), font=("Arial", 18, "bold"), text_color="white")
    home_time.place(x=28, y=2)
    home_widgets["time"] = home_time
    home_status = ctk.CTkLabel(manhinh_chinh, text="▮▮▮  WiFi  🔋 35%", font=("Arial", 13, "bold"), text_color="white")
    home_status.place(x=205, y=2)

    widget_map = ctk.CTkFrame(manhinh_chinh, width=135, height=105, corner_radius=25, fg_color="#2f4f6f")
    widget_map.place(x=28, y=70)
    ctk.CTkLabel(widget_map, text="📍", font=("Segoe UI Emoji", 32), text_color="white").place(x=50, y=12)
    ctk.CTkLabel(widget_map, text="Bản đồ", font=("Arial", 15, "bold"), text_color="white").place(x=42, y=65)

    widget_calendar = ctk.CTkFrame(manhinh_chinh, width=135, height=105, corner_radius=25, fg_color="#1f1f1f")
    widget_calendar.place(x=185, y=70)
    calendar_month = f"THÁNG {int(time.strftime('%m'))}"
    calendar_day = time.strftime("%d")
    ctk.CTkLabel(widget_calendar, text=calendar_month, font=("Arial", 13, "bold"), text_color="#ff4d4d").place(x=18, y=15)
    ctk.CTkLabel(widget_calendar, text=calendar_day, font=("Arial", 42, "bold"), text_color="white").place(x=18, y=38)
    ctk.CTkLabel(widget_calendar, text="Lịch", font=("Arial", 15, "bold"), text_color="white").place(x=88, y=65)

    def fake_app(parent, x, y, icon, name, color="#ffffff", text_color="black"):
        app_btn = ctk.CTkButton(parent, text=icon, width=58, height=58, corner_radius=16, fg_color=color, hover_color="#e5e5e5", text_color=text_color, font=("Segoe UI Emoji", 25))
        app_btn.place(x=x, y=y)
        app_label = ctk.CTkLabel(parent, text=name, width=70, height=18, font=("Arial", 10, "bold"), text_color="white")
        app_label.place(x=x + 33, y=y + 64, anchor="center")

    def dock_app(parent, x, icon, color="#ffffff", text_color="black"):
        btn = ctk.CTkButton(parent, text=icon, width=58, height=58, corner_radius=16, fg_color=color, hover_color="#e5e5e5", text_color=text_color, font=("Segoe UI Emoji", 25))
        btn.place(x=x, y=12)

    fake_app(manhinh_chinh, 35, 210, "📞", "Phone", "#34C759", "white")
    fake_app(manhinh_chinh, 110, 210, "📅", "Lịch", "#ffffff", "black")
    fake_app(manhinh_chinh, 185, 210, "🖼", "Ảnh", "#ffffff", "black")
    fake_app(manhinh_chinh, 260, 210, "📷", "Camera", "#ffffff", "black")

    fake_app(manhinh_chinh, 35, 305, "✉", "Mail", "#2D8CFF", "white")
    fake_app(manhinh_chinh, 110, 305, "📝", "Ghi chú", "#ffffff", "black")
    fake_app(manhinh_chinh, 185, 305, "⏰", "Đồng hồ", "#ffffff", "black")
    fake_app(manhinh_chinh, 260, 305, "☁", "Thời tiết", "#2D8CFF", "white")

    crab_img = ctk.CTkImage(Image.open(r"C:\Users\ASUS\Downloads\crab.icon"),size=(45, 45))
    crab_box = ctk.CTkFrame(manhinh_chinh, width=58, height=58, corner_radius=16, fg_color="white", bg_color="transparent")
    crab_box.place(x=35, y=400)
    crab_icon = ctk.CTkLabel(crab_box, image=crab_img, text="")
    crab_icon.place(relx=0.5, rely=0.45, anchor="center")
    crab_label = ctk.CTkLabel(manhinh_chinh, text="CRAB", width=70, height=18, font=("Arial", 10, "bold"), text_color="white")
    crab_label.place(x=64, y=464, anchor="center")
    crab_box.bind("<Button-1>", lambda e: open_app())
    crab_icon.bind("<Button-1>", lambda e: open_app())
    crab_label.bind("<Button-1>", lambda e: open_app())

    fake_app(manhinh_chinh, 110, 400, "🎧", "Podcast", "#8E44AD", "white")
    fake_app(manhinh_chinh, 185, 400, "⚙", "Cài đặt", "#8E8E93", "white")
    fake_app(manhinh_chinh, 260, 400, "🗺", "Bản đồ", "#ffffff", "black")

    search_bar = ctk.CTkFrame(manhinh_chinh, width=130, height=36, corner_radius=20, fg_color="#A9CBE8")
    search_bar.place(x=110, y=510)
    ctk.CTkLabel(search_bar, text="⌕ Tìm kiếm", font=("Arial", 14, "bold"), text_color="white").place(relx=0.5, rely=0.5, anchor="center")

    dock = ctk.CTkFrame(manhinh_chinh, width=300, height=82, corner_radius=30, fg_color="#A9CBE8")
    dock.place(x=25, y=575)
    dock_app(dock, 15, "☎", "#34C759", "white")
    dock_app(dock, 87, "🌐", "#ffffff", "black")
    dock_app(dock, 159, "💬", "#34C759", "white")
    dock_app(dock, 231, "♫", "#FF2D55", "white")

window= ctk.CTk(fg_color="#ffffff")
window.geometry("400x740")
window.title('Smart Phone')

khung_đth= ctk.CTkFrame(window, width=380, height=720, corner_radius=50, fg_color="black", bg_color="transparent")
khung_đth.place(relx=0.5, rely=0.5, anchor="center")
man_hinh = ctk.CTkFrame(khung_đth, width=350, height=680, corner_radius=45, fg_color="#010101", bg_color="black",)
man_hinh.place(relx=0.5, rely=0.5, anchor="center")
manhinh_khoa = ctk.CTkFrame(man_hinh, width=330, height=660, corner_radius=35, fg_color="#1a1a1a", bg_color='transparent')
manhinh_khoa.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)

label_network = ctk.CTkLabel(manhinh_khoa, text="MobiFone", font=("Arial", 14, "bold"), text_color="white")
label_network.place(x=25, y=0)
label_status = ctk.CTkLabel(manhinh_khoa, text="▮▮▮  WiFi  🔋 35%", font=("Arial", 13, "bold"), text_color="white")
label_status.place(x=210, y=0)
label_lock = ctk.CTkLabel(manhinh_khoa, text="🔒", font=("Arial", 22), text_color="white")
label_lock.place(x=175, y=62, anchor="center")
label_ngay = ctk.CTkLabel(manhinh_khoa, text="Thứ Hai, ngày 01 tháng 01", font=("Arial", 16, "bold"), text_color="white")
label_ngay.place(x=175, y=95, anchor="center")
label_thoigian = ctk.CTkLabel(manhinh_khoa, font=("Arial", 72, "bold"), text_color="white")
label_thoigian.place(x=175, y=155, anchor="center")

label_pin = ctk.CTkLabel(manhinh_khoa, text="35%", font=("Arial", 18, "bold"), text_color="white", justify="left")
label_pin.place(x=7, y=212)
pin_bar_bg = ctk.CTkFrame(manhinh_khoa, width=130, height=10, corner_radius=10, fg_color="#b8c7d9")
pin_bar_bg.place(x=45, y=220)
pin_bar_fill = ctk.CTkFrame(manhinh_khoa, width=45, height=10, corner_radius=10, fg_color="white")
pin_bar_fill.place(x=45, y=220)
btn_spotify = ctk.CTkButton(manhinh_khoa, text="♫", width=10, height=45, corner_radius=35, fg_color="#1a1a1a", hover_color="#d9e6ff", text_color="white", font=("Arial", 38, "bold"))
btn_spotify.place(x=190, y=200)
btn_insta = ctk.CTkButton(manhinh_khoa, text="♪", width=10, height=45, corner_radius=35, fg_color="#1a1a1a", hover_color="#d9e6ff", text_color="white", font=("Arial", 38, "bold"))
btn_insta.place(x=275, y=200)

label1 = ctk.CTkLabel(manhinh_khoa, text="Chạm để mở khóa", text_color="white", font=("Arial", 15))
label1.place(x=175, y=620, anchor="center")
btn_flash = ctk.CTkButton(manhinh_khoa, text="🔦", width=45, height=45, corner_radius=55, fg_color="#1a1a1a", hover_color="#A7CBEA", text_color="white", font=("Arial", 24), anchor="center")
btn_flash.place(x=10, y=600)
btn_camera = ctk.CTkButton(manhinh_khoa, text="📷", width=45, height=45, corner_radius=55, fg_color="#1a1a1a", hover_color="#A7CBEA", text_color="white", font=("Arial", 24), anchor="top")
btn_camera.place(x=265, y=598)
home_bar = ctk.CTkFrame(manhinh_khoa, width=120, height=5, corner_radius=10, fg_color="white")
home_bar.place(x=115, y=667)
manhinh_khoa.bind("<Button-1>", unlock)
label_thoigian.bind("<Button-1>", unlock)
label1.bind("<Button-1>", unlock)
label_ngay.bind("<Button-1>", unlock)
label_lock.bind("<Button-1>", unlock)
threading.Thread(target=load_map).start()
init_drivers()
update_time()
window.mainloop()