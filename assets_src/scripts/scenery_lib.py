"""
Shared scenery toolkit for the panoramic town (v0.11) and the hex-battle backdrops.

Everything here runs inside Blender (bpy 4.2, Cycles/CPU) and builds REAL meshes - nothing is a flat card:
  * Nishita sky + procedural painted cloud deck, golden-hour light rig (warm key, cool fill, rim)
  * numpy ridged-multifractal terrain -> one continuous mesh, rock/grass/snow/forest shading, aerial haze
  * conifer (scalloped drooping tiers on a tapered trunk) and broadleaf (displaced lumpy canopy) trees
  * `Builder`: a bmesh architecture kit (boxes, frusta, extruded roof profiles, flags, windows, timber)
    that creates ONE welded, bevelled mesh per building, uniformly scaled to a screen-space footprint.

Camera model: pinhole, level, horizon in the middle of the frame, so a building is placed by
(screen x, ground-contact screen y, screen width) and the world position/scale follow exactly.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_common as rc  # noqa: E402

PANO_W, PANO_H = 1280, 344          # logical panorama size used by the game
HFOV = math.radians(60.0)
F_PX = (PANO_W / 2.0) / math.tan(HFOV / 2.0)   # focal length in logical pixels
CAM_H = 6.0
CAM_Y = -60.0
HORIZON_PX = PANO_H / 2.0


def scene():
    return bpy.context.scene


# --------------------------------------------------------------------------------------------- render
def setup_render(w, h, samples=32, transparent=False):
    sc = rc.clear_scene()
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 2
    sc.cycles.transparent_max_bounces = 12
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    vs = sc.view_settings
    for vt in ("Filmic", "AgX", "Standard"):
        try:
            vs.view_transform = vt
            break
        except Exception:
            continue
    try:
        items = [i.identifier for i in vs.bl_rna.properties["look"].enum_items]
        for cand in items:
            if "Medium High Contrast" in cand:
                vs.look = cand
                break
    except Exception:
        pass
    vs.exposure = -0.15
    return sc


def make_camera(lens_hfov=HFOV, loc=(0.0, CAM_Y, CAM_H), pitch_deg=0.0, shift_y=0.0):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.sensor_width = 36.0
    cam_data.lens = 18.0 / math.tan(lens_hfov / 2.0)
    cam_data.shift_y = shift_y
    cam_data.clip_end = 5000.0
    cam = bpy.data.objects.new("Cam", cam_data)
    scene().collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (math.radians(90.0 - pitch_deg), 0.0, 0.0)
    scene().camera = cam
    return cam


def px_to_world(px, base_y):
    """Screen x / ground-contact screen y (logical 1280x344 px) -> (world x, world y, depth)."""
    d = F_PX * CAM_H / max(1.0, (base_y - HORIZON_PX))
    return (px - PANO_W / 2.0) * d / F_PX, CAM_Y + d, d


# --------------------------------------------------------------------------------------------- sky + light
def build_world(sun_az_deg=40.0, sun_el_deg=14.0, cloud_seed=3.0, haze=(0.74, 0.80, 0.92), key_energy=3.0, strength=0.55):
    sc = scene()
    w = bpy.data.worlds.new("SkyWorld")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    sky = nodes.new("ShaderNodeTexSky")
    try:
        sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(sun_el_deg)
        sky.sun_rotation = math.radians(sun_az_deg)
        sky.altitude = 120.0
        sky.air_density = 1.5
        sky.dust_density = 2.2
        sky.ozone_density = 1.0
        sky.sun_disc = False
        sky.sun_size = math.radians(1.0)
        sky.sun_intensity = 0.9
    except Exception:
        pass
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    # planar cloud-deck projection: uv = xy / (z + k)
    zk = nodes.new("ShaderNodeMath")
    zk.operation = "ADD"
    zk.inputs[1].default_value = 0.22
    links.new(sep.outputs["Z"], zk.inputs[0])
    zc = nodes.new("ShaderNodeMath")
    zc.operation = "MAXIMUM"
    zc.inputs[1].default_value = 0.05
    links.new(zk.outputs[0], zc.inputs[0])
    dx = nodes.new("ShaderNodeMath")
    dx.operation = "DIVIDE"
    links.new(sep.outputs["X"], dx.inputs[0])
    links.new(zc.outputs[0], dx.inputs[1])
    dy = nodes.new("ShaderNodeMath")
    dy.operation = "DIVIDE"
    links.new(sep.outputs["Y"], dy.inputs[0])
    links.new(zc.outputs[0], dy.inputs[1])
    comb = nodes.new("ShaderNodeCombineXYZ")
    comb.inputs["Z"].default_value = cloud_seed
    links.new(dx.outputs[0], comb.inputs["X"])
    links.new(dy.outputs[0], comb.inputs["Y"])
    n1 = nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 1.7
    n1.inputs["Detail"].default_value = 7.0
    n1.inputs["Roughness"].default_value = 0.58
    links.new(comb.outputs["Vector"], n1.inputs["Vector"])
    n2 = nodes.new("ShaderNodeTexNoise")        # shifted copy -> sun-side lit edges
    n2.inputs["Scale"].default_value = 1.7
    n2.inputs["Detail"].default_value = 7.0
    n2.inputs["Roughness"].default_value = 0.58
    off = nodes.new("ShaderNodeVectorMath")
    off.operation = "ADD"
    off.inputs[1].default_value = (0.045, -0.03, 0.0)
    links.new(comb.outputs["Vector"], off.inputs[0])
    links.new(off.outputs[0], n2.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.50
    ramp.color_ramp.elements[1].position = 0.74
    links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    shade = nodes.new("ShaderNodeValToRGB")     # cloud body colour: shadowed violet-grey -> sunlit cream
    shade.color_ramp.elements[0].position = 0.40
    shade.color_ramp.elements[0].color = (0.58, 0.56, 0.74, 1.0)
    shade.color_ramp.elements[1].position = 0.62
    shade.color_ramp.elements[1].color = (1.0, 0.92, 0.80, 1.0)
    diff = nodes.new("ShaderNodeMath")
    diff.operation = "SUBTRACT"
    links.new(n2.outputs["Fac"], diff.inputs[0])
    links.new(n1.outputs["Fac"], diff.inputs[1])
    lift = nodes.new("ShaderNodeMath")
    lift.operation = "MULTIPLY_ADD"
    lift.inputs[1].default_value = 6.0
    lift.inputs[2].default_value = 0.5
    links.new(diff.outputs[0], lift.inputs[0])
    links.new(lift.outputs[0], shade.inputs["Fac"])
    fade = nodes.new("ShaderNodeMath")          # clouds thin out towards the horizon
    fade.operation = "MULTIPLY"
    links.new(ramp.outputs["Color"], fade.inputs[0])
    zfade = nodes.new("ShaderNodeMapRange")
    zfade.inputs["From Min"].default_value = 0.02
    zfade.inputs["From Max"].default_value = 0.30
    zfade.clamp = True
    links.new(sep.outputs["Z"], zfade.inputs["Value"])
    links.new(zfade.outputs["Result"], fade.inputs[1])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs["Fac"].default_value = 1.0
    links.new(fade.outputs[0], mix.inputs["Fac"])
    links.new(sky.outputs["Color"], mix.inputs["Color1"])
    gain = nodes.new("ShaderNodeMixRGB")
    gain.blend_type = "MULTIPLY"
    gain.inputs["Fac"].default_value = 1.0
    gain.inputs["Color2"].default_value = (1.35, 1.35, 1.35, 1.0)
    links.new(shade.outputs["Color"], gain.inputs["Color1"])
    links.new(gain.outputs["Color"], mix.inputs["Color2"])
    links.new(mix.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], out.inputs["Surface"])

    # light rig: warm key from upper-right/behind (rim + long shadows), cool front fill, soft bounce
    def sun(name, direction_to_light, energy, color, angle_deg):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.color, d.angle = energy, color, math.radians(angle_deg)
        o = bpy.data.objects.new(name, d)
        sc.collection.objects.link(o)
        o.rotation_euler = (-Vector(direction_to_light)).to_track_quat("-Z", "Y").to_euler()
        return o
    az = math.radians(sun_az_deg)
    sun("Key", (math.sin(az) * 0.8, 0.55, 0.62), key_energy, (1.0, 0.86, 0.66), 2.5)
    sun("Fill", (-0.55, -0.80, 0.40), 1.15, (0.66, 0.78, 1.0), 25.0)
    sun("Warm", (0.30, -0.9, 0.18), 0.55, (1.0, 0.82, 0.62), 18.0)
    return w


# --------------------------------------------------------------------------------------------- materials
def mat_simple(name, color, rough=0.6, metal=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    return rc.make_textured_mat(name, None, tint=(*color, 1.0), roughness=rough, metallic=metal, ao_strength=0.0,
                                emission_color=emission, emission_strength=strength)


def mat_stripes(name, c1, c2, freq=8.0, axis="X"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.8
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = axis
    wave.inputs["Scale"].default_value = freq
    wave.inputs["Distortion"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = (*c1, 1.0)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (*c2, 1.0)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def mat_water(name="water", color=(0.05, 0.22, 0.34)):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = 0.06
    return m


def mat_terrain(name, haze=(0.46, 0.58, 0.80), snow=True, base=(0.17, 0.27, 0.13), rock=(0.36, 0.33, 0.38), haze_dist=760.0):
    """Height/slope/forest shaded terrain with camera-distance aerial perspective."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.95
    geo = nodes.new("ShaderNodeNewGeometry")
    pos = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Object"], sep.inputs["Vector"])
    nz = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Normal"], nz.inputs["Vector"])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.035
    noise.inputs["Detail"].default_value = 8.0
    links.new(pos.outputs["Object"], noise.inputs["Vector"])
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 0.35
    fine.inputs["Detail"].default_value = 6.0
    links.new(pos.outputs["Object"], fine.inputs["Vector"])
    # slope -> rock
    sl = nodes.new("ShaderNodeValToRGB")
    sl.color_ramp.elements[0].position = 0.60
    sl.color_ramp.elements[0].color = (0, 0, 0, 1)
    sl.color_ramp.elements[1].position = 0.82
    sl.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(nz.outputs["Z"], sl.inputs["Fac"])        # 1 = flat, 0 = vertical (ramp reversed below)
    inv = nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    links.new(sl.outputs["Color"], inv.inputs[1]) if False else None
    # colours
    grass = nodes.new("ShaderNodeValToRGB")
    grass.color_ramp.elements[0].color = (base[0] * 0.55, base[1] * 0.6, base[2] * 0.6, 1)
    grass.color_ramp.elements[1].color = (base[0] * 1.5, base[1] * 1.35, base[2] * 1.1, 1)
    links.new(noise.outputs["Fac"], grass.inputs["Fac"])
    rockc = nodes.new("ShaderNodeValToRGB")
    rockc.color_ramp.elements[0].color = (rock[0] * 0.6, rock[1] * 0.58, rock[2] * 0.62, 1)
    rockc.color_ramp.elements[1].color = (rock[0] * 1.3, rock[1] * 1.2, rock[2] * 1.2, 1)
    links.new(fine.outputs["Fac"], rockc.inputs["Fac"])
    mix_rock = nodes.new("ShaderNodeMixRGB")
    links.new(sl.outputs["Color"], mix_rock.inputs["Fac"])
    links.new(rockc.outputs["Color"], mix_rock.inputs["Color1"])   # steep -> rock
    links.new(grass.outputs["Color"], mix_rock.inputs["Color2"])
    last = mix_rock.outputs["Color"]
    if snow:
        sn = nodes.new("ShaderNodeMapRange")
        sn.inputs["From Min"].default_value = 70.0
        sn.inputs["From Max"].default_value = 95.0
        links.new(sep.outputs["Z"], sn.inputs["Value"])
        sn_m = nodes.new("ShaderNodeMath")
        sn_m.operation = "MULTIPLY"
        links.new(sn.outputs["Result"], sn_m.inputs[0])
        links.new(sl.outputs["Color"], sn_m.inputs[1]) if False else None
        sn_m.inputs[1].default_value = 1.0
        mix_s = nodes.new("ShaderNodeMixRGB")
        links.new(sn_m.outputs[0], mix_s.inputs["Fac"])
        links.new(last, mix_s.inputs["Color1"])
        mix_s.inputs["Color2"].default_value = (0.92, 0.94, 1.0, 1.0)
        last = mix_s.outputs["Color"]
    # aerial perspective
    cd = nodes.new("ShaderNodeCameraData")
    hz = nodes.new("ShaderNodeMapRange")
    hz.inputs["From Min"].default_value = 80.0
    hz.inputs["From Max"].default_value = haze_dist
    hz.inputs["To Max"].default_value = 0.88
    links.new(cd.outputs["View Z Depth"], hz.inputs["Value"])
    hmix = nodes.new("ShaderNodeMixRGB")
    links.new(hz.outputs["Result"], hmix.inputs["Fac"])
    links.new(last, hmix.inputs["Color1"])
    hmix.inputs["Color2"].default_value = (*haze, 1.0)
    links.new(hmix.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# --------------------------------------------------------------------------------------------- terrain
def _ridged(xs, ys, seed, octaves=7, base_freq=0.0035):
    rng = np.random.RandomState(seed)
    h = np.zeros_like(xs)
    amp = 1.0
    f = base_freq
    for _ in range(octaves):
        a = rng.rand() * math.tau
        px, py, ph = rng.rand() * 100, rng.rand() * 100, rng.rand() * math.tau
        u = (xs * math.cos(a) + ys * math.sin(a)) * f + px
        v = (-xs * math.sin(a) + ys * math.cos(a)) * f * 1.3 + py
        r = 1.0 - np.abs(np.sin(u * 2.3 + ph) * np.cos(v * 1.7 + ph * 0.6))
        h += amp * r * r
        amp *= 0.52
        f *= 2.03
    return h


def make_terrain(name, x0, x1, y0, y1, nx, ny, height_fn, mat, z_off=0.0):
    xs = np.linspace(x0, x1, nx)
    ys = np.linspace(y0, y1, ny)
    X, Y = np.meshgrid(xs, ys)
    Z = height_fn(X, Y) + z_off
    verts = [(float(X[j, i]), float(Y[j, i]), float(Z[j, i])) for j in range(ny) for i in range(nx)]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    scene().collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def make_plane(name, size_x, size_y, loc, mat):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (size_x, size_y, 1.0)
    ob.data.materials.append(mat)
    return ob


# --------------------------------------------------------------------------------------------- trees
def _obj_from_bm(bm, name, mats):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return me


def conifer_mesh(name, height, radius, tiers=9, seed=1, mats=None):
    rng = random.Random(seed)
    bm = bmesh.new()
    seg = 22
    trunk = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=radius * 0.10, radius2=radius * 0.035,
                                  depth=height * 0.96, matrix=Matrix.Translation((0, 0, height * 0.48)))
    for v in trunk["verts"]:
        for f in v.link_faces:
            f.material_index = 0
    z_start = height * 0.13
    for t in range(tiers):
        k = t / float(tiers - 1)
        zt = z_start + (height - z_start) * k
        top_z = zt + height * (0.16 - 0.06 * k)
        rr = radius * (1.0 - k) ** 0.85 * (0.95 + 0.1 * rng.random()) + radius * 0.06
        apex = bm.verts.new((rng.uniform(-0.02, 0.02) * radius, rng.uniform(-0.02, 0.02) * radius, top_z + 0.03 * height))
        for layer, (rs, dz) in enumerate(((1.0, 0.0), (0.62, -0.035 * height))):
            ring = []
            for j in range(seg):
                a = j / seg * math.tau + t * 0.7
                lobe = 1.0 + 0.16 * math.sin(a * 5 + t) + rng.uniform(-0.07, 0.07)
                droop = (0.07 * height * (0.5 + 0.5 * math.sin(a * 7 + t * 2))) * (1.0 - 0.5 * k) + (0.0 if layer == 0 else 0.0)
                ring.append(bm.verts.new((math.cos(a) * rr * rs * lobe, math.sin(a) * rr * rs * lobe, zt + dz - droop * (rs))))
            for j in range(seg):
                f = bm.faces.new((apex, ring[j], ring[(j + 1) % seg]))
                f.material_index = 1
    return _obj_from_bm(bm, name, mats or [])


def broadleaf_mesh(name, height, radius, seed=1, mats=None):
    rng = random.Random(seed)
    bm = bmesh.new()
    trunk = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=radius * 0.13, radius2=radius * 0.05,
                                  depth=height * 0.62, matrix=Matrix.Translation((0, 0, height * 0.31)))
    for v in trunk["verts"]:
        for f in v.link_faces:
            f.material_index = 0
    clumps = [(0, 0, height * 0.70, radius * 0.86)]
    for _ in range(6):
        a = rng.random() * math.tau
        r = radius * rng.uniform(0.35, 0.62)
        clumps.append((math.cos(a) * r, math.sin(a) * r, height * rng.uniform(0.52, 0.86), radius * rng.uniform(0.42, 0.6)))
    nz_seed = rng.random() * 50
    for (cx, cy, cz, cr) in clumps:
        res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=cr, matrix=Matrix.Translation((cx, cy, cz)))
        for v in res["verts"]:
            d = v.co - Vector((cx, cy, cz))
            n = math.sin(d.x * 3.1 + nz_seed) * math.cos(d.y * 2.7 + nz_seed * 0.7) * math.sin(d.z * 3.6 + 1.3)
            v.co += d.normalized() * cr * (0.22 * n + 0.08 * math.sin(d.x * 9 + d.z * 7 + nz_seed))
            for f in v.link_faces:
                f.material_index = 1
    return _obj_from_bm(bm, name, mats or [])


def scatter_instances(mesh_list, spots, parent_collection=None, rng=None, name="tree"):
    rng = rng or random.Random(5)
    out = []
    for i, (x, y, z, s) in enumerate(spots):
        me = mesh_list[rng.randrange(len(mesh_list))]
        ob = bpy.data.objects.new("%s_%d" % (name, i), me)
        ob.location = (x, y, z)
        ob.rotation_euler = (0, 0, rng.random() * math.tau)
        ob.scale = (s * rng.uniform(0.9, 1.1), s * rng.uniform(0.9, 1.1), s)
        (parent_collection or scene().collection).objects.link(ob)
        out.append(ob)
    return out


# --------------------------------------------------------------------------------------------- building toolkit
class Builder:
    """bmesh architecture kit.  Local frame: x right, y into the screen (front face = -y), z up, origin on the ground."""

    _uid = 0

    def __init__(self, bid, px, base_y, width_px, model_w):
        Builder._uid += 1
        self.id = "%s_%d" % (bid, Builder._uid)
        self.bid = bid
        wx, wy, d = px_to_world(px, base_y)
        self.s = width_px * d / F_PX / model_w
        self.pos = (wx, wy)
        self.depth = d
        self.bm = bmesh.new()
        self.mats = []
        self._mi = {}

    # ---- materials (texture tile size is given in MODEL units)
    def mi(self, key, tex=None, tint=(1, 1, 1), tile=1.6, **kw):
        if key in self._mi:
            return self._mi[key]
        sc = 1.0 / (tile * self.s)
        m = rc.make_textured_mat("%s_%s" % (key, self.id), tex, tint=(*tint, 1.0), scale=(sc, sc, sc), **kw)
        self.mats.append(m)
        self._mi[key] = len(self.mats) - 1
        return self._mi[key]

    def mat_obj(self, key, material):
        if key not in self._mi:
            self.mats.append(material)
            self._mi[key] = len(self.mats) - 1
        return self._mi[key]

    def _tag(self, verts, mi):
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mi

    def _xf(self, x, y, z, rz=0.0, ry=0.0, sx=1.0, sy=1.0, sz=1.0):
        return (Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y")
                @ Matrix.Diagonal((sx, sy, sz, 1.0)))

    def box(self, cx, cy, z0, w, d, h, mi, rz=0.0, ry=0.0):
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=self._xf(cx, cy, z0 + h / 2.0, rz, ry, w, d, h))
        self._tag(r["verts"], mi)
        return r["verts"]

    def cyl(self, cx, cy, z0, r, h, mi, seg=20, r2=None, rz=0.0):
        r2 = r if r2 is None else r2
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r2,
                                    depth=h, matrix=self._xf(cx, cy, z0 + h / 2.0, rz))
        self._tag(res["verts"], mi)
        return res["verts"]

    def sphere(self, cx, cy, cz, r, mi, sub=3, sx=1.0, sy=1.0, sz=1.0):
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r, matrix=self._xf(cx, cy, cz, 0, 0, sx, sy, sz))
        self._tag(res["verts"], mi)
        return res["verts"]

    def prism(self, pts, y0, y1, mi, cx=0.0, cy=0.0, rot=0.0):
        v0 = [self.bm.verts.new((x, y0, z)) for x, z in pts]
        v1 = [self.bm.verts.new((x, y1, z)) for x, z in pts]
        n = len(pts)
        faces = [self.bm.faces.new(v0), self.bm.faces.new(v1[::-1])]
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new((v0[i], v0[j], v1[j], v1[i])))
        for f in faces:
            f.material_index = mi
        if rot:
            bmesh.ops.rotate(self.bm, cent=(cx, cy, 0.0), matrix=Matrix.Rotation(rot, 3, "Z"), verts=v0 + v1)
        return v0 + v1

    def gable_roof(self, cx, cy, z0, w, d, rise, over, thick, roof_mi, wall_mi=None, rot=0.0, end_over=0.25):
        hw = w / 2.0 + over
        pts = [(cx - hw, z0 - thick), (cx - hw, z0), (cx, z0 + rise), (cx + hw, z0), (cx + hw, z0 - thick), (cx, z0 + rise - thick * 1.2)]
        self.prism(pts, cy - d / 2.0 - end_over, cy + d / 2.0 + end_over, roof_mi, cx, cy, rot)
        if wall_mi is not None:
            tri = [(cx - w / 2.0 + 0.01, z0 - 0.02), (cx, z0 + rise - thick * 1.25), (cx + w / 2.0 - 0.01, z0 - 0.02)]
            self.prism(tri, cy - d / 2.0, cy + d / 2.0, wall_mi, cx, cy, rot)
        # ridge cap
        rv = self.box(cx, cy, z0 + rise - thick * 0.9, 0.22, d + end_over * 2 + 0.05, 0.16, roof_mi)
        if rot:
            bmesh.ops.rotate(self.bm, cent=(cx, cy, 0.0), matrix=Matrix.Rotation(rot, 3, "Z"), verts=rv)

    def hip_roof(self, cx, cy, z0, w, d, rise, over, mi, seg_base=4, rz=0.0):
        """Pyramid/hip roof (square or rectangular), welded."""
        hw, hd = w / 2.0 + over, d / 2.0 + over
        c = [(cx - hw, cy - hd, z0), (cx + hw, cy - hd, z0), (cx + hw, cy + hd, z0), (cx - hw, cy + hd, z0)]
        top = self.bm.verts.new((cx, cy, z0 + rise))
        vs = [self.bm.verts.new(p) for p in c]
        for i in range(4):
            f = self.bm.faces.new((vs[i], vs[(i + 1) % 4], top))
            f.material_index = mi
        f = self.bm.faces.new(vs[::-1])
        f.material_index = mi

    def cone(self, cx, cy, z0, r, h, mi, seg=20, flare=1.0):
        """Conical roof with a slight eave flare (two-ring profile)."""
        ring0 = [self.bm.verts.new((cx + math.cos(i / seg * math.tau) * r * flare, cy + math.sin(i / seg * math.tau) * r * flare, z0 - h * 0.04)) for i in range(seg)]
        ring1 = [self.bm.verts.new((cx + math.cos(i / seg * math.tau) * r * 0.80, cy + math.sin(i / seg * math.tau) * r * 0.80, z0 + h * 0.22)) for i in range(seg)]
        apex = self.bm.verts.new((cx, cy, z0 + h))
        for i in range(seg):
            j = (i + 1) % seg
            f = self.bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
            f.material_index = mi
            f2 = self.bm.faces.new((ring1[i], ring1[j], apex))
            f2.material_index = mi
        f3 = self.bm.faces.new(ring0[::-1])
        f3.material_index = mi

    def crenellate(self, cx, cy, z, r, n, mw, mh, mi, ring=True, w=None, d=None):
        if ring:
            for i in range(n):
                a = i / n * math.tau
                self.box(cx + math.cos(a) * r, cy + math.sin(a) * r, z, mw, mw * 0.8, mh, mi, rz=a + math.pi / 2)

    def flag(self, x, y, z, w, h, mi, pole_mi, wave=0.12, phase=0.0, pole_h=None):
        pole_h = pole_h or h * 2.4
        self.cyl(x, y, z, 0.035, pole_h, pole_mi, seg=8)
        self.sphere(x, y, z + pole_h + 0.03, 0.06, pole_mi, sub=2)
        n = 8
        top = z + pole_h - 0.1
        cols = []
        for i in range(n + 1):
            u = i / n
            yy = y + math.sin(u * 5.0 + phase) * wave * u
            cols.append((self.bm.verts.new((x + 0.04 + u * w, yy, top)), self.bm.verts.new((x + 0.04 + u * w, yy, top - h * (1 - 0.35 * u)))))
        for i in range(n):
            f = self.bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
            f.material_index = mi

    def window(self, x, yface, z, w, h, frame_mi, glass_mi, shutter_mi=None, arched=False, side=-1):
        o = 0.05 * side
        self.box(x, yface + o * 0.6, z - 0.08, w + 0.2, 0.09, h + 0.16, frame_mi)
        self.box(x, yface + o * 1.5, z, w, 0.03, h, glass_mi)
        self.box(x, yface + o * 2.0, z + h / 2 - 0.02, w + 0.04, 0.03, 0.04, frame_mi)
        self.box(x, yface + o * 2.0, z, 0.04, 0.03, h, frame_mi)
        self.box(x, yface + o * 3.0, z - 0.1, w + 0.34, 0.12, 0.09, frame_mi)     # sill
        if shutter_mi is not None:
            for sx in (-1, 1):
                self.box(x + sx * (w / 2 + 0.2), yface + o * 1.2, z - 0.04, 0.18, 0.04, h + 0.08, shutter_mi)

    def door(self, x, yface, w, h, door_mi, frame_mi, side=-1):
        o = 0.05 * side
        self.box(x, yface + o * 0.8, 0.0, w + 0.3, 0.10, h + 0.14, frame_mi)
        self.box(x, yface + o * 1.7, 0.0, w, 0.06, h, door_mi)
        self.box(x + w * 0.28, yface + o * 2.6, h * 0.45, 0.07, 0.05, 0.07, frame_mi)

    def timber_front(self, x0, x1, z0, z1, yface, beam_mi, step=1.25, side=-1):
        o = 0.045 * side
        self.box((x0 + x1) / 2, yface + o, z0, x1 - x0, 0.06, 0.12, beam_mi)
        self.box((x0 + x1) / 2, yface + o, z1 - 0.12, x1 - x0, 0.06, 0.12, beam_mi)
        n = max(2, int((x1 - x0) / step))
        for i in range(n + 1):
            xx = x0 + (x1 - x0) * i / n
            self.box(xx, yface + o, z0, 0.12, 0.06, z1 - z0, beam_mi)
        for i in range(n):
            xa = x0 + (x1 - x0) * (i + 0.5) / n
            dxs = (x1 - x0) / n
            ry = math.atan2(dxs, (z1 - z0)) * (1 if i % 2 == 0 else -1)
            ln = math.hypot(z1 - z0, dxs) * 0.96
            self.box(xa, yface + o * 1.1, (z0 + z1) / 2 - ln / 2, 0.10, 0.05, ln, beam_mi, ry=ry)

    def barrel(self, x, y, mi, band_mi, r=0.28, h=0.6):
        self.cyl(x, y, 0.0, r, h, mi, seg=14, r2=r)
        self.cyl(x, y, h * 0.2, r * 1.04, 0.05, band_mi, seg=14)
        self.cyl(x, y, h * 0.75, r * 1.04, 0.05, band_mi, seg=14)

    # ---- finish
    def finish(self, name, collection=None, bevel=0.025, shift_z=0.0):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.scale(bm, vec=(self.s, self.s, self.s), space=Matrix.Identity(4), verts=bm.verts[:])
        bmesh.ops.translate(bm, vec=(self.pos[0], self.pos[1], shift_z), verts=bm.verts[:])
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = False
        ob = bpy.data.objects.new(name, me)
        (collection or scene().collection).objects.link(ob)
        if bevel:
            md = ob.modifiers.new("Bevel", "BEVEL")
            md.width = bevel * self.s
            md.segments = 2
            md.limit_method = "ANGLE"
            md.angle_limit = math.radians(35)
        return ob
