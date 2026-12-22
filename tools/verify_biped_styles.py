"""Regression checks for optional motion presets. Run with python tools/verify_biped_styles.py."""
from pathlib import Path
import json
import tempfile
import numpy as np
from PIL import Image
import biped_gait as g
from verify_biped import check_balance, check_motion


def check():
    total = 0
    for arch, base in g.BODIES.items():
        side = arch == g.SIDE
        n = 4 if side else 8
        view = "side2" if side else "iso8"
        for style in g.STYLES:
            assert g.styled(arch, style, 0) is base
        assert g.styled(arch) is base
        for style in ("masculine", "feminine"):
            for strength in (25, 60, 100):
                c = g.styled(arch, style, strength)
                check_motion(c, n)
                check_balance(c, n)
                direction = g.STYLES[style]
                assert (g.stride(c, 0) - g.stride(base, 0)) * direction > 0
                assert (sum(g.clock(c,"walk",n)) - sum(g.clock(base,"walk",n))) * direction > 0
                assert abs(g.expression(c,1)) < abs(g.expression(c,0))
                for clip,(a,b) in g.CLIPS.items():
                    meta = g.metadata(arch, view, clip, config=c)
                    assert (meta["motionStyle"],meta["strength"]) == (style,strength)
                    frames = meta["frames"]
                    speeds = [f["advancePx"]/f["durationMs"] for f in frames]
                    if clip in g.STOPS:
                        assert speeds[-1] == 0 and frames[-1]["doubleSupport"]
                        a,b = 1,0
                    assert all((y-x)*(b-a) >= -1e-8 for x,y in zip(speeds,speeds[1:]))
                    total += 1
        assert "motionStyle" not in g.metadata(arch,view,"walk")
    for invalid in (-1, 101, 0.5):
        try:
            g.styled("studio_64", "feminine", invalid)
        except ValueError:
            continue
        raise AssertionError(invalid)
    # Interleave presets in one process to expose cache leaks and QC reference mismatches.
    arch, view = "studio_64","topdown4"
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)/arch/view
        for style,level in [("feminine",60),("masculine",100),("masculine",0),("neutral",100)]:
            g.build(arch,view,"walk",d,False,motion_style=style,strength=level)
            meta = json.loads((folder/"walk.gait.json").read_bytes())
            report = dict(qc=dict(totalClipFrames=0, totalEmptyFrames=0,
                                  floatingFootRows=[], hint=None, **{"pass": True}))
            with Image.open(folder/"walk.png") as sheet:
                g.compare_sheet(sheet,arch,view,"walk",report,style,level)
                assert report["gaitReference"] == meta
                assert all(max(row.values()) == 0 for row in report["qc"]["gaitDeviation"].values())
                if level == 0 or style == "neutral":
                    root = Path(__file__).resolve().parents[1]/"mannequins"/arch/view
                    with Image.open(root/"walk.png") as default:
                        assert np.array_equal(sheet,default)
                    assert json.loads((root/"walk.gait.json").read_bytes()) == meta
    print(f"OK: {total} motion checks, preset isolation, default fallback and matching QC references")


if __name__ == "__main__":
    check()
