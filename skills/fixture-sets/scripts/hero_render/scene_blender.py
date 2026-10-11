"""Blender: a printed part as a monument, in black glass, at dusk.

Run by render.py, which prepares the mesh and passes:

    Blender -b -P scene_blender.py -- <mesh.ply> <out.png> <width> <height>
        <samples> <face_y> <floor_y> <cx> <cy> <tall_mm> <height_m>

The mesh is in millimetres, standing, its main face pointing -y (toward
the camera). face_y / floor_y are that face and the floors of its relief -
both "nan" when the part has no relief, and then nothing glows. cx/cy is
the centre of the whole export, tall_mm the main body's height, height_m
what that height becomes. Every
look - exposure, haze, glow, flare, orbit - has a default here that is the
one settled on; each can be overridden from the environment (EXPO, HAZE,
GLOW, ORBIT, PEEK, SKY) for a variant without editing anything.

WHAT MAKES IT 200 M: the camera at eye height looking up, so the top
converges away; haze that thins with height; and a few people for the eye
to measure by. WHAT MAKES IT OBSIDIAN: near-black glass with a rippled,
faintly iridescent coat. THE FLARE: the sun is FOUND, by rays swept along
its elevation until they stop hitting stone, and set just past that edge so
the monolith clips the disc into a starburst.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
PLY, OUT = argv[0], argv[1]
W, H, SAMPLES = int(argv[2]), int(argv[3]), int(argv[4])

FACE_Y, FLOOR_Y = float(argv[5]), float(argv[6])   # mm
CX, CY = float(argv[7]), float(argv[8])            # mm
TALL_MM = float(argv[9])                           # the main body, standing
HEIGHT_M = float(argv[10]) if len(argv) > 10 else 200.0
SCALE = HEIGHT_M / TALL_MM         # mm -> monument metres
GLOW_ON = FACE_Y == FACE_Y         # nan != nan: no relief, no glow

SUN_ELEV = 16.0                    # degrees

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.cycles.volume_step_rate = 4.0
sc.cycles.max_bounces = 8
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = "GPU"
    print("  device: Metal GPU")
except Exception as e:
    print("  device: CPU", e)
for vt, look in (("AgX", "AgX - Punchy"), ("AgX", "Punchy"), ("Filmic", "High Contrast")):
    try:
        sc.view_settings.view_transform = vt
        sc.view_settings.look = look
        print("  colour:", vt, look)
        break
    except Exception:
        continue
sc.view_settings.exposure = float(os.environ.get("EXPO", "-1.6"))

# ---------------------------------------------------------------- the monument
bpy.ops.wm.ply_import(filepath=PLY)
mono = bpy.context.selected_objects[0]
mono.name = "monument"
mono.scale = (SCALE,) * 3
mono.location = (-CX * SCALE, -CY * SCALE, 0.0)
bpy.ops.object.shade_flat()

obs = bpy.data.materials.new("obsidian")
obs.use_nodes = True
nt = obs.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Base Color"].default_value = (0.006, 0.0055, 0.007, 1)
bsdf.inputs["Roughness"].default_value = 0.07
bsdf.inputs["IOR"].default_value = 1.49
for name, v in (("Coat Weight", 0.35), ("Coat Roughness", 0.02),
                ("Thin Film Thickness", 420.0), ("Thin Film IOR", 1.55),
                ("Specular IOR Level", 0.45)):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = v
# conchoidal ripple in the gloss - knapped glass, not plastic
tc = nt.nodes.new("ShaderNodeTexCoord")
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 0.08
noise.inputs["Detail"].default_value = 6.0
nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
rmap = nt.nodes.new("ShaderNodeMapRange")
rmap.inputs["To Min"].default_value = 0.04
rmap.inputs["To Max"].default_value = 0.16
nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.08
nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

# THE GLYPHS GLOW: the engraved floors, found by where they are - the plane
# 0.9 mm behind the face, facing the viewer - in the mesh's own millimetres
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"
gt.inputs[1].default_value = FACE_Y + 0.3
lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"
lt.inputs[1].default_value = FLOOR_Y + 0.25
nt.links.new(sep.outputs["Y"], gt.inputs[0])
nt.links.new(sep.outputs["Y"], lt.inputs[0])
band = nt.nodes.new("ShaderNodeMath"); band.operation = "MULTIPLY"
nt.links.new(gt.outputs[0], band.inputs[0])
nt.links.new(lt.outputs[0], band.inputs[1])
geo = nt.nodes.new("ShaderNodeNewGeometry")
nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
# the floor faces -y in object space: use the object-space normal
vt = nt.nodes.new("ShaderNodeVectorTransform")
vt.vector_type = "NORMAL"; vt.convert_from = "WORLD"; vt.convert_to = "OBJECT"
nt.links.new(geo.outputs["Normal"], vt.inputs["Vector"])
nt.links.new(vt.outputs["Vector"], nsep.inputs["Vector"])
facing = nt.nodes.new("ShaderNodeMath"); facing.operation = "LESS_THAN"
facing.inputs[1].default_value = -0.6
nt.links.new(nsep.outputs["Y"], facing.inputs[0])
mask = nt.nodes.new("ShaderNodeMath"); mask.operation = "MULTIPLY"
nt.links.new(band.outputs[0], mask.inputs[0])
nt.links.new(facing.outputs[0], mask.inputs[1])
glow = nt.nodes.new("ShaderNodeEmission")
glow.inputs["Color"].default_value = (1.0, 0.42, 0.08, 1)
glow.inputs["Strength"].default_value = float(os.environ.get("GLOW", "3.0"))
mix = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(mask.outputs[0], mix.inputs["Fac"])
nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
nt.links.new(glow.outputs["Emission"], mix.inputs[2])
if GLOW_ON:
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
else:
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
mono.data.materials.append(obs)

# ---------------------------------------------------------------- the desert
bpy.ops.mesh.primitive_plane_add(size=12000, location=(0, 0, 0))
ground = bpy.context.object
sand = bpy.data.materials.new("sand")
sand.use_nodes = True
gn = sand.node_tree
gb = gn.nodes["Principled BSDF"]
gb.inputs["Base Color"].default_value = (0.42, 0.29, 0.17, 1)
gb.inputs["Roughness"].default_value = 0.92
gtc = gn.nodes.new("ShaderNodeTexCoord")
gnoise = gn.nodes.new("ShaderNodeTexNoise")
gnoise.inputs["Scale"].default_value = 0.02
gnoise.inputs["Detail"].default_value = 8.0
gn.links.new(gtc.outputs["Object"], gnoise.inputs["Vector"])
gbump = gn.nodes.new("ShaderNodeBump")
gbump.inputs["Strength"].default_value = 0.35
gn.links.new(gnoise.outputs["Fac"], gbump.inputs["Height"])
gn.links.new(gbump.outputs["Normal"], gb.inputs["Normal"])
ground.data.materials.append(sand)

# ---------------------------------------------------------------- the camera
# OFF THE FACE by ORBIT, to the left - "viewing it from the side a bit more".
# The slab shows its thickness, and whatever stands on it spreads out in
# depth instead of lining up behind itself.
ORBIT = math.radians(float(os.environ.get("ORBIT", "0")))   # head-on
RADIUS = 270.0 * HEIGHT_M / 200.0
cam_loc = Vector((-RADIUS * math.sin(ORBIT), -RADIUS * math.cos(ORBIT), 1.7))
target = Vector((0.0, 0.0, 1.7 + math.tan(math.radians(21.0)) * RADIUS))
bpy.ops.object.camera_add(location=cam_loc)
cam = bpy.context.object
cam.data.lens = 20
cam.data.sensor_width = 36
cam.rotation_euler = (target - cam_loc).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam
bpy.context.view_layer.update()

# ---------------------------------------------------------------- the sun
# FOUND, not placed: rays from the camera swept rightwards along the sun's
# elevation until they stop hitting the monument. The sun goes just past
# that edge, so the stone clips the disc and the flare bursts off the edge.
fwd = target - cam_loc
heading = math.atan2(fwd.x, fwd.y)          # from +y toward +x
el = math.radians(SUN_ELEV)
dg = bpy.context.evaluated_depsgraph_get()
edge, seen = None, False
for i in range(0, 1600):
    a_ = heading + math.radians(i * 0.04)
    d = Vector((math.sin(a_) * math.cos(el), math.cos(a_) * math.cos(el),
                math.sin(el)))
    hit = sc.ray_cast(dg, cam_loc, d)[0]
    if hit:
        seen = True
    elif seen:
        edge = a_
        break
az = (edge if edge is not None else heading + math.radians(25)) \
    + math.radians(float(os.environ.get("PEEK", "0.35")))
print(f"  monolith edge at {math.degrees(edge - heading) if edge else -1:.2f} deg right "
      f"of centre; sun at {math.degrees(az):.2f} deg from +y")
to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el),
                 math.sin(el)))
bpy.ops.object.light_add(type="SUN")
sun = bpy.context.object
sun.data.energy = 3.2
sun.data.angle = math.radians(0.6)
sun.data.color = (1.0, 0.78, 0.55)
sun.rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()

# ---------------------------------------------------------------- the people
# what makes it 200 m: someone standing next to it. Placed along the line of
# sight, so they stay in frame whatever the orbit.
dark = bpy.data.materials.new("cloth")
dark.use_nodes = True
dark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.08, 0.06, 0.05, 1)
flat = Vector((fwd.x, fwd.y, 0.0)).normalized()
side = Vector((flat.y, -flat.x, 0.0))          # to the right of the view
people = []
for dist, off, n in ((58.0, -9.0, 3), (140.0, -22.0, 2), (150.0, 30.0, 1),
                     (225.0, -48.0, 2), (232.0, 14.0, 1)):
    base = cam_loc + flat * dist + side * off
    for j in range(n):
        people.append((base.x + j * 2.3, base.y + (j % 2) * 1.6, (j - 1) * 0.3))
for x, y, lean in people:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.24, depth=1.45,
                                        location=(x, y, 0.75))
    body = bpy.context.object
    body.rotation_euler = (0, lean * 0.1, 0)
    body.data.materials.append(dark)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(x, y, 1.62))
    bpy.context.object.data.materials.append(dark)

# ---------------------------------------------------------------- the air
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 700))
air = bpy.context.object
air.scale = (2600, 2600, 1400)
haze = bpy.data.materials.new("haze")
haze.use_nodes = True
hn = haze.node_tree
hn.nodes.clear()
hout = hn.nodes.new("ShaderNodeOutputMaterial")
vol = hn.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Anisotropy"].default_value = 0.75
vol.inputs["Color"].default_value = (1.0, 0.86, 0.7, 1)
# AIR THINS WITH HEIGHT: density falls off exp(-z / 140 m), so the haze sits
# on the desert, the monument's top stands above most of it - which is what
# makes the top read as far away - and the box's lid is invisible
hgeo = hn.nodes.new("ShaderNodeNewGeometry")
hsep = hn.nodes.new("ShaderNodeSeparateXYZ")
hn.links.new(hgeo.outputs["Position"], hsep.inputs["Vector"])
hdiv = hn.nodes.new("ShaderNodeMath"); hdiv.operation = "MULTIPLY"
hdiv.inputs[1].default_value = -1.0 / 140.0
hn.links.new(hsep.outputs["Z"], hdiv.inputs[0])
hexp = hn.nodes.new("ShaderNodeMath"); hexp.operation = "EXPONENT"
hn.links.new(hdiv.outputs[0], hexp.inputs[0])
hden = hn.nodes.new("ShaderNodeMath"); hden.operation = "MULTIPLY"
hden.inputs[1].default_value = 0.00042 * float(os.environ.get("HAZE", "0.45"))
hn.links.new(hexp.outputs[0], hden.inputs[0])
hn.links.new(hden.outputs[0], vol.inputs["Density"])
hn.links.new(vol.outputs["Volume"], hout.inputs["Volume"])
air.data.materials.append(haze)

world = bpy.data.worlds.new("dusk")
sc.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
wout = wn.nodes.new("ShaderNodeOutputWorld")
bg = wn.nodes.new("ShaderNodeBackground")
sky = wn.nodes.new("ShaderNodeTexSky")
used = None
for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
    try:
        sky.sky_type = t
        used = t
        break
    except Exception:
        continue
print("  sky:", used)
sky.sun_elevation = el
# THE SKY'S OWN AZIMUTH (Blender 5, multiple scattering): rotation 0 puts
# its sun dead ahead along +y - found by rendering a panorama - and positive
# turns it to the right (+x), the same sense as `az`, so they are the same
# number. The Sun lamp above is aimed by vector and needs no convention.
sky.sun_rotation = az
for name, v in (("altitude", 0.0), ("air_density", 1.6), ("dust_density", 4.5),
                ("ozone_density", 1.0), ("sun_intensity", 1.0),
                ("sun_size", math.radians(1.2))):
    try:
        setattr(sky, name, v)
    except Exception:
        pass
bg.inputs["Strength"].default_value = float(os.environ.get("SKY", "0.35"))
wn.links.new(sky.outputs["Color"], bg.inputs["Color"])
wn.links.new(bg.outputs["Background"], wout.inputs["Surface"])

# ---------------------------------------------------------------- the flare
def comp_tree():
    if hasattr(sc, "compositing_node_group"):          # Blender 5
        ng = bpy.data.node_groups.new("flare", "CompositorNodeTree")
        sc.compositing_node_group = ng
        try:
            ng.interface.new_socket("Image", in_out="OUTPUT",
                                    socket_type="NodeSocketColor")
        except Exception:
            pass
        return ng, "group"
    sc.use_nodes = True
    return sc.node_tree, "scene"


try:
    ct, kind = comp_tree()
    for n in list(ct.nodes):
        ct.nodes.remove(n)
    rl = ct.nodes.new("CompositorNodeRLayers")
    last = rl.outputs["Image"]

    def glare(kind_, **kw):
        """Blender 5's Glare takes everything as input sockets, by name."""
        global last
        g = ct.nodes.new("CompositorNodeGlare")
        g.inputs["Type"].default_value = kind_
        for k, v in kw.items():
            g.inputs[k].default_value = v
        ct.links.new(last, g.inputs["Image"])
        last = g.outputs[0]
        return g

    q = "High"
    glare("Bloom", Quality=q, Threshold=3.0, Strength=0.12, Size=0.40)
    glare("Ghosts", Quality=q, Threshold=9.0, Strength=0.24, Iterations=4,
          **{"Color Modulation": 0.65})
    glare("Streaks", Quality=q, Threshold=12.0, Strength=0.22, Streaks=6,
          Fade=0.93, Iterations=4,
          **{"Streaks Angle": math.radians(14)})
    try:
        ld = ct.nodes.new("CompositorNodeLensdist")
        ct.links.new(last, ld.inputs[0])
        for nm, v in (("Dispersion", 0.012), ("Distortion", -0.015)):
            if nm in ld.inputs:
                ld.inputs[nm].default_value = v
        last = ld.outputs[0]
    except Exception as e:
        print("  no lens distortion:", e)
    if kind == "group":
        go = ct.nodes.new("NodeGroupOutput")
        ct.links.new(last, go.inputs[0])
    else:
        co = ct.nodes.new("CompositorNodeComposite")
        ct.links.new(last, co.inputs[0])
    print("  compositor:", kind)
except Exception as e:
    print("  COMPOSITOR FAILED:", e)

sc.render.filepath = OUT
sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)
print("  wrote", OUT)
