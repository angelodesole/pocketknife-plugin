#! python3
"""Spike: does Rhino 8 keep group membership inside block definitions?

Throwaway test, not a command. Run it with _RunPythonScript.

Mode=Create
    Select grouped objects. The script builds a block definition from copies
    of them, keeping each object's group list in its attributes and writing
    the group names as user text (key ``pk.groups``). It inserts two
    instances to the right of the selection. The originals are not touched.

Mode=Report
    Select any objects (exploded pieces, block instances, objects in a
    BlockEdit session) and read their group lists and ``pk.groups`` user text
    in the command history. For a block instance it also lists the objects
    of its definition.
"""

from __future__ import annotations

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System

USER_TEXT_KEY = "pk.groups"


def group_names(doc, attributes):
    """Returns the groups listed in object attributes.

    Args:
        doc: The Rhino document.
        attributes: Rhino.DocObjects.ObjectAttributes.

    Returns:
        A list of "index:name" strings, "index:<missing>" for an index with no
        live group in the document.
    """
    indices = attributes.GetGroupList()
    if not indices:
        return []
    names = []
    for index in indices:
        group = doc.Groups.FindIndex(index)
        if group is None or group.IsDeleted:
            names.append(f"{index}:<missing>")
        else:
            names.append(f"{index}:{group.Name}")
    return names


def describe(doc, rhino_object, indent="  "):
    """Prints the groups and user text of one object.

    Args:
        doc: The Rhino document.
        rhino_object: A Rhino.DocObjects.RhinoObject.
        indent: Prefix for the printed line.
    """
    attributes = rhino_object.Attributes
    user_text = attributes.GetUserString(USER_TEXT_KEY)
    print(
        f"{indent}{rhino_object.ObjectType} {str(rhino_object.Id)[:8]}"
        f"  groups={group_names(doc, attributes)}"
        f"  {USER_TEXT_KEY}={user_text!r}"
    )


def get_mode():
    """Asks for the mode.

    Returns:
        "Create", "Report" or None when cancelled.
    """
    getter = Rhino.Input.Custom.GetOption()
    getter.SetCommandPrompt("Spike mode")
    create = getter.AddOption("Create")
    report = getter.AddOption("Report")
    if getter.Get() != Rhino.Input.GetResult.Option:
        return None
    index = getter.OptionIndex()
    if index == create:
        return "Create"
    if index == report:
        return "Report"
    return None


def get_objects(prompt):
    """Asks for objects.

    Args:
        prompt: Command prompt.

    Returns:
        A list of RhinoObject, empty when cancelled.
    """
    getter = Rhino.Input.Custom.GetObject()
    getter.SetCommandPrompt(prompt)
    getter.GroupSelect = False
    getter.SubObjectSelect = False
    getter.GetMultiple(1, 0)
    if getter.CommandResult() != Rhino.Commands.Result.Success:
        return []
    return [getter.Object(i).Object() for i in range(getter.ObjectCount)]


def create(doc):
    """Builds a test block from the selection and inserts two instances."""
    objects = get_objects("Select grouped objects for the test block")
    if not objects:
        return
    box = rg.BoundingBox.Empty
    geometries = System.Collections.Generic.List[rg.GeometryBase]()
    attributes = System.Collections.Generic.List[Rhino.DocObjects.ObjectAttributes]()
    for rhino_object in objects:
        box = rg.BoundingBox.Union(box, rhino_object.Geometry.GetBoundingBox(True))
        geometries.Add(rhino_object.Geometry.Duplicate())
        copy = rhino_object.Attributes.Duplicate()
        copy.SetUserString(USER_TEXT_KEY, ",".join(group_names(doc, copy)))
        attributes.Add(copy)

    name = doc.InstanceDefinitions.GetUnusedInstanceDefinitionName("pkGroupSpike")
    base = box.Min
    index = doc.InstanceDefinitions.Add(
        name, "pk group spike", base, geometries, attributes
    )
    if index < 0:
        print("Spike: InstanceDefinitions.Add failed.")
        return

    step = max(box.Diagonal.X, 1.0) * 1.5
    for k in (1, 2):
        move = rg.Transform.Translation(rg.Vector3d(step * k, 0.0, 0.0))
        doc.Objects.AddInstanceObject(index, move)

    print(f"Spike: block '{name}' created, two instances to the right.")
    print("Definition objects as stored by Rhino:")
    for rhino_object in doc.InstanceDefinitions[index].GetObjects():
        describe(doc, rhino_object)
    doc.Views.Redraw()


def report(doc):
    """Prints groups and user text of the selected objects."""
    objects = get_objects("Select objects to report")
    for rhino_object in objects:
        describe(doc, rhino_object)
        if isinstance(rhino_object, Rhino.DocObjects.InstanceObject):
            definition = rhino_object.InstanceDefinition
            print(f"    definition '{definition.Name}':")
            for inner in definition.GetObjects():
                describe(doc, inner, "      ")


def main():
    """Runs the spike."""
    doc = sc.doc
    mode = get_mode()
    if mode == "Create":
        create(doc)
    elif mode == "Report":
        report(doc)


if __name__ == "__main__":
    main()
