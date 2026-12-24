import torch
import json

with open("configs/config.json") as f:
    config = json.load(f)

BEST_MODEL_PATH = config["training"]["best_model"]

checkpoint = torch.load(BEST_MODEL_PATH, map_location="cpu")

saved_epoch = checkpoint["epoch"]
metrics = checkpoint["metrics"]

print(f"Best model saved at epoch index: {saved_epoch}")
print(f"Best model corresponds to training epoch: {saved_epoch + 1}")
print("Metrics:")
for k, v in metrics.items():
    print(f"  {k}: {v}")