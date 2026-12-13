import maya.cmds as cmds

def set_all_target_weights_to_one(blendshape):

    geometries = cmds.blendShape(
        blendshape, query=True, geometry=True
    ) or []

    for geo_index, geo in enumerate(geometries):

        vertex_count = cmds.polyEvaluate(geo, vertex=True)

        target_indices = cmds.getAttr(
            "{}.inputTarget[{}].inputTargetGroup".format(
                blendshape, geo_index
            ),
            multiIndices=True
        ) or []

        for target_index in target_indices:

            for vtx in range(vertex_count):

                attr = (
                    "{}.inputTarget[{}].inputTargetGroup[{}].targetWeights[{}]"
                    .format(blendshape, geo_index, target_index, vtx)
                )

                cmds.setAttr(attr, 1.0)

    print("Finished: All target weights set to 1.")


# Usage
set_all_target_weights_to_one("blendShape1")
