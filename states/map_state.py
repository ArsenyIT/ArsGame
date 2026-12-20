import pygame
from input_handler import InputHandler
import json

from utils import resource_path


class MapState:
    def __init__(self, game):
        self.game = game
        self.type_map = "World_1"
        self.id_map = 0

    def on_enter(self):
        self.type_map = self.game.type_map
        with open(resource_path("assets/data/id_map.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
            self.id_map = data
        if self.type_map == "World_1":
            self.map = self.game.resources.get_image(f"map_{self.id_map+1}")
        elif self.type_map == "House":
            self.map = self.game.resources.get_image("gg_house_map_1")

        self.hero_pin = self.game.resources.get_image("pin")

    def on_exit(self):
        print("Выход из карт")

    def update(self, dt, events):
        if InputHandler.is_key_pressed(events, pygame.K_m) or InputHandler.is_key_pressed(events, pygame.K_ESCAPE):
            self.game.change_state("world")

    def draw(self, screen):
        screen.blit(self.map, (0,0))
        if self.type_map == "World_1":
            screen.blit(self.hero_pin, self.game.map_pos)