"""Import the CC0 VRoid geometry and make the skinned costume and youth proportions."""
import hashlib
import json
import math
import struct
import tempfile
from pathlib import Path
from urllib.request import urlopen

import bmesh
import bpy
from mathutils import Vector

SOURCE = ("https://raw.githubusercontent.com/madjin/vrm-samples/"
          "e16eb187100149a315ad92c3c9968f1d5baa6c7d/vroid/beta/Sakurada_Fumiriya.vrm")
SHA256 = "d8fb05f33e377df028cb6b9d58c441ce68326c41fa23f6c735d40c65ae3dc710"
MARKS = ((0, 0), (.105, .077), (.58, .382), (1.103, .693),
         (1.43, .881), (1.60, .976), (1.69, 1.031), (2.0, 1.337))


def mix(a, b, t):
    return a + (b - a) * t


def youth(point):
    x, y, z = point
    # Widen head relative to torso, shorten the long T-pose arms and adult legs.
    head = max(0, min(1, (z - 1.58) / .085))
    shoulder = max(0, abs(x) - .15)
    x = math.copysign(abs(x) * mix(.78, 1.02, head) - .19 * shoulder, x)
    for (lo, a), (hi, b) in zip(MARKS, MARKS[1:]):
        if z <= hi:
            return Vector((x, y * mix(.83, 1.02, head), mix(a, b, (z - lo) / (hi - lo))))
    return Vector((x, y, z - .663))


def get_avatar(cache):
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(SOURCE, timeout=70) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError("Avatar download checksum mismatch")
        temp = cache.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(cache)
    data = cache.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError(f"Avatar cache checksum mismatch: {cache}")
    size = struct.unpack_from("<I", data, 12)[0]
    descriptor = json.loads(data[20:20 + size])
    meta = descriptor["extensions"]["VRM"]
    if meta["meta"]["licenseName"] != "CC0":
        raise ValueError("The expected CC0 avatar metadata is missing")
    face = descriptor["meshes"][0]
    names = [f"Face shape {i:02d}" for i in range(len(face["primitives"][0]["targets"]))]
    for expression in meta["blendShapeMaster"]["blendShapeGroups"]:
        for binding in expression["binds"]:
            if binding["mesh"] == 0:
                names[binding["index"]] = expression["name"]
    face["extras"] = {"targetNames": names}
    descriptor["extensions"].pop("VRM")
    descriptor["extensionsUsed"] = [x for x in descriptor.get("extensionsUsed", []) if x != "VRM"]
    payload = json.dumps(descriptor, separators=(",", ":")).encode()
    payload += b" " * (-len(payload) % 4)
    tail = data[20 + size:]
    glb = struct.pack("<4sIIII", b"glTF", 2, 20 + len(payload) + len(tail),
                      len(payload), 0x4E4F534A) + payload + tail
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "lindon.glb"
        file.write_bytes(glb)
        bpy.ops.import_scene.gltf(filepath=str(file), bone_heuristic="TEMPERANCE")
    bones = {entry["bone"]: descriptor["nodes"][entry["node"]]["name"]
             for entry in meta["humanoid"]["humanBones"]}
    return bones


def toon(name, light, shadow=(.50, .46, .54), texture=None, alpha=False,
         gray=False, ink=.28):
    """Banded key-light response plus diffuse BSDF for physical light and shadows in Cycles."""
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*light, 1)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    geometry = nodes.new("ShaderNodeNewGeometry")
    normal = nodes.new("ShaderNodeVectorMath")
    normal.operation = "DOT_PRODUCT"
    links.new(geometry.outputs["Normal"], normal.inputs[0])
    normal.inputs[1].default_value = (.54, -.30, .786)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = (*shadow, 1)
    ramp.color_ramp.elements[1].position = .62
    ramp.color_ramp.elements[1].color = (1, .94, .84, 1)
    ramp.color_ramp.elements.new(.04).color = (.78, .71, .74, 1)
    links.new(normal.outputs["Value"], ramp.inputs[0])
    multiply = nodes.new("ShaderNodeMixRGB")
    multiply.blend_type = "MULTIPLY"
    multiply.inputs[0].default_value = 1
    multiply.inputs[1].default_value = (*light, 1)
    if texture:
        image = nodes.new("ShaderNodeTexImage")
        image.image = texture
        if gray:
            mono = nodes.new("ShaderNodeRGBToBW")
            links.new(image.outputs["Color"], mono.inputs[0])
            value = nodes.new("ShaderNodeValToRGB")
            value.color_ramp.elements[0].color = (*light, 1)
            value.color_ramp.elements[1].color = tuple(min(1, 3.8 * c) for c in light) + (1,)
            links.new(mono.outputs[0], value.inputs[0])
            links.new(value.outputs[0], multiply.inputs[1])
        else:
            links.new(image.outputs["Color"], multiply.inputs[1])
    links.new(ramp.outputs[0], multiply.inputs[2])
    color = multiply.outputs[0]
    if ink:
        angle = nodes.new("ShaderNodeVectorMath")
        angle.operation = "DOT_PRODUCT"
        links.new(geometry.outputs["Incoming"], angle.inputs[0])
        links.new(geometry.outputs["Normal"], angle.inputs[1])
        rim = nodes.new("ShaderNodeMapRange")
        # Incoming is camera-facing in Cycles. Use absolute incidence for both faces.
        absolute = nodes.new("ShaderNodeMath")
        absolute.operation = "ABSOLUTE"
        links.new(angle.outputs["Value"], absolute.inputs[0])
        links.new(absolute.outputs[0], rim.inputs[0])
        rim.inputs["From Min"].default_value = .032
        rim.inputs["From Max"].default_value = .14
        rim.inputs["To Min"].default_value = ink
        rim.inputs["To Max"].default_value = 0
        contour = nodes.new("ShaderNodeMixRGB")
        links.new(rim.outputs[0], contour.inputs[0])
        links.new(color, contour.inputs[1])
        contour.inputs[2].default_value = (.007, .009, .016, 1)
        color = contour.outputs[0]
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    emit = nodes.new("ShaderNodeEmission")
    links.new(color, diffuse.inputs["Color"])
    links.new(color, emit.inputs["Color"])
    emit.inputs["Strength"].default_value = .76
    lighting = nodes.new("ShaderNodeMixShader")
    lighting.inputs[0].default_value = .46
    links.new(diffuse.outputs[0], lighting.inputs[1])
    links.new(emit.outputs[0], lighting.inputs[2])
    shader = lighting.outputs[0]
    if texture and alpha:
        mask = nodes.new("ShaderNodeMixShader")
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        links.new(image.outputs["Alpha"], mask.inputs[0])
        links.new(transparent.outputs[0], mask.inputs[1])
        links.new(shader, mask.inputs[2])
        shader = mask.outputs[0]
    links.new(shader, out.inputs[0])
    return material


def import_character(cache):
    bones = get_avatar(cache)
    model = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    rigs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if len(rigs) != 1 or len(model) != 3:
        raise RuntimeError(f"Unexpected glTF import: {len(rigs)} rigs, {len(model)} meshes")
    rig = rigs[0]
    rig.name = "Lindon · Armature"
    rig.show_in_front = True
    for obj in model:
        if obj.data.name.startswith("Body"):
            body = obj
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            modern = [f for f in bm.faces if any(key in obj.data.materials[f.material_index].name
                       for key in ("Tops", "Bottoms", "AccessoryNeck"))]
            bmesh.ops.delete(bm, geom=modern, context="FACES")
            unused = [v for v in bm.verts if not v.link_faces]
            bmesh.ops.delete(bm, geom=unused, context="VERTS")
            bm.to_mesh(obj.data)
            bm.free()
        elif obj.data.shape_keys:
            face = obj
        else:
            hair = obj
        world = obj.matrix_world.copy()
        inverse = world.inverted()
        layers = obj.data.shape_keys
        if layers:
            for shape in layers.key_blocks:
                for point in shape.data:
                    point.co = inverse @ youth(world @ point.co)
        for vert in obj.data.vertices:
            point = youth(world @ vert.co)
            if obj.data.name.startswith("Hair"):
                # Clear the pupil on the camera side while leaving the irregular sideburns.
                x,y,z = point
                forward = max(0,min(1,(y-.040)/.047))
                fringe = math.exp(-((z-1.059)/.070)**2)
                side = math.exp(-((x-.027)/.084)**4)
                point.z += .047 * forward * fringe * side
            vert.co = inverse @ point
        obj.data.update()
        for slot in obj.material_slots:
            old = slot.material
            if old is None:
                continue
            tag = old.name
            texture = next((n.image for n in old.node_tree.nodes if n.type == "TEX_IMAGE"), None)
            # Prefer the actual painted albedo over any auxiliary normal or shade texture.
            principled = next((n for n in old.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if principled and principled.inputs["Base Color"].is_linked:
                node = principled.inputs["Base Color"].links[0].from_node
                if node.type == "TEX_IMAGE":
                    texture = node.image
            is_hair = "HAIR" in tag
            iris = "EyeIris" in tag
            footwear = "Shoes" in tag
            alpha = not any(k in tag for k in ("FaceMouth", "EyeWhite", "Face_00_SKIN"))
            if is_hair:
                color = (.009, .011, .017)
            elif iris:
                color = (.052, .033, .026)
            elif footwear:
                color = (.052, .043, .044)
            else:
                color = (.72, .41, .30)
            slot.material = toon(tag + " · cel", color, texture=texture,
                                 alpha=alpha, gray=is_hair or iris or footwear,
                                 ink=.38 if is_hair else (.18 if not alpha else 0))
    face.name, body.name, hair.name = "Lindon · Face", "Lindon · Skin and shoes", "Lindon · Hair"
    return rig, bones, body, face


def weighted_mesh(name, vertices, faces, weights, mats, rig, slots=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = rig
    obj.matrix_parent_inverse = rig.matrix_world.inverted()
    for mat in mats:
        mesh.materials.append(mat)
    groups = {}
    for index, entries in enumerate(weights):
        total = sum(entries.values())
        for name, weight in entries.items():
            if weight <= 0:
                continue
            if name not in groups:
                groups[name] = obj.vertex_groups.new(name=name)
            groups[name].add([index], weight / total, "REPLACE")
    for poly in mesh.polygons:
        poly.use_smooth = True
        if slots:
            poly.material_index = slots[poly.index]
    mod = obj.modifiers.new("Weighted cloth deformation", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True
    return obj


def costume(rig, bones):
    wool = toon("Iron charcoal · folded silk", (.092, .105, .123), ink=.58)
    inner = toon("Undyed warm gray · under robe", (.26, .237, .198), ink=.5)
    trim = toon("Smoky blue · binding", (.133, .174, .197), ink=.65)
    stitch = toon("Old bronze · embroidered cord", (.44, .285, .132), ink=.4)
    sash = toon("Deep ink · sash", (.036, .058, .079), ink=.5)
    pants = toon("Ash cloth · trousers", (.053, .062, .072), ink=.48)
    world = rig.matrix_world

    def joint(key):
        return world @ rig.data.bones[bones[key]].head_local

    def loft(name, rows, materials, slot_for, segments=48):
        vertices, weights, faces, slots = [], [], [], []
        for i, row in enumerate(rows):
            for j in range(segments):
                angle = j * math.tau / segments
                point, group = row(angle)
                vertices.append(point)
                weights.append(group)
                if i:
                    a, b = (i-1)*segments+j, (i-1)*segments+(j+1)%segments
                    faces.append((a, b, b+segments, a+segments))
                    slots.append(slot_for(i, j))
        obj = weighted_mesh(name, vertices, faces, weights, materials, rig, slots)
        obj.data.validate()
        return obj

    def torso(z, rx, ry, crease, group):
        def ring(a):
            # Longitudinal tailored folds and deeper folds near the free hem.
            fold = 1 + crease * (.55 * math.cos(7*a + z*5) + .45 * math.sin(11*a - z*4))
            hem = .016 * math.sin(5*a + .8) if z < .43 else 0
            return ((rx * math.cos(a) * fold, ry * math.sin(a) * fold, z + hem), group(a))
        return ring

    def solid(key):
        return lambda a: {bones[key]: 1}

    def cloth(a, amount):
        l = (1 - math.cos(a)) * .5
        front = (1 + math.sin(a)) * .5
        return {bones["hips"]: 1 - amount,
                "Robe.front.L": amount*l*front, "Robe.front.R": amount*(1-l)*front,
                "Robe.back.L": amount*l*(1-front), "Robe.back.R": amount*(1-l)*(1-front)}

    pelvis, chest, neck = joint("hips"), joint("upperChest"), joint("neck")
    long_robe = [
        (.422, .183, .125, .16, lambda a: cloth(a, .96)),
        (.434, .181, .125, .15, lambda a: cloth(a, .94)),
        (.477, .174, .120, .13, lambda a: cloth(a, .88)),
        (.555, .156, .108, .11, lambda a: cloth(a, .68)),
        (.635, .143, .095, .09, lambda a: cloth(a, .28)),
        (pelvis.z + .013, .140, .094, .08, solid("hips")),
        (pelvis.z + .057, .131, .089, .07, solid("spine")),
        (.810, .144, .091, .045, solid("chest")),
        (chest.z, .160, .089, .045, solid("upperChest")),
        (.906, .120, .071, .04, solid("upperChest")),
        (neck.z-.020, .069, .056, .035, solid("upperChest")),
        (neck.z+.013, .052, .042, .025, solid("neck")),
    ]
    obj = loft("Lindon · Fluted robe", [torso(*row) for row in long_robe], [wool, trim, inner],
               lambda i, j: 1 if i == 1 else (2 if i == 11 else 0))
    lining = obj.modifiers.new("Silk lining", "SOLIDIFY")
    lining.thickness = .003
    lining.material_offset = 2

    def ribbon(name, points, widths, group, material):
        vertices, weights, faces = [], [], []
        for i, point in enumerate(points):
            p = Vector(point)
            a = Vector(points[min(i+1, len(points)-1)]) - Vector(points[max(i-1, 0)])
            # Lay the binding across the front of the tailored torso.
            across = Vector((a.z, 0, -a.x)).normalized() * widths[i]
            vertices.extend([p-across, p+across])
            weights.extend([group[i], group[i]])
            if i:
                faces.append((2*i-2, 2*i-1, 2*i+1, 2*i))
        return weighted_mesh(name, vertices, faces, weights, [material], rig)

    collar = [(-.050, .041, .971), (-.071, .075, .932), (-.045, .090, .892),
              (-.002, .095, .851), (.052, .090, .806), (.096, .079, .761)]
    collar_groups = [{bones[k]: 1} for k in ("neck", "upperChest", "upperChest", "upperChest", "chest", "spine")]
    ribbon("Lindon · Left collar binding", collar, [.011]*6, collar_groups, inner)
    crossover = [(.050,.044,.973), (.076,.077,.933), (.050,.094,.893),
                 (.007,.102,.851), (-.053,.094,.807), (-.094,.079,.764)]
    ribbon("Lindon · Folded crossover lapel", crossover, [.017]*6, collar_groups, trim)
    edge = [(x-.011, y+.0014, z+.006) for x,y,z in crossover]
    ribbon("Lindon · Embroidered lapel edge", edge, [.0018]*6, collar_groups, stitch)
    belt_rows = [(z, rx, ry, .02, solid("spine")) for z, rx, ry in
                 ((.734,.144,.101),(.740,.145,.102),(.752,.141,.102),
                  (.759,.141,.103),(.777,.142,.102),(.781,.142,.100))]
    loft("Lindon · Layered obi", [torso(*row) for row in belt_rows],
         [sash, trim, stitch], lambda i,j: {1:1, 3:2, 5:1}.get(i,0))
    for side, sign in (("R", 1), ("L", -1)):
        prefix = "right" if sign == 1 else "left"
        shoulder, elbow, wrist = [joint(prefix+k) for k in ("UpperArm","LowerArm","Hand")]
        upper, lower = [bones[prefix+k] for k in ("UpperArm","LowerArm")]

        def sleeve(center, r, drop, weights, fold):
            def section(a):
                drape = 1 + fold * math.cos(5*a + 7*center.x)
                return (center + Vector((0, r*math.cos(a)*drape,
                                         r*math.sin(a)*drape - drop)), weights)
            return section

        rows = [
            sleeve(shoulder - Vector((sign*.064,0,0)), .067, .008, {bones["upperChest"]: .85, upper:.15}, .03),
            sleeve(shoulder, .084, .009, {bones["upperChest"]:.28, upper:.72}, .06),
            sleeve(shoulder.lerp(elbow,.55), .069, .012, {upper:1}, .09),
            sleeve(elbow, .071, .015, {upper:.52, lower:.48}, .12),
            sleeve(elbow.lerp(wrist,.44), .077, .015, {lower:.94, f"Sleeve.{side}":.06}, .12),
            sleeve(elbow.lerp(wrist,.79), .080, .014, {lower:.85, f"Sleeve.{side}":.15}, .13),
            sleeve(elbow.lerp(wrist,.85), .079, .014, {lower:.83, f"Sleeve.{side}":.17}, .13),
            sleeve(elbow.lerp(wrist,.87), .075, .013, {lower:.83, f"Sleeve.{side}":.17}, .13),
            sleeve(elbow.lerp(wrist,.85), .066, .012, {lower:.92, f"Sleeve.{side}":.08}, .09),
            sleeve(elbow.lerp(wrist,.67), .043, .004, {lower:1}, .06),
        ]
        if sign == -1:
            rows = list(reversed(rows))
        order = lambda i,j: i if sign == 1 else len(rows)-i
        loft(f"Lindon · Bell sleeve {side}", rows, [wool, trim, stitch, inner],
             lambda i,j: {6:1,7:2,8:1,9:3}.get(order(i,j),0), segments=40)
        hip, knee, ankle = [joint(prefix+k) for k in ("UpperLeg","LowerLeg","Foot")]
        thigh, calf, foot = [bones[prefix+k] for k in ("UpperLeg","LowerLeg","Foot")]

        def leg(center, rx, ry, weights, fold):
            return lambda a: (center + Vector((rx*math.cos(a)*(1+fold*math.sin(5*a)),
                                               ry*math.sin(a)*(1+fold*math.sin(5*a)),0)),weights)
        legs = [leg(ankle-Vector((0,0,.001)), .040,.047,{calf:.45,foot:.55},.04),
                leg(ankle.lerp(knee,.14),.043,.049,{calf:1},.11),
                leg(ankle.lerp(knee,.43),.055,.057,{calf:1},.10),
                leg(knee,.064,.064,{calf:.52,thigh:.48},.10),
                leg(knee.lerp(hip,.45),.073,.074,{thigh:1},.07),
                leg(hip,.081,.078,{thigh:.85,bones["hips"]:.15},.06)]
        loft(f"Lindon · Tapered trousers {side}",legs,[pants,trim],
             lambda i,j: int(i == 1),segments=32)
