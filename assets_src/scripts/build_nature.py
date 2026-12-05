"""
Nature 3D-to-2D Isometric Asset Builder for Champions of Honor (v0.02):
- Gnarled Ancient Oaks (oak_1, oak_2) built with twisted wooden branches &
  TRUE 2D sprite-based alpha-cutout leaf cluster cards (ZERO blobby spheres!)
- Tall Feathery Pines (pine_1, pine_2, pine_3) built with tapered bark trunks &
  layered drooping 2D sprite-based pine-bough needle cards (ZERO traffic cones!)
- Dramatic Craggy Alpine Mountains (mountain_1..3) with fractured cliff ridges &
  slope-blended velvety emerald moss drapes (matching champions.jpg / Frazetta!)
- Faceted Mossy Granite Boulders (rock_1, rock_2) with grass tufts.

Archives source models to assets_src/models/nature.blend.
"""
import os
import sys
import math
import json
import random
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, make_textured_mat, make_leaf_card_mat, load_image_cached,
    set_smooth, add_subsurf, save_blend, postprocess_sprite,
    SPRITES_DIR
)

NATURE_DIR = os.path.join(SPRITES_DIR, "nature")
os.makedirs(NATURE_DIR, exist_ok=True)


def link_to(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# MATERIALS (2D LEAF SPRITE CARDS + SLOPE-BLENDED ALPINE ROCK/MOSS)
# ---------------------------------------------------------------------------
def make_nature_mats():
    m = {}
    m["bark"] = make_textured_mat(
        "Nature_GnarledBark", "tree_bark.png",
        tint=(0.86, 0.78, 0.72, 1.0), roughness=0.88, specular=0.18,
        scale=(2.2, 2.2, 2.2), bump_strength=0.45, ao_strength=0.55
    )
    m["pine_bark"] = make_textured_mat(
        "Nature_PineBark", "tree_bark.png",
        tint=(0.82, 0.60, 0.48, 1.0), roughness=0.86, specular=0.18,
        scale=(2.4, 2.4, 2.4), bump_strength=0.42, ao_strength=0.52
    )
    # 2D Sprite-Based Leaf Cards (alpha-cutout + backlit sunlit translucency!)
    m["oak_leaf_rich"] = make_leaf_card_mat(
        "Oak_LeafCard_Rich", "leaf_oak_cluster.png",
        tint=(0.94, 1.02, 0.90, 1.0), translucency=0.30, roughness=0.56, bump_strength=0.16
    )
    m["oak_leaf_sun"] = make_leaf_card_mat(
        "Oak_LeafCard_Sunlit", "leaf_oak_sunlit.png",
        tint=(1.06, 1.08, 0.88, 1.0), translucency=0.36, roughness=0.52, bump_strength=0.14
    )
    m["pine_bough"] = make_leaf_card_mat(
        "Pine_BoughCard_Mid", "leaf_pine_bough.png",
        tint=(0.92, 1.02, 0.94, 1.0), translucency=0.22, roughness=0.60, bump_strength=0.15
    )
    m["pine_bough_sun"] = make_leaf_card_mat(
        "Pine_BoughCard_Sun", "leaf_pine_bough.png",
        tint=(1.06, 1.12, 0.96, 1.0), translucency=0.28, roughness=0.56, bump_strength=0.14
    )

    # Slope-and-Height Blended Alpine Mountain Rock + Velvety Moss Material!
    mat_mtn = bpy.data.materials.new("Nature_Mountain_MossRock")
    mat_mtn.use_nodes = True
    nt = mat_mtn.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.84
    if "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.25

    tex_coord = nodes.new("ShaderNodeTexCoord")
    geom = nodes.new("ShaderNodeNewGeometry")
    sep_norm = nodes.new("ShaderNodeSeparateXYZ")
    sep_pos = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geom.outputs["Normal"], sep_norm.inputs["Vector"])
    links.new(tex_coord.outputs["Object"], sep_pos.inputs["Vector"])

    # Rock texture
    map_r = nodes.new("ShaderNodeMapping")
    map_r.inputs["Scale"].default_value = (1.1, 1.1, 1.35)
    links.new(tex_coord.outputs["Object"], map_r.inputs["Vector"])
    tex_rock = nodes.new("ShaderNodeTexImage")
    tex_rock.image = load_image_cached("mountain_rock.png")
    tex_rock.projection = 'BOX'
    tex_rock.projection_blend = 0.22
    links.new(map_r.outputs["Vector"], tex_rock.inputs["Vector"])

    # Moss / alpine meadow grass texture draped over lower slopes & ledges
    map_g = nodes.new("ShaderNodeMapping")
    map_g.inputs["Scale"].default_value = (1.5, 1.5, 1.5)
    links.new(tex_coord.outputs["Object"], map_g.inputs["Vector"])
    tex_moss = nodes.new("ShaderNodeTexImage")
    tex_moss.image = load_image_cached("grass_meadow.png")
    tex_moss.projection = 'BOX'
    tex_moss.projection_blend = 0.25
    links.new(map_g.outputs["Vector"], tex_moss.inputs["Vector"])

    # Noise perturbation so moss border is jagged and organic (like champions.jpg!)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.6
    noise.inputs["Detail"].default_value = 5.0
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    # Compute moss factor: strong near base (Z < 0.72) AND on upward-facing ledges (Normal.Z > 0.56)
    z_inv = nodes.new("ShaderNodeMapRange")
    z_inv.inputs["From Min"].default_value = 0.12
    z_inv.inputs["From Max"].default_value = 0.96
    z_inv.inputs["To Min"].default_value = 1.0
    z_inv.inputs["To Max"].default_value = 0.0
    links.new(sep_pos.outputs["Z"], z_inv.inputs["Value"])

    # Combine height + slope + noise
    n_mul = nodes.new("ShaderNodeMath")
    n_mul.operation = 'MULTIPLY'
    n_mul.inputs[1].default_value = 0.55
    links.new(noise.outputs["Fac"], n_mul.inputs[0])

    s_mul = nodes.new("ShaderNodeMath")
    s_mul.operation = 'MULTIPLY'
    s_mul.inputs[1].default_value = 0.68
    links.new(sep_norm.outputs["Z"], s_mul.inputs[0])

    add1 = nodes.new("ShaderNodeMath")
    add1.operation = 'ADD'
    links.new(z_inv.outputs["Result"], add1.inputs[0])
    links.new(s_mul.outputs["Value"], add1.inputs[1])

    add2 = nodes.new("ShaderNodeMath")
    add2.operation = 'ADD'
    links.new(add1.outputs["Value"], add2.inputs[0])
    links.new(n_mul.outputs["Value"], add2.inputs[1])

    moss_ramp = nodes.new("ShaderNodeValToRGB")
    moss_ramp.color_ramp.elements[0].position = 0.86
    moss_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    moss_ramp.color_ramp.elements[1].position = 1.12
    moss_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(add2.outputs["Value"], moss_ramp.inputs["Fac"])

    mix_col = nodes.new("ShaderNodeMixRGB")
    links.new(moss_ramp.outputs["Color"], mix_col.inputs["Fac"])
    links.new(tex_rock.outputs["Color"], mix_col.inputs["Color1"])
    links.new(tex_moss.outputs["Color"], mix_col.inputs["Color2"])

    # Deep dramatic AO crevices on craggy cliffs
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.65
    ao_ramp = nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.14
    ao_ramp.color_ramp.elements[0].color = (0.24, 0.24, 0.34, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.90
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    ao_mix = nodes.new("ShaderNodeMixRGB")
    ao_mix.blend_type = 'MULTIPLY'
    ao_mix.inputs["Fac"].default_value = 0.62
    links.new(mix_col.outputs["Color"], ao_mix.inputs["Color1"])
    links.new(ao_ramp.outputs["Color"], ao_mix.inputs["Color2"])
    links.new(ao_mix.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.42
    bump.inputs["Distance"].default_value = 0.06
    links.new(tex_rock.outputs["Color"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    m["mountain"] = mat_mtn

    # Craggy granite boulder material
    m["rock"] = make_textured_mat(
        "Nature_BoulderRock", "mountain_rock.png",
        tint=(0.94, 0.94, 0.98, 1.0), roughness=0.80, specular=0.26,
        scale=(1.8, 1.8, 1.8), bump_strength=0.42, ao_strength=0.58
    )
    return m


# ---------------------------------------------------------------------------
# GEOMETRY HELPERS: CURVED TAPERED BRANCH TUBES & 2D SPRITE LEAF CARDS
# ---------------------------------------------------------------------------
def build_branch_tube(name, points_and_radii, col, mat, sides=9):
    """Build an organically twisted, tapered wood branch/trunk/root tube."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col)

    bm = bmesh.new()
    rings = []
    n_pts = len(points_and_radii)
    for idx, (pt, rad) in enumerate(points_and_radii):
        p = Vector(pt)
        if idx == 0:
            tangent = (Vector(points_and_radii[1][0]) - p).normalized()
        elif idx == n_pts - 1:
            tangent = (p - Vector(points_and_radii[idx - 1][0])).normalized()
        else:
            tangent = (Vector(points_and_radii[idx + 1][0]) - Vector(points_and_radii[idx - 1][0])).normalized()

        up = Vector((0, 0, 1)) if abs(tangent.z) < 0.92 else Vector((1, 0, 0))
        side_a = tangent.cross(up).normalized()
        side_b = tangent.cross(side_a).normalized()
        ring = []
        for s in range(sides):
            ang = (s / sides) * math.tau
            # Slight organic bark gnarl irregularity
            r_j = rad * (1.0 + 0.08 * math.sin(ang * 3.0 + idx * 1.3))
            v = p + (side_a * math.cos(ang) + side_b * math.sin(ang)) * r_j
            ring.append(bm.verts.new(v))
        rings.append(ring)

    for r in range(len(rings) - 1):
        for s in range(sides):
            ns = (s + 1) % sides
            bm.faces.new((rings[r][s], rings[r][ns], rings[r + 1][ns], rings[r + 1][s]))

    # Cap ends
    c0 = bm.verts.new(Vector(points_and_radii[0][0]))
    c1 = bm.verts.new(Vector(points_and_radii[-1][0]))
    for s in range(sides):
        ns = (s + 1) % sides
        bm.faces.new((rings[0][ns], rings[0][s], c0))
        bm.faces.new((rings[-1][s], rings[-1][ns], c1))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    set_smooth(obj, True)
    return obj


def add_curved_leaf_card(name, loc, rot_euler, width, height, col, mat,
                         bend_z=0.14, arch_x=0.10, pivot_at_base=False):
    """
    Create a gently cupped/curved 3x3 2D sprite leaf card with exact [0..1] UVs!
    Cupping gives 2D sprite-based foliage natural 3D light catch and lush volume
    from the 30-degree isometric camera without ever looking like flat stickers.
    """
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    nx, ny = 3, 3
    grid = []
    for iy in range(ny):
        v_coord = iy / (ny - 1)  # 0 = bottom (stem/tip), 1 = top
        row = []
        for ix in range(nx):
            u_coord = ix / (nx - 1)
            lx = (u_coord - 0.5) * width
            if pivot_at_base:
                # For pine boughs: V=1 (root of bough in leaf_pine_bough.png is at top of image!)
                # So row iy=2 (V=1) sits at local Y=0 (attached to trunk), extending outward along +Y!
                ly = (1.0 - v_coord) * height
                # Droop gracefully outward + cup downward at edges
                lz = -((1.0 - v_coord) ** 1.6) * bend_z * height - ((u_coord - 0.5) ** 2) * arch_x * width
            else:
                # For oak leaf clusters: centered at (0,0,0), slightly domed/cupped!
                ly = (v_coord - 0.5) * height
                r2 = ((u_coord - 0.5) * 2.0) ** 2 + ((v_coord - 0.5) * 2.0) ** 2
                lz = (1.0 - r2 * 0.5) * bend_z * width
            row.append((bm.verts.new((lx, ly, lz)), u_coord, v_coord))
        grid.append(row)

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v00, u00, w00 = grid[iy][ix]
            v10, u10, w10 = grid[iy][ix + 1]
            v11, u11, w11 = grid[iy + 1][ix + 1]
            v01, u01, w01 = grid[iy + 1][ix]
            f = bm.faces.new((v00, v10, v11, v01))
            uvs = [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = loc
    obj.rotation_euler = rot_euler
    obj.data.materials.append(mat)
    set_smooth(obj, True)
    return obj


# ---------------------------------------------------------------------------
# 1. GNARLED ANCIENT OAKS WITH 2D SPRITE-BASED LEAF CLUSTERS (oak_1, oak_2)
# ---------------------------------------------------------------------------
def build_oak_tree(col, variant, m):
    rng = random.Random(500 + variant * 73)
    s = 0.86 if variant == 1 else 0.80
    lean_x = 0.14 if variant == 1 else -0.16
    lean_y = -0.06 if variant == 1 else 0.12

    # Flared gnarled exposed roots clutching the meadow floor
    for ri in range(5):
        ang = (ri / 5.0) * math.tau + rng.uniform(-0.25, 0.25)
        rpts = [
            ((0.0, 0.0, 0.24 * s), 0.13 * s),
            ((math.cos(ang) * 0.24 * s, math.sin(ang) * 0.24 * s, 0.09 * s), 0.085 * s),
            ((math.cos(ang) * 0.44 * s, math.sin(ang) * 0.44 * s, -0.01), 0.032 * s),
        ]
        build_branch_tube(f"Oak{variant}_Root_{ri}", rpts, col, m["bark"], sides=7)

    # Crooked gnarled main oak trunk
    trunk_pts = [
        ((0.0, 0.0, 0.0), 0.21 * s),
        ((lean_x * 0.35, lean_y * 0.35, 0.38 * s), 0.165 * s),
        ((lean_x * 0.85, lean_y * 0.70, 0.78 * s), 0.138 * s),
        ((lean_x * 1.05, lean_y * 0.95, 1.12 * s), 0.102 * s),
    ]
    build_branch_tube(f"Oak{variant}_Trunk", trunk_pts, col, m["bark"], sides=10)
    crown_hub = Vector(trunk_pts[-1][0])

    # Spreading gnarled primary boughs + forked secondary limbs (just like champions.jpg!)
    branch_tips = []
    n_boughs = 6
    for bi in range(n_boughs):
        az = (bi / n_boughs) * math.tau + (0.28 if variant == 1 else 0.85) + rng.uniform(-0.2, 0.2)
        reach = rng.uniform(0.76, 1.05) * s
        rise = rng.uniform(0.45, 0.78) * s
        p0 = crown_hub + Vector((0, 0, -0.14 * s if bi % 2 == 0 else -0.04 * s))
        p1 = p0 + Vector((math.cos(az) * reach * 0.48, math.sin(az) * reach * 0.48, rise * 0.56))
        p2 = p0 + Vector((math.cos(az + 0.15) * reach, math.sin(az + 0.15) * reach, rise))
        build_branch_tube(f"Oak{variant}_Bough_{bi}",
                          [(p0, 0.088 * s), (p1, 0.056 * s), (p2, 0.026 * s)], col, m["bark"], sides=7)
        branch_tips.append((p1, 0.52 * s, False))
        branch_tips.append((p2, 0.62 * s, True))

        # Two crooked secondary twigs forking off each main bough
        for sub_side in (-1, 1):
            s_az = az + sub_side * rng.uniform(0.48, 0.82)
            s_len = rng.uniform(0.38, 0.58) * s
            sp0 = p1.lerp(p2, 0.45)
            sp1 = sp0 + Vector((math.cos(s_az) * s_len, math.sin(s_az) * s_len, rng.uniform(0.16, 0.36) * s))
            build_branch_tube(f"Oak{variant}_Sub_{bi}_{sub_side}",
                              [(sp0, 0.040 * s), (sp1, 0.016 * s)], col, m["bark"], sides=6)
            branch_tips.append((sp1, 0.54 * s, True))

    # Central upper canopy leader limb
    top_p = crown_hub + Vector((lean_x * 0.2, lean_y * 0.2, 0.88 * s))
    build_branch_tube(f"Oak{variant}_Leader",
                      [(crown_hub, 0.075 * s), (crown_hub.lerp(top_p, 0.55) + Vector((0.08, -0.05, 0)), 0.048 * s), (top_p, 0.020 * s)],
                      col, m["bark"], sides=7)
    branch_tips.append((top_p, 0.64 * s, True))

    # POPULATE BRANCHES WITH LAYERED 2D SPRITE-BASED LEAF CLUSTER CARDS!
    # Camera sits toward (+X, -Y, +Z), so orienting crossed cupped cards slightly camera-facing
    # and radially outward ensures airy, vivid, individual painted oak leaves with branches peeking through!
    card_idx = 0
    for center, csize, is_outer in branch_tips:
        # 2 to 3 crossed/layered cupped 2D leaf cards per branch cluster
        n_cards = 3 if is_outer else 2
        for ci in range(n_cards):
            off = Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(-0.10, 0.16))) * s
            pos = center + off
            # Sunlit golden-emerald leaf cards on upper/NW sunlit crown, rich emerald cards inside/lower!
            sun_score = pos.z + (-pos.x + pos.y) * 0.35
            mat_leaf = m["oak_leaf_sun"] if (sun_score > 1.65 * s or rng.random() < 0.36) else m["oak_leaf_rich"]

            # Mix camera-angled hero cards + sloped canopy cards for lush 3D volume
            if ci == 0:
                # Gently tilted facing upper-camera (+X, -Y, +Z) so oak leaf silhouettes read razor-crisp!
                rx = math.radians(rng.uniform(22, 42))
                ry = math.radians(rng.uniform(18, 38))
                rz = math.radians(rng.uniform(-45, 45))
            else:
                rx = math.radians(rng.uniform(-42, 48))
                ry = math.radians(rng.uniform(-42, 48))
                rz = rng.uniform(0, math.tau)

            w = csize * rng.uniform(0.95, 1.32)
            h = csize * rng.uniform(0.92, 1.25)
            add_curved_leaf_card(
                f"Oak{variant}_LeafCard_{card_idx}",
                pos, Euler((rx, ry, rz)), w, h, col, mat_leaf,
                bend_z=0.18, arch_x=0.14, pivot_at_base=False
            )
            card_idx += 1


# ---------------------------------------------------------------------------
# 2. FEATHERY EVERGREEN PINES WITH 2D SPRITE-BASED PINE BOUGHS (pine_1..3)
# ---------------------------------------------------------------------------
def build_pine_tree(col, variant, m):
    rng = random.Random(700 + variant * 59)
    specs = {
        1: (2.50, 0.96, 10, 0.50),   # Tall majestic spruce
        2: (2.20, 0.86, 9,  0.44),   # Medium lush pine
        3: (1.76, 0.70, 8,  0.36),   # Young slender pine
    }
    height, max_rad, n_tiers, skirt_z = specs[variant]

    # Exposed root flare & tapered reddish-brown trunk (visible near base just like champions.jpg!)
    trunk_pts = [
        ((0.0, 0.0, 0.0), 0.135 * (height / 2.2)),
        ((0.01, -0.01, height * 0.28), 0.088 * (height / 2.2)),
        ((-0.01, 0.01, height * 0.62), 0.052 * (height / 2.2)),
        ((0.0, 0.0, height * 0.96), 0.012),
    ]
    build_branch_tube(f"Pine{variant}_Trunk", trunk_pts, col, m["pine_bark"], sides=9)

    for ri in range(4):
        ang = (ri / 4.0) * math.tau + 0.4
        build_branch_tube(f"Pine{variant}_Root_{ri}", [
            ((0, 0, 0.14), 0.075),
            ((math.cos(ang) * 0.24, math.sin(ang) * 0.24, -0.01), 0.024)
        ], col, m["pine_bark"], sides=6)

    # LAYERED TIERS OF DROOPING 2D SPRITE-BASED FEATHERY PINE BOUGHS!
    card_idx = 0
    for ti in range(n_tiers):
        t = ti / float(n_tiers - 1)  # 0 = bottom wide skirt -> 1 = top slender spire
        z_tier = skirt_z + t * (height - skirt_z - 0.14)
        # Graceful conifer silhouette taper (slight graceful curve, wider near bottom)
        tier_rad = max_rad * ((1.0 - t * 0.86) ** 0.92) + 0.12
        n_boughs = max(4, int(round(7 - t * 3.0)))
        az_base = ti * 1.17 + rng.uniform(-0.2, 0.2)

        for bi in range(n_boughs):
            az = az_base + (bi / n_boughs) * math.tau + rng.uniform(-0.18, 0.18)
            # Lower boughs droop more heavily; upper boughs angle slightly upward
            pitch = math.radians(-28 + t * 44 + rng.uniform(-6, 6))
            roll = math.radians(rng.uniform(-16, 16))
            b_len = tier_rad * rng.uniform(0.95, 1.22)
            b_wid = tier_rad * rng.uniform(0.88, 1.12)
            mat_b = m["pine_bough_sun"] if (t > 0.55 or math.cos(az - 2.3) > 0.25) else m["pine_bough"]

            # Attach bough card cleanly to trunk at z_tier
            attach = Vector((math.cos(az) * 0.04, math.sin(az) * 0.04, z_tier + rng.uniform(-0.04, 0.04)))
            # Card extends along local +Y -> rotate around Z by (az - pi/2)
            rot = Euler((pitch, roll, az - math.pi * 0.5), 'XYZ')
            add_curved_leaf_card(
                f"Pine{variant}_Bough_{card_idx}",
                attach, rot, b_wid, b_len, col, mat_b,
                bend_z=0.22 * (1.0 - t * 0.45), arch_x=0.16, pivot_at_base=True
            )
            card_idx += 1

    # Delicate vertical crossed spire tip cards at the very crown of the pine!
    for ci, cz_rot in enumerate((math.radians(35), math.radians(125))):
        add_curved_leaf_card(
            f"Pine{variant}_SpireTip_{ci}",
            Vector((0, 0, height - 0.10)),
            Euler((math.radians(-86), 0, cz_rot)),
            0.34, 0.48, col, m["pine_bough_sun"],
            bend_z=0.05, arch_x=0.06, pivot_at_base=True
        )


# ---------------------------------------------------------------------------
# 3. DRAMATIC CRAGGY ALPINE MOUNTAINS WITH VELVETY MOSS DRAPES (mountain_1..3)
# ---------------------------------------------------------------------------
def create_craggy_peak(name, col, mat, center, rx, ry, height, seed=1):
    """Build a sculpted sharp-ridged craggy fantasy cliff peak with faceted vertical ribs."""
    rng = random.Random(seed)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col)

    bm = bmesh.new()
    n_ang = 24
    n_rings = 11
    # Random angular ridge ribs radiating from peak (creates dramatic Frazetta rock spires!)
    n_ribs = 6
    rib_phases = [rng.uniform(0, math.tau) for _ in range(3)]
    lean_x = rng.uniform(-0.18, 0.18) * rx
    lean_y = rng.uniform(-0.18, 0.18) * ry

    rings = []
    for ir in range(n_rings):
        t = ir / float(n_rings - 1)  # 0 = wide flared base -> 1 = jagged razor peak
        # Concave steep alpine spire profile
        r_prof = ((1.0 - t) ** 0.82) * (1.0 + 0.18 * math.sin(t * math.pi))
        z_cur = (t ** 1.12) * height
        row = []
        for ia in range(n_ang):
            ang = (ia / n_ang) * math.tau
            # Sharp star-like jagged rock ribs + cliff step ledges!
            rib = (0.24 * abs(math.cos(ang * 2.5 + rib_phases[0]))
                   + 0.15 * math.sin(ang * 5.0 + rib_phases[1])
                   + 0.08 * math.cos(ang * 8.0 + rib_phases[2]))
            crag = 1.0 + rib * (0.45 + 0.55 * (1.0 - t))
            # Subtle horizontal rock strata overhang steps
            ledge = 1.0 + 0.08 * math.sin(t * math.pi * 5.0 + ang * 2.0)
            px = center[0] + lean_x * (t ** 1.4) + math.cos(ang) * rx * r_prof * crag * ledge
            py = center[1] + lean_y * (t ** 1.4) + math.sin(ang) * ry * r_prof * crag * ledge
            pz = z_cur + (rng.uniform(-0.04, 0.04) * height * (1.0 - t) if ir > 0 else 0.0)
            row.append(bm.verts.new((px, py, max(0.0, pz))))
        rings.append(row)

    for ir in range(n_rings - 1):
        for ia in range(n_ang):
            nia = (ia + 1) % n_ang
            bm.faces.new((rings[ir][ia], rings[ir][nia], rings[ir + 1][nia], rings[ir + 1][ia]))

    # Sharp sculpted summit ridge
    top_v = bm.verts.new((center[0] + lean_x, center[1] + lean_y, height * 1.05))
    for ia in range(n_ang):
        nia = (ia + 1) % n_ang
        bm.faces.new((rings[-1][ia], rings[-1][nia], top_v))

    # Ground cap
    bot_v = bm.verts.new((center[0], center[1], 0.0))
    for ia in range(n_ang):
        nia = (ia + 1) % n_ang
        bm.faces.new((rings[0][nia], rings[0][ia], bot_v))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)
    # Keep faceted sharp crag shading (flat polygons + micro-bump look WAY more jagged & painted!)
    set_smooth(obj, False)
    return obj


def build_mountain_cluster(col, variant, m):
    if variant == 1:
        peaks = [
            (( 0.02,  0.04), 0.92, 0.86, 1.98, 101),
            ((-0.62, -0.22), 0.68, 0.62, 1.42, 102),
            (( 0.66, -0.16), 0.66, 0.58, 1.32, 103),
            ((-0.18,  0.54), 0.58, 0.55, 1.24, 104),
            (( 0.24, -0.58), 0.52, 0.46, 0.88, 105),
        ]
    elif variant == 2:
        peaks = [
            ((-0.26,  0.14), 0.86, 0.78, 2.10, 201),
            (( 0.46, -0.10), 0.78, 0.72, 1.72, 202),
            ((-0.64, -0.34), 0.56, 0.54, 1.15, 203),
            (( 0.14,  0.56), 0.60, 0.54, 1.28, 204),
            (( 0.68,  0.34), 0.50, 0.48, 0.96, 205),
        ]
    else:
        peaks = [
            (( 0.00,  0.02), 0.74, 0.68, 1.56, 301),
            ((-0.44, -0.20), 0.48, 0.46, 0.96, 302),
            (( 0.42,  0.18), 0.46, 0.44, 0.88, 303),
        ]
    for i, (ctr, rx, ry, h, sd) in enumerate(peaks):
        create_craggy_peak(f"Mtn{variant}_Peak_{i}", col, m["mountain"], ctr, rx, ry, h, seed=sd)


# ---------------------------------------------------------------------------
# 4. FACETED MOSSY GRANITE BOULDERS (rock_1, rock_2)
# ---------------------------------------------------------------------------
def build_boulders(col, variant, m):
    rng = random.Random(900 + variant * 37)
    specs = [
        ((0.0, 0.0, 0.18), (0.42, 0.34, 0.28)),
        ((0.32, -0.18, 0.11), (0.24, 0.20, 0.16)),
        ((-0.28, 0.16, 0.10), (0.20, 0.18, 0.14)),
    ] if variant == 1 else [
        ((0.02, 0.0, 0.16), (0.36, 0.30, 0.24)),
        ((-0.26, -0.14, 0.10), (0.22, 0.18, 0.15)),
    ]
    for bi, (loc, sc) in enumerate(specs):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = f"Rock{variant}_Stone_{bi}"
        link_to(obj, col)
        # Angular granite chisel fracture deformation
        for v in obj.data.vertices:
            n = (math.sin(v.co.x * 5.2 + bi) * math.cos(v.co.y * 4.7) + math.sin(v.co.z * 6.1)) * 0.16
            v.co.x *= sc[0] * (1.0 + n + rng.uniform(-0.08, 0.08))
            v.co.y *= sc[1] * (1.0 - n * 0.7 + rng.uniform(-0.08, 0.08))
            v.co.z *= sc[2] * (1.0 + n * 0.6)
            if v.co.z < -loc[2] + 0.02:
                v.co.z = -loc[2]
        obj.data.materials.append(m["rock"])
        set_smooth(obj, False)


# ---------------------------------------------------------------------------
# RENDER PIPELINE
# ---------------------------------------------------------------------------
def render_nature_sprite(scene, col, out_name, res_x, res_y, target_z):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    out_path = os.path.join(NATURE_DIR, out_name)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    postprocess_sprite(out_path, saturation=1.22, contrast=1.12, warmth=1.05, sharpen_amount=0.52)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered nature: {out_name} ({res_x}x{res_y})")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=18.0, z=0.0)
    scene.cycles.samples = 28
    scene.cycles.transparent_max_bounces = 24  # crystal-clear overlapping 2D leaf cards!
    m = make_nature_mats()

    names = ["Mountain1", "Mountain2", "Mountain3", "Pine1", "Pine2", "Pine3", "Oak1", "Oak2", "Rock1", "Rock2"]
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        cols[n] = c

    build_mountain_cluster(cols["Mountain1"], 1, m)
    build_mountain_cluster(cols["Mountain2"], 2, m)
    build_mountain_cluster(cols["Mountain3"], 3, m)
    build_pine_tree(cols["Pine1"], 1, m)
    build_pine_tree(cols["Pine2"], 2, m)
    build_pine_tree(cols["Pine3"], 3, m)
    build_oak_tree(cols["Oak1"], 1, m)
    build_oak_tree(cols["Oak2"], 2, m)
    build_boulders(cols["Rock1"], 1, m)
    build_boulders(cols["Rock2"], 2, m)

    save_blend("nature.blend")

    for c in cols.values():
        c.hide_render = True

    meta = {}
    meta["mountain_1"] = render_nature_sprite(scene, cols["Mountain1"], "mountain_1.png", 216, 192, 0.84)
    meta["mountain_2"] = render_nature_sprite(scene, cols["Mountain2"], "mountain_2.png", 224, 200, 0.92)
    meta["mountain_3"] = render_nature_sprite(scene, cols["Mountain3"], "mountain_3.png", 152, 152, 0.66)
    meta["pine_1"] = render_nature_sprite(scene, cols["Pine1"], "pine_1.png", 160, 192, 1.05)
    meta["pine_2"] = render_nature_sprite(scene, cols["Pine2"], "pine_2.png", 152, 176, 0.94)
    meta["pine_3"] = render_nature_sprite(scene, cols["Pine3"], "pine_3.png", 120, 148, 0.78)
    meta["oak_1"] = render_nature_sprite(scene, cols["Oak1"], "oak_1.png", 192, 184, 0.92)
    meta["oak_2"] = render_nature_sprite(scene, cols["Oak2"], "oak_2.png", 192, 184, 0.92)
    meta["rock_1"] = render_nature_sprite(scene, cols["Rock1"], "rock_1.png", 88, 72, 0.22)
    meta["rock_2"] = render_nature_sprite(scene, cols["Rock2"], "rock_2.png", 80, 68, 0.20)

    with open(os.path.join(NATURE_DIR, "nature_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)

    print("ALL 2D-LEAF-SPRITE TREES & ALPINE NATURE ASSETS COMPLETE!")


if __name__ == "__main__":
    main()
