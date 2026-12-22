"""Run against a complete mannequins folder. No NB3 access needed."""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
import biped_gait as g


def check_motion(c, n):
    # Evaluate at the article's physical times, before sprite sampling.
    def at(clip, frame, period):
        return g.pose(c,clip,8*frame/period,8)[1]
    walk=[at("walk",i,32) for i in range(32)]
    jog=[at("run",i,20) for i in range(20)]
    assert walk[0]["feet"]["R"]["ankleZ"]>jog[0]["feet"]["R"]["ankleZ"]
    for seq,targets in [(walk,[(0,5),(3,16),(23,63)]),(jog,[(0,19),(3,45),(13,99)])]:
        for i,expected in targets:
            actual=seq[i]["feet"]["R"]["kneeSideDeg"]
            assert abs(actual-expected)<2.,(i,expected,actual)
        for i,f in enumerate(seq):
            other=seq[(i+len(seq)//2)%len(seq)]
            assert abs(f["pelvisY"]-other["pelvisY"])<1e-6
            assert abs(f["feet"]["R"]["ankleZ"]-other["feet"]["L"]["ankleZ"])<1e-6
    assert jog[3]["pelvisY"]<jog[0]["pelvisY"]
    assert walk[3]["pelvisY"]>walk[0]["pelvisY"]
    assert {f["feet"]["R"]["pivot"] for f in walk}=={"heel","flat","forefoot","air"}
    assert [i for i,f in enumerate(jog) if f["flight"]]==[8,9,18,19]


def check_balance(c,n):
    for clip in g.CLIPS:
        keys,dense=g.cached(c,clip,n)
        ms=g.clock(c,clip,n)
        report=g.report(c,clip,n)
        assert report["sampleCount"]*1000/sum(ms)>=119
        for bones,d,_ in (dense or keys):
            assert np.allclose(g.centre(c,bones),d["comPx"],atol=1.e-8)
            assert abs(sum(f["loadBW"] for f in d["feet"].values())-d["verticalBW"])<1e-9
            assert np.isfinite(d["comPx"]).all()
            for k,f in d["feet"].items():
                assert min(f["soleY"])>=-1.e-7
                assert f["loadBW"]>=0
                if not f["contact"]:
                    assert f["loadBW"]==0 and f["pressureXZ"] is None
                if f["pressureXZ"] is not None:
                    points=np.array([p[[0,2]] for p,h in zip(bones[k][2:],f["soleY"]) if h<1e-6])
                    assert np.all(points.min(axis=0)-1e-7<=f["pressureXZ"])
                    assert np.all(points.max(axis=0)+1e-7>=f["pressureXZ"])
            if d["flight"]:
                assert d["pressureXZ"] is None and d["verticalBW"]==0
        if dense:
            assert abs(report["meanLoadBW"]-1)<1.e-8
            assert abs(sum(d["forwardBW"] for _,d,_ in dense))<1.e-7
            for i,(_,d,_) in enumerate(dense):
                if d["flight"]:
                    dt=sum(ms)/160000
                    acc=(np.array(dense[i-1][1]["comPx"])+dense[(i+1)%160][1]["comPx"]
                         -2*np.array(d["comPx"]))/dt**2
                    assert np.allclose(acc,[0,-g.gravity(c),0],atol=1e-6),acc
        if clip=="walk":
            f=dense[8][1]["feet"]
            assert f["R"]["forwardBW"]<0<f["L"]["forwardBW"]
        if clip in g.STOPS:
            assert np.allclose(keys[-1][1]["secondaryPx"]["hairZY"],[0,0])
            assert all(abs(f["loadBW"]-.5)<1e-8 for f in keys[-1][1]["feet"].values())


def check(root, stops_only=False):
    frames=cards=joins=0
    for arch,c in g.BODIES.items():
        for view,v in g.VIEWS.items():
            if (arch==g.SIDE)!=(view=="side2"):
                continue
            folder=root/arch/view
            first="walk_to_idle" if stops_only else "walk"
            opts=json.loads((folder/(first+".gait.json")).read_bytes())
            c=g.styled(arch,opts.get("motionStyle","neutral"),opts.get("strength",100))
            size=c["cell"]
            n=4 if view=="side2" else 8
            if not stops_only:
                check_motion(c,n)
                check_balance(c,n)
            strips={}
            for clip,(a,b) in g.CLIPS.items():
                if stops_only and clip not in g.STOPS:
                    continue
                with Image.open(folder/(clip+".png")) as im:
                    data=np.array(im)
                info=json.loads((folder/(clip+".gait.json")).read_bytes())
                assert info==g.metadata(arch,view,clip,config=c)
                assert data.shape==(len(v["dirs"])*size,size*n,4)
                tiles=data.reshape(len(v["dirs"]),size,n,size,4).transpose(0,2,1,3,4)
                strips[clip]=tiles
                mask=tiles[...,3]>0
                assert mask.any(axis=(2,3)).all()
                assert not (mask[:,:,[0,-1],:].any() or mask[:,:,:,[0,-1]].any())
                for target,source in info["mirror"].items():
                    assert np.array_equal(tiles[info["rows"].index(target)],tiles[info["rows"].index(source),:,:,::-1])
                frames+=len(tiles)*n
                if clip=="walk":
                    assert sum(f["doubleSupport"] for f in info["frames"])==2
                    assert not any(f["flight"] for f in info["frames"])
                if clip=="run":
                    assert sum(f["flight"] for f in info["frames"])==2
                    assert not any(f["doubleSupport"] for f in info["frames"])
                for i,f in enumerate(info["frames"]):
                    bones=g.pose(c,clip,i,n)[0]
                    for k,foot in f["feet"].items():
                        assert min(foot["soleY"])>=-1e-6
                        assert foot["contact"]==(min(foot["soleY"])<1e-6)
                        hip,knee,ankle=bones[k][:3]
                        lengths=np.array([np.linalg.norm(hip-knee),np.linalg.norm(knee-ankle)])
                        assert np.allclose(lengths,(c["hip_y"]-c["foot_r"])*np.array([.55,.51]))
                    if i and a!=b and clip not in g.STOPS:
                        assert (b-a)*(f["lowerRun"]-info["frames"][i-1]["lowerRun"])>=0
                if clip in g.STOPS:
                    prior=Path(sys.argv[3])/arch/view if stops_only else folder
                    assert info["nextClip"]=="idle" and info["nextFrame"]==1 and not info["loop"]
                    track=info["frames"]
                    assert not any(f["flight"] for f in track)
                    assert track[-1]["doubleSupport"] and track[-1]["advancePx"]==0
                    assert all(f["advancePx"]>=0 for f in track)
                    speeds=[f["advancePx"]/f["durationMs"] for f in track]
                    entry=g.metadata(arch,view,info["source"],config=c)["frames"][-1]
                    assert speeds[0]<=entry["advancePx"]/entry["durationMs"]+1e-8
                    assert all(p+1e-8>=q for p,q in zip(speeds,speeds[1:])), speeds
                    with Image.open(prior/(info["source"]+".png")) as moving:
                        assert np.array_equal(data[:,:size],np.asarray(moving)[:,:size])
                    with Image.open(folder/info["idleSheet"]) as aligned:
                        assert np.array_equal(data[:,-size:],np.asarray(aligned)[:,:size])
                    with Image.open(prior/"idle.png" if not c.get("preset") and (prior/"idle.png").is_file() else folder/"idle_aligned.png") as idle:
                        for row,code in enumerate(info["rows"]):
                            j=info["rows"].index(info["mirror"].get(code,code))
                            ref=np.asarray(idle)[j*size:(j+1)*size,:size]
                            if code in info["mirror"]:
                                ref=ref[:,::-1]
                            assert np.array_equal(tiles[row,-1],ref),(arch,view,code)
                    joins+=len(tiles)*2
                elif a!=b:
                    speeds=[f["advancePx"]/f["durationMs"] for f in info["frames"]]
                    assert all((b-a)*(v-u)>=-1e-8 for u,v in zip(speeds,speeds[1:])), speeds
                    if n==8:
                        for f in info["frames"]:
                            if 0<f["lowerRun"]<1:
                                assert f["feet"]["L"]["contact"] and not f["feet"]["R"]["contact"]
                    assert abs(info["frames"][1]["upperRun"]-a)>abs(info["frames"][1]["lowerRun"]-a)
                    for index,neighbor in [(0,info["source"]),(-1,info["nextClip"])]:
                        assert np.array_equal(tiles[:,index],strips[neighbor][:,index]),(arch,view,clip,index)
                        joins+=len(tiles)
                for _,code,_ in v["dirs"][:v["canonical_count"]]:
                    formats=["1x4"] if n==4 else ["h0","h1"]+(["2x4"] if "nb3_grid_2x4" in c else [])
                    for fmt in formats:
                        with Image.open(folder/"cards"/f"ref2_{clip}_{code}_{fmt}.png") as card:
                            card.verify()
                        cards+=1
    print(f"OK: {frames} frames, {cards} pose cards, {joins} join checks")


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--stops":
        check(Path(sys.argv[2]),True)
    else:
        check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"mannequins")
