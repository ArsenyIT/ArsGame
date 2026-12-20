import json

import pygame
from input_handler import InputHandler
from utils import resource_path


class QuestState:
    def __init__(self, game):
        self.game = game
        self.font = pygame.font.Font(None, 48)
        self.challenge_font = pygame.font.Font(None, 28)
        self.story_font = pygame.font.Font(None, 24)
        self.rewards_font = pygame.font.Font(None, 32)
        self.quests = [
            "preface",
            "chapter_1"
        ]

    def on_enter(self):
        self.menu = self.game.resources.get_image("quest_menu")
        with open(resource_path("assets/data/quests/quests_save.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
            active = data.get("active")
            quest = list(active.keys())
            self.active_quest_id = int(quest[0])
        with open(resource_path("assets/data/quests/quests.json"), "r", encoding="utf-8") as f:
            quest_data = json.load(f)
            name = quest_data.get(self.quests[self.active_quest_id])
            self.quest_name = name.get("name")
            quest_stages = name.get("stages")
            self.quest_text = quest_stages[0].get("text")
            self.type_quest = quest_stages[0].get("type")
            self.quest_x = quest_stages[0].get("x")
            self.quest_y = quest_stages[0].get("y")
            quest_rewards = name.get("rewards")
            self.item_rewards = quest_rewards[0].get("item")
            self.amount_rewards = quest_rewards[0].get("amount")

    def on_exit(self):
        print("Выход из квестов")

    def update(self, dt, events):
        if InputHandler.is_key_pressed(events, pygame.K_j) or InputHandler.is_key_pressed(events, pygame.K_ESCAPE):
            self.game.change_state("world")

    def draw(self, screen):
        screen.blit(self.menu, (0, 0))

        name_text = self.font.render(f"{self.quest_name}", True, (255, 255, 255))
        screen.blit(name_text, (720, 25))

        text = self.story_font.render(f"{self.quest_text}", True, (255, 255, 255))
        screen.blit(text, (720, 180))

        if self.type_quest == "position":
            challenge = self.challenge_font.render(f"Придите на координаты: {self.quest_x}, {self.quest_y}", True, (255, 255, 255))
            screen.blit(challenge, (720, 140))

        reward_text = self.rewards_font.render("Награда:", True, (255, 255, 255))
        screen.blit(reward_text, (720, 680))

        rewards = self.rewards_font.render(f"{self.item_rewards} x {self.amount_rewards}", True, (255, 255, 255))
        screen.blit(rewards, (750, 720))