"""Editable, axis-aligned bench for the standalone Assembly probe."""
import os
import tempfile

from assembly_mode import App, Project


def tie_top(p):
    p.tie("Top", "Left", ((0, 0, 1), (9, 10, p.master_value("Height"))))


def open_bench(root):
    """Seed a complete project before publishing its folder. Never replace an existing bench."""
    folder = os.path.join(root, "Bench")
    if not os.path.exists(folder):
        with tempfile.TemporaryDirectory(dir=root) as staging:
            p = Project(os.path.join(staging, "Bench"), create=True)
            try:
                p.set_master("Height", 390)
                p.set_master("Depth", 310)
                V, R = App.Vector, App.Rotation
                upright = R(V(0, 0, 1), 90).multiply(R(V(1, 0, 0), 90))
                for name, x in (("Left", 0), ("Right", 622)):
                    p.make_component(name, dict(Width="=Depth", Length="=Height", Thickness=18),
                                     App.Placement(V(x, 0, 0), upright))
                p.make_component("Top", dict(Width=640, Length="=Depth", Thickness=24),
                                 App.Placement(V(0, 0, 390), R()))
                tie_top(p)
                p.save()
            finally:
                p.close()
            os.rename(p.folder, folder)
    return Project(folder)


def lift(p, distance):
    placement = p.link("Top").Placement
    placement.Base = placement.Base + App.Vector(0, 0, distance)
    p.move("Top", placement)


def set_tied(p, tied):
    if tied:
        with p.action("Seat and tie the top"):
            lift(p, p.master_value("Height") - p.world_box("Top").ZMin)
            tie_top(p)
    else:
        p.untie("Top")


def check():
    with tempfile.TemporaryDirectory() as root:
        p = open_bench(root)
        assert p.world_box("Right").XMax == 640
        p.set_master("Height", 480)
        p.set_master("Depth", 365)
        assert all(abs(p.world_box(s).YLength - 365) < 1e-5 for s in ("Left", "Right", "Top"))
        assert abs(p.world_box("Top").ZMin - 480) < 1e-5
        lift(p, 30)
        p.set_master("Height", 520)
        assert abs(p.world_box("Top").ZMin - 550) < 1e-5
        set_tied(p, False)
        p.set_master("Height", 430)
        assert abs(p.world_box("Top").ZMin - 550) < 1e-5
        set_tied(p, True)
        assert abs(p.world_box("Top").ZMin - 430) < 1e-5
        p.undo()
        assert not p.ties_of("Top") and abs(p.world_box("Top").ZMin - 550) < 1e-5
        set_tied(p, True)
        p.resize("Top", "Thickness", 30)
        p.save()
        p.close()
        p = open_bench(root)
        assert p.ties_of("Top") and abs(p.world_box("Top").ZMax - 460) < 1e-5
        p.close()
        print("Bench passed including copy, undo, save and reopen")


if __name__ == "__main__":
    check()
