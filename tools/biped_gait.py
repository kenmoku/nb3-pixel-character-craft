"""Phase-driven in-place biped sprites. Units are virtual pixels, Y up, Z forward."""
import argparse
from copy import deepcopy
from functools import lru_cache
import json
import math as m
from pathlib import Path
from PIL import Image
import numpy as np
import build_mannequin_library as rig
import build_side2_mannequins as side

CLIPS = {"walk": (0, 0), "run": (1, 1), "walk_to_run": (0, 1), "run_to_walk": (1, 0)}
SIDE = "side_chibi_64"
BODIES = dict(rig.ARCHETYPES, side_chibi_64=dict(side.CFG, walk_stride=5.7, run_stride=7.3,
              walk_lift=3.0, run_lift=4.3, walk_arm_amp=32, run_arm_amp=43,
              walk_bob=0.65, run_bob=1.15, run_lean=14, eye_rel={1:[(-3,2),(5,2)]}))
VIEWS = dict(rig.PERSPECTIVES, side2=dict(pitch_sin=0., canonical_count=1,
             dirs=[(2,"R",72.), (6,"L",288.)]))


# Optional performance direction. The sign controls expression, never anatomy.
STYLES = {"neutral": 0, "masculine": 1, "feminine": -1}


def style_args(parser):
    parser.add_argument("--motion-style", type=str.lower, choices=STYLES, default="neutral",
                        help="Optional biped performance preset (default: neutral)")
    parser.add_argument("--strength", type=int, default=100, metavar="0..100",
                        help="Integer percent of the selected preset, 0 reproduces neutral")


def styled(arch, motion_style="neutral", strength=100):
    if motion_style not in STYLES or type(strength) is not int or not 0 <= strength <= 100:
        raise ValueError("Expected a valid motion style and integer strength from 0 to 100")
    value = STYLES[motion_style] * strength
    return _config(arch, value) if value else BODIES[arch]


@lru_cache(maxsize=64)
def _config(arch, value):
    base = BODIES[arch]
    k = value / 100.
    c = dict(base, preset=value, archetype=arch)
    # Keep planted feet at a constant lateral offset even across gait changes.
    width_gain = .16 if k < 0 and base["cell"] < 64 else .31
    c["walk_foot_x_scale"] = base.get("walk_foot_x_scale", .8) * (1 + width_gain*k)
    width = base.get("stance_x", .3*base["cell"]/64)
    c["stance_x"] = width + .32*base["hip_x"]*k
    c["idle_arm_offset"] = .85*k
    c["idle_elbow"] = 16. - 9.*k
    return c


def expression(c, run=0.):
    # Upper-body cues soften at speed. Keep the gait clock independent of anatomy.
    return c.get("preset", 0) / 100. * (1. - .62*run)


def stride(c, run):
    return (1.+.18*(tempo(c)-1.)) * (1.+.062*expression(c, run))


def side_idle(c, bob=0., swing=0.):
    k = expression(c)
    bend = 12. - 8.*k
    span = 28. + 6.*k - swing
    return side.build_side2_frame(bob,-1.5,1.8,0.,0.,0.,0.,-span,span,
                                  r_elbow_bend=bend,l_elbow_bend=bend,lean_deg=0.,
                                  foot_scale=c.get("walk_foot_x_scale", .8))



def mix(a, b, t):
    return a + (b-a)*t


def smooth(t, start=0., end=1.):
    u = min(1., max(0., (t-start)/(end-start)))
    return u*u*(3-2*u)


def sample_phase(i, n, lower):
    # Include a flight sample on the four-column side sheet.
    return i/n + (.125*lower if n==4 else 0.)


def timing(clip, i, n):
    a,b = CLIPS[clip]
    t = i/(n-1)
    upper = mix(a, b, smooth(t, 0., .91))
    if n == 8:
        # R leads here. Change the legs while L alone can support both gaits.
        phase = bridge_phase(i,clip) if a!=b else i/n
        lower = mix(a,b,smooth(phase,.61,.843))
    else:
        lower = mix(a,b,smooth(t,.40,.87))
    cadence = mix(a, b, smooth(t))
    ms = round(mix(180,120,cadence) if n == 4 else mix(1000*32/240,1000*20/240,cadence))
    return upper, lower, ms


def bridge_phase(i,clip):
    # Spend extra samples in single support without extending total duration.
    mid=(.643,.733) if clip=="walk_to_run" else (.593,.729)
    return float(np.interp(i,[0,4,5,6,7,8],[0,.5,*mid,.875,1]))


def curve(t, points):
    """Shape-preserving cubic through phase landmarks. Zero slope at extrema."""
    if t<=points[0][0]:
        return points[0][1]
    if t>=points[-1][0]:
        return points[-1][1]
    def slope(j):
        if j==0 or j==len(points)-1:
            return 0.
        x,y=points[j]
        a=(y-points[j-1][1])/(x-points[j-1][0])
        b=(points[j+1][1]-y)/(points[j+1][0]-x)
        return 0. if a*b<=0 else 2*a*b/(a+b)
    j=next(k for k,p in enumerate(points) if p[0]>t)
    x,y=points[j-1]
    width=points[j][0]-x
    u=(t-x)/width
    return mix(y,points[j][1],smooth(u))+width*u*(1-u)*((1-u)*slope(j-1)-u*slope(j))


def stance_knee(t,run):
    walk=curve(t,[(0,5),(.094,16),(.125,17),(.313,6),(.375,4.5),(.469,9),(.5,14)])
    jog=curve(t,[(0,19),(.05,31),(.10,41),(.15,45),(.2,43),(.35,26),(.5,19)])
    return mix(walk,jog,run)


def footprint(c,sign,anchor,pitch,toe_pitch,lift,width):
    # The anchor is the neutral heel coordinate on a rolling shoe. When
    # pushing off, preserve the Z of the ball of the foot, then extend toes.
    a,b=map(m.radians,(pitch,toe_pitch))
    rear,tip=.74*c["toe_len"],.26*c["toe_len"]
    z=anchor+(rear*(1-m.cos(a)) if a<0 else 0.)
    x=sign*width
    foot=np.array([[x,0.,z],[x,rear*m.sin(a),z+rear*m.cos(a)],
                   [x,rear*m.sin(a)+tip*m.sin(b),z+rear*m.cos(a)+tip*m.cos(b)]])
    foot[:,1]+=c["foot_r"]+lift-foot[:,1].min()
    return foot


def sole(c, phase, run, sign):
    rest=c["hip_y"]-c["foot_r"]
    duty=mix(.61,.35,run)
    if abs(phase-duty)<1e-9: phase=duty
    # The faster gait lands closer under the pelvis. Speed comes from
    # shorter support and higher cadence rather than reaching farther.
    stride_scale=stride(c,run)
    lead=rest*mix(.359,.267,run)*stride_scale
    # Tall legs need more forward reach to keep the rear toe planted at heel strike.
    if c["cell"]==128:
        lead+=.037*rest*max(0.,expression(c))*(1.-run)
    travel=rest*mix(1.50,1.96,run)*stride_scale
    anchor=lead-travel*phase
    swing=max(0.,(phase-duty)/(1-duty))
    touch=mix(17.,6.,run)
    scale=min(1.,.18*rest/c["toe_len"])
    push=mix(62.,35.,run)*scale
    flat=mix(.091,.075,run)
    rise=mix(.34,.18,run)
    pitch=touch*(1-smooth(phase,0.,flat))
    if phase>rise:
        u=min(1.,(phase-rise)/(duty-rise))
        late=curve(.34+.27*u,[(.34,0.),(.469,1.8),(.50,4.0),(.54,22.),(.594,53.),(.61,62.)])
        pitch=-mix(late,35*smooth(u),run)*scale
    toe=max(0.,pitch)
    lift=0.
    if swing:
        # Heel recovery precedes the forward peak of the thigh.
        end=lead-travel*duty
        back=mix(.19,.25,run)
        anchor=curve(swing,[(0.,end),(back,end-.065*rest),
                            (.49,-.18*rest),(.72,.14*rest),(.92,lead+.005*rest),(1.,lead)])
        pitch=curve(swing,[(0.,-push),(.22,-push-6*scale),(.56,-12*scale),(.83,touch*.67),(1.,touch)])
        toe=pitch*smooth(swing,0.,.24)
        lift=rest*mix(.023,.044,run)*m.sin(m.pi*swing)
        if phase%.5>.35:
            arc=m.sin(m.pi*(phase%.5-.35)/.15)
            if swing>.65:
                # Give the incoming foot clearance early, then extend it into contact.
                lift*=1-run*.5
                lift+=run*max(.74,rest*.026)*arc*(1-smooth(phase,.875,.985))
            else:
                lift+=run*max(.96,rest*.05)*arc
    foot=footprint(c,sign,anchor,pitch,toe,lift,c["hip_x"]*c.get("walk_foot_x_scale",.8))
    return foot,anchor,travel,phase<=duty


def solve_height(thigh,shin,hip,ankle,knee):
    dx,_,dz=ankle-hip
    d2=thigh**2+shin**2+2*thigh*shin*m.cos(m.radians(knee))
    return ankle[1]+m.sqrt(max(0.,d2-dx*dx-dz*dz))-hip[1]


def recover_heel(hip,foot,phase,run,thigh,shin):
    # Swing flexion drives heel lift without changing bone lengths.
    duty=mix(.61,.35,run)
    if abs(phase-duty)<1e-9: phase=duty
    q=(phase-duty)/(1-duty)
    bend=curve(q,[(0.,mix(44,26,run)),(.16,mix(56,63,run)),
                  (.28,mix(63,84,run)),(.462,mix(54,99,run)),
                  (.615,mix(38,78,run)),(.78,mix(20,24,run)),
                  (.93,mix(7,17,run)),(1.,mix(5,19,run))])
    dx,_,dz=foot[0]-hip
    d2=thigh**2+shin**2+2*thigh*shin*m.cos(m.radians(bend))
    target=hip[1]-m.sqrt(max(0.,d2-dx**2-dz**2))
    foot[:,1]+=max(0.,target-foot[0,1])*smooth(q,0.,.13)*(1-smooth(q,.9,1.))


STOPS = {"walk_to_idle": "walk", "run_to_idle": "run"}
CLIPS.update({k:(int(v=="run"),2) for k,v in STOPS.items()})


def brake(c, clip, i, n):
    """Virtual ground advances to rest. The walk keeps the lead leg, the run replants it."""
    run = clip=="run_to_idle"
    short = n==4
    t = i/(n-1)
    start = .125 if run and short else 0.
    first = sole(c,start,int(run),-1)[1]
    back = c.get("idle_stagger",1.5)
    front = c.get("idle_stagger",1.8)
    # Distance is cumulative. The active foot's world anchor stays put through support.
    if run:
        frac = [0,.635,.955,1] if short else [0,.31,.56,.76,.90,.975,1,1]
        ms = [120,135,155,160] if short else [83,85,88,93,99,107,115,125]
        distance = 1.82*sole(c,0,1,-1)[1] if short else 2.25*first
        sink = [0,.048,.018,0] if short else [0,.039,.024,.015,.038,.015,.005,0]
        lean = [0,4,-2,0] if short else [0,8,5,1,-3,-2,-1,0]
    else:
        frac = [0,.60,.92,1] if short else [0,.30,.526,.715,.865,.96,1,1]
        ms = [180,155,145,145] if short else [133,102,93,85,83,83,88,104]
        distance = first+back
        sink = [0,.015,.006,0] if short else [0,.002,-.018,-.026,.001,-.005,-.002,0]
        lean = [0,2,-1,0] if short else [0,3,2,.5,-1.8,-1,-.3,0]
    z=distance*frac[i]
    remain=distance-z
    advance=distance*(frac[min(n-1,i+1)]-frac[i])
    w=smooth(t,.13,.95)
    # Arm swing carries through the braking step, then returns to the original idle.
    angle=m.tau*(start+(.72 if run else .65)*t)
    return dict(run=run,phase=angle/m.tau,first=first,z=z,remain=remain,advance=advance,
                back=back,front=front,sink=sink[i],lean=lean[i],ms=ms[i],settle=w)


def brake_foot(c,b,i,n,sign):
    run=b["run"]
    short=n==4
    x0=c["hip_x"]*c.get("walk_foot_x_scale",.8)
    x1=x0 if short else c["hip_x"]+c.get("stance_x",.3*c["cell"]/64)
    anchor=b["first"]-b["z"]
    r=c["foot_r"]
    length=c["toe_len"]
    lift=pitch=0.
    if sign<0:
        # Walking halts on the first plant. Running needs a second braking step.
        if run:
            release,land=(0,2) if short else (2,5)
            u=min(1.,max(0.,(i-release)/(land-release)))
            if i>release:
                old=-b["first"]*(.65 if short else .69)
                goal=b["remain"]-b["back"]
                anchor=goal if i>=land else mix(old,-b["back"],smooth(u))
                lift=.56*c["run_lift"]*m.sin(m.pi*u) if i<land else 0.
                pitch=-26*m.sin(m.pi*u) if i<land else 0.
            elif i==release:
                pitch=-18
            x=mix(x0,x1,smooth(u))
        else:
            # Leave the planted heel still until the other leg supports.
            x=mix(x0,x1,smooth(i,4,6)) if not short else x0
            if not short and i==5:
                lift=max(.65,.045*c["hip_y"])
    else:
        land=(1 if run else 2) if short else (3 if run else 4)
        u=min(1.,i/land)
        x=mix(x0,x1,smooth(u))
        anchor=b["remain"]+b["front"]
        if i<land:
            if run:
                anchor=b["first"]*[-.98,-.42,.48][i]
                lift=c["run_lift"]*[1.,.82,.42][i]
                pitch=(-30,-16,5)[i]
            else:
                anchor=b["first"]*(-.64*m.cos(m.pi*u)-.16*m.sin(m.pi*u))
                lift=.71*c["walk_lift"]*m.sin(m.pi*u)
                pitch=-27*m.cos(m.pi*u)*m.sin(m.pi*u)
        elif i==land:
            pitch=8 if run else 5
    return footprint(c,sign,anchor,pitch,max(pitch,0.),lift,x),anchor,b["advance"]*n,lift==0.


def idle_frame(c,view,direction,degrees):
    if view=="side2":
        return side_idle(c)
    return rig.build_frame(c,VIEWS[view]["pitch_sin"],"idle",0,direction,degrees)


def raw_pose(c, clip, i, n, correction=0.):
    stop = brake(c,clip,i,n) if clip in STOPS else None
    if stop and not i:
        bones,data,_=raw_pose(c,STOPS[clip],0,n)
        data.update(stopProgress=0.,durationMs=stop["ms"])
        return bones,data,stop["advance"]
    if stop:
        u=int(stop["run"])*(1-smooth(i/(n-1),.11,.93))
        l=int(stop["run"])*(1-smooth(i/(n-1),.02,.72))
        ms=stop["ms"]
    else:
        u,l,ms = timing(clip,i,n)
    phase=sample_phase(i,n,l)
    if stop:
        phase=stop['phase']
    elif n==8 and clip in ("walk_to_run","run_to_walk"):
        phase=bridge_phase(i,clip)
    a=m.tau*phase
    rest=c["hip_y"]-c["foot_r"]
    thigh,shin=rest*.55,rest*.51
    # Use each foot separately. Unloading the trailing leg can coincide
    # with loading the front foot. These are animation cues, not force data.
    wr=envelope(phase%1,l)
    wl=envelope((phase+.5)%1,l)
    weight=(wl-wr)/max(1.,wl+wr)
    if stop:
        weight=-m.cos(a)*.68
    # Weight shift peaks before the opposite hip drops. Keep orientation
    # independent from translation, including while the trunk starts to turn.
    sway=-min(.16*c["hip_x"],.032*rest)*m.sin(a+.56)*mix(1.,.5,l)
    sway+=weight*.020*rest
    pelvis=-m.radians(mix(4.8,6.3,l))*m.cos(a)
    twist=m.radians(mix(4.4,7.,u))*m.cos(a-.14)
    tilt=m.radians(mix(3.1-.65*m.cos(2*a),7.5-1.5*m.cos(2*a-.8),u))
    roll=m.radians(mix(3.4,3.1,l))*m.sin(a+.39)
    k=expression(c,u)
    # Small chibi hips have less vertical room for a lateral weight shift.
    balance=k*min(1.,max(.18,(rest-4.)/9.)) if k<0 else k
    sway*=1.-.38*balance
    pelvis*=1.-.52*balance
    twist*=1.+.60*k
    roll*=1.-.48*balance
    tilt+=m.radians(1.7*k)
    if stop:
        fade=1-stop["settle"]
        sway*=fade
        pelvis*=fade
        twist*=fade
        roll*=fade
        tilt=m.radians(stop["lean"]*(1.+.27*k))
    rhythm=m.sin(a-.28)
    # Accelerate the shoulders into a stride and let the chest continue
    # forward over the planted leg before settling back.
    impulse=m.sin(m.pi*i/(n-1)) if clip not in ("walk","run") else 0.
    if stop:
        tilt+=m.radians(5.5 if stop["run"] else 3.)*impulse*m.cos(m.pi*i/(n-1))
    elif clip=="walk_to_run":
        tilt+=m.radians(3.8)*impulse
    elif clip=="run_to_walk":
        tilt-=m.radians(3.2)*impulse
    else:
        tilt+=m.radians(.9+2.*u)*m.sin(2*a-.42)
    legs={}
    for sign,key in [(-1,"R"), (1,"L")]:
        p=(phase+(0 if sign<0 else .5))%1.
        if stop:
            foot,anchor,speed,contact=brake_foot(c,stop,i,n,sign)
        else:
            foot,anchor,speed,contact=sole(c,p,l,sign)
        if clip=="run_to_walk" and key=="L" and .5<=phase<(.875 if n==8 else .75):
            # Plan the braking plant backwards from the last walk sample.
            # This prevents speed undershoot as the support interval lengthens.
            z=rest*(float(np.interp(phase,[.5,.593,.729,.875],
                                    [.396,.175,-.014,-.2035])) if n==8 else .355)
            z*=stride(c,l)
            if c["cell"]==128:
                z+=.037*rest*max(0.,expression(c))
            foot[:,2]+=z-anchor
            anchor=z
        # Carry the longer walking step through the support exchange.
        # This keeps rounded frame times from creating a small speed reversal.
        if n==8 and clip=="walk_to_run" and key=="L" and .643<phase<.875:
            extra=.020 if c["cell"]==128 else .003
            offset=rest*extra*max(0.,expression(c))*curve(phase,[(.643,0.),(.733,1.),(.875,0.)])
            foot[:,2]+=offset
            anchor+=offset
        radius=sign*c["hip_x"]
        hip=np.array([sway+radius*m.cos(pelvis)*m.cos(roll),-radius*m.sin(roll),
                      radius*m.sin(pelvis)*m.cos(roll)])
        legs[key]=(hip,foot,anchor,contact)
    if stop:
        hip_y=c["hip_y"]-rest*stop["sink"]
    else:
        step=phase%.5
        stance="R" if phase<.5 else "L"
        h,f,_,ground=legs[stance]
        if ground:
            hip_y=solve_height(thigh,shin,h,f[0],stance_knee(step,l))
            if step>.43 and l==0:
                landing=raw_pose(c,"walk",0,8)[1]["pelvisY"]
                hip_y=mix(hip_y,landing,smooth(step,.43,.5))
        else:
            # Free flight has its own crest. Never snap the lower shoe down.
            launch=raw_pose(c,"run",.35*8,8)[1]["pelvisY"]
            landing=raw_pose(c,"run",0,8)[1]["pelvisY"]
            hip_y=curve(step,[(.35,launch),(.407,max(launch,landing)+rest*.011),(.5,landing)])
        hip_y+=correction
        for key,(hip,foot,_,contact) in legs.items():
            if not contact:
                h=hip.copy()
                h[1]+=hip_y
                recover_heel(h,foot,(phase+(0 if key=="R" else .5))%1.,l,thigh,shin)
    if stop:
        hip_y+=correction
    # A tiny bend removes the straight-leg singularity. Keep both feet fixed.
    for hip,foot,_,_ in legs.values():
        hip_y=min(hip_y,solve_height(thigh,shin,hip,foot[0],2.5))

    data = dict(frame=i, durationMs=ms, phase=phase, upperRun=u, lowerRun=l,
                pelvisY=hip_y, leanDeg=m.degrees(tilt), feet={},
                pelvisX=sway, pelvisRollDeg=m.degrees(roll), pelvisYawDeg=m.degrees(pelvis),
                chestYawDeg=m.degrees(twist), trunkYawDeg=[m.degrees(mix(pelvis,twist,w))
                       for w in (0.,.235,.55,1.)])
    bones = {}
    if stop:
        data["stopProgress"]=i/(n-1)
        bones["settle"]=stop["settle"]
        bones["atRest"]=i==n-1
    for key, (hip,foot,anchor,contact) in legs.items():
        hip[1] += hip_y
        axis = foot[0]-hip
        d = np.linalg.norm(axis)
        if not abs(thigh-shin)<d<thigh+shin:
            raise ValueError("unreachable ankle")
        axis /= d
        front = np.array([0.,0.,1.])-axis[2]*axis
        front /= np.linalg.norm(front)
        along = (thigh**2-shin**2+d*d)/(2*d)
        knee = hip+along*axis+m.sqrt(thigh**2-along**2)*front
        angle = m.degrees(m.acos((d*d-thigh**2-shin**2)/(2*thigh*shin)))
        heights = foot[:,1]-c["foot_r"]
        if contact != (abs(min(heights)) < 1e-6) or min(heights)<-1e-6:
            raise ValueError("sole/contact mismatch")
        bones[key] = (hip,knee,*foot)
        data["feet"][key] = dict(contact=contact, kneeDeg=angle, anchorZ=anchor,
                                 soleY=heights.tolist(), ankleZ=float(foot[0,2]),
                                 kneeSideDeg=m.degrees(m.atan2(knee[2]-hip[2],hip[1]-knee[1])
                                  - m.atan2(foot[0,2]-knee[2],knee[1]-foot[0,1])),
                                 pivot=("air" if not contact else "heel" if heights[1]>1e-6
                                        else "forefoot" if heights[0]>1e-6 else "flat"))
    data["flight"] = not any(f["contact"] for f in data["feet"].values())
    data["doubleSupport"] = all(f["contact"] for f in data["feet"].values())

    def spine(at, fraction, lateral=0.):
        h = c[at]-c["hip_y"]
        yaw = mix(pelvis,twist,fraction)
        return np.array([sway*(1-.76*fraction)+lateral*m.cos(yaw),
                         hip_y+h*m.cos(tilt)-lateral*m.sin(roll)*(1-1.38*fraction),
                         h*m.sin(tilt)*(.62+.38*fraction)+lateral*m.sin(yaw)])
    bones["waist"] = spine("waist_y",.235)
    bones["trunkYaw"]=(mix(pelvis,twist,.235),mix(pelvis,twist,.55),twist)
    bones["chest"] = spine("chest_y",1.)
    bones["head"] = spine("head_y",1.)
    follow=1.-bones.get("settle",0.)
    bones["head"][2] *= .50 if n==4 else .77
    bones["head"][2]-=follow*rest*.046*m.sin(2*a-.90)*(.45+.55*u)
    bones["chest"][0]-=follow*weight*rest*.032
    bones["head"][0]-=follow*weight*rest*.020
    bones["head"][1] += (c["head_y"]-c["hip_y"])*(1-m.cos(tilt))*.7
    for key, sign in [("R",-1), ("L",1)]:
        wave = sign*m.cos(a+.18*l-(.36 if n==4 else 0.))
        shoulder = spine("sh_y",1.,sign*c["sh_x"])
        shoulder[2]+=follow*rest*.052*wave*(1.+.50*k)
        shoulder[1]+=follow*rest*.027*sign*rhythm*(1.+.40*k)
        shoulder[0]-=follow*weight*rest*.032
        amp = mix(c["walk_arm_amp"],c["run_arm_amp"],u)
        angle = m.radians(amp*(1.+.24*k)*wave-mix(7,29,u)+5.*k)
        flex = m.radians(mix(20.5+9.5*wave,80.5+16.5*wave,u)-10.5*k)
        out = sign*c["sh_x"]*(.112+.205*k)
        if stop:
            idle_swing=sign*(28+6.*expression(c) if n==4 else -5)
            if c.get("preset") and n!=4:
                out=mix(out,sign*(.45+c["idle_arm_offset"])*c["cell"]/64,stop["settle"])
            angle=mix(angle,m.radians(idle_swing),stop["settle"])
            flex=mix(flex,m.radians(12-8.*expression(c) if n==4 else c.get("idle_elbow",16)),stop["settle"])
        elbow = shoulder + np.array([out,-c["upper_arm"]*m.cos(angle),c["upper_arm"]*m.sin(angle)])
        hand = elbow + np.array([.20*out,-c["fore_arm"]*m.cos(angle+flex),
                                c["fore_arm"]*m.sin(angle+flex)])
        bones[key+"arm"] = (shoulder,elbow,hand)
    return bones,data,speed/n


# Nominal leg size in metres and head mass fraction for stylised game rigs.
# Not estimates of any particular person's anatomy.
PROFILES={"chibi_32":(.49,.155), "cozy_48":(.60,.125), "studio_64":(.76,.081),
          "heroic_128":(.91,.075), SIDE:(.56,.14)}
for _key,_cfg in BODIES.items():
    _cfg["leg_m"],_cfg["head_mass"]=PROFILES[_key]


def tempo(c):
    # Compare like dimensionless speeds across different leg lengths.
    return m.sqrt(c.get("leg_m",.76)/.76)


def clock(c,clip,n):
    if clip in STOPS:
        base=[brake(c,clip,i,n)["ms"] for i in range(n)]
    else:
        base=[timing(clip,i,n)[2] for i in range(n)]
    if c.get("preset"):
        a,b=CLIPS[clip]
        # The first stop interval shares its source cadence.
        return [round(v*tempo(c)*(1.+.055*expression(c,a if clip in STOPS else
                       mix(a,b,smooth(i/(n-1)))))) for i,v in enumerate(base)]
    return [round(v*tempo(c)) for v in base]


def gravity(c):
    return 9.80665*1.06*(c["hip_y"]-c["foot_r"])/c.get("leg_m",.76)


def centre(c,b):
    """Twenty point masses, in pose-local X,Y,Z. Split the trunk and feet."""
    head=c.get("head_mass",.081)
    hip=(b["R"][0]+b["L"][0])*.5
    neck=mix(b["chest"],b["head"],.52)
    skull=b["head"]+np.array([0.,.55*c["head_ry"],0.])
    total=head*mix(neck,skull,.51)
    body=.144*mix(hip,b["waist"],.53)+.143*mix(b["waist"],b["chest"],.49)+.21*mix(b["chest"],neck,.42)
    for k in ("L","R"):
        sh,el,w=b[k+"arm"]
        h,j,a,f,t=b[k]
        mid=mix(a,f,.45)
        body+=.028*mix(sh,el,.436)+.016*mix(el,w,.43)+.006*(w+.08*(w-el))
        body+=.1*mix(h,j,.433)+.0465*mix(j,a,.433)
        body+=.006*mix(a,mid,.29)+.006*mix(mid,f,.53)+.0025*mix(f,t,.47)
    return total+body*((1-head)/.919)


def envelope(phase,run):
    duty=mix(.61,.35,run)
    q=phase/duty
    if not 0.<q<1.:
        return 0.
    # Two load peaks for walking, one broad peak for running.
    walk=(.87+.29*m.cos(m.tau*(q-.15))**2)*smooth(q,0.,.17)*(1-smooth(q,.82,1.))
    return mix(walk,2.35*m.sin(m.pi*q),run)


def forces(d):
    q=d["phase"]
    r=d["lowerRun"]
    vertical=[]
    fore=[]
    for key,offset in (("R",0.),("L",.5)):
        p=(q+offset)%1.
        amp=envelope(p,r) if d["feet"][key]["contact"] else 0.
        vertical.append(amp)
        fore.append(amp*(p/mix(.61,.35,r)-.5)*.5)
    return np.array([*vertical,*fore])


def cyclic_integral(samples,dt):
    # Periodic trapezoidal integration with no drift.
    x=samples-samples.mean()
    integral=np.cumsum((x+np.roll(x,1))*.5)*dt
    return integral-integral.mean()


def oscillator(nodes,ms,periodic):
    """Lag in virtual pixels, driven by the smoothed acceleration of the base."""
    dt=np.array(ms)*.001
    v=np.diff(nodes,axis=0)/dt[:,None]
    accel=(v-np.roll(v,1,axis=0))/((dt+np.roll(dt,1))[:,None]*.5)
    if not periodic:
        accel[0]=accel[-1]=0
    for _ in range(9):
        a=np.pad(accel,((1,1),(0,0)),mode="wrap" if periodic else "edge")
        accel=(a[:-2]+2*a[1:-1]+a[2:])*.25
    omega=np.array([16.,16.,23.,23.])
    x=np.zeros(4)
    vel=np.zeros(4)
    result=[]
    for lap in range(4 if periodic else 1):
        result=[]
        for h,acc in zip(dt,accel):
            result.append(x.copy())
            vel+=h*(-omega**2*x-1.34*omega*vel-.58*acc)
            x+=h*vel
    return np.array(result)


def translate(b,d,offset):
    # In flight only. Translating ALL segments leaves angles and lengths intact.
    for k in ("head","waist","chest"):
        b[k]+=offset
    for k in ("L","R"):
        for point in (*b[k],*b[k+"arm"]):
            point+=offset
        f=d["feet"][k]
        f["soleY"]=[h+offset[1] for h in f["soleY"]]
        f["anchorZ"]+=offset[2]
        f["ankleZ"]+=offset[2]
    d["pelvisY"]+=offset[1]
    d["pelvisX"]+=offset[0]


def attach(c,b,d,load,lag):
    centres=[]
    for j,key in enumerate(("R","L")):
        foot=d["feet"][key]
        w=float(load[j]) if foot["contact"] else 0.
        foot["loadBW"]=w
        foot["forwardBW"]=float(load[j+2]) if w else 0.
        foot["pressureXZ"]=None
        if w>1e-8:
            active=[p[[0,2]] for p,h in zip(b[key][2:],foot["soleY"]) if h<1e-6]
            along=((d["phase"]+.5*j)%1.)/mix(.61,.35,d["lowerRun"])
            q=mix(active[0],active[-1],smooth(along,.04,.96))
            foot["pressureXZ"]=q.tolist()
            centres.append(w*q)
    total=sum(f["loadBW"] for f in d["feet"].values())
    d["pressureXZ"]=(sum(centres)/total).tolist() if centres else None
    d["comPx"]=centre(c,b).tolist()
    d["verticalBW"]=total
    d["forwardBW"]=sum(f["forwardBW"] for f in d["feet"].values())
    d["secondaryPx"]=dict(hairZY=lag[:2].tolist(),hemZY=lag[2:].tolist())


def periodic_track(c,clip,n):
    count=160
    run=clip=="run"
    duration=sum(clock(c,clip,n))*.001
    dt=duration/count
    shift=.125 if run and n==4 else 0.
    def sample(j,correction=0.):
        return raw_pose(c,clip,(j/count-shift)*n,n,correction)
    raw=[sample(j) for j in range(count)]
    loads=np.stack([forces(d) for _,d,_ in raw])
    loads/=loads[:,:2].sum(axis=1).mean()
    # Horizontal impulse must sum to zero over a steady straight cycle.
    loads[:,2:]-=loads[:,:2]*loads[:,2:].sum(axis=1).mean()
    v=cyclic_integral((loads[:,:2].sum(axis=1)-1)*gravity(c),dt)
    dy=cyclic_integral(v,dt)
    rest=c["hip_y"]-c["foot_r"]
    y=np.array([centre(c,b)[1] for b,_,_ in raw])
    # Balance soft tracking against the stance leg's reach. Retain the
    # loading knee keys and let the ankle/hip solver reject overextension.
    bias=dy-y+y.mean()
    correction=np.clip(.44*bias,-.036*rest,.036*rest)
    for j in range(count):
        t=(j%80)/count
        correction[j]*=smooth(t,.155 if run else .125,.23)* (1-smooth(t,.38,.50))
    frames=[sample(j,correction[j]) for j in range(count)]
    if run:
        for start in (56,136):
            finish=start+24
            take=centre(c,frames[start][0])
            land=centre(c,frames[finish%count][0])
            for j in range(start+1,finish):
                b,d,_=frames[j]
                target=mix(take,land,(j-start)/24)
                target[1]+=.5*gravity(c)*(j-start)*(finish-j)*dt**2
                delta=target-centre(c,b)
                translate(b,d,delta)
                if min(min(f["soleY"]) for f in d["feet"].values())<-1e-7:
                    raise ValueError("flight intersects ground")
    nodes=np.array([[b["head"][2],b["head"][1],b["waist"][2],b["waist"][1]]
                    for b,_,_ in frames])
    lag=oscillator(np.vstack([nodes,nodes[0]]),[1000*dt]*count,True)
    for (b,d,_),load,x in zip(frames,loads,lag):
        attach(c,b,d,load,2.4*np.tanh(x/2.4))
    return frames,correction

def transition(c,clip,n):
    a,b=CLIPS[clip]
    start=track(c,("walk","run")[a],n)
    stop=clip in STOPS
    end=None if stop else track(c,("walk","run")[b],n)
    durations=clock(c,clip,n)
    rest=c["hip_y"]-c["foot_r"]
    samples=[]
    # Braking plans have explicit world anchors. Sample their support,
    # envelope and torso acceleration on the same fine clock as the IK keys.
    for j in range(n):
        pose0=raw_pose(c,clip,j,n)
        if j==0:
            pose0=(*deepcopy(start[0][:2]),pose0[2])
            if stop:
                pose0[1]["stopProgress"]=0.
        elif j==n-1 and not stop:
            pose0=deepcopy(end[-1])
        else:
            _,d,_=pose0
            w=m.sin(m.pi*j/(n-1))
            correction=-rest*(.016+.014*a)*w if stop else -.023*rest*w
            pose0=raw_pose(c,clip,j,n,correction)
        samples.append(pose0)
    nodes=[]
    times=[]
    picks=[]
    loads=[]
    advance=0.
    count=0
    for i,(bones,d,step) in enumerate(samples):
        picks.append(count)
        nxt=samples[min(n-1,i+1)] if stop or i<n-1 else end[0]
        if not stop:
            anchors=[f["anchorZ"]-nxt[1]["feet"][key]["anchorZ"]
                     for key,f in d["feet"].items() if f["contact"] and nxt[1]["feet"][key]["contact"]]
            if anchors:
                step=anchors[0]
        steps=m.ceil(durations[i]*.12)
        for sub in range(steps):
            u=sub/steps
            t=min(1.,(i+u)/(n-1))
            time=durations[i]/steps
            times.append(time)
            count+=1
            if not stop and i<n-1:
                # Solve both legs on the fine clock, including the shared plant.
                q,measure,_=raw_pose(c,clip,i+u,n,-.023*rest*m.sin(m.pi*t))
                load=forces(measure)
                if not sub:
                    q=bones
            else:
                q={k:mix(bones[k],nxt[0][k],u) for k in ("waist","head")}
                load=forces(d)
            if stop:
                run=clip=="run_to_idle"
                # Body weight is transferred from the first braking foot
                # to the other foot, then shared in the final stance.
                if n==4:
                    right=curve(t,[(0.,1.),(.333,0. if run else 1.),(.667,.38 if run else .8),(1.,.5)])
                elif run:
                    right=curve(t,[(0.,1.),(.286,1.),(.428,0.),(.70,0.),(1.,.5)])
                else:
                    right=curve(t,[(0.,0.),(.14,1.),(.43,1.),(.57,.8),(.714,0.),(1.,.5)])
                vert=1.+(.48 if run else .18)*m.sin(m.pi*min(1.,t*2))-.105*m.sin(m.pi*t)
                load=np.array([right,1-right,-right,-(1-right)])
                load[:2]*=vert
                load[2:]*=(.24 if run else .12)*(1-t)**2
            loads.append(load)
            nodes.append([q["head"][2]+advance,q["head"][1],q["waist"][2]+advance,q["waist"][1]])
            advance+=step/steps
    lag=oscillator(np.array(nodes+[nodes[-1]]),times,False)
    for i,(bones,d,_) in enumerate(samples):
        if i==0 or (i==n-1 and not stop):
            continue
        load=loads[picks[i]].copy()
        x=lag[picks[i]]
        if stop:
            x*=1.-smooth(i/(n-1),.65,1.)
            for j,key in enumerate(("R","L")):
                if not d["feet"][key]["contact"]:
                    load[1-j]+=load[j]
                    load[3-j]+=load[2+j]
                    load[j]=load[j+2]=0.
        attach(c,bones,d,load,2.4*np.tanh(x/2.4))
    return samples


@lru_cache(maxsize=64)
def compiled(name,clip,n,signature,preset=0):
    c=_config(name,preset) if preset else BODIES[name]
    if clip in ("walk","run"):
        grid,_=periodic_track(c,clip,n)
        start=20 if n==4 and clip=="run" else 0
        frames=[grid[(start+160*i//n)%160] for i in range(n)]
        return frames,grid
    return transition(c,clip,n),None


def cached(c,clip,n):
    if c.get("preset") and c is _config(c["archetype"],c["preset"]):
        return compiled(c["archetype"],clip,n,repr(c),c["preset"])
    name=next((k for k,v in BODIES.items() if v is c),None)
    if name is None:
        if clip in ("walk","run"):
            grid,_=periodic_track(c,clip,n)
            start=20 if n==4 and clip=="run" else 0
            return [grid[(start+160*i//n)%160] for i in range(n)],grid
        return transition(c,clip,n),None
    return compiled(name,clip,n,repr(c))


def track(c,clip,n):
    return cached(c,clip,n)[0]


def pose(c,clip,i,n):
    frames,grid=cached(c,clip,n)
    if grid is not None:
        index=round(160*sample_phase(i,n,int(clip=="run")))%160
        b,d,advance=deepcopy(grid[index])
    else:
        if not float(i).is_integer():
            raise ValueError("one-shot pose requires an output frame index")
        b,d,advance=deepcopy(frames[int(i)])
    durations=clock(c,clip,n)
    d.update(frame=i,durationMs=durations[int(i)%n],timeMs=sum(durations[:int(i)]))
    return b,d,advance


def report(c,clip,n):
    frames,grid=cached(c,clip,n)
    ms=clock(c,clip,n)
    total=sum(ms)
    info=dict(durationMs=total,legMeters=c.get("leg_m",.76),gravityPxSec2=gravity(c),
              massPoints=20,forceModel="animation estimate in body weights",sampleCount=160 if grid else sum(m.ceil(t*.12) for t in ms))
    if grid:
        info["meanLoadBW"]=sum(d["verticalBW"] for _,d,_ in grid)/160
        info["stepRatePerMinute"]=120000/total
        info["events"]=[]
        offset=.125 if clip=="run" and n==4 else 0.
        for foot,p in (("R",0.),("L",.5)):
            for event,v in (("touch",p),("release",p+(.35 if clip=="run" else .61))):
                info["events"].append(dict(foot=foot,event=event,timeMs=round(((v-offset)%1.)*total,4)))
        info["events"].sort(key=lambda e:e["timeMs"])
    return info


def render(c, view, bones, direction, degrees):
    if bones.get("atRest"):
        return idle_frame(c,view,direction,degrees)
    profile = view=="side2"
    yaw = m.radians(degrees)
    inset = {"iso8":1,"topdown4":2}.get(view,0) if c["cell"]==64 else 0
    # Fixed per row to preserve headroom without frame-dependent drift.
    if c["cell"]==64 and not profile and direction==4:
        inset-=1
    inset*=1-bones.get("settle",0.)
    cv = rig.PixelZCanvas(c["cell"],c["foot_y"]-inset,VIEWS[view]["pitch_sin"])
    ball = cv.draw_ellipsoid
    rod = cv.draw_capsule
    for part, pid, col in [("chest",rig.PID_CHEST,rig.COL_RIGHT),("waist",rig.PID_WAIST,rig.COL_MID)]:
        # Orient each ellipsoid locally, preserving its world-space centre.
        rot=bones["trunkYaw"][2 if part=="chest" else 0]
        centre=rig.local_to_world(*bones[part],rot)
        ball(centre,*[c[part+"_r"+k] for k in "xyz"],yaw-rot,pid,col)
    head = bones["head"]
    if c.get("neck_r",0):
        rod(bones["chest"],head,c["neck_r"]*1.67,c["neck_r"]*.8,yaw,rig.PID_NECK,rig.COL_RIGHT)
    hyaw = m.radians(24) if profile else yaw
    head = rig.local_to_world(*head,yaw-hyaw)
    ball(head,c["head_rx"],c["head_ry"],c["head_rz"],hyaw,rig.PID_HEAD,rig.COL_MID,z_bias=.48)
    for key,leg,arm,col in [("R",rig.PID_R_LEG,rig.PID_R_ARM,rig.COL_RIGHT),
                            ("L",rig.PID_L_LEG,rig.PID_L_ARM,rig.COL_LEFT)]:
        hip,knee,heel,fore,toe=bones[key]
        r=c["foot_r"]
        rod(hip,knee,c["leg_ra"],c["leg_rb"],yaw,leg,col)
        rod(knee,heel,c["leg_rb"],c.get("ankle_r",r),yaw,leg,col)
        rod(heel,fore,r,r,yaw,leg,col,steps=6)
        rod(fore,toe,r,r,yaw,leg,col,steps=3)
        sh,el,hand=bones[key+"arm"]
        rod(sh,el,c["arm_ra"],c["arm_rb"],yaw,arm,col,z_bias=.18)
        rod(el,hand,c["arm_rb"],c["arm_rb"] if profile else c["hand_r"],yaw,arm,col,z_bias=.22)
        if profile:
            ball(hand,c["hand_r"],c["hand_r"]*.95,c["hand_r"],yaw,arm,col,z_bias=.35)
    return cv.finalize_pixel_art(1 if profile else direction,head,hyaw,c)


def metadata(arch,view,clip,poses=None,*,config=None):
    c=config or BODIES[arch]
    if (view=="side2") != (arch==SIDE) or view not in VIEWS:
        raise ValueError("side_chibi_64 requires side2; other bipeds use iso8 or topdown4")
    n=4 if view=="side2" else 8
    poses=poses or [pose(c,clip,i,n) for i in range(n)]
    a,b=CLIPS[clip]
    frames=[p[1] for p in poses]
    for i,frame in enumerate(frames):
        if clip in STOPS:
            frame["advancePx"]=poses[i][2]
            if i+1<n:
                for key,foot in frame["feet"].items():
                    nxt=frames[i+1]["feet"][key]
                    if foot["contact"] and nxt["contact"]:
                        assert abs(foot["anchorZ"]-nxt["anchorZ"]-frame["advancePx"])<1e-6
            continue
        following=frames[(i+1)%n] if i+1<n or a==b else pose(c,("walk","run")[b],0,n)[1]
        steps=[f["anchorZ"]-following["feet"][k]["anchorZ"] for k,f in frame["feet"].items()
               if f["contact"] and following["feet"][k]["contact"]]
        frame["advancePx"]=steps[0] if steps else poses[i][2]
        if frame["advancePx"]<=0 or (steps and max(steps)-min(steps)>1e-6):
            raise ValueError("support drift")
    return dict(**({"idleSheet":"idle_aligned.png"} if clip in STOPS else {}),clip=clip,loop=a==b,source=("walk","run")[a],nextClip=("walk","run","idle")[b],
                nextFrame=1 if clip in STOPS else 0,rows=[d[1] for d in VIEWS[view]["dirs"]],cols=n,cell=BODIES[arch]["cell"],
                mirror={"iso8":{"NW":"NE","W":"E","SW":"SE"},"topdown4":{"W":"E"},"side2":{"L":"R"}}[view],
                frameDurationsMs=[f["durationMs"] for f in frames],frames=frames,
                dynamics=report(c,clip,n),
                **(dict(motionStyle="masculine" if c["preset"]>0 else "feminine",
                        strength=abs(c["preset"])) if c.get("preset") else {}))


def matched_idle(c,view,meta,dest):
    """Build a companion idle sheet using the same reflected rows as the gait sheets."""
    n,cell=meta["cols"],c["cell"]
    result=Image.new("RGBA",(n*cell,len(meta["rows"])*cell))
    rows={}
    for j,(direction,code,yaw) in enumerate(VIEWS[view]["dirs"]):
        if code in meta["mirror"]:
            row=[im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) for im in rows[meta["mirror"][code]]]
        elif view=="side2":
            row=[side_idle(c,b,ab)
                 for b,ab in [(0.,0.),(-.4,-2.),(-.9,-4.),(-.4,-2.)]]
        else:
            row=[rig.build_frame(c,VIEWS[view]["pitch_sin"],"idle",f,direction,yaw) for f in range(n)]
        rows[code]=row
        for i,im in enumerate(row):
            result.paste(im,(i*cell,j*cell))
    result.save(dest/"idle_aligned.png")


def make_sheet(arch,view,clip,c):
    cell=c["cell"]
    v=VIEWS[view]
    n=4 if view=="side2" else 8
    poses=[pose(c,clip,i,n) for i in range(n)]
    meta=metadata(arch,view,clip,poses,config=c)
    sheet=Image.new("RGBA",(n*cell,len(v["dirs"])*cell))
    rows={}
    for j,(direction,code,yaw) in enumerate(v["dirs"]):
        if code in meta["mirror"]:
            row=[im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) for im in rows[meta["mirror"][code]]]
        else:
            row=[render(c,view,p[0],direction,yaw) for p in poses]
        rows[code]=row
        for i,im in enumerate(row):
            box=im.getbbox()
            if not box or min(box[:2])<=0 or max(box[2:])>=cell:
                raise ValueError(f"empty or clipped {arch}/{view}/{clip}/{code}/{i}: {box}")
            sheet.paste(im,(i*cell,j*cell))
    return sheet,meta,rows


def build(arch,view,clip,out,cards=True,*,motion_style="neutral",strength=100):
    c=styled(arch,motion_style,strength)
    v=VIEWS[view]
    sheet,meta,rows=make_sheet(arch,view,clip,c)
    dest=Path(out)/arch/view
    dest.mkdir(parents=True,exist_ok=True)
    if clip in STOPS:
        matched_idle(c,view,meta,dest)
    sheet.save(dest/(clip+".png"))
    (dest/(clip+".gait.json")).write_text(json.dumps(meta,indent=2,allow_nan=False),encoding="utf8")
    if cards:
        folder=dest/"cards"
        folder.mkdir(exist_ok=True)
        if view=="side2":
            side.export_card_1x4(rows["R"],folder/f"ref2_{clip}_R_1x4.png")
        else:
            rig.export_nb3_cards(sheet,c,view,clip,str(folder))
    print(arch,view,clip,sheet.size,flush=True)



def compare_sheet(sheet, arch, view, clip, report, motion_style="neutral", strength=100):
    """Compare against a matching clip and retain the original loop heuristics."""
    config=styled(arch,motion_style,strength)
    if config.get("preset"):
        reference,meta,_=make_sheet(arch,view,clip,config)
    else:
        meta=metadata(arch,view,clip)
        reference=Image.open(Path(__file__).resolve().parents[1]/"mannequins"/arch/view/(clip+".png"))
    with reference as ref:
        if ref.size!=sheet.size:
            raise ValueError("gait reference dimensions differ")
        c=meta["cell"]
        def track(im):
            a=np.asarray(im.convert("RGBA"))[...,3]>127
            ys,xs=np.where(a)
            if not len(xs):
                return None
            band=xs[ys<ys.min()+max(3,round(c*.16))]
            return np.array([ys.max(),(band.min()+band.max())*.5])
        scores={}
        for r,code in enumerate(meta["rows"]):
            deltas=[]
            for f in range(meta["cols"]):
                rect=(f*c,r*c,(f+1)*c,(r+1)*c)
                actual=track(sheet.crop(rect))
                if actual is not None:
                    deltas.append(actual-track(ref.crop(rect)))
            # Allow constant costume offsets, measure frame-to-frame shifts.
            error=np.ptp(deltas,axis=0) if deltas else np.array([c,c])
            scores[code]=dict(soleRangePx=float(error[0]),headRangePx=float(error[1]))
    qc=report["qc"]
    qc["legacyLoopTest"]={k:qc[k] for k in ("pass","hint","floatingFootRows")}
    limit=max(2,round(c*.036))
    qc["gaitDeviation"]=scores
    qc["gaitLimitPx"]=limit
    qc["floatingFootRows"]=[d for d,v in scores.items() if v["soleRangePx"]>limit]
    qc["pass"]=not (qc["totalClipFrames"] or qc["totalEmptyFrames"] or
                    any(max(v.values())>limit for v in scores.values()))
    qc["hint"]="Review head drift and foot height against the clip reference." if not qc["pass"] else None
    report.update(clip=clip,loop=meta["loop"],nextClip=meta["nextClip"],nextFrame=meta["nextFrame"],
                  frameDurationsMs=meta["frameDurationsMs"],gaitReference=meta)
    report["frameDurationMs"]=meta["frameDurationsMs"][0] if meta["loop"] else None
    report["recommendedFps"]=1000/report["frameDurationMs"] if meta["loop"] else None


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archetype",choices=[*BODIES,"all"],default="studio_64")
    ap.add_argument("--perspective",choices=[*VIEWS,"all"],default="all")
    ap.add_argument("--clip",choices=[*CLIPS,"stops","all"],default="all")
    ap.add_argument("--out-dir",required=True,type=Path)
    ap.add_argument("--no-cards",action="store_true")
    style_args(ap)
    args=ap.parse_args()
    if not 0<=args.strength<=100:
        ap.error("--strength must be an integer from 0 to 100")
    count=0
    for arch in BODIES:
        for view in VIEWS:
            if (arch==SIDE)!=(view=="side2") or args.archetype not in ("all",arch) or args.perspective not in ("all",view):
                continue
            for clip in CLIPS:
                if args.clip in ("all",clip) or (args.clip=="stops" and clip in STOPS):
                    build(arch,view,clip,args.out_dir,not args.no_cards,
                          motion_style=args.motion_style,strength=args.strength)
                    count+=1
    if not count:
        ap.error("incompatible perspective and archetype")


if __name__=="__main__":
    main()
