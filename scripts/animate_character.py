"""Staged locomotion, FK acting, world-space contact, and motion diagnostics."""
import json
import math

import bpy
from mathutils import Euler, Quaternion, Vector

from rig_character import aim_hand, key_world, rest_matrix, set_fk, tune_pole, world_joint

START, END, FPS = 1, 180, 30
TOUCH = 151
WATER_HEIGHT = .692
BOWL_CENTER = (.123, .330)
WATER_RADIUS = .159
CONTACT = Vector((.143, .220, WATER_HEIGHT - .010))
STILL_FRAMES = (12, 29, 76, 124, 151, 174)

# Frame, hips X/Y, height offset, pelvis pitch/yaw, walking shoulder counter-yaw.
ROOT = [
    (1,-.010,-.824,-.054, 1,-2,-4), (8,-.035,-.819,-.062,-3, 0,-2),
    (16,-.042,-.761,-.046,-4,-3, 2), (24,-.023,-.621,-.033,-4,-6, 7),
    (31,.018,-.511,-.063,-2,-5, 6), (38,.036,-.442,-.047,-2, 0, 3),
    (45,.042,-.322,-.031,-4, 5,-5), (53,.009,-.181,-.058,-2, 5,-7),
    (61,-.006,-.099,-.055, 0, 1, 0), (70,-.007,-.090,-.052,-1, 0, 0),
    (85,-.006,-.090,-.049,-2, 0, 0), (96,-.004,-.088,-.052,-3,-1, 0),
    (111,.004,-.084,-.053,-4,-3,-3), (127,.009,-.077,-.051,-7,-4,-5),
    (141,.012,-.071,-.054,-9,-4,-4), (151,.014,-.069,-.057,-10,-4,-3),
    (161,.014,-.069,-.057,-10,-4,-3), (173,.010,-.075,-.055,-7,-2,-2),
    (180,.009,-.077,-.053,-6,-2,-1),
]

# World Y, additional swing height and pitch. The support ankle stays fixed.
FEET = {
    "R": [(1,-.931,0,0),(9,-.931,0,0),(15,-.892,.021,-18),
          (22,-.624,.082,-7),(27,-.374,.044,17),(31,-.225,0,17),
          (36,-.225,0,0),(180,-.225,0,0)],
    "L": [(1,-.731,0,0),(32,-.731,0,0),(39,-.663,.032,-20),
          (45,-.472,.079,-8),(49,-.231,.057,15),(54,-.024,0,15),
          (60,-.024,0,0),(180,-.024,0,0)],
}

# Right and left wrist offsets relative to the pelvis's floor position during the walk.
ARMS = [
    (1,.218,-.036,.616, -.210,.063,.617),
    (8,.226,-.074,.614, -.216,.084,.620),
    (16,.223,-.090,.626, -.213,.107,.631),
    (24,.218,-.101,.631, -.205,.122,.646),
    (31,.207,-.055,.613, -.203,.079,.624),
    (38,.210,.034,.626, -.213,-.005,.615),
    (45,.204,.116,.645, -.218,-.095,.630),
    (53,.204,.088,.628, -.222,-.064,.617),
    (61,.210,.009,.611, -.211,.026,.614),
    (73,.207,.020,.611, -.205,.050,.617),
    (85,.207,.025,.621, -.205,.053,.627),
    (95,.206,.035,.622, -.201,.050,.621),
    (110,.225,.112,.699, -.192,.083,.631),
    (124,.218,.222,.827, -.187,.106,.634),
    (137,.171,.278,.800, -.181,.115,.628),
    (145,.161,.287,.763, -.184,.115,.628),
    (151,.156,.290,.733, -.184,.112,.629),
    (160,.155,.289,.732, -.184,.109,.627),
    (171,.155,.286,.734, -.185,.103,.630),
    (180,.155,.284,.735, -.190,.100,.633),
]

# Right palm leading direction, dorsal direction, finger flexion in degrees.
HAND = [
    (1,(.07,.06,-1),(1,.10,.04),24),(73,(.05,.12,-1),(1,.05,.06),29),
    (95,(.09,.23,-1),(1,.05,.10),38),(110,(.04,.83,-.46),(.6,-.15,.9),32),
    (124,(-.08,.98,.10),(.04,-.12,1),16),(137,(-.08,.91,-.29),(.06,.28,1),4),
    (145,(-.10,.71,-.64),(.10,.66,.8),2),(151,(-.10,.64,-.77),(.15,.70,.68),2),
    (160,(-.09,.64,-.77),(.15,.70,.68),3),(171,(-.07,.65,-.76),(.22,.70,.68),4),
    (180,(-.06,.66,-.75),(.19,.69,.69),4),
]


def euler(x, y=0, z=0):
    return Euler(tuple(math.radians(v) for v in (x,y,z)), "XYZ").to_quaternion()


def sample(rows, frame):
    for earlier, later in zip(rows, rows[1:]):
        if frame <= later[0]:
            t = (frame - earlier[0]) / (later[0] - earlier[0])
            return [a+(b-a)*t for a,b in zip(earlier[1:], later[1:])]
    return rows[-1][1:]


def fingertips(rig, bones, body):
    world = body.matrix_world
    names = {}
    for digit in ("Index","Middle"):
        name = bones[f"right{digit}Distal"]
        distal = rest_matrix(rig, name).translation
        previous = rest_matrix(rig, bones[f"right{digit}Intermediate"]).translation
        direction = (distal-previous).normalized()
        slot = body.vertex_groups[name].index
        candidates = [v for v in body.data.vertices
                      if any(g.group == slot and g.weight > .20 for g in v.groups)]
        if not candidates:
            raise ValueError(f"Cannot find weighted vertices for {name}")
        names[digit] = max(candidates, key=lambda v:(world@v.co).dot(direction)).index
    return names


def shoe_vertex_indices(rig, body, bones):
    slots = {i for i,m in enumerate(body.data.materials) if "Shoes" in m.name}
    outer = {v for p in body.data.polygons if p.material_index in slots for v in p.vertices}
    shoes = {}
    for side in ("right", "left"):
        head = rest_matrix(rig, bones[side+"Foot"]).translation
        fit = [i for i in outer if head.x * (body.matrix_world @ body.data.vertices[i].co).x > 0]
        if not fit:
            raise ValueError(f"No sole geometry for {side}")
        shoes[side[0].upper()] = fit
    return shoes


def pose(rig, bones, chains, body, face):
    tips = fingertips(rig, bones, body)
    shoes = shoe_vertex_indices(rig, body, bones)
    hips_rest = rest_matrix(rig,bones["hips"]).translation
    for frame,x,y,z,tilt,turn,counter in ROOT:
        key_world(rig,bones["hips"],hips_rest+Vector((x,y,z)),frame=frame)
        set_fk(rig,bones["hips"],euler(tilt, 3*x/.04, turn),frame)
        set_fk(rig,bones["spine"],euler(-tilt*.40,-2*x/.04,counter*.55),frame)
        set_fk(rig,bones["upperChest"],euler(-tilt*.22,-x/.04,counter*.45),frame)
        set_fk(rig,bones["rightShoulder"],euler(-8 if frame >= 124 else 0,0,-3),frame)
        set_fk(rig,bones["leftShoulder"],euler(0,0,2),frame)
    for frame,x,y,z in [(1,4,0,-4),(20,1,0,-2),(31,0,0,-3),(47,1,0,-1),
                        (61,-3,0,-1),(74,-9,0,-3),(87,-13,0,-3),(96,-11,0,-2),
                        (123,-13,-2,-2),(144,-18,-4,-3),(152,-17,-3,-2),
                        (163,-18,-3,-2),(171,-10,4,-6),(180,-7,6,-7)]:
        set_fk(rig,bones["neck"],euler(x*.46,y*.4,z*.40),frame)
        set_fk(rig,bones["head"],euler(x*.54,y*.6,z*.60),frame)
        for side in ("left","right"):
            set_fk(rig,bones[side+"Eye"],euler((x-4)*.23,0,z*.1),frame)

    for side, sign in (("right",1),("left",-1)):
        suffix = side[0].upper()
        key = "IK.Foot."+suffix
        foot = rest_matrix(rig,bones[side+"Foot"])
        offsets = [body.matrix_world @ body.data.vertices[i].co - foot.translation for i in shoes[suffix]]
        x = sign*(.052 if sign==1 else .060)
        for frame,y,raise_by,pitch in FEET[suffix]:
            delta = euler(pitch,0,-sign*5)
            ground = -min((delta@p).z for p in offsets)
            key_world(rig,key,(x,y,ground+raise_by),delta@foot.to_quaternion(),frame)
        for frame in (1,16,32,45,60,91,140,180):
            _,y,*_ = sample(ROOT, frame)
            key_world(rig,"Pole.Knee."+suffix,(x+sign*.021,y+.44,.35),frame=frame)

    positions = {}
    for frame,*coords in ARMS:
        rx,ry,*_ = sample(ROOT,frame)
        for i,(side,sign) in enumerate((("right",1),("left",-1))):
            suffix = side[0].upper()
            x,y,z = coords[i*3:i*3+3]
            if sign == -1:
                x += .018
                y *= .78
                z += .041
            elif frame <= 95:
                x -= .013
                y *= .84
                z += .033
            elif frame >= 137:
                y -= .024
                z += .027
            loc = Vector((x+rx,y+ry,z))
            positions[frame,suffix] = loc
            key_world(rig,"IK.Wrist."+suffix,loc,frame=frame)
            # The elbow moves sideways and trails behind the hand during the reach.
            lead = max(0,min(1,(frame-93)/38)) if sign==1 else 0
            key_world(rig,"Pole.Elbow."+suffix,
                      (sign*(.38+.07*lead),ry-.14+.03*lead,.66-.06*lead),frame=frame)
    for frame, lead, up, curl in HAND:
        orientation = aim_hand(rig,bones,"right",lead,up)
        pb = rig.pose.bones["IK.Wrist.R"]
        pb.rotation_quaternion = rest_matrix(rig,pb.name).to_quaternion().inverted() @ orientation
        pb.keyframe_insert("rotation_quaternion",frame=frame,group=pb.name)
        finger_pose(rig,bones,"right",frame,curl)
    for frame, flex, yaw in ((1,23,0),(24,18,5),(47,25,-5),(66,25,0),(89,34,3),
                             (121,28,-3),(151,29,1),(180,24,1)):
        name = "IK.Wrist.L"
        orient = aim_hand(rig,bones,"left",(.03,.09,-1),(-1,.14,.02))
        pb = rig.pose.bones[name]
        pb.rotation_quaternion = rest_matrix(rig,name).to_quaternion().inverted() @ euler(0,0,yaw) @ orient
        pb.keyframe_insert("rotation_quaternion",frame=frame,group=name)
        finger_pose(rig,bones,"left",frame,flex)
    secondary(rig)
    expression(face)

    scene = bpy.context.scene
    scene.frame_set(16)
    for chain in chains.values():
        tune_pole(rig,chain,world_joint(rig,chain[3]))
    scene.frame_set(TOUCH)
    # Use the evaluated, weighted mesh as the contact reference.
    # Resolve the reach against the actual fingertip after the wrist and finger rotations.
    wrist = world_joint(rig, bones["rightHand"])
    desired_wrist = CONTACT - (tip_position(body, tips["Middle"]) - wrist)
    correction = desired_wrist - positions[TOUCH,"R"]
    for frame, scale in ((124,.0),(137,.32),(145,.80),(151,1),(160,1),(171,1),(180,1)):
        key_world(rig,"IK.Wrist.R",positions[frame,"R"]+correction*scale,frame=frame)
    for owner in (rig,face.data.shape_keys):
        action = owner.animation_data.action
        for curve in action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"
    scene.frame_set(1)
    return tips


def finger_pose(rig,bones,side,frame,flex):
    palm = Vector((0,0,-1))
    for digit, bias in (("Index",.78),("Middle",.93),("Ring",1.10),("Little",1.20),("Thumb",.53)):
        for joint, scale in (("Proximal",1),("Intermediate",1.25),("Distal",.68)):
            name = bones[side+digit+joint]
            b = rig.data.bones[name]
            along = rig.matrix_world.to_3x3() @ (b.tail_local-b.head_local)
            axis = along.cross(palm).normalized()
            if axis.length > .01:
                set_fk(rig,name,Quaternion(axis,math.radians(flex*bias*scale)),frame)


def secondary(rig):
    names = [p.name for p in rig.pose.bones if p.name.startswith("HairJoint")]
    for frame, impulse, side in [(1,0,0),(12,1,-1),(28,-4,2),(37,5,-3),
                                 (47,-3,-2),(57,5,3),(67,-2,1),(76,1,0),
                                 (91,0,0),(110,1,1),(130,-2,-1),(150,1,0),
                                 (163,-1,0),(173,2,-1),(180,0,0)]:
        for i,name in enumerate(names):
            set_fk(rig,name,euler(impulse*(.45+.24*math.sin(i*.83)),
                                 side*.35*math.sin(i),side*.42),frame)
        for suffix,sign in (("L",-1),("R",1)):
            set_fk(rig,"Sleeve."+suffix,euler(impulse*.7,side*sign*.7,side*2),frame)
            drive = {1:0,12:-5,28:8,37:-8,47:8,57:3,67:-3,76:0}.get(frame,0)
            for panel,direction in (("front",1),("back",-1)):
                set_fk(rig,f"Robe.{panel}.{suffix}",
                       euler(drive*sign+direction*(3 if frame>=130 else 1),
                             side*.65,sign*(1+impulse*.34)),frame)


def expression(face):
    shapes = face.data.shape_keys.key_blocks
    channels = {
        "Blink": [(1,0),(17,0),(20,1),(23,0),(58,0),(61,1),(64,0),
                  (95,0),(98,.84),(101,0),(130,0),(133,1),(136,0),
                  (161,0),(165,1),(168,0),(180,0)],
        "Fun": [(1,.22),(58,.19),(89,.10),(136,.045),(159,.0),(180,0)],
        "Sorrow": [(1,.13),(63,.17),(92,.24),(133,.19),(158,.15),(177,.32),(180,.30)],
        "Surprised": [(1,0),(72,.0),(89,.10),(104,.0),(153,.02),(170,.19),(180,.15)],
        "O": [(1,0),(69,0),(86,.18),(95,.16),(105,.035),(152,.025),(172,.16),(180,.10)],
    }
    for name,keys in channels.items():
        for frame,value in keys:
            block = shapes[name]
            block.value = value
            block.keyframe_insert("value",frame=frame,group=name)


def tip_position(body, index):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = body.evaluated_get(depsgraph)
    return mesh.matrix_world @ mesh.data.vertices[index].co


def diagnostics(rig, bones, chains, body, tips, path):
    scene = bpy.context.scene
    visible = set(bones.values())
    data = {"fps":FPS, "bowl":[*BOWL_CENTER,WATER_HEIGHT,WATER_RADIUS], "frames":[]}
    shoes = shoe_vertex_indices(rig, body, bones)
    max_ik = 0
    planted_min, planted_max = 0, 0
    for frame in range(START, END+1):
        scene.frame_set(frame)
        segments = {}
        for name,bone in bones.items():
            bone_data = rig.pose.bones[bone]
            parent = bone_data.parent
            while parent and parent.name not in visible:
                parent = parent.parent
            if parent:
                segments[name] = [list(world_joint(rig,parent.name)), list(world_joint(rig,bone))]
        controls = {n:list(world_joint(rig,n)) for n in chains}
        errors = [(world_joint(rig,tip)-Vector(controls[name])).length
                  for name,(_,_,tip,_,_) in chains.items()]
        max_ik = max(max_ik,*errors)
        body_eval = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        sole = {side:min((body_eval.matrix_world @ body_eval.data.vertices[i].co).z for i in indices)
                for side,indices in shoes.items()}
        planted = [sole[side] for side,first,second in (("R",9,36),("L",32,60))
                   if frame <= first or frame >= second]
        planted_min = min(planted_min,*planted) if planted else planted_min
        planted_max = max(planted_max,*planted) if planted else planted_max
        data["frames"].append({"bones":segments,"controls":controls,
                              "tips":{n:list(tip_position(body,i)) for n,i in tips.items()},
                              "sole_height_m":sole,"ik_error_m":max(errors)})
    scene.frame_set(1)
    contact = data["frames"][TOUCH-1]["tips"]["Middle"]
    error = (Vector(contact)-CONTACT).length
    data["metrics"] = {"middle_contact_error_m":error,"max_ik_error_m":max_ik,
                       "planted_sole_height_m":[planted_min,planted_max]}
    path.write_text(json.dumps(data,separators=(",",":")))
    print(f"Motion checks: {error*1000:.1f} mm fingertip contact error; {max_ik*1000:.1f} mm maximum IK error.",flush=True)
    if error > .020 or max_ik > .024:
        raise RuntimeError("Contact or IK error exceeds the scene tolerance; check motion.json.")
    return contact
