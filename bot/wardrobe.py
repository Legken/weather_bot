import json
import os

from color_utils import detect_color_profile


class Wardrobe:
    def __init__(self, file_path="wardrobe.json"):
        self.file_path = file_path
        self.users = {}
        self.legacy_items = []
        self.load()

    def ensure_user(self, user_id):
        user_id = str(user_id)
        if user_id not in self.users:
            self.users[user_id] = {
                "id": int(user_id),
                "items": self.legacy_items if self.legacy_items else [],
                "weather_location": None,
            }
            self._normalize_user(self.users[user_id])
            if self.legacy_items:
                self.legacy_items = []
                self.save()
        return self.users[user_id]

    def _normalize_user(self, user):
        changed = False

        if "weather_location" not in user:
            user["weather_location"] = None
            changed = True

        items = user.get("items", [])
        max_id = 0

        for item in items:
            item_id = item.get("id")
            if isinstance(item_id, int) and item_id > max_id:
                max_id = item_id

        for item in items:
            if not isinstance(item.get("id"), int):
                max_id += 1
                item["id"] = max_id
                changed = True

            if "photo_file_id" not in item:
                item["photo_file_id"] = None
                changed = True

            profile = detect_color_profile(item.get("color"))
            if item.get("color_family") != profile["family"]:
                item["color_family"] = profile["family"]
                changed = True
            if item.get("color_hue") != profile["hue"]:
                item["color_hue"] = profile["hue"]
                changed = True

        return changed

    def _next_item_id(self, user):
        item_ids = [item.get("id", 0) for item in user["items"] if isinstance(item.get("id"), int)]
        return max(item_ids, default=0) + 1

    def add_item(self, user_id, name, color, type_, min_temp, max_temp, waterproof, photo_file_id=None):
        user = self.ensure_user(user_id)
        color_profile = detect_color_profile(color)
        item = {
            "id": self._next_item_id(user),
            "name": name,
            "color": color,
            "color_family": color_profile["family"],
            "color_hue": color_profile["hue"],
            "type": type_.strip().title(),
            "min_temp": min_temp,
            "max_temp": max_temp,
            "waterproof": waterproof,
            "photo_file_id": photo_file_id,
        }
        user["items"].append(item)
        self.save()
        return item

    def get_item(self, user_id, item_id):
        user = self.ensure_user(user_id)
        for item in user["items"]:
            if item.get("id") == item_id:
                return item
        return None

    def remove_item(self, user_id, item_id):
        user = self.ensure_user(user_id)
        for i, item in enumerate(user["items"]):
            if item.get("id") == item_id:
                removed = user["items"].pop(i)
                self.save()
                return removed
        return None

    def edit_item(self, user_id, item_id, **kwargs):
        user = self.ensure_user(user_id)
        for item in user["items"]:
            if item.get("id") == item_id:
                item.update(kwargs)
                self.save()
                return item
        return None

    def list_items(self, user_id):
        user = self.ensure_user(user_id)
        return user["items"]

    def set_weather_location(self, user_id, location):
        user = self.ensure_user(user_id)
        user["weather_location"] = location
        self.save()
        return location

    def get_weather_location(self, user_id):
        user = self.ensure_user(user_id)
        return user.get("weather_location")

    def save(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self.users, f, ensure_ascii=False, indent=4)

    def load(self):
        if not os.path.exists(self.file_path):
            self.users = {}
            return

        with open(self.file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            self.users = {}
            self.legacy_items = data
            return

        if not isinstance(data, dict):
            self.users = {}
            return

        self.users = {}
        self.legacy_items = []
        changed = False

        for user_id, user_data in data.items():
            if not isinstance(user_data, dict):
                continue

            normalized_user_id = str(user_id)
            normalized_user = {
                "id": user_data.get("id", int(normalized_user_id)),
                "items": user_data.get("items", []),
                "weather_location": user_data.get("weather_location"),
            }
            if self._normalize_user(normalized_user):
                changed = True
            self.users[normalized_user_id] = normalized_user

        if changed:
            self.save()
