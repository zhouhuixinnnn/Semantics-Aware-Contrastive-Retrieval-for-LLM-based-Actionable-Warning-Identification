import subprocess

commands = [
    # ["python", "-m", "experiments.pipeline", "--topk", "1"],
    ["python", "-m", "experiments.pipeline", "--method", "rag", "--topk", "2"],
    # ["python", "-m", "experiments.pipeline", "--method", "cl_rag"],
]

failed = []

for i, cmd in enumerate(commands, 1):
    print(f"\n==============================")
    print(f"Running ({i}/{len(commands)}): {' '.join(cmd)}")
    print(f"==============================\n")

    result = subprocess.run(cmd)

    if result.returncode != 0:
        print(f"\n❌ Failed: {' '.join(cmd)}")
        failed.append(" ".join(cmd))

print("\n==============================")
print("Execution finished")
print("==============================")

if failed:
    print("\n⚠️ Failed commands:")
    for f in failed:
        print(f"- {f}")
else:
    print("\n✅ All commands finished successfully!")