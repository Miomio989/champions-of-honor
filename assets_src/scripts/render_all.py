#!/usr/bin/env python3
"""
Master 3D Asset & Sprite Pipeline Runner for Champions of Honor.
Run from repo root: python3 assets_src/scripts/render_all.py
Requires: Python 3 + Pillow/NumPy and Blender 3.4+ in PATH.
"""
import os
import subprocess
import sys

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))

def run(cmd):
    print("==>", " ".join(cmd))
    subprocess.run(cmd, check=True)

def main():
    run([sys.executable, os.path.join(SCRIPTS_DIR, "build_textures.py")])
    for script in ["build_hero.py", "build_structures.py", "build_pickups.py", "build_nature.py"]:
        run(["blender", "--background", "--python", os.path.join(SCRIPTS_DIR, script)])
    print("All 3D models and pre-rendered isometric sprites rebuilt successfully!")

if __name__ == "__main__":
    main()
