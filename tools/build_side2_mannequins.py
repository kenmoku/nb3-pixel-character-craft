"""
Clean-Room CC0 2D Side-Scroller Chibi Mannequin Generator (`side_chibi_64` / `side2`)
=====================================================================================
Generates 100% original CC0 2D side-scroller chibi mannequins (~1.8-head SD platformer/MMO
proportions, 64x64 cell, ~54-55px tall) with decoupled head_yaw (24 deg cute 3/4 face) and
body_yaw (72 deg flat 2D platformer plane, pitch_sin = 0.0):

  - idle.png : 4-frame gentle breathing stand cycle (256x128: Row 0 = Right, Row 1 = Left)
  - walk.png : 4-frame classic symmetric 1px-bounce walk1 (180ms/f, UP/DOWN/UP/DOWN, wide hands)
  - run.png  : 4-frame forward-leaning energetic platformer sprint (120ms/f)
  - jump.png : 4-frame jump arc (Anticipation -> Rise -> Apex Tuck -> Landing Cushion)

Exports 16:9 1x4 #FF00FF NB3 pose cards (192x108 virtual grid -> 2560x1440 = 13.3x scale,
generous 48px slot spacing for fluffy hair, hats, and capes!) plus 1:1 ref_pose_idle_R.png.
"""

import os
import sys
import json
import math
import numpy as np
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN_ROOT = os.path.join(REPO_ROOT, "mannequins")
SAMPLES_ROOT = os.path.join(REPO_ROOT, "samples")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mannequin_library as bml

CFG = {
    "cell": 64,
    "foot_y": 58.0,
    "head_rx": 14.4, "head_ry": 12.6, "head_rz": 12.6,
    "head_y": 39.5,
    "chest_rx": 5.6, "chest_ry": 4.4, "chest_rz": 5.0, "chest_y": 21.0,
    "waist_rx": 5.2, "waist_ry": 3.0, "waist_rz": 4.8, "waist_y": 15.2,
    "hip_y": 12.4, "hip_x": 2.1,
    "sh_y": 22.8, "sh_x": 5.6,
    "upper_arm": 5.0, "fore_arm": 4.6,
    "arm_ra": 1.75, "arm_rb": 1.65, "hand_r": 3.0,
    "leg_ra": 2.35, "leg_rb": 2.05, "ankle_r": 1.9,
    "foot_r": 2.0, "toe_len": 3.8, "ankle_y0": 1.85,
    "crease_dz": 2.4,
    "eye_w": 3, "eye_h": 4,
}


def build_side2_frame(
    bob,
    r_leg_fwd, l_leg_fwd,
    r_foot_lift, l_foot_lift,
    r_toe_pitch, l_toe_pitch,
    r_arm_swing, l_arm_swing,
    r_elbow_bend=14.0, l_elbow_bend=14.0,
    lean_deg=2.0,
    head_yaw_deg=24.0, body_yaw_deg=72.0,
    air_lift=0.0, foot_scale=0.80,
):
    cfg = CFG
    head_yaw = math.radians(head_yaw_deg)
    body_yaw = math.radians(body_yaw_deg)
    cv = bml.PixelZCanvas(cfg["cell"], cfg["foot_y"], pitch_sin=0.0)

    hip_y = cfg["hip_y"] + bob + air_lift
    piv = (0.0, hip_y, 0.0)

    def xform(pt):
        return bml.rot_x_local(pt[0], pt[1], pt[2], piv[0], piv[1], piv[2], lean_deg)

    chest_c = xform((0.0, cfg["chest_y"] + bob + air_lift, 0.0))
    waist_c = xform((0.0, cfg["waist_y"] + bob + air_lift, 0.0))
    head_c_body = bml.rot_x_local(
        0.0, cfg["head_y"] + bob + air_lift, 0.3,
        piv[0], piv[1], piv[2], lean_deg * 0.15
    )

    L_rest = (cfg["hip_y"] + 1.0) - cfg["ankle_y0"]
    L1 = L_rest * 0.54
    L2 = L_rest * 0.51

    def build_leg(side_sign, fwd, lift, toe_pitch):
        hip = (side_sign * cfg["hip_x"], hip_y, 0.0)
        ankle_raw = (side_sign * (cfg["hip_x"] * foot_scale), cfg["ankle_y0"] + lift + air_lift, fwd)
        knee, ankle = bml.solve_2bone_ik_yz(hip, ankle_raw, L1, L2)
        tp = math.radians(toe_pitch)
        toe = (
            ankle[0],
            max(cfg["ankle_y0"] - 0.10, ankle[1] - 0.08 + cfg["toe_len"] * math.sin(tp)),
            ankle[2] + cfg["toe_len"] * math.cos(tp),
        )
        return hip, knee, ankle, toe

    r_hip, r_knee, r_ankle, r_toe = build_leg(-1.0, r_leg_fwd, r_foot_lift, r_toe_pitch)
    l_hip, l_knee, l_ankle, l_toe = build_leg(+1.0, l_leg_fwd, l_foot_lift, l_toe_pitch)

    def build_arm(side_sign, swing_deg, elbow_deg):
        sh = xform((side_sign * cfg["sh_x"], cfg["sh_y"] + bob + air_lift, 0.0))
        r1 = math.radians(swing_deg + lean_deg * 0.25)
        el = (
            sh[0] + side_sign * 0.9,
            sh[1] - cfg["upper_arm"] * math.cos(r1),
            sh[2] + cfg["upper_arm"] * math.sin(r1),
        )
        r2 = r1 + math.radians(elbow_deg)
        hand = (
            el[0] + side_sign * 0.25,
            el[1] - cfg["fore_arm"] * math.cos(r2),
            el[2] + cfg["fore_arm"] * math.sin(r2),
        )
        return sh, el, hand

    r_sh, r_el, r_hand = build_arm(-1.0, r_arm_swing, r_elbow_bend)
    l_sh, l_el, l_hand = build_arm(+1.0, l_arm_swing, l_elbow_bend)

    cv.draw_ellipsoid(chest_c, cfg["chest_rx"], cfg["chest_ry"], cfg["chest_rz"], body_yaw, bml.PID_CHEST, bml.COL_RIGHT)
    cv.draw_ellipsoid(waist_c, cfg["waist_rx"], cfg["waist_ry"], cfg["waist_rz"], body_yaw, bml.PID_WAIST, bml.COL_MID, z_bias=0.06)

    cv.draw_capsule(r_hip, r_knee, cfg["leg_ra"], cfg["leg_rb"], body_yaw, bml.PID_R_LEG, bml.COL_RIGHT)
    cv.draw_capsule(r_knee, r_ankle, cfg["leg_rb"], cfg["ankle_r"], body_yaw, bml.PID_R_LEG, bml.COL_RIGHT)
    cv.draw_capsule(r_ankle, r_toe, cfg["foot_r"], cfg["foot_r"] * 0.90, body_yaw, bml.PID_R_LEG, bml.COL_RIGHT)

    cv.draw_capsule(l_hip, l_knee, cfg["leg_ra"], cfg["leg_rb"], body_yaw, bml.PID_L_LEG, bml.COL_LEFT)
    cv.draw_capsule(l_knee, l_ankle, cfg["leg_rb"], cfg["ankle_r"], body_yaw, bml.PID_L_LEG, bml.COL_LEFT)
    cv.draw_capsule(l_ankle, l_toe, cfg["foot_r"], cfg["foot_r"] * 0.90, body_yaw, bml.PID_L_LEG, bml.COL_LEFT)

    cv.draw_capsule(r_sh, r_el, cfg["arm_ra"], cfg["arm_rb"], body_yaw, bml.PID_R_ARM, bml.COL_RIGHT, z_bias=0.25)
    cv.draw_capsule(r_el, r_hand, cfg["arm_rb"], cfg["arm_rb"] * 1.05, body_yaw, bml.PID_R_ARM, bml.COL_RIGHT, z_bias=0.28)
    cv.draw_ellipsoid(r_hand, cfg["hand_r"], cfg["hand_r"] * 0.95, cfg["hand_r"], body_yaw, bml.PID_R_ARM, bml.COL_RIGHT, z_bias=0.35)

    cv.draw_capsule(l_sh, l_el, cfg["arm_ra"], cfg["arm_rb"], body_yaw, bml.PID_L_ARM, bml.COL_LEFT, z_bias=0.10)
    cv.draw_capsule(l_el, l_hand, cfg["arm_rb"], cfg["arm_rb"] * 1.05, body_yaw, bml.PID_L_ARM, bml.COL_LEFT, z_bias=0.12)
    cv.draw_ellipsoid(l_hand, cfg["hand_r"], cfg["hand_r"] * 0.95, cfg["hand_r"], body_yaw, bml.PID_L_ARM, bml.COL_LEFT, z_bias=0.16)

    hwx, hwy, hwz = bml.local_to_world(head_c_body[0], head_c_body[1], head_c_body[2], body_yaw)
    sh_y, ch_y = math.sin(head_yaw), math.cos(head_yaw)
    hlx = hwx * ch_y - hwz * sh_y
    hlz = hwx * sh_y + hwz * ch_y
    head_c_local = (hlx, hwy, hlz)
    cv.draw_ellipsoid(head_c_local, cfg["head_rx"], cfg["head_ry"], cfg["head_rz"], head_yaw, bml.PID_HEAD, bml.COL_MID, z_bias=0.55)

    cfg_eyes = dict(cfg)
    cfg_eyes["eye_rel"] = {1: [(-3, 2), (5, 2)]}
    return cv.finalize_pixel_art(1, head_c_local, head_yaw, cfg_eyes)


def build_cycles():
    # 1. Idle (4-frame gentle breathing stand1)
    idle = [
        build_side2_frame(
            bob=b, r_leg_fwd=-1.5, l_leg_fwd=+1.8,
            r_foot_lift=0.0, l_foot_lift=0.0,
            r_toe_pitch=0.0, l_toe_pitch=0.0,
            r_arm_swing=-28.0 + ab, l_arm_swing=+28.0 - ab,
            r_elbow_bend=12.0, l_elbow_bend=12.0, lean_deg=0.0,
        )
        for b, ab in [(0.0, 0.0), (-0.4, -2.0), (-0.9, -4.0), (-0.4, -2.0)]
    ]

    jump = [
        # f0: Anticipation Crouch
        build_side2_frame(
            bob=-1.8, r_leg_fwd=-2.2, l_leg_fwd=+2.6,
            r_foot_lift=0.0, l_foot_lift=0.0,
            r_toe_pitch=0.0, l_toe_pitch=0.0,
            r_arm_swing=-42.0, l_arm_swing=-34.0,
            r_elbow_bend=24.0, l_elbow_bend=24.0, lean_deg=6.0, air_lift=0.0,
        ),
        # f1: Launch / Rising
        build_side2_frame(
            bob=0.0, r_leg_fwd=-4.0, l_leg_fwd=+4.2,
            r_foot_lift=2.8, l_foot_lift=1.8,
            r_toe_pitch=-32.0, l_toe_pitch=-18.0,
            r_arm_swing=+68.0, l_arm_swing=+76.0,
            r_elbow_bend=32.0, l_elbow_bend=36.0, lean_deg=2.0, air_lift=2.5,
        ),
        # f2: Apex Mid-Air Tuck (Signature cute MapleStory jump!)
        build_side2_frame(
            bob=0.0, r_leg_fwd=-5.2, l_leg_fwd=+5.0,
            r_foot_lift=4.4, l_foot_lift=3.6,
            r_toe_pitch=-40.0, l_toe_pitch=-24.0,
            r_arm_swing=-52.0, l_arm_swing=+74.0,
            r_elbow_bend=20.0, l_elbow_bend=44.0, lean_deg=3.0, air_lift=3.2,
        ),
        # f3: Landing Cushion
        build_side2_frame(
            bob=-1.5, r_leg_fwd=-3.0, l_leg_fwd=+3.4,
            r_foot_lift=0.0, l_foot_lift=0.0,
            r_toe_pitch=0.0, l_toe_pitch=0.0,
            r_arm_swing=-34.0, l_arm_swing=+36.0,
            r_elbow_bend=18.0, l_elbow_bend=20.0, lean_deg=4.5, air_lift=0.0,
        ),
    ]

    import biped_gait as gait
    cycles = {"idle": idle, "jump": jump}
    cfg = gait.BODIES[gait.SIDE]
    for clip in gait.CLIPS:
        cycles[clip] = [gait.render(cfg, "side2", gait.pose(cfg,clip,i,4)[0], 2, 72.) for i in range(4)]
    return cycles


def export_card_1x4(frames, out_path):
    gw, gh = 192, 108
    cx4 = [24, 72, 120, 168]
    base_y = 92
    card = Image.new("RGBA", (gw, gh), (255, 0, 255, 255))
    for i, im in enumerate(frames):
        a = np.array(im)
        ys, xs = np.where(a[..., 3] >= 180)
        cr = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        tx = max(1, min(gw - 1 - cr.shape[1], cx4[i] - 32 + int(xs.min())))
        ty = max(1, min(gh - 1 - cr.shape[0], base_y - 58 + int(ys.min())))
        card.alpha_composite(Image.fromarray(cr, "RGBA"), (tx, ty))
    card.convert("RGB").resize((2560, 1440), Image.NEAREST).save(out_path)


def build_all():
    out_dir = os.path.join(MAN_ROOT, "side_chibi_64", "side2")
    card_dir = os.path.join(out_dir, "cards")
    os.makedirs(card_dir, exist_ok=True)
    os.makedirs(os.path.join(SAMPLES_ROOT, "gifs"), exist_ok=True)
    os.makedirs(os.path.join(SAMPLES_ROOT, "side2"), exist_ok=True)

    cycles = build_cycles()
    import biped_gait as gait
    for clip in gait.CLIPS:
        with open(os.path.join(out_dir,clip+".gait.json"),"w",encoding="utf8") as f:
            json.dump(gait.metadata(gait.SIDE,"side2",clip),f,indent=2)
    for kind, fs_r in cycles.items():
        # Save 256x128 sheet (Row 0 = R, Row 1 = L auto-mirrored)
        sh = Image.new("RGBA", (256, 128), (0, 0, 0, 0))
        clips = 0
        y0s, y1s = [], []
        for i, im_r in enumerate(fs_r):
            sh.paste(im_r, (i * 64, 0))
            sh.paste(im_r.transpose(Image.FLIP_LEFT_RIGHT), (i * 64, 64))
            a = np.array(im_r)
            ys, xs = np.where(a[..., 3] > 0)
            y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
            y0s.append(y0); y1s.append(y1)
            if y0 == 0 or y1 == 63 or x0 == 0 or x1 == 63:
                clips += 1
        sh.save(os.path.join(out_dir, f"{kind}.png"))
        export_card_1x4(fs_r, os.path.join(card_dir, f"ref2_{kind}_R_1x4.png"))
        print(f"[OK] side_chibi_64 / side2 / {kind:4s} -> 256x128 | y0={y0s} y1={y1s} clips={clips}")

    # Export 1:1 idle pose guide for Step 1 ref1 creation!
    idle0 = Image.new("RGBA", (64, 64), (255, 0, 255, 255))
    idle0.alpha_composite(cycles["idle"][0])
    idle0.convert("RGB").resize((1024, 1024), Image.NEAREST).save(os.path.join(card_dir, "ref_pose_idle_R.png"))

    # Update MANNEQUIN_CATALOG.json cleanly
    cat_path = os.path.join(MAN_ROOT, "MANNEQUIN_CATALOG.json")
    with open(cat_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    manifest["perspectives"]["side2"] = {
        "label": "2D 横版卷轴 2 向 (Side-Scroller Chibi · MapleStory Style)",
        "dirs": [
            {"code": "R", "dirNum": 2, "yaw": 72.0},
            {"code": "L", "dirNum": 6, "yaw": 288.0},
        ],
        "canonicalCount": 1,
        "framesPerCycle": 4,
        "recommendedWalkMs": 180,
    }
    manifest["archetypes"]["side_chibi_64"] = {
        "id": "side_chibi_64",
        "name": "2D 横版萌系大头（冒险岛风格）",
        "enName": "Side-Scroller Chibi (64×64)",
        "cell": 64,
        "footY": 58,
        "targetH": "54–58px",
        "ratio": "~1.8 头身",
        "games": "MapleStory 冒险岛 · 2D 横版萌系 MMO / 平台冒险",
        "styleNote": "头身解耦（头 24° 微正脸显双眼 + 身体 72° 纯 2D 横版平地），对称 1px 轻弹步态（180ms/帧），大圆手外露防遮挡；仅需 1 次 NB3 1×4 调用即可自动镜像左右双向",
        "perspectives": ["side2"],
        "cycles": ["idle", *gait.CLIPS, "jump"],
        "nb3Grid": [192, 108],
        "nb3Grid2x4": None,
    }
    with open(cat_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("[OK] Updated MANNEQUIN_CATALOG.json with side2 & side_chibi_64")

    # Render CC0 Mannequin 4-Action In-Place Animated GIF for README & Viewer!
    W, H = 820, 290
    gif_frames = []
    for f in range(4):
        bg = Image.new("RGB", (W, H), (240, 247, 253))
        d = ImageDraw.Draw(bg)
        d.text((18, 10), "V2 CC0 2D Side-Scroller Chibi Mannequins (side_chibi_64 / side2 · 64x64 · 1 NB3 Call = Left + Right!)", fill=(34, 38, 48))
        gy = 248
        d.rectangle([18, gy, W - 18, gy + 8], fill=(116, 198, 72))
        d.rectangle([18, gy + 8, W - 18, H - 14], fill=(166, 118, 76))
        for xdiv in (210, 410, 610):
            d.line([(xdiv, 34), (xdiv, H - 14)], fill=(204, 214, 224), width=2)
        for idx, (k, lbl) in enumerate([("idle", "Idle (4f)"), ("walk", "Walk (4f · 180ms)"), ("run", "Run (4f)"), ("jump", "Jump (4f)")]):
            sp = cycles[k][f].resize((192, 192), Image.NEAREST)
            px = 14 + idx * 200
            bg.paste(sp, (px, gy - 58 * 3 + 3), sp)
            d.text((px + 54, gy + 12), lbl, fill=(255, 250, 242))
        gif_frames.append(bg)
    gif_path = os.path.join(SAMPLES_ROOT, "gifs", "demo_side2_mannequin_cycles.gif")
    gif_frames[0].save(gif_path, save_all=True, append_images=gif_frames[1:], duration=180, loop=0, optimize=False)

    # Render 4-cycle static showcase PNG
    sc = 3; cw = 64 * sc
    sh_im = Image.new("RGB", (cw * 4 + 140, cw * 4 + 64), (244, 238, 228))
    dr = ImageDraw.Draw(sh_im)
    dr.text((18, 10), "V2 CC0 side_chibi_64 / side2 Mannequin Suite (4 Cycles x 4 Frames · 0 Clipping)", fill=(38, 34, 30))
    for ri, (k, lbl) in enumerate([("idle", "IDLE (4f)"), ("walk", "WALK (4f)"), ("run", "RUN (4f)"), ("jump", "JUMP (4f)")]):
        yt = 36 + ri * (cw + 6)
        dr.text((18, yt + cw // 2 - 8), lbl, fill=(60, 54, 48))
        dr.line([(120, yt + 58 * sc), (sh_im.width - 18, yt + 58 * sc)], fill=(195, 185, 168), width=2)
        for ci, im_r in enumerate(cycles[k]):
            up = im_r.resize((cw, cw), Image.NEAREST)
            sh_im.paste(up, (124 + ci * cw, yt), up)
    sh_im.save(os.path.join(SAMPLES_ROOT, "side2", "showcase_side2_mannequins.png"))
    print(f"[OK] Saved {gif_path}")


if __name__ == "__main__":
    build_all()
