import json
import os

class Wardrobe:
    def __init__(self, file_path="wardrobe.json"):
        self.file_path = file_path
        self.items = []
        self.load()  # загружаем данные при старте

    def add_item(self, name, color, type_, material, min_temp, max_temp, waterproof):
        item = {
            'name': name,
            'color': color,
            'type': type_.strip().title(),
            'material': material,
            'min_temp': min_temp,
            'max_temp': max_temp,
            'waterproof': waterproof
        }
        self.items.append(item)
        self.save()  # сохраняем после изменения
        return item

    def remove_item(self, name):
        for i, item in enumerate(self.items):
            if item['name'].lower() == name.lower():  # игнорируем регистр
                removed = self.items.pop(i)
                self.save()
                return removed
        return None

    def edit_item(self, name, **kwargs):
        for item in self.items:
            if item["name"].lower() == name.lower():
                item.update(kwargs)
                self.save()
                return item
        return None

    def list_items(self):
        return self.items

    def save(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self.items, f, ensure_ascii=False, indent=4)

    def load(self):
        if os.path.exists(self.file_path):
            with open(self.file_path, "r", encoding="utf-8") as f:
                self.items = json.load(f)
        else:
            self.items = []
