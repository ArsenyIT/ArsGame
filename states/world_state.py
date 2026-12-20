import pygame
import json
from camera import Camera
from input_handler import InputHandler
from inventory import ITEM_DATA
from utils import resource_path
import time
import random

MAP_FILES = {
    "World_1": ["assets/maps/map.json", "assets/maps/map_2.json"],
    "House": ["assets/maps/gg_house.json"],
}
DEFAULT_SPAWNS = {
    "World_1": (7000, 7500),
    "House": (228, 1400),
}

class WorldState:
    def __init__(self, game):
        self.game = game
        self.inventory = game.player.inventory
        self.position_modified = False
        self.items = []
        self.items_state = {}
        self.near_chest_data = None
        self.chest_loot = {}
        self.get_items = []
        self.gets = False
        self.map_name = "World_1"
        self.game.type_map = self.map_name
        self.id_map = 0
        self.near_item_data = None
        self.hint_font = pygame.font.Font(None, 24)
        self.font = pygame.font.Font(None, 16)
        self.tile_size = 50
        self.direction = "right"
        self.idle_frames = {
            "back": ["gg_back_1", "gg_back_2"],
            "straight": ["gg_straight_1", "gg_straight_2"],
            "left": ["gg_left_1", "gg_left_2"],
            "right": ["gg_right_1", "gg_right_2"]
        }
        self.walk_frames = {
            "back": ["gg_goes_back_1", "gg_goes_back_2", "gg_goes_back_3", "gg_goes_back_4"],
            "straight": ["gg_goes_straight_1", "gg_goes_straight_2", "gg_goes_straight_3", "gg_goes_straight_4"],
            "left": ["gg_goes_left_1", "gg_goes_left_2", "gg_goes_left_3", "gg_goes_left_4"],
            "right": ["gg_goes_right_1", "gg_goes_right_2", "gg_goes_right_3", "gg_goes_right_4"]
        }
        self.idle_frames_index = 0
        self.walk_frames_index = 0
        self.idle_timer = 0.0
        self.walk_timer = 0.0
        self.save_timer = 0.0
        self.gets_timer = 0.0
        self.idle_interval = 0.55
        self.walk_interval = 0.25
        self.save_interval = 5
        self.gets_interval = 15
        self.is_moving = False
        self.next_spawn = None  # Спавн после перехода
        self.doors = []
        self.near_door_data = None

    def on_enter(self):
        # Загрузить карту, спрайты, инициализировать положение игрока
        if self.next_spawn:
            self.hero_x, self.hero_y = self.next_spawn
            self.next_spawn = None
        else:
            with open(resource_path("assets/data/position.json"), "r", encoding="utf-8") as f:
                positions = json.load(f)
                type = list(positions.keys())
                self.map_name = type[0]
                self.game.type_map = self.map_name
                map_position = positions.get(self.map_name)
                if len(map_position) > 0:
                    self.hero_x, self.hero_y = map_position[0], map_position[1]
        self.hero_width = int(self.game.WIDTH * 0.0329) #45
        self.hero_height = int(self.game.HEIGHT * 0.12) #90
        self.hero_rect = pygame.Rect(self.hero_x, self.hero_y, self.hero_width, self.hero_height)
        self.game.hero_pos = (self.hero_x // 50 + self.hero_width // 2 + 120, self.hero_y // 50 + self.hero_height // 2 + 450)
        with open(resource_path("assets/data/items_state.json"), "r", encoding="utf-8") as f:
            all_state = json.load(f)
        self.items_state = all_state.get(self.map_name, {})
        with open(resource_path("assets/data/chest_loot.json"), "r", encoding="utf-8") as f:
            self.chest_loot = json.load(f)
        with open(resource_path("assets/data/id_map.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
            self.id_map = data
            self.offset(self.id_map)
        maps = MAP_FILES[self.map_name]
        if self.map_name == "World_1":
            map_file = maps[self.id_map]
            with open(resource_path(map_file), "r", encoding="utf-8") as f:
                map_json = json.load(f)
        else:
            map_file = maps[0]
            with open(resource_path(map_file), "r", encoding="utf-8") as f:
                map_json = json.load(f)
        map_width = map_json["width"] * self.tile_size
        map_height = map_json["height"] * self.tile_size
        self.ground_data = None
        self.collision_data = None
        self.collision_rects = []
        self.overlay_rects = []
        self.items = []
        self.chests = []
        for layer in map_json["layers"]:
            if layer["type"] == "tilelayer":
                if layer["name"] == "Ground":
                    width = map_json["width"]
                    height = map_json["height"]
                    data_2d = [layer["data"][i * width: (i + 1) * width] for i in range(height)]
                    self.ground_data = data_2d
                if layer["name"] == "Collision_tiles":
                    width = map_json["width"]
                    height = map_json["height"]
                    data_2d = [layer["data"][i * width: (i + 1) * width] for i in range(height)]
                    self.collision_data = data_2d
            elif layer["type"] == "objectgroup" and layer["name"] == "Collision_objects":
                for obj in layer["objects"]:
                    obj_name = obj.get("name")  # Имя объекта
                    rect = pygame.Rect(obj["x"], obj["y"], obj["width"], obj["height"])
                    self.collision_rects.append((rect, obj_name))
            elif layer["type"] == "objectgroup" and layer["name"] == "Overlay":
                for obj in layer["objects"]:
                    rect = pygame.Rect(obj["x"], obj["y"], obj["width"], obj["height"])
                    self.overlay_rects.append((rect, obj["name"], int(obj["id"])))
            elif layer["type"] == "objectgroup" and layer["name"] == "Items":
                for obj in layer["objects"]:
                    props = {p["name"]: p["value"] for p in obj.get("properties", [])}
                    rect = pygame.Rect(obj["x"], obj["y"], obj["width"], obj["height"])

                    # Зона сбора: расширяем rect предмета на pickup_padding пикселей с каждой стороны.
                    pickup_padding = props.get("pickup_padding", 25)
                    pickup_zone = rect.inflate(pickup_padding * 2, pickup_padding * 2)

                    self.items.append({
                        "id": str(obj["id"]),
                        "name": obj["name"],
                        "rect": rect,
                        "pickup_zone": pickup_zone,
                        "amount": props.get("amount", 1),
                        "respawn": props.get("respawn", 0),
                    })

            elif layer["type"] == "objectgroup" and layer["name"] == "Chests":
                for obj in layer["objects"]:
                    props = {p["name"]: p["value"] for p in obj.get("properties", [])}
                    rect = pygame.Rect(obj["x"], obj["y"], obj["width"], obj["height"])

                    # Зона сбора: расширяем rect предмета на pickup_padding пикселей с каждой стороны.
                    pickup_padding = props.get("pickup_padding", 25)
                    pickup_zone = rect.inflate(pickup_padding * 2, pickup_padding * 2)

                    self.chests.append({
                        "id": str(obj["id"]),
                        "name": obj["name"],
                        "rect": rect,
                        "pickup_zone": pickup_zone,
                        "amount": props.get("amount", 1),
                        "respawn": props.get("respawn", 0),
                    })

            elif layer["type"] == "objectgroup" and layer["name"] == "Doors":
                for obj in layer["objects"]:
                    rect = pygame.Rect(obj["x"], obj["y"], obj["width"], obj["height"])
                    pickup_zone = rect.inflate(20, 130)
                    self.doors.append({
                        "id": str(obj["id"]),
                        "name": obj["name"],
                        "rect": rect,
                        "pickup_zone": pickup_zone,
                    })

        self.camera = Camera(map_width, map_height, self.tile_size, self.game.WIDTH, self.game.HEIGHT)

        self.tile_textures_world = {
            1: self.game.resources.get_image("grass_1"),
            2: self.game.resources.get_image("grass_2"),
            3: self.game.resources.get_image("void_1"),
            4: self.game.resources.get_image("void_2"),
            5: self.game.resources.get_image("water_1_level"),
            6: self.game.resources.get_image("water_2_level"),
            7: self.game.resources.get_image("water_3_level"),
            8: self.game.resources.get_image("water_4_level"),
            9: self.game.resources.get_image("white"),
            10: self.game.resources.get_image("border_middle"),
            11: self.game.resources.get_image("border_1"),
            12: self.game.resources.get_image("border_2"),
            13: self.game.resources.get_image("border_3"),
            14: self.game.resources.get_image("border_4"),
            15: self.game.resources.get_image("border_angel_1"),
            16: self.game.resources.get_image("border_angel_2"),
            17: self.game.resources.get_image("border_angel_3"),
            18: self.game.resources.get_image("border_angel_4"),
            19: self.game.resources.get_image("border_square_1"),
            20: self.game.resources.get_image("border_square_2"),
            21: self.game.resources.get_image("border_square_3"),
            22: self.game.resources.get_image("border_square_4"),
            23: self.game.resources.get_image("path"),
            24: self.game.resources.get_image("forest_grass"),
            25: self.game.resources.get_image("path_with_grass_1"),
            26: self.game.resources.get_image("path_with_grass_2"),
            27: self.game.resources.get_image("path_with_grass_3"),
            28: self.game.resources.get_image("path_with_grass_4"),
            29: self.game.resources.get_image("path_with_grass_angle_1"),
            30: self.game.resources.get_image("path_with_grass_angle_2"),
            31: self.game.resources.get_image("path_with_grass_angle_3"),
            32: self.game.resources.get_image("path_with_grass_angle_4"),
            33: self.game.resources.get_image("path_with_grass_rim_1"),
            34: self.game.resources.get_image("path_with_grass_rim_2"),
            35: self.game.resources.get_image("path_with_grass_rim_3"),
            36: self.game.resources.get_image("path_with_grass_rim_4"),
            37: self.game.resources.get_image("path_with_forest_grass_1"),
            38: self.game.resources.get_image("path_with_forest_grass_2"),
            39: self.game.resources.get_image("path_with_forest_grass_3"),
            40: self.game.resources.get_image("path_with_forest_grass_4"),
            41: self.game.resources.get_image("path_with_forest_grass_angle_1"),
            42: self.game.resources.get_image("path_with_forest_grass_angle_2"),
            43: self.game.resources.get_image("path_with_forest_grass_angle_3"),
            44: self.game.resources.get_image("path_with_forest_grass_angle_4"),
            45: self.game.resources.get_image("path_with_forest_grass_rim_1"),
            46: self.game.resources.get_image("path_with_forest_grass_rim_2"),
            47: self.game.resources.get_image("path_with_forest_grass_rim_3"),
            48: self.game.resources.get_image("path_with_forest_grass_rim_4"),
            49: self.game.resources.get_image("grass_with_flowers")
        }

        self.tile_textures_house = {
            1: self.game.resources.get_image("boards_in_the_corridor"),
            2: self.game.resources.get_image("boards_in_the_room"),
            3: self.game.resources.get_image("carpet"),
            4: self.game.resources.get_image("floor_carpet"),
            5: self.game.resources.get_image("void_3"),
            6: self.game.resources.get_image("wall_1"),
            7: self.game.resources.get_image("wall_2"),
            8: self.game.resources.get_image("wall_3"),
            9: self.game.resources.get_image("wall_4"),
            10: self.game.resources.get_image("wall_angle_1"),
            11: self.game.resources.get_image("wall_angle_2"),
            12: self.game.resources.get_image("wall_angle_3"),
            13: self.game.resources.get_image("wall_angle_4"),
        }

        if self.map_name == "House":
            self.tile_textures = self.tile_textures_house
        else:
            self.tile_textures = self.tile_textures_world

        self.squad = self.game.resources.get_image("squad_list")
        self.menu_received_items = self.game.resources.get_image("menu_received_items")

        self.world_open = self.game.resources.get_image("world_button_open")
        self.world_collect = self.game.resources.get_image("world_button_collect")
        self.world_log_in = self.game.resources.get_image("world_button_log_in")

        self.overlay_rects.sort(key=lambda x: x[2])

    def on_exit(self):
        self.game.position_modified = self.position_modified
        self.game.save_all()

    def offset(self, id):
        with open(resource_path("assets/data/offsets.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
            map = data.get(self.map_name)
            offset = map[f"{id}"].get("offset")
            done = map[f"{id}"].get("done")
            if done == "False":
                self.hero_rect.x, self.hero_rect.y = self.hero_rect.x + offset[0], self.hero_rect.y + offset[1]
                self.game.hero_pos = (self.hero_rect.x + offset[0], self.hero_rect.y + offset[1])
                self.game.position_modified = True
                data["World_1"][f"{id}"]["done"] = "True"
            with open(resource_path("assets/data/offsets.json"), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

    def try_enter_door(self, door):
        name = door["name"]
        if self.map_name == "World_1" and name == "gg_door":
            self.map_name = "House"
            self.game.type_map = self.map_name
            self.next_spawn = (228, 1400)
            self.game.change_state("world")
        elif self.map_name == "House" and name == "gg_door_inside_1":
            self.map_name = "World_1"
            self.game.type_map = self.map_name
            self.next_spawn = (7338, 7100)
            self.game.change_state("world")

    def roll_chest_loot(self, chest_type):
        result = []
        table = self.chest_loot.get(chest_type, [])
        for entry in table:
            if random.random() * 100 < entry["chance"]:
                amount = random.randint(entry["min"], entry["max"])
                result.append((entry["item"], amount))
        return result

    def check_tile_collision(self, rect):
        if self.collision_data is None:
            return False

        left = rect.left // self.tile_size
        right = (rect.right - 1) // self.tile_size
        top = rect.top // self.tile_size
        bottom = (rect.bottom - 1) // self.tile_size
        width = len(self.collision_data[0])
        height = len(self.collision_data)
        for row in range(top, bottom + 1):
            for col in range(left, right + 1):
                if row < 0 or row >= height:
                    return True
                if col < 0 or col >= width:
                    return True
                if self.collision_data[row][col] != 0:
                    return True
        return False

    def save_items_state(self):
        path = resource_path("assets/data/items_state.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                all_state = json.load(f)
        except FileNotFoundError:
            all_state = {}
        all_state[self.map_name] = self.items_state
        with open(path, "w", encoding="utf-8") as f:
            json.dump(all_state, f, ensure_ascii=False, indent=2)

    def is_item_available(self, item):
        state = self.items_state.get(item["id"], {})
        if not state.get("collected"):
            return True
        respawn_at = state.get("respawn_at", 0)
        if respawn_at == 0:
            return False  # Собран навсегда
        return time.time() >= respawn_at  # Возродился?

    def update(self, dt, events):
        # Обработать ввод для перемещения, открытия меню, начала диалога и т.д.
        if InputHandler.is_key_pressed(events, pygame.K_b):
            self.game.type_map = self.map_name
            self.game.change_state("inventory")
        if InputHandler.is_key_pressed(events, pygame.K_c):
            self.game.type_map = self.map_name
            self.game.change_state("character")
        if InputHandler.is_key_pressed(events, pygame.K_m):
            self.game.type_map = self.map_name
            self.game.change_state("map")
        if InputHandler.is_key_pressed(events, pygame.K_j):
            self.game.type_map = self.map_name
            self.game.change_state("quest_log")
        if InputHandler.is_key_pressed(events, pygame.K_g):
            self.game.type_map = self.map_name
            self.game.change_state("tutorials")
        if InputHandler.is_key_pressed(events, pygame.K_t):
            self.game.type_map = self.map_name
            self.game.change_state("party")
        if InputHandler.is_key_pressed(events, pygame.K_f):
            if self.near_door_data is not None:
                self.try_enter_door(self.near_door_data)
            elif self.near_chest_data is not None:
                chest = self.near_chest_data
                loot = self.roll_chest_loot(chest["name"])
                for item_name, amount in loot:
                    #print(f"PASSING: item_name={item_name!r} ({type(item_name).__name__}), amount={amount!r} ({type(amount).__name__})")
                    self.inventory.add_item(item_name, amount)
                    self.get_items.append((item_name, amount))
                    self.gets = True
                state = self.items_state.setdefault(chest["id"], {})
                state["collected"] = True
                state["respawn_at"] = 0
                self.save_items_state()
                self.near_chest_data = None
            elif self.near_item_data is not None:
                item = self.near_item_data
                self.game.player.inventory.add_item(item["name"], item["amount"])
                now = time.time()
                state = self.items_state.setdefault(item["id"], {})
                state["collected"] = True
                state["respawn_at"] = (now + item["respawn"]) if item["respawn"] > 0 else 0
                self.save_items_state()  # Отдельный метод — сохранить items_state.json
                self.near_item_data = None
            else:
                self.game.type_map = self.map_name
                self.game.change_state("dialog")

        if InputHandler.is_key_pressed(events, pygame.K_F1):
            self.game.change_state("events")
        if InputHandler.is_key_pressed(events, pygame.K_F2):
            self.game.change_state("battlepass")
        if InputHandler.is_key_pressed(events, pygame.K_F3):
            self.game.change_state("gacha")
        if InputHandler.is_key_pressed(events, pygame.K_F4):
            self.game.change_state("passport")

        keys = pygame.key.get_pressed()
        self.is_moving = False
        self.position_modified = False
        dx = 0
        dy = 0
        move_speed = 5
        if InputHandler.is_key_held(keys, pygame.K_w):
            dy -= move_speed
            self.direction = "back"
            self.is_moving = True
        if InputHandler.is_key_held(keys, pygame.K_s):
            dy += move_speed
            self.direction = "straight"
            self.is_moving = True
        if InputHandler.is_key_held(keys, pygame.K_a):
            dx -= move_speed
            self.direction = "left"
            self.is_moving = True
        if InputHandler.is_key_held(keys, pygame.K_d):
            dx += move_speed
            self.direction = "right"
            self.is_moving = True

        new_rect_x = self.hero_rect.move(dx, 0)
        if not self.check_tile_collision(new_rect_x) and not any(new_rect_x.colliderect(r) for r, _ in self.collision_rects):
            self.hero_rect.x = new_rect_x.x
            self.position_modified = True
        new_rect_y = self.hero_rect.move(0, dy)
        if not self.check_tile_collision(new_rect_y) and not any(new_rect_y.colliderect(r) for r, _ in self.collision_rects):
            self.hero_rect.y = new_rect_y.y
            self.position_modified = True

        self.game.map_pos = (self.hero_rect.x // 50 + self.hero_width // 2 + 120, self.hero_rect.y // 50 + self.hero_height // 2 + 445)
        self.game.hero_pos = (self.hero_rect.x, self.hero_rect.y)

        self.camera.update(self.hero_rect)

        if not self.is_moving:
            self.idle_timer += dt
            if self.idle_timer >= self.idle_interval:
                self.idle_frames_index = (self.idle_frames_index + 1) % len(self.idle_frames[self.direction])
                self.idle_timer = 0.0
        else:
            self.idle_frames_index = 0
            self.idle_timer = 0.0

        if self.is_moving:
            self.walk_timer += dt
            if self.walk_timer >= self.walk_interval:
                self.walk_frames_index = (self.walk_frames_index + 1) % len(self.walk_frames[self.direction])
                self.walk_timer = 0.0
        else:
            self.walk_frames_index = 0
            self.walk_timer = 0.0

        self.save_timer += dt
        if self.save_timer >= self.save_interval:
            self.game.position_modified = True
            self.game.type_map = self.map_name
            self.save_timer = 0.0

        if self.gets:
            self.gets_timer += dt
            if self.gets_timer >= self.gets_interval:
                self.gets = False
                self.gets_timer = 0.0

        self.near_item_data = None
        for item in self.items:
            if self.hero_rect.colliderect(item["pickup_zone"]) and self.is_item_available(item):
                self.near_item_data = item
                break

        self.near_chest_data = None
        for chest in self.chests:
            if self.hero_rect.colliderect(chest["pickup_zone"]) and self.is_item_available(chest):
                self.near_chest_data = chest
                break

        self.near_door_data = None
        for door in self.doors:
            if self.hero_rect.colliderect(door["pickup_zone"]):
                self.near_door_data = door
                break

    def draw(self, screen):
        self.camera.draw_map(screen, self.ground_data, self.tile_textures)

        for rect, tex_name in self.collision_rects:
            img = self.game.resources.get_image(tex_name)
            if img:
                screen_rect = self.camera.apply(rect)
                screen.blit(img, screen_rect)
            else:
                print(f"Текстура для {tex_name} не найдена")

        for door in self.doors:
            img = self.game.resources.get_image(door["name"])
            if img:
                screen.blit(img, self.camera.apply(door["rect"]))

        for item in self.items:
            if not self.is_item_available(item):
                continue
            img = self.game.resources.get_image(item["name"])
            if img:
                screen.blit(img, self.camera.apply(item["rect"]))

        for chest in self.chests:
            if not self.is_item_available(chest):
                continue
            img = self.game.resources.get_image(chest["name"])
            if img:
                screen.blit(img, self.camera.apply(chest["rect"]))

        hero_screen_rect = self.camera.apply(self.hero_rect)
        if self.is_moving == False:
            frames = self.idle_frames[self.direction]
            key = frames[self.idle_frames_index]
        elif self.is_moving == True:
            frames = self.walk_frames[self.direction]
            key = frames[self.walk_frames_index]
        player_sprite = self.game.resources.get_image(key)
        if player_sprite:
            screen.blit(player_sprite, hero_screen_rect)

        for rect, tex_name, obj_id in self.overlay_rects:
            img = self.game.resources.get_image(tex_name)
            if img:
                screen.blit(img, self.camera.apply(rect))

        #squad_width = self.game.WIDTH * 0.18
        #squad_height = self.game.HEIGHT * 0.45
        #squad_y = self.game.HEIGHT * 0.1
        #squad_x = self.game.WIDTH - squad_width - self.game.WIDTH * 0.02
        #ramka = pygame.Rect(squad_x, squad_y, squad_width, squad_height)
        #screen.blit(self.squad, ramka)

        if self.near_door_data is not None:
            door_screen_rect = self.camera.apply(self.near_door_data["rect"])
            hint_x = door_screen_rect.x - self.game.WIDTH * 0.0014 #2
            hint_y = door_screen_rect.y - self.game.HEIGHT * 0.039 #30
            screen.blit(self.world_log_in, (hint_x, hint_y))
        elif self.near_chest_data is not None:
            chest_screen_rect = self.camera.apply(self.near_chest_data["rect"])
            hint_x = chest_screen_rect.x - self.game.WIDTH * 0.0146 #20
            hint_y = chest_screen_rect.y - self.game.HEIGHT * 0.039 #30
            screen.blit(self.world_open, (hint_x, hint_y))
        elif self.near_item_data is not None:
            item_screen_rect = self.camera.apply(self.near_item_data["rect"])
            hint_x = item_screen_rect.x - self.game.WIDTH * 0.0183 #25
            hint_y = item_screen_rect.y - self.game.HEIGHT * 0.039 #30
            screen.blit(self.world_collect, (hint_x, hint_y))

        if self.gets:
            screen.blit(self.menu_received_items, (10, 380))
            items = []
            y_txt = 400
            for id, amount in self.get_items:
                item = ITEM_DATA.get(id, [])
                name_item = item.get("name")
                items.append(name_item)
                loots = self.font.render(f"{items[-1]} + {amount}", True, (150, 150, 150))
                screen.blit(loots, (30, y_txt))
                y_txt += 20