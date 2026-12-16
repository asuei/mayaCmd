# Vertex Relative Move
import maya.cmds as cmds
import math
import re

# Vector Utilities

def vrm_add(a, b):
    return [a[i] + b[i] for i in range(3)]

def vrm_sub(a, b):
    return [a[i] - b[i] for i in range(3)]

def vrm_mul(a, s):
    return [x * s for x in a]

def vrm_dot(a, b):
    return sum(a[i] * b[i] for i in range(3))

def vrm_cross(a, b):
    return a[1]*b[2] - a[2]*b[1],a[2]*b[0] - a[0]*b[2],a[0]*b[1] - a[1]*b[0]

def vrm_length(a):
    return math.sqrt(vrm_dot(a, a))

def vrm_normalize(a):
    l = vrm_length(a)
    if l < 1e-10:
        raise RuntimeError("Invalid normal or direction.")
    return vrm_mul(a, 1.0 / l)

# Get Mesh Information

def vrm_get_mesh_shapes(transform):

    shapes = cmds.listRelatives(transform,shapes=True,fullPath=True) or []
    visible = []
    original = []

    for shape in shapes:

        if cmds.nodeType(shape) != "mesh":
            continue

        if cmds.getAttr(shape + ".intermediateObject"):
            original.append(shape)
        else:
            visible.append(shape)

    if not visible:
        raise RuntimeError("Cannot find visible mesh.")

    if not original:
        raise RuntimeError(
            "Cannot find Orig Mesh."
        )

    return visible[0], original[0]


def vrm_get_vertex_position(shape, index):
    return cmds.pointPosition("{}.vtx[{}]".format(shape, index),world=True)


def vrm_get_neighbors(shape, index):

    vertex = "{}.vtx[{}]".format(shape, index)

    edges = cmds.polyListComponentConversion(vertex,fromVertex=True,toEdge=True)
    neighbors = cmds.polyListComponentConversion(edges,fromEdge=True,toVertex=True)
    neighbors = cmds.filterExpand(neighbors,selectionMask=31,expand=True) or []

    ids = []
    for v in neighbors:
        match = re.search(r'\.vtx\[(\d+)\]',v)
        if match:
            vid = int(match.group(1))
            if vid != index and vid not in ids:
                ids.append(vid)

    return ids

# Order Four Vertices Around Their Centroid

def vrm_order_vertices(vertex_ids, points):

    center = [
        sum(p[i] for p in points) / 4.0
        for i in range(3)
    ]

    vectors = [
        vrm_sub(p, center)
        for p in points
    ]

    best = None
    best_len = 0.0

    for i in range(4):
        for j in range(i + 1, 4):
            n = vrm_cross(vectors[i],vectors[j])
            if vrm_length(n) > best_len:
                best = n
                best_len = vrm_length(n)

    if best is None or best_len < 1e-10:
        raise RuntimeError(
            "Four vertices are nearly collinear."
        )

    normal = vrm_normalize(best)

    longest = max(
        range(4),
        key=lambda i: vrm_length(vectors[i])
    )

    axis_x = vrm_normalize(vectors[longest])

    axis_y = vrm_normalize(
        vrm_cross(normal, axis_x)
    )

    angles = []
    for i, v in enumerate(vectors):
        angle = math.atan2(vrm_dot(v, axis_y),vrm_dot(v, axis_x))
        angles.append((angle, i))

    angles.sort()

    ordered_ids = [
        vertex_ids[i]
        for _, i in angles
    ]

    return ordered_ids


# --------------------------------------------------
# Bilinear Surface
# Order: P00, P10, P11, P01
# --------------------------------------------------

def vrm_surface(points, u, v):

    p00, p10, p11, p01 = points

    return vrm_add(
        vrm_add(vrm_mul(p00, (1-u)*(1-v)),vrm_mul(p10, u*(1-v))),
        vrm_add(vrm_mul(p11, u*v),vrm_mul(p01, (1-u)*v))
    )


def vrm_derivatives(points, u, v):

    p00, p10, p11, p01 = points

    du = vrm_add(
        vrm_mul(vrm_sub(p10, p00),1-v),
        vrm_mul(vrm_sub(p11, p01),v)
    )

    dv = vrm_add(
        vrm_mul(vrm_sub(p01, p00),1-u),
        vrm_mul(vrm_sub(p11, p10),u)
    )

    return du, dv


# --------------------------------------------------
# Solve UV Using Gauss-Newton
# --------------------------------------------------

def vrm_solve_uv(points, target):

    u = 0.5
    v = 0.5

    for iteration in range(50):
        s = vrm_surface(points, u, v)
        residual = vrm_sub(target, s)
        du, dv = vrm_derivatives(points,u,v)

        a = vrm_dot(du, du)
        b = vrm_dot(du, dv)
        c = vrm_dot(dv, dv)

        r1 = vrm_dot(du, residual)
        r2 = vrm_dot(dv, residual)

        det = a*c - b*b

        if abs(det) < 1e-12:
            raise RuntimeError(
                "Cannot solve UV coordinates."
            )

        delta_u = (r1*c - r2*b) / det
        delta_v = (r2*a - r1*b) / det

        u += delta_u
        v += delta_v

        if abs(delta_u) + abs(delta_v) < 1e-8:
            break

    return u, v


# --------------------------------------------------
# Main
# --------------------------------------------------

def vrm_move_vertex():

    selection = cmds.ls(selection=True,flatten=True)

    if not selection or len(selection) != 1:
        cmds.error("Please select exactly ONE vertex.")

    match = re.match(r'(.+)\.vtx\[(\d+)\]',selection[0])
    if not match:
        cmds.error("Please select a mesh vertex.")

    transform = match.group(1)
    center_id = int(match.group(2))

    visible_shape, orig_shape = vrm_get_mesh_shapes(transform)
    neighbor_ids = vrm_get_neighbors(visible_shape,center_id)

    if len(neighbor_ids) != 4:
        cmds.error("Requires exactly 4 connected neighbors. "
            "Found: {}".format(len(neighbor_ids))
        )

    orig_center = vrm_get_vertex_position(orig_shape,center_id)

    # Original neighbor positions
    orig_points = [
        vrm_get_vertex_position(orig_shape, i)
        for i in neighbor_ids
    ]

    # Order neighbors using original positions
    ordered_ids = vrm_order_vertices(neighbor_ids,orig_points)

    # Rebuild ordered original points
    orig_points = [
        vrm_get_vertex_position(orig_shape, i)
        for i in ordered_ids
    ]

    # Get deformed neighbor positions
    new_points = [vrm_get_vertex_position(visible_shape, i)for i in ordered_ids]

    # Solve original UV
    u, v = vrm_solve_uv(orig_points,orig_center)

    # Original surface position
    orig_surface = vrm_surface(orig_points,u,v)

    # Original surface normal
    du, dv = vrm_derivatives(orig_points,u,v)
    orig_normal = vrm_normalize(vrm_cross(du, dv))

    # Signed original height
    height = vrm_dot(vrm_sub(orig_center, orig_surface),orig_normal)

    # Deformed surface position
    new_surface = vrm_surface(new_points,u,v)

    # Deformed surface normal
    new_du, new_dv = vrm_derivatives(new_points,u,v)
    new_normal = vrm_normalize(vrm_cross(new_du, new_dv))

    # Calculate final position
    final_position = vrm_add(
        new_surface,
        vrm_mul(new_normal, height)
    )

    # Move vertex
    cmds.move(final_position[0],final_position[1],final_position[2],"{}.vtx[{}]".format(visible_shape, center_id),absolute=True,worldSpace=True)

vrm_move_vertex()
