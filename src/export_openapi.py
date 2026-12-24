import json
import re
from src.main import kanban_app

schema = kanban_app.openapi()

# 1. Фильтруем paths
filtered_paths = {
    path: value
    for path, value in schema.get("paths", {}).items()
    # if "task_board_user" in path.lower()
}
schema["paths"] = filtered_paths

# 2. Рекурсивно собираем все $ref из отфильтрованных путей
def collect_refs(obj, refs):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "$ref" and isinstance(value, str):
                m = re.match(r"^#/components/(\w+)/(.+)$", value)
                if m:
                    refs.add((m.group(1), m.group(2)))
            else:
                collect_refs(value, refs)
    elif isinstance(obj, list):
        for item in obj:
            collect_refs(item, refs)

refs = set()
collect_refs(filtered_paths, refs)

# 3. Транзитивно добираем схемы, на которые ссылаются уже найденные
components = schema.get("components", {})
changed = True
while changed:
    changed = False
    for section, name in list(refs):
        target = components.get(section, {}).get(name)
        if target is None:
            continue
        before = len(refs)
        collect_refs(target, refs)
        if len(refs) > before:
            changed = True

# 4. Оставляем только нужные схемы
new_components = {}
for section, name in refs:
    new_components.setdefault(section, {})[name] = components[section][name]

# Сохраняем securitySchemes и прочие не-schema секции components
for key, value in components.items():
    if key != "schemas" and key not in new_components:
        new_components[key] = value

schema["components"] = new_components

# 5. Пишем файл
with open("kanban_.json", "w", encoding="utf-8") as f:
    json.dump(schema, f, ensure_ascii=False, indent=2)

print(f"✅ Путей: {len(filtered_paths)}")
print(f"✅ Схем: {sum(len(v) for v in new_components.values())}")
for section, items in new_components.items():
    print(f"   {section}: {sorted(items)}")