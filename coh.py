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

    def opt(name, default=None):
        """--name value  (also --name=value)"""
        for i, a in enumerate(sys.argv):
            if a == "--" + name and i + 1 < len(sys.argv):
                return sys.argv[i + 1]
            if a.startswith("--" + name + "="):
                return a.split("=", 1)[1]
        return default

    # v0.09: the default game is a RANDOM map.  --stage valenhold / desert still loads the two hand-made scenarios.
    preview_mode = any(a.startswith("--render-") for a in sys.argv)
    stage = opt("stage", "valenhold" if preview_mode else "random")
    if stage not in ("random", "valenhold", "desert"):
        stage = "random"
    spec = {"seed": int(opt("seed", 0) or 0) or __import__("random").randint(1, 999999),
            "size": opt("size", "medium"), "biome": opt("biome", "meadow"),
            "water": opt("water", "normal"), "difficulty": opt("difficulty", "normal")}
    hero_kind = opt("hero", "knight")
    # without a fixed seed (or --quick) the New Adventure screen opens first
    show_setup = stage == "random" and opt("seed") is None and "--quick" not in sys.argv and not preview_mode
    engine = ChampionsEngine(start_res=start_res, stage=stage, map_spec=spec if stage == "random" else None,
                             hero_kind=hero_kind, show_setup=show_setup)

    if "--render-combat-previews" in sys.argv:
        # Headless v0.04 battle screenshots for ./visuals-preview (deterministic seeds)
        import pygame as _pg
        from game.combat import Battle
        from game.combat_ui import CombatScreen
        from game.hero import Hero
        out_dir = os.path.join(ROOT_DIR, "visuals-preview")
        shots = [
            ("combat_sunscorch_dunes.png", "desert", [("levy_spearman", 14), ("nomad_spearman", 6), ("dune_jackal", 5)],
             [("dune_brute", 3), ("sand_squid", 6), ("carrion_vulture", 5)], 7, 40),
            ("combat_valenhold_meadow.png", "meadow", [("levy_spearman", 20), ("nomad_spearman", 8)],
             [("emerald_basilisk", 4), ("prism_unicorn", 2)], 11, 40),
        ]
        surf = _pg.Surface((1280, 720))
        for fname, theme, mine, foes, seed, frames in shots:
            hero = Hero()
            hero.army = [list(u) for u in mine]
            cs = CombatScreen(engine.assets, engine.audio, Battle(mine, foes, hero=hero, seed=seed, theme=theme), theme, "Neutral Host")
            for _ in range(frames):
                cs.update(0.05)
            cs.mouse = (700, 330)
            cs.render(surf)
            _pg.image.save(surf, os.path.join(out_dir, fname))
            print("Saved combat preview:", fname)
        # Victory panel (a winnable skirmish)
        hero = Hero()
        cs = CombatScreen(engine.assets, engine.audio, Battle([("levy_spearman", 20), ("nomad_spearman", 8)], [("sand_imp", 12), ("dune_jackal", 4)], hero=hero, seed=3, theme="meadow"), "meadow", "Neutral Host")
        cs.skip_to_end()
        cs.render(surf)
        _pg.image.save(surf, os.path.join(out_dir, "combat_result_panel.png"))
        _pg.quit()
        return

    if "--render-town-previews" in sys.argv:
        # Headless v0.05 screenshots for ./visuals-preview: the Town screen and Mending Light in battle
        import pygame as _pg
        from game.combat import Battle
        from game.combat_ui import CombatScreen
        from game.hero import Hero
        from game.town import Town
        from game.town_ui import TownScreen
        out_dir = os.path.join(ROOT_DIR, "visuals-preview")
        surf = _pg.Surface((1280, 720))
        town, res, hero = Town(), dict(engine.resources), Hero()
        res.update(gold=12000, wood=30, sulfur=4, gems=8, crystal=8)
        for bid in ("marketplace", "archery_range", "town_hall", "mage_guild"):
            town.build(bid, res)
            town.new_day()
        town.build("griffin_roost", res)
        hero.spells.append("mend")
        hero.add_troops("marchwarden_archer", 8)
        ts = TownScreen(engine.assets, engine.audio, town, hero, res, engine.calendar,
                        intro="The Mage Guild restores your Mana in full and teaches you Mending Light!")
        ts.sel = "hart_glade"
        ts.mouse = (700, 700)
        ts.render(surf)
        ts.render(surf)
        _pg.image.save(surf, os.path.join(out_dir, "town_valenhold.png"))
        print("Saved town preview: town_valenhold.png")
        ts.do(("select", "marketplace"))
        ts.render(surf)
        _pg.image.save(surf, os.path.join(out_dir, "town_marketplace.png"))
        print("Saved town preview: town_marketplace.png")
        hero = Hero()
        hero.spells = ["lance", "ward", "mend"]
        hero.mana = 30
        mine = [("levy_spearman", 14), ("marchwarden_archer", 8), ("skyrider_griffin", 3)]
        hero.army = [list(u) for u in mine]
        b = Battle(mine, [("sand_squid", 6), ("dune_jackal", 5)], hero=hero, seed=5, theme="desert")
        cs = CombatScreen(engine.assets, engine.audio, b, "desert", "Neutral Host")
        for _ in range(30):
            cs.update(0.05)
        levy = next(st for st in b.stacks if st.ukey == "levy_spearman")
        levy.take_damage(60)
        cs.vis[levy.uid]["count"] = levy.count
        for _ in range(2000):
            if b.current and b.current.is_hero and cs.anim is None and not cs.timeline:
                break
            cs.update(0.05)
            if b.current and b.current.side == "P" and not b.current.is_hero and cs.anim is None and not cs.timeline:
                b.act_defend()
                cs._drain_events()
        b.act_spell("mend", levy.uid)
        cs._drain_events()
        for _ in range(14):
            cs.update(0.05)
        cs.mouse = (700, 330)
        cs.render(surf)
        _pg.image.save(surf, os.path.join(out_dir, "combat_mending_light.png"))
        print("Saved combat preview: combat_mending_light.png")
        _pg.quit()
        return

    if "--render-skill-previews" in sys.argv:
        # Headless v0.06 screenshots for ./visuals-preview: level-up Discipline dialog and the hero HUD with skills
        import pygame as _pg
        out_dir = os.path.join(ROOT_DIR, "visuals-preview")
        engine.hero.skills = {"swordcraft": 1, "pathfinding": 1}
        engine.hero.gain_xp(engine.hero.xp_next)
        engine.update(0.05)
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "levelup_disciplines.png"))
        print("Saved skill preview: levelup_disciplines.png")
        engine._handle_ui_action("skill:bulwark")
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "hud_disciplines.png"))
        print("Saved skill preview: hud_disciplines.png")
        _pg.quit()
        return

    if "--render-mine-previews" in sys.argv:
        # Headless v0.07 screenshots for ./visuals-preview: flagged mines on the meadow, the Kingdom Overview, the desert mines
        import pygame as _pg
        from game import mines as _mines
        from game.constants import grid_to_world as _g2w
        out_dir = os.path.join(ROOT_DIR, "visuals-preview")
        engine.set_stage("valenhold")
        for o in engine.game_map.objects:
            if _mines.is_mine(o.obj_type) and o.obj_type != "crystal_cavern":
                o.claimed = True
        engine.cam_x, engine.cam_y = _g2w(12.5, 15.5)
        engine._clamp_camera()
        engine._end_turn()
        engine.update(0.05)
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "mines_valenhold.png"))
        print("Saved mine preview: mines_valenhold.png")
        engine._open_kingdom_overview()
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "kingdom_overview.png"))
        print("Saved mine preview: kingdom_overview.png")
        engine.ui.close_modal()
        engine.set_stage("desert")
        for oid in ("creature_sand_squid", "creature_dune_brute"):
            next(o for o in engine.game_map.objects if o.obj_id == oid).collected = True
        engine.game_map.rebuild_index()
        for o in engine.game_map.objects:
            if o.obj_id in ("sawmill_d", "gold_mine_d", "gem_quarry_d"):
                o.claimed = True
        engine.cam_x, engine.cam_y = _g2w(11.0, 17.0)
        engine._clamp_camera()
        engine.update(0.05)
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "mines_sunscorch.png"))
        print("Saved mine preview: mines_sunscorch.png")
        _pg.quit()
        return

    if "--render-gear-previews" in sys.argv:
        # Headless v0.08 screenshots for ./visuals-preview: the Inventory screen, an icon sheet of every artifact
        import pygame as _pg
        from game import artifacts as _art
        from game.inventory_ui import InventoryScreen, make_icon
        out_dir = os.path.join(ROOT_DIR, "visuals-preview")
        h = engine.hero
        h.gain_xp(h.xp_next)
        for aid in ("lionheart_cuirass", "lion_shield", "ironbrow_helm", "oathkeeper_blade", "fortune_clover", "courier_boots",
                    "warden_signet", "starweave_robe", "tusk_mace", "clear_thought_circlet", "dawn_orb_pendant", "resolve_plate"):
            h.pick_up_artifact(aid)
        surf = _pg.Surface((1280, 720))
        inv = InventoryScreen(engine.assets, engine.audio, h)
        inv.sel = ("pack", 1)
        inv.toast = ["Dunestalker's Tusk Mace is worn; Oathkeeper Blade goes back to the pack.", 9.0, (150, 232, 150)]
        inv.mouse = (700, 600)
        inv.render(surf)
        _pg.image.save(surf, os.path.join(out_dir, "inventory_screen.png"))
        print("Saved gear preview: inventory_screen.png")
        ids = _art.all_ids()
        sheet = _pg.Surface((8 * 104 + 8, 2 * 104 + 8))
        sheet.fill((40, 28, 18))
        for i, aid in enumerate(ids):
            ic = make_icon(aid=aid, size=96)
            x, y = 8 + (i % 8) * 104, 8 + (i // 8) * 104
            _pg.draw.rect(sheet, (26, 18, 12), (x - 2, y - 2, 100, 100))
            sheet.blit(ic, (x, y))
        _pg.image.save(sheet, os.path.join(out_dir, "artifact_icons.png"))
        print("Saved gear preview: artifact_icons.png")
        from game.constants import grid_to_world as _g2w
        engine.set_stage("valenhold")
        engine.hero.gx, engine.hero.gy = 18, 7
        engine.hero.vis_gx, engine.hero.vis_gy = 18.0, 7.0
        engine._center_camera_on_hero()
        engine.update(0.05)
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "relic_cache_map.png"))
        print("Saved gear preview: relic_cache_map.png")
        engine.hero.gx, engine.hero.gy = 19, 6
        engine.hero.vis_gx, engine.hero.vis_gy = 19.0, 6.0
        engine.hero.equipment["neck"] = "fortune_clover"
        engine._trigger_arrival((19, 6))
        engine.render()
        _pg.image.save(engine.screen, os.path.join(out_dir, "relic_cache_opened.png"))
        print("Saved gear preview: relic_cache_opened.png")
        _pg.quit()
        return

    if "--render-map-previews" in sys.argv:
        # v0.10: top-down overviews of generated maps for ./visuals-preview (deterministic seeds)
        import pygame as _pg
        from game.map_data import GameMap
        from game.map_overview import render_overview
        out_dir = os.path.join(ROOT_DIR, "visuals-preview")
        for fname, sp in (("map_medium_meadow.png", {"seed": 3, "size": "medium", "biome": "meadow"}),
                          ("map_large_mixed.png", {"seed": 5, "size": "large", "biome": "mixed"}),
                          ("map_small_desert_islands.png", {"seed": 8, "size": "small", "biome": "desert", "water": "high"})):
            surf, _counts = render_overview(GameMap("random", sp), 768)
            _pg.image.save(surf, os.path.join(out_dir, fname))
            print("Saved map preview:", fname)
        _pg.quit()
        return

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
