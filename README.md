v0.00.0.1:
...

[Important: do NOT change anything below this line in the following document.]

"Champions of Honor" is an old-school (as in early-2000s) turn-based strategy game implemented in PyGame (Python 3.10.0), optimized for low-end systems such as mobile intel 4 series express chipset, or Android smartphone (but this specific version shall stay PC-oriented with NO mobile/touch controls). Avoid anything what is incompatible with old (as in year 2010) hardware.

The implementation shall stay minimal, with very basic features: just one small map to explore with player's hero, no enemy players nor enemy AI, no town screen. Think of it as a demo version or early pre-alpha, or a free distributed version of shareware videogame.

The graphics: implemented in the same technical way as in HoMM4 (or Age of Empires 1/2, Diablo 2, Fallout Tactics etc.): the isometry, with use of 2D sprites pre-rendered from the high-quality high-poly 3D models (including the animated sprites with all the frames of the animation rendered properly). As a base, you will create the high-quality 3D models with their rigs, animate them, and render it the efficient resolution with isometrical view and with the commmon (uniform) lighting applied, and then save the sprites (spritesheets when there are frames of animations) to use in the project. For the hero model, implement all possible directions it is turned in (N, S, E, W, NE, NW, SE, SW), along with animations in every turn direction. Also store the origin 3D models in the project as development resources, so I can add changes and re-render again later.

OST: harmonious and pleasant, chilling, rhythmical tunes of folk genre, with heavy influences by High Fantasy genres, somewhat fairytale-like, and somewhat similar to Lineage II Interlude soundtracks. For the qurrent implementation, stick to the midi format, like midi OSTs of the old HoMM2.

The constraints: 
- Keep the game being launchable by coh.py (by double click in any Windows 10 where Python is installed), after the repository's zip were downloaded and unpacked into a folder anywhere on the PC. The game is portable, any data can only be stored in its folder's subfolders and nowhere else on the hard drive nor the system.
- The game's graphics are designed speciically to be visible properly even if it's run in 480p resolution, as in PS2-era (though it is currently running in 720p)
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
