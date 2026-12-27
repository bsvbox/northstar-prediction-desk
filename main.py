"""Sandbox entrypoint for Northstar Prediction Desk.

The race itself runs live on predicted.gg from bot.py. In the make.fun
sandbox this program only has to hand over the signed bind receipt, so it
copies PREDICTED.json from the repository root to the output directory,
byte for byte, and fails loudly if the receipt is missing.
"""

import os
import shutil
import sys


def main():
    source_dir = os.environ.get("MAKEFUN_BOT_DIR", "/bot")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    receipt = os.path.join(source_dir, "PREDICTED.json")
    if not os.path.isfile(receipt):
        print(f"bind receipt not found at {receipt}", file=sys.stderr)
        return 1
    os.makedirs(output_dir, exist_ok=True)
    shutil.copyfile(receipt, os.path.join(output_dir, "PREDICTED.json"))
    print("PREDICTED.json copied to output")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
