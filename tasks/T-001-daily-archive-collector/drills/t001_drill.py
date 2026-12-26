import json
import os

def save_checkpoint(day, path):
    with open(f"{os.path.dirname(path)}/tmp_checkpoint.json", "w") as f:
        data = {"last_day": day}
        f.write(data)
        os.replace(f"{path}/tmp_checkpoint.json", "checkpoint.json")

def load_checkpoint(path):
    with open(path, "r") as f:
        data = json.load(f)
        return data.get("last_days")