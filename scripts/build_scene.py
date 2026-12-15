"""Assemble and save the editable six-second Blender scene."""
import argparse
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from animate_character import BOWL_CENTER, END, FPS, START, STILL_FRAMES, TOUCH, WATER_HEIGHT
from animate_character import WATER_RADIUS, diagnostics, pose
from create_character import costume, import_character, youth
from rig_character import make_rig

MODES = {"draft":(360,640,3,.19), "preview":(720,1280,8,.13),
         "final":(1080,1920,12,.10)}


def surface(name,color,rough=.55,metal=0,grain=None):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color,1)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color,1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    if grain:
        scale, stretch = grain
        coordinates = tree.nodes.new("ShaderNodeTexCoord")
        vector = tree.nodes.new("ShaderNodeVectorMath")
        vector.operation = "MULTIPLY"
        vector.inputs[1].default_value = stretch
        tree.links.new(coordinates.outputs["Object"],vector.inputs[0])
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 2
        tree.links.new(vector.outputs["Vector"],noise.inputs["Vector"])
        tones = tree.nodes.new("ShaderNodeValToRGB")
        tones.color_ramp.elements[0].color = tuple(x*.48 for x in color)+(1,)
        tones.color_ramp.elements[1].color = tuple(min(1,x*1.31) for x in color)+(1,)
        tree.links.new(noise.outputs["Fac"],tones.inputs[0])
        tree.links.new(tones.outputs[0],shader.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .22
        bump.inputs["Distance"].default_value = .011
        tree.links.new(noise.outputs["Fac"],bump.inputs["Height"])
        tree.links.new(bump.outputs[0],shader.inputs["Normal"])
    return mat


def box(name,loc,size,mat,bevel=.008):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    obj = bpy.context.object
    obj.name = name
    for v in obj.data.vertices:
        for i in range(3):
            v.co[i] *= size[i]
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rounded joinery","BEVEL")
        mod.width,mod.segments = bevel,2
        normals = obj.modifiers.new("Weighted surface normals","WEIGHTED_NORMAL")
        normals.keep_sharp = True
    return obj


def rod(name,a,b,width,mat,depth=None):
    a,b = Vector(a),Vector(b)
    ob = box(name,(a+b)*.5,(width,depth or width,(b-a).length),mat,.004)
    ob.rotation_euler = (b-a).to_track_quat("Z","Y").to_euler()
    return ob


def lathe(name,center,profile,materials,n=96):
    vertices = [(r*math.cos(i*math.tau/n),r*math.sin(i*math.tau/n),z)
                for r,z,_ in profile for i in range(n)]
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
             for j in range(len(profile)-1) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (*center,0)
    for mat in materials:
        mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.material_index = profile[poly.index//n][2]
        poly.use_smooth = True
    return obj


def hall():
    palette = {
        "oak":surface("Red cedar · long grain",(.159,.073,.043),.51,grain=(7,(3.7,4,.20))),
        "dark":surface("Stained wooden joinery",(.052,.033,.034),.46,grain=(5,(2,2,.37))),
        "red":surface("Weathered cinnabar lacquer",(.225,.063,.043),.46,grain=(12,(3,3,.25))),
        "mortar":surface("Blue-gray mortar",(.089,.109,.112),.8),
        "jade":surface("Dark green stone",(.043,.104,.102),.50,grain=(8,(1,1,1))),
        "plaster":surface("Cool gray plaster",(.172,.198,.194),.87,grain=(4,(1,1,1))),
        "brass":surface("Old brass · architectural inlays",(.39,.247,.100),.31,.68),
        "paper":surface("Golden mulberry paper",(.75,.48,.21),.69),
    }
    p = palette
    area_paper = p["paper"].node_tree.nodes.get("Principled BSDF")
    area_paper.inputs["Emission Color"].default_value = (.74,.49,.24,1)
    area_paper.inputs["Emission Strength"].default_value = 1.45
    box("Hall foundation",(0,0,-.065),(6.6,7,.128),p["mortar"],.04)
    tiles = [surface(f"Slate tile · {i}",c,.69,grain=(9,(1,1.2,1))) for i,c in
             enumerate(((.213,.24,.237),(.243,.257,.243),(.200,.217,.220),
                        (.245,.245,.219),(.180,.207,.213),(.229,.239,.229)))]
    rng=random.Random(72)
    for i in range(-5,6):
        for j in range(-6,7):
            box("Dressed slate flagstone",(i*.495+(j%2)*.2475,j*.46,-.023),
                (.485,.450,.047),rng.choice(tiles),.006)
    for x in (-.67,.60):
        box("Processional border",(x,0,.002),(.039,4.22,.007),p["jade"],.001)
        width=.016
        box("Brass floor inlay",(x-.022,0,.004),(width,4.22,.005),p["brass"],.001)

    for y in (-2.8,-1.51,-.22,1.07,2.36):
        x=-1.64
        box("Stone pillar footing",(x,y,.077),(.31,.31,.155),p["jade"],.024)
        box("Bronze-shod pillar base",(x,y,.176),(.26,.26,.037),p["brass"],.009)
        box("Cinnabar cedar pillar",(x,y,1.44),(.208,.215,2.51),p["red"],.028)
        for z,width in ((.26,.238),(2.37,.255),(2.46,.31),(2.58,.36)):
            box("Pillar collar",(x,y,z),(width,width,.065),p["oak"],.012)
        for sign in (-1,1):
            rod("Angled dougong brace",(x,y,2.29),(x+.01,y+sign*.33,2.57),.093,p["dark"],.12)
    for z, height in ((.38,.105),(2.28,.116),(2.68,.15)):
        box("Longitudinal tie beam",(-1.67,-.22,z),(.23,5.58,height),p["dark"],.021)
    for y in (-2.15,-.86,.43,1.72):
        x=-1.75
        box("Window lower plaster panel",(x-.05,y,.274),(.094,1.1,.41),p["plaster"],.014)
        box("Paper screen luminous panel",(x-.064,y,1.35),(.033,1.045,1.66),p["paper"],.004)
        for dy in (-.553,.553):
            box("Window jamb",(x,y+dy,1.35),(.105,.073,1.79),p["dark"],.009)
        for z in (.496,.553,2.148,2.205):
            box("Carved window rail",(x,y,z),(.118,1.16,.05),p["oak"],.006)
        for dy in (-.37,-.185,0,.185,.37):
            box("Screen mullion",(x+.018,y+dy,1.35),(.038,.022,1.61),p["dark"],.002)
        for z in (.78,1.06,1.37,1.68,1.96):
            box("Screen crosspiece",(x+.018,y,z),(.044,1.083,.021),p["dark"],.003)
        for z in (.78,1.96):
            for sign in (-1,1):
                rod("Diamond lattice spear",(x+.043,y-.12,z),(x+.043,y,z+sign*.13),.016,p["oak"])
                rod("Diamond lattice spear",(x+.043,y,z+sign*.13),(x+.043,y+.12,z),.016,p["oak"])
    box("Far wall",(.05,-2.73,1.53),(3.4,.12,3.06),p["plaster"],.019)
    for x in (-1.3,-.42,.42,1.3):
        box("Far wall timber post",(x,-2.64,1.51),(.086,.125,3.02),p["oak"],.012)
    for z in (.24, 2.24, 2.54,2.71):
        box("Far wall split rail",(0,-2.65,z),(3.5,.125,.075),p["dark"],.008)
    for y in (-2.51,-1.50,-.48,.54,1.56):
        box("Exposed ceiling beam",(.10,y,2.75),(3.46,.162,.173),p["dark"],.012)
    return p


def offering(p):
    x,y = BOWL_CENTER
    bronze = surface("Hammered honey bronze",(.53,.274,.107),.28,.73,grain=(37,(1,1,1)))
    tarnish = surface("Bronze recesses · patina",(.112,.113,.067),.38,.65,grain=(20,(1,1,1)))
    bright = surface("Polished chased bronze",(.73,.397,.145),.23,.76)
    stone = surface("Carved blue-green altar stone",(.080,.129,.128),.51,grain=(12,(1,1,1)))
    wood = p["dark"]
    brass = p["brass"]
    box("Ceremonial low dais",(x,y+.023,.037),(.484,.372,.078),stone,.030)
    box("Altar stepped foot",(x,y+.020,.086),(.411,.350,.048),stone,.015)
    for dx in (-.154,.154):
        for dy in (-.137,.137):
            rod("Carved altar leg",(x+dx,y+dy,.111),(x+dx*.81,y+dy*.81,.489),.062,wood,.062)
            box("Capped altar foot",(x+dx,y+dy,.122),(.075,.075,.028),brass,.005)
    box("Altar apron",(x,y,.447),(.376,.327,.075),wood,.018)
    box("Altar band inlay",(x,y,.471),(.386,.336,.013),brass,.006)
    box("Altar stone tabletop",(x,y,.498),(.419,.364,.040),stone,.016)
    box("Silk mat under offering",(x,y,.522),(.304,.273,.013),p["red"],.008)
    profile = [(.002,.495,0),(.074,.495,1),(.085,.501,2),(.087,.510,0),
               (.073,.518,0),(.052,.530,1),(.055,.539,2),(.077,.544,0),
               (.110,.553,0),(.134,.574,0),(.153,.602,0),(.169,.631,1),
               (.176,.650,2),(.181,.666,2),(.181,.673,0),(.176,.677,2),
               (.169,.675,2),(.166,.664,0),(.155,.627,0),(.140,.595,0),
               (.111,.569,0),(.072,.553,0),(.002,.547,0)]
    lathe("Ritual bowl · spun and chased bronze",(x,y),[(r,z+.034,i) for r,z,i in profile],[bronze,tarnish,bright])
    decorations = [(.146,.588),(.155,.600),(.162,.611),(.168,.623)]
    for i in range(34):
        a = math.tau*i/34
        def mark(dr,z,da=0):
            return (x+dr*math.cos(a+da),y+dr*math.sin(a+da),z+.034)
        for sign in (-1,1):
            rod("Chased petal on bowl",mark(*decorations[0]),mark(*decorations[1],sign*.034),
                .0032,bright)
            rod("Chased petal on bowl",mark(*decorations[1],sign*.034),
                mark(*decorations[2],sign*.028),.0032,bright)
            rod("Chased petal on bowl",mark(*decorations[2],sign*.028),mark(*decorations[3]),
                .0032,bright)


def water(contact):
    x,y = BOWL_CENTER
    radius = WATER_RADIUS
    material = surface("Pure madra · unlit pale water",(.113,.274,.284),.18,.36)
    shader=material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Coat Weight"].default_value=.55
    shader.inputs["Coat Roughness"].default_value=.14
    shader.inputs["IOR"].default_value=1.333
    steps, segments = 38, 96
    vertices = [(0,0,WATER_HEIGHT)]
    for i in range(1,steps+1):
        r=radius*i/steps
        for j in range(segments):
            a=j*math.tau/segments
            vertices.append((r*math.cos(a),r*math.sin(a),WATER_HEIGHT))
    faces=[(0,1+j,1+(j+1)%segments) for j in range(segments)]
    for i in range(steps-1):
        for j in range(segments):
            a,b=1+i*segments+j,1+i*segments+(j+1)%segments
            faces.append((a,a+segments,b+segments,b))
    mesh=bpy.data.meshes.new("Madra surface radial grid")
    mesh.from_pydata(vertices,[],faces)
    obj=bpy.data.objects.new("Pure madra · fingertip ripples",mesh)
    bpy.context.collection.objects.link(obj)
    obj.location=(x,y,0)
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.use_smooth=True
    obj.shape_key_add(name="Still water")
    keys=obj.data.shape_keys
    keys.use_relative=False
    for frame in range(TOUCH,END+1,2):
        elapsed=(frame-TOUCH)/FPS
        block=obj.shape_key_add(name=f"Water surface {frame:03d}",from_mix=False)
        block.interpolation="KEY_LINEAR"
        for vertex,(px,py,pz) in zip(block.data,vertices):
            d=math.hypot(px+x-contact[0],py+y-contact[1])
            edge=max(0,min(1,(radius-math.hypot(px,py))/.031))
            amplitude=.0047*(1-math.exp(-24*elapsed))*math.exp(-2.5*elapsed)
            envelope=math.exp(-((d-.20*elapsed)/(.024+.045*elapsed))**2)
            vertex.co.z=pz+amplitude*edge*envelope*math.sin(244*(d-.20*elapsed))
        keys.eval_time=block.frame
        keys.keyframe_insert("eval_time",frame=frame)


def lighting(scene):
    world = bpy.data.worlds.new("Cool morning fill")
    world.use_nodes=True
    world.node_tree.nodes["Background"].inputs[0].default_value=(.34,.45,.56,1)
    world.node_tree.nodes["Background"].inputs[1].default_value=.36
    scene.world=world

    def light(name,type_,pos,look,power,color,size):
        data=bpy.data.lights.new(name,type_)
        data.energy,data.color=power,color
        if type_=="AREA":
            data.shape="DISK"
            data.size=size
        else:
            data.angle=size
        obj=bpy.data.objects.new(name,data)
        bpy.context.collection.objects.link(obj)
        obj.location=pos
        obj.rotation_euler=(Vector(look)-obj.location).to_track_quat("-Z","Y").to_euler()
        return obj

    light("Morning sun · high side key","SUN",(-3.2,-.7,4.1),(.0,.0,.5),1.15,(1,.72,.43),.084)
    light("Warm window key","AREA",(-1.1,.53,2.07),(0,.02,.67),113,(1,.73,.48),1.23)
    light("Cool bounced fill","AREA",(2.3,2.45,2.67),(0,.05,.75),122,(.67,.82,1),2.25)
    light("Warm edge light","AREA",(-.55,-2.03,1.91),(0,-.17,.82),70,(1,.56,.31),1.04)
    light("Bowl reflection card","AREA",(.75,-.60,1.67),(.12,.38,.65),23,(.88,.95,1),.56)

    fog=bpy.data.materials.new("Window haze")
    fog.use_nodes=True
    tree=fog.node_tree
    tree.nodes.clear()
    out=tree.nodes.new("ShaderNodeOutputMaterial")
    vol=tree.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Density"].default_value=.031
    vol.inputs["Color"].default_value=(.66,.73,.76,1)
    vol.inputs["Anisotropy"].default_value=.28
    tree.links.new(vol.outputs[0],out.inputs["Volume"])
    box("Incense haze beside the windows",(-1.46,-.20,1.45),(.38,5.24,2.85),fog,0)


def configure(scene,mode,threads):
    width,height,samples,noise=MODES[mode]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_prefilter = "FAST" if mode == "draft" else "ACCURATE"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = noise
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.volume_bounces = 0
    scene.render.use_persistent_data = True
    scene.render.resolution_x,scene.render.resolution_y = width,height
    scene.render.resolution_percentage = 100
    scene.render.fps,scene.render.fps_base = FPS,1
    scene.frame_start,scene.frame_end=START,END
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 20
    if threads:
        scene.render.threads_mode="FIXED"
        scene.render.threads=threads
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .20
    scene.unit_settings.system = "METRIC"


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=MODES,default="draft")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--asset",type=Path,required=True)
    parser.add_argument("--threads",type=int,default=0)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.output.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    configure(scene,args.mode,args.threads)
    rig,bones,body,face=import_character(args.asset)
    chains=make_rig(rig,bones,youth)
    costume(rig,bones)
    tips=pose(rig,bones,chains,body,face)
    contact=diagnostics(rig,bones,chains,body,tips,args.output/"motion.json")
    offering(hall())
    water(contact)
    lighting(scene)

    camera_data=bpy.data.cameras.new("Stable three-quarter camera")
    camera=bpy.data.objects.new("Stable three-quarter camera",camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location=(2.97,3.46,1.77)
    camera.rotation_euler=(Vector((.042,-.225,.674))-camera.location).to_track_quat("-Z","Y").to_euler()
    camera_data.type="ORTHO"
    camera_data.ortho_scale=2.19
    scene.camera=camera
    for frame,label in [(1,"Approach"),(31,"First heel strike"),(54,"Second heel strike"),
                        (61,"Settle"),(80,"Nervous breath"),(91,"Reach"),
                        (TOUCH,"Fingertips enter madra"),(168,"Confusion")]:
        scene.timeline_markers.new(label,frame=frame)
    for frame in STILL_FRAMES:
        scene.timeline_markers.new(f"Review {frame:03d}",frame=frame)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_perspective="CAMERA"
    scene.frame_set(TOUCH)
    scene.render.filepath="//frames/frame_"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.color_type = "MATERIAL"
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output/"lindon-ceremony.blend"))


if __name__=="__main__":
    main()
