v0.02.0.0:
- Complete artistic and technical visual overhaul toward vibrant, cinematic retro dark-fantasy graphics (Frank Frazetta, Boris Vallejo, HoMM3, Diablo II, King's Bounty, and Heretic/Hexen art direction) while preserving full 2010-era PC hardware compatibility and 720p/480p clarity.
- Built a vector mesh-gradient (PyCairo Coons-patch MeshPattern, multi-layer alpha compositing) and simulated Wacom pressure-tapered digital-brushstroke texture studio (assets_src/scripts/build_textures.py), upgrading all 3D materials, meadow grass, interlocking mossy flagstones, organic sea-foam shorelines, and 12-frame shimmering painterly ocean water (water_bg_0..11.png).
- Redesigned trees (Oaks and Pines) to use genuine hand-painted 2D alpha-cutout sprite-based leaf clusters and feathery pine-bough cards (leaf_oak_cluster.png, leaf_oak_sunlit.png, leaf_pine_bough.png) with translucent backlit Cycles shading over sculpted gnarled roots and crooked branches, alongside redesigned craggy slope-blended mossy alpine mountains and granite boulders.
- Completely sculpted a badass Frank Frazetta / Boris Vallejo inspired Hero Champion featuring a shadowed horned warlord helm with glowing amber eyes, jagged wolf-fur shoulder mantle, angular obsidian-steel and bronze gothic cuirass, bare oiled muscular arms with spiked pauldrons and gauntlets, billowing royal-blue/crimson battle cloak, gleaming greatsword, and muscular armored war-stallion; upgraded hero animations to 12 frames Idle and 12 frames Gallop across all 8 directions plus a new dramatic hero portrait and 1024x1024 T-pose preview (visuals-preview/hero_tpose.png).
- Redesigned all structures and pickups and expanded animation smoothness: 16-frame Post Windmill with latticed billowing canvas sails, 16-frame Fountain of Youth, 16-frame Ring of the Fae mushroom circle with orbiting fireflies, 16-frame Horned Arcane Magic Well, 16-frame hovering sculpted Golden Muscle-Cuirass artifact, 12-frame crackling Campfire, 12-frame bubbling Witch's Cauldron, upgraded Fortress of Valenhold, Gothic Cemetery, Gold Mine Watchtower with ore chute, overflowing camera-facing Treasure Chest, sculpted resource piles, and supersampled vector HUD resource icons.
- Upgraded render_common.py with golden-hour 3-point lighting, ambient-occlusion crevice glazing, and post-render cinematic color grading; updated the PyGame engine (assets_loader.py, renderer.py) for dynamic 12-frame ocean animation and subtle drifting sunlit meadow motes; regenerated visuals-preview/stage_valenhold_meadow.png.

v0.01.0.0:
- Implemented the first playable pre-alpha version of Champions of Honor in PyGame (Python 3.10+ compatible, portable double-click launcher via coh.py, zero external runtime dependencies beyond PyGame, optimized for 2010-era PC hardware, crisp UI and visibility at both 720p default and 480p PS2-era mode via F11 or HUD toggle).
- Modeled, textured, rigged, and archived original 3D Blender source assets (assets_src/models/*.blend, stylized painterly textures in assets_src/textures/, and automated uniform-lighting isometric rendering pipeline in assets_src/scripts/).
- Pre-rendered all 2:1 isometric 2D sprites and animated spritesheets with uniform sunlit lighting and baked Cycles ground shadows: mounted Knight Hero across all 8 directions (N, NE, E, SE, S, SW, W, NW) with Idle and Gallop cycles, Fortress of Valenhold, animated Post Windmill, animated Fountain of Youth, Silent Crypts Cemetery, Gold Mine Watchtower, animated Ring of the Fae mushroom circle, animated Arcane Magic Well, bubbling Witch's Cauldron, crackling Campfire, Treasure Chests, hovering Golden Cuirass artifact, all 5 resource piles (Wood, Gold, Sulfur, Gems, Crystal Spires), craggy moss-capped mountains, evergreen pines, gnarled oaks, boulders, seamless meadow grass, cobblestone road, and animated ocean coastlines.
- Added textured renders to ./visuals-preview/ (hero_tpose.png for the Knight character in T-Pose and stage_valenhold_meadow.png for Stage 01 as rendered in-game).
- Built the complete Valenhold Meadow adventure map closely matching concept/overall-graphics-reference.zip with classic HoMM-style 8-directional A* pathfinding, green/amber turn-budget movement arrows, road speed bonus, right-click object inspection, Treasure Chest Gold/XP choice modals, claimable daily-income Gold Mine, weekly shrines, interactive minimap, calendar progression, optional grid/walkability overlays, and portable ./saves/ quicksave/load.
- Composed and added High Fantasy Folk MIDI OST (valenhold_meadow.mid and twilight_sanctuary.mid) inspired by Lineage II Interlude & HoMM2 MIDI soundtracks, paired with fantasy WAV sound effects.

v0.00.0.1:
- Initial project concept, design document, and graphics/grid/walkability references.

[Important: do NOT change anything below this line in the following document.]

"Champions of Honor" is an old-school (as in early-2000s) turn-based strategy game implemented in PyGame (Python 3.10.0), optimized for low-end systems such as mobile intel 4 series express chipset, or Android smartphone (but this specific version shall stay PC-oriented with NO mobile/touch controls). Avoid anything what is incompatible with old (as in year 2010) hardware.

The implementation shall stay minimal, with very basic features: just one small map to explore with player's hero, no enemy players nor enemy AI, no town screen. Think of it as a demo version or early pre-alpha, or a free distributed version of shareware videogame.

The graphics: implemented in the same technical way as in HoMM4 (or Age of Empires 1/2, Diablo 2, Fallout Tactics etc.): the isometry, with use of 2D sprites pre-rendered from the high-quality high-poly 3D models (including the animated sprites with all the frames of the animation rendered properly). As a base, you will create the high-quality 3D models with their rigs, animate them, and render it the efficient resolution with isometrical view and with the commmon (uniform) lighting applied, and then save the sprites (spritesheets when there are frames of animations) to use in the project. For the models, you can also use particles and VFX where applicable. For the hero model, implement all possible directions it is turned in (N, S, E, W, NE, NW, SE, SW), along with animations in every turn direction. Also store the origin 3D models in the project as development resources, so I can add changes and re-render again later.
For the textures, you can use vector tools like mesh gradients, layers, transparency etc., also simulating digital brushtrokes (like in digital painting technique with Wacom) where applicable, and apply any kind of vector post-production for professionally-done, finalized look. Ensure vibrant cinematic-looking graphics, even if implemented with 2D sprites in isometry and not in realtime 3D.

OST: harmonious and pleasant, chilling, rhythmical tunes of folk genre, with heavy influences by High Fantasy genres, somewhat fairytale-like, and somewhat similar to Lineage II Interlude soundtracks. For the qurrent implementation, stick to the midi format, like midi OSTs of the old HoMM2.

The constraints: 
- Keep the game being launchable by coh.py (by double click in any Windows 10 where Python is installed), after the repository's zip were downloaded and unpacked into a folder anywhere on the PC. The game is portable, any data can only be stored in its folder's subfolders and nowhere else on the hard drive nor the system.
- Up to 60 megabytes in maximum size
- Up to 900k lines of code
- You can write in this repository, and can delete obsolete resources if there any

The sources of inspiration (DON'T do plagiarism: this is just the examples):
- Overall approach to the game design: Heroes of Might and Magic IV, Heroes of Might and Magic II, Heroes of Might and Magic III
- Approach to the designs and the overall art direction: King's Bounty (2008 game), Royal Quest (MMORPG by the same developer), HoMM 3
- The stylistical and visual art direction influences for the artstyle: Battle for Wesnoth (for its expressive and vibrant, anime-adjacent style), HoMM 2 (for its vibrant and smooth, fairytale-like graphics)
- The lore is inspired by: D&D, old Might and Magic games series, Ultima games series,
- The approach to the 3D models design (assets before it is rendered, in part of their meshes, textures, etc) - King's Bounty (2008) and Royal Quest, and "Harry Potter: The Chamber of Secrets"; the textures also has a bit of World of Warcraft and Diablo III stylization
- The approach to the rendered sprites (their look, baked lighting etc) - the spritework in Diablo II, or HoMM 3 (adapted for the isometrical view).
- The overall art direction feel: "Heretic" and "Hexen" by Raven Software (for its vibrant, old-school look and eye-catching retro dark fantasy designs)

The project is old-school as in 2000s, and is being developed by the quality standards of Blizzard Entertainment/Blizzard North (the era of Diablo II and Warcraft III), the old NWC (the era of HoMM 2, HoMM 3 and MM6:Mandate of Heaven), and Ultima developer (Richard Garriott and Origin Systems). Just like the old Blizzard, you're publishing something, only and only when it is finished.

The references (concept art images of the project) of the project are stored in ./concept subfolder. (May also be placed in a zip from that folder)
The current refs: the reference of in-game graphics and the objects on the map. Implement everything you're seeing on those. There are three images: graphics as is visible in game, and same but with the grid (for technical reference only), and same but with the walkable/interactive/water tiles marked. Reproduce that very closely, implementing the game engine, the object models, hero and their animations, etc.
