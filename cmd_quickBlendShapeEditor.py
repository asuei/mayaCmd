import maya.cmds as cmds
import maya.mel as mel

WINDOW = "QuickBlendShapeEditor"

EDIT_STATE = {
    "node": None,
    "index": None
}

NORMAL_COLOR = (0.36, 0.36, 0.36)
EDIT_COLOR = (0.65, 0.12, 0.12)

# Create BlendShape
def create_quick_blendshape():

    selection = cmds.ls(sl=1,long=1,type="transform")

    if len(selection) != 2:
        cmds.warning("Please select exactly TWO polygon objects.")
        return

    source = selection[0]
    target = selection[1]

    # Validate polygon meshes
    for obj in selection:
        shapes = cmds.listRelatives(obj,shapes=True,noIntermediate=True,type="mesh")
        if not shapes:
            cmds.warning("{} is not a polygon mesh.".format(obj))
            return
    duplicate = cmds.duplicate(source,name="temp_blendShape")[0] # Duplicate source

    try:
        bs = cmds.blendShape(duplicate,target,name=target.split("|")[-1] + "_BS",origin="local")[0]
    finally:
        if cmds.objExists(duplicate):
            cmds.delete(duplicate)

    # Get target index
    indices = cmds.getAttr(bs + ".weight",multiIndices=True) or []
    if not indices:
        cmds.warning("No blendShape target found.")
        return
    index = indices[0]

    # Set initial weight to 1
    cmds.setAttr("{}.weight[{}]".format(bs, index),1.0)

    show_quick_editor(bs, index)


# End Target Editing
def end_edit():

    node = EDIT_STATE["node"]

    if node and cmds.objExists(node):

        try:
            cmds.sculptTarget(node,edit=True,target=-1)

        except Exception as e:
            cmds.warning(str(e))

    EDIT_STATE["node"] = None
    EDIT_STATE["index"] = None


# Toggle Edit Mode
def toggle_edit(node, index, button):

    # Finish editing
    if EDIT_STATE["node"] == node:
        end_edit()
        cmds.button(button,edit=True,label="Edit",backgroundColor=NORMAL_COLOR)
        return

    # Finish previous editing session
    end_edit()

    try:

        # Enter Maya native Target Editing Mode
        cmds.sculptTarget(node,edit=True,target=index)

        EDIT_STATE["node"] = node
        EDIT_STATE["index"] = index

        cmds.button(button,edit=True,label="Finish Editing",backgroundColor=EDIT_COLOR)

        cmds.select(clear=True)

    except Exception as e:

        cmds.warning("Cannot enter Target Editing Mode: {}".format(e))

# Sculpt Mode
def activate_smooth_target(node):

    if not EDIT_STATE["node"]:
        cmds.warning("Please enter Target Editing Mode first.")
        return
    geo = cmds.blendShape(node,query=True,geometry=True)
    cmds.select(geo,r=1)
    try:
        mel.eval('setMeshSculptTool "Sculpt";')
        mel.eval('setMeshSculptTool("SmoothTarget");')

    except Exception as e:
        cmds.warning(
            "Cannot activate Smooth Target: {}".format(e)
        )

# Mirror / Flip Target
def target_operation(operation, node, index, edit_button):

    if not cmds.objExists(node):
        cmds.warning("BlendShape node no longer exists.")
        return

    # Check current editing state
    was_editing = EDIT_STATE["node"] == node

    # Temporarily exit Sculpt Editing
    if was_editing:
        end_edit()

    try:

        if operation == "mirror":
            cmds.blendShape(node,edit=1,mirrorTarget=(0, index),mirrorDirection=1,symmetryAxis="X",symmetrySpace=1)
        elif operation == "flip":
            cmds.blendShape(node,edit=1,flipTarget=(0, index),symmetryAxis="X",symmetrySpace=1)
        cmds.symmetricModelling(symmetry=False)
        print("{} Target completed.".format(operation.capitalize()))

    except Exception as e:
        cmds.warning("{} Target failed: {}".format(operation.capitalize(),e))

    finally:

        # Resume Target Editing
        if was_editing:
            try:
                cmds.sculptTarget(node,edit=True,target=index)
                EDIT_STATE["node"] = node
                EDIT_STATE["index"] = index
                cmds.button(edit_button,edit=True,label="Finish Editing",backgroundColor=EDIT_COLOR)

            except Exception as e:
                end_edit()
                cmds.button(edit_button,edit=True,label="Edit",backgroundColor=NORMAL_COLOR)
                cmds.warning("Cannot resume Target Editing: {}".format(e))

# Create Final Shape
def create_final_shape(node, index, target):

    if not cmds.objExists(node):
        cmds.warning("BlendShape node no longer exists.")
        return

    if not cmds.objExists(target):
        cmds.warning("Target object no longer exists.")
        return

    try:
        # End Target Editing if active
        end_edit()

        cmds.setAttr("{}.weight[{}]".format(node, index),1.0)
        new_mesh = cmds.duplicate(target,returnRootsOnly=True,name=target.split("|")[-1] + "_FinalShape")[0]
        cmds.delete(new_mesh,constructionHistory=True)

        current_x = cmds.getAttr(new_mesh + ".translateX")
        cmds.setAttr(new_mesh + ".translateX",current_x + 3.0)
        cmds.delete(node)

        if cmds.window(WINDOW, exists=True):
            cmds.deleteUI(WINDOW)

        cmds.select(new_mesh, replace=True)

    except Exception as e:
        cmds.warning("Create Final Shape failed: {}".format(e))


# Quick BlendShape Editor UI
def show_quick_editor(node, index):

    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)

    end_edit()

    # Get target name
    #aliases = cmds.aliasAttr(node, query=True) or []

    #attr = "{}.weight[{}]".format(node, index)
    attr = node+'.envelope'

    # Get target mesh
    target = cmds.listConnections(node + ".outputGeometry",source=False,destination=True,type="mesh")
    geometries = cmds.blendShape(node,query=True,geometry=True)
    if not geometries:
        cmds.warning("Cannot find blendShape target geometry.")
        return
    target = geometries[0]

    # Create window
    cmds.window(WINDOW,title="Quick BlendShape Editor",widthHeight=(380, 180),sizeable=True)
    cmds.columnLayout(adjustableColumn=True,rowSpacing=10,columnOffset=("both", 12))

    cmds.separator(height=5)
    cmds.text(label=node,align="left")
    
    cmds.attrFieldSliderGrp(attribute=attr,minValue=0.0,maxValue=1.0,step=0.01)
    
    edit_button = cmds.button(label="Edit",height=32,backgroundColor=NORMAL_COLOR)
    cmds.button(edit_button,edit=True,command=lambda *_:toggle_edit(node, index, edit_button))
    cmds.gridLayout(numberOfRowsColumns=[1,3],cellWidth=106)
    sculpt_button = cmds.button(label="sculpt",command=lambda *_: activate_smooth_target(node))
    mirror_button = cmds.button(label="mirror",command=lambda *_: target_operation("mirror",node,index,edit_button))
    flip_button = cmds.button(label="flip",command=lambda *_: target_operation("flip",node,index,edit_button))
    cmds.setParent("..")
    
    cmds.button(label="Finish",command=lambda *_:create_final_shape(node, index, target))
    cmds.showWindow(WINDOW)
    cmds.separator(height=5)

create_quick_blendshape()
