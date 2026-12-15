"""FK deformation skeleton, world-space foot/wrist IK, and secondary cloth bones."""
import math

import bpy
from mathutils import Matrix, Vector

UP = Vector((0, 0, 1))


def world_joint(rig, bone, tail=False):
    pb = rig.pose.bones[bone]
    return rig.matrix_world @ (pb.tail if tail else pb.head)


def rest_matrix(rig, bone):
    return rig.matrix_world @ rig.data.bones[bone].matrix_local


def key_world(rig, name, position, orientation=None, frame=None):
    pb = rig.pose.bones[name]
    rest = rest_matrix(rig, name)
    pb.location = rest.inverted() @ Vector(position)
    if orientation is not None:
        pb.rotation_quaternion = rest.to_quaternion().inverted() @ orientation
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)
    if frame is not None:
        pb.keyframe_insert("location", frame=frame, group=name)


def set_fk(rig, name, rotation, frame=None):
    pb = rig.pose.bones[name]
    rest = rest_matrix(rig, name).to_quaternion()
    pb.rotation_quaternion = rest.inverted() @ rotation @ rest
    if frame is not None:
        pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)


def make_rig(rig, bones, reshape):
    """Keep source bind weights and orient the IK chain along its actual joint centers."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = rig.data.edit_bones
    world = rig.matrix_world.copy()
    inverse = world.inverted()
    outlines = {b.name: (inverse @ reshape(world @ b.head), inverse @ reshape(world @ b.tail),
                         b.matrix.to_3x3().col[2].copy()) for b in edit}
    links = {}
    for side in ("left", "right"):
        for parent, child in (("UpperLeg","LowerLeg"),("LowerLeg","Foot"),
                              ("UpperArm","LowerArm"),("LowerArm","Hand")):
            links[bones[side+parent]] = bones[side+child]
        for digit in ("Index","Middle","Ring","Little","Thumb"):
            for first, second in (("Proximal","Intermediate"),("Intermediate","Distal")):
                links[bones[side+digit+first]] = bones[side+digit+second]
    for b in edit:
        b.use_connect = False
    for b in edit:
        head, tail, roll = outlines[b.name]
        b.head = head
        b.tail = outlines[links[b.name]][0] if b.name in links else tail
        if b.length < .001:
            b.tail = b.head + Vector((0, 0, .02))
        b.align_roll(roll)
    for p, c in links.items():
        if edit[c].parent == edit[p]:
            edit[c].use_connect = True

    def make(name, head, tail, parent=None, deform=False, roll=None):
        b = edit.new(name)
        b.head, b.tail = head, tail
        b.parent = parent
        b.use_deform = deform
        if roll is not None:
            b.align_roll(roll)
        return b

    for side, sign in (("left", -1), ("right", 1)):
        suffix = side[0].upper()
        for last, label in (("Foot","Foot"),("Hand","Wrist")):
            last_bone = edit[bones[side+last]]
            make(f"IK.{label}.{suffix}", last_bone.head, last_bone.tail,
                 roll=last_bone.matrix.to_3x3().col[2])
        for label, chain in (("Knee","LowerLeg"),("Elbow","LowerArm")):
            joint = edit[bones[side+chain]].head.copy()
            make(f"Pole.{label}.{suffix}", joint, joint + Vector((0,0,.055)))
        hips = edit[bones["hips"]]
        for panel, direction in (("front", 1),("back",-1)):
            anchor = inverse @ Vector((sign*.085, direction*.064, .670))
            tip = inverse @ Vector((sign*.132, direction*.105, .439))
            make(f"Robe.{panel}.{suffix}", anchor, tip, hips, deform=True)
        lower = edit[bones[side+"LowerArm"]]
        make(f"Sleeve.{suffix}", lower.head, lower.tail, lower, deform=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    controls = rig.data.collections.new("IK targets and pole vectors")
    deform = rig.data.collections.new("Deformation skeleton")
    secondary = rig.data.collections.new("Cloth and hair")
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        name = pb.name
        for collection in list(pb.bone.collections):
            collection.unassign(pb.bone)
        if name.startswith(("IK.", "Pole.")):
            controls.assign(pb.bone)
            pb.bone.color.palette = "THEME04" if name.startswith("IK.") else "THEME03"
        elif name.startswith(("Robe.", "Sleeve.", "HairJoint")):
            secondary.assign(pb.bone)
        else:
            deform.assign(pb.bone)
    secondary.is_visible = False
    rig.data.display_type = "STICK"

    chains = {}
    for side, sign in (("left",-1),("right",1)):
        suffix = side[0].upper()
        for first, last, end, ik, pole in (
            ("UpperLeg","LowerLeg","Foot","Foot","Knee"),
            ("UpperArm","LowerArm","Hand","Wrist","Elbow"),
        ):
            upper, lower, tip = [bones[side+k] for k in (first, last, end)]
            target, pole_name = f"IK.{ik}.{suffix}", f"Pole.{pole}.{suffix}"
            pb = rig.pose.bones[lower]
            constraint = pb.constraints.new("IK")
            constraint.name = f"{ik} two-bone IK"
            constraint.target = rig
            constraint.subtarget = target
            constraint.pole_target = rig
            constraint.pole_subtarget = pole_name
            constraint.chain_count = 2
            constraint.use_stretch = False
            constraint.iterations = 64
            for bone in (upper, lower):
                rig.pose.bones[bone].ik_stretch = 0
            copy = rig.pose.bones[tip].constraints.new("COPY_ROTATION")
            copy.name = "Match world-space IK orientation"
            copy.target, copy.subtarget = rig, target
            copy.target_space = copy.owner_space = "WORLD"
            chains[target] = (upper, lower, tip, pole_name, constraint)
    return chains


def tune_pole(rig, chain, goal):
    """Solve Blender's pole angle against the requested anatomical bend plane."""
    upper, lower, tip, pole, constraint = chain
    position = world_joint(rig, tip)
    root = world_joint(rig, upper)
    axis = (position-root).normalized()

    def radial(a):
        p = Vector(a) - root
        return (p - p.dot(axis)*axis).normalized()

    wanted = radial(goal)
    samples = []
    for angle in (0, math.pi/2, math.pi):
        constraint.pole_angle = angle
        bpy.context.view_layer.update()
        actual = radial(world_joint(rig, lower))
        error = math.atan2(axis.dot(actual.cross(wanted)), actual.dot(wanted))
        samples.append((angle, error))
    # Pole angle and observed bend may have opposite handedness.
    direction = math.atan2(math.sin(samples[1][1]-samples[0][1]),
                           math.cos(samples[1][1]-samples[0][1]))
    correction = -samples[0][1] if direction > 0 else samples[0][1]
    constraint.pole_angle = math.atan2(math.sin(correction), math.cos(correction))


def aim_hand(rig, bones, side, forward, dorsal):
    hand = rest_matrix(rig, bones[side+"Hand"])
    middle = rest_matrix(rig, bones[side+"MiddleDistal"]).translation
    original = (middle-hand.translation).normalized()

    def basis(f, up):
        y = Vector(f).normalized()
        z = (Vector(up) - y*Vector(up).dot(y)).normalized()
        return Matrix((y.cross(z), y, z)).transposed().to_quaternion()

    return basis(forward, dorsal) @ basis(original, UP).inverted() @ hand.to_quaternion()
