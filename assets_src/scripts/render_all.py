"""
Full Automated 3D-to-2D Isometric Asset Pipeline Runner for Champions of Honor (v0.02).
Runs vector/Wacom texture synthesis, 2D-leaf-sprite trees & nature, redesigned 16-frame
structures, redesigned pickups, Frazetta/Vallejo Hero + T-pose/portrait, and Stage 01 preview.
"""
import os
import subprocess
import sys

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(SCRIPTS_DIR))


def run(cmd):
    print(">>>", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    py = sys.executable
    run([py, os.path.join(SCRIPTS_DIR, "build_textures.py")])
    for bscript in ["build_nature.py", "build_structures.py", "build_pickups.py", "build_hero.py"]:
        run(["blender", "--background", "--python", os.path.join(SCRIPTS_DIR, bscript)])
    run([py, os.path.join(REPO_ROOT, "coh.py"), "--render-previews"])
    print("ALL CHAMPIONS OF HONOR v0.02 ASSETS & PREVIEWS REBUILT!")


if __name__ == "__main__":
    main()
