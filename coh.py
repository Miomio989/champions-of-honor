#!/usr/bin/env python3
"""
Champions of Honor — Portable Double-Click Launcher (Python 3.10+ & PyGame).
All resources and saves live strictly inside this directory's subfolders.
"""
import os
import sys

# Ensure portable imports work regardless of working directory when double-clicked on Windows
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)


def main():
    try:
        import pygame  # noqa: F401
    except ImportError:
        msg = (
            "Champions of Honor requires PyGame.\n"
            "Please install it with:  pip install pygame\n"
            "Then double-click coh.py again."
        )
        print(msg, file=sys.stderr)
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror("Champions of Honor — Missing Dependency", msg)
        except Exception:
            pass
        sys.exit(1)

    from game.constants import RES_720P, RES_480P
    from game.engine import ChampionsEngine

    start_res = RES_480P if "--480p" in sys.argv else RES_720P
    stage = "desert" if ("--stage" in sys.argv and "desert" in sys.argv) else "valenhold"
    engine = ChampionsEngine(start_res=start_res, stage=stage)

    # Optional headless verification & visuals-preview generator hook
    if "--render-previews" in sys.argv:
        out_stage = os.path.join(ROOT_DIR, "visuals-preview", "stage_valenhold_meadow.png")
        os.makedirs(os.path.dirname(out_stage), exist_ok=True)
        engine.set_stage("desert")
        out_desert = os.path.join(ROOT_DIR, "visuals-preview", "stage_sunscorch_dunes.png")
        engine.render_stage_preview_image(out_desert, 1024, 620)
        print("Saved stage preview:", out_desert)
        engine.set_stage("valenhold")
        engine.render_stage_preview_image(out_stage, 1024, 620)
        print("Saved stage preview:", out_stage)

        # Also save 720p & 480p HUD test captures to /tmp for QA inspection
        # Plot a sample HoMM path so we verify arrows too!
        from game.pathfinding import find_path, compute_path_costs
        p = find_path(engine.game_map, (engine.hero.gx, engine.hero.gy), (13, 11))
        engine.preview_path = p
        engine.preview_costs = compute_path_costs(engine.game_map, (engine.hero.gx, engine.hero.gy), p)
        engine.preview_goal = (13, 11)
        engine.render()
        import pygame as _pg
        _pg.image.save(engine.screen, "/tmp/coh_verify_720p.png")

        # Also capture grid + walkability comparison render!
        engine.show_grid = True
        engine.show_walkability = True
        engine.render()
        _pg.image.save(engine.screen, "/tmp/coh_verify_walkability.png")
        engine.show_grid = False
        engine.show_walkability = False

        # Switch to 480p and verify crisp readability!
        engine._toggle_resolution()
        engine.render()
        _pg.image.save(engine.screen, "/tmp/coh_verify_480p.png")
        _pg.quit()
        print("All headless verification captures complete!")
        return

    engine.run()


if __name__ == "__main__":
    main()
