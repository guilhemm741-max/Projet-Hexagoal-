"""Test de la chaîne Blender (bpy, sans interface) : logo texte métallique.
Usage : python3 blender/test_logo_metal.py out/logo-metal.png
"""
import sys, math, bpy

out = sys.argv[-1] if sys.argv[-1].endswith('.png') else 'out/logo-metal.png'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Texte 3D biseauté
bpy.ops.object.text_add(location=(0, 0, 0))
txt = bpy.context.object
txt.data.body = 'HEXAGOAL'
txt.data.align_x = 'CENTER'
txt.data.align_y = 'CENTER'
txt.data.extrude = 0.12
txt.data.bevel_depth = 0.02
txt.data.bevel_resolution = 4
txt.rotation_euler = (math.radians(90), 0, 0)

# Matériau or métallique
mat = bpy.data.materials.new('OrMetal')
mat.use_nodes = True
bsdf = mat.node_tree.nodes['Principled BSDF']
bsdf.inputs['Base Color'].default_value = (0.95, 0.72, 0.15, 1)
bsdf.inputs['Metallic'].default_value = 1.0
bsdf.inputs['Roughness'].default_value = 0.22
txt.data.materials.append(mat)

# Monde sombre + éclairage trois points
world = bpy.data.worlds.new('Monde')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.01, 0.02, 0.05, 1)
scene.world = world
for name, loc, energy, color in [
    ('Key', (4, -5, 4), 900, (1, 0.95, 0.9)),
    ('Fill', (-5, -4, 1), 300, (0.5, 0.65, 1)),
    ('Rim', (0, 4, 3), 700, (1, 1, 1)),
]:
    light = bpy.data.lights.new(name, 'AREA')
    light.energy = energy
    light.color = color
    light.size = 3
    ob = bpy.data.objects.new(name, light)
    ob.location = loc
    scene.collection.objects.link(ob)
    ob.rotation_euler = (0, 0, 0)
    c = ob.constraints.new('TRACK_TO')
    c.target = txt

cam_data = bpy.data.cameras.new('Cam')
cam = bpy.data.objects.new('Cam', cam_data)
cam.location = (0, -9, 0.6)
scene.collection.objects.link(cam)
c = cam.constraints.new('TRACK_TO')
c.target = txt
scene.camera = cam

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print('OK', out)
