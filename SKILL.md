---
name: nb3-pixel-character-craft
description: >-
  Use this skill when creating, restyling, animating, or extracting true-pixel 2D game
  character & non-human creature sprite sheets (Isometric 8-direction, Top-Down 4-direction,
  2D Side-Scroller MapleStory-style Chibi, AND V3 Non-Human Parametric 8-Direction Quadruped
  Pets/Companions — cats, dogs, teacup piggies, spirit foxes, custom-morphed animals — plus
  universal everyday NPC actions) with Nano Banana 3 (NB3). V3 bundles 15 studio-grade Style
  Starter templates (humanoid + quadruped pets) paired with 100% clean-room CC0 2-Bone IK
  greyscale mannequins, an Agent-Adaptive Parametric Quadruped CLI compiler, native-pitch
  lossless virtual-grid extraction, auto-mirroring sprite sheet assembly, and game-engine
  import parameters. 歩行停止と走行停止の白モデルから待機までの一回再生にも使用する。 二足歩行の白モデル、歩行、走行、歩きと走りをつなぐ加速・減速の個別生成にも使用する。
---

# Nano Banana 3 Pixel Character Craft V3 (`nb3-pixel-character-craft`)

**Pick a Studio Style Starter (Human or Quadruped Pet) → Restyle it in Nano Banana 3 → Stamp onto CC0 `iso8` / `topdown4` / `side2` / `quad_iso8` 2-Bone IK Mannequins (with live Agent-Adaptive Anatomy Sliders!) → Extract & Auto-Assemble a game-ready sprite sheet.**

- **What's New in V3 (`v3.0.0`)**:
  - **🐾 Non-Human Parametric 8-Direction Quadruped Suite (`quad_iso8` / `quad_pet_64`)**: 100% clean-room CC0 **True 4-Leg 2-Bone IK** gait engine (`RR → RF → LR → LF` 4-beat lateral walk with straight weight-bearing front stance + forward-bent lifting front wrist `>`, smooth digitigrade hind extension, `0.00px` horizontal head/eye wobble, plus playful bounding gallop `run` & wagging-tail `idle`!) — **5 canonical NB3 calls (`S, SE, E, NE, N`) + 3 auto-mirrored (`NW, W, SW`) = 37.5% cost saved!**
  - **🎛️ Agent-Adaptive Parametric Anatomy Compiler (`tools/build_quad_mannequins.py`)**: Ships **4 bundled species presets** (`cat_chibi`, `dog_shiba`, `teacup_piggy`, `fox_spirit` → 12 new CC0 sheets / 768 frames, `0` clips) **AND** lets the Agent tune 7 live sliders (`--head-scale`, `--body-length`, `--body-chub`, `--leg-length`, `--muzzle-scale`, `--ear-scale`, `--tail-scale`) in 1 second to custom-fit **ANY** 4-legged creature (corgis, lop bunnies, teacup piggies, munchkin cats, spirit deer!) so cats never look like dogs and pet piggies never look like farm pigs!
  - **🔬 V3 Zero-Jitter Fixed-Slot `200×150` Quadruped Extractor (`--archetype quad_pet_64`)**: Pink-safe chroma keying (zero pixel loss on pastel pink piggies!), enclosed belly-gap hole keying, warm-outline JPEG despill (`0.00%` leak), and exact zero-shift native slot mapping (never tricked by fluffy cheeks or long J-curved tails!).
  - **⭐ 3 New Clean-Room Quadruped Style Starters**: Golden Shiba Inu (`dog_shiba`), Fluffy Calico Cat (`cat_chibi`), and Chibi Teacup Pet Piggy (`teacup_piggy`) in `starters/quad_pet_64/`.
- **Included from V2 (`v2.0.1`)**:
  - `side2` (`side_chibi_64`, MapleStory-style 2D Side-Scroller Chibi: 1 NB3 `1×4` call → complete Left + Right cycle), V2 `--auto-pitch` extractor, and V5.3 `iso8`/`topdown4` rock-solid `0.00px` horizontal head/eye stability + `S / N` symmetric seams.
- **4 camera / rig modes**: `iso8` (Humanoid 8-dir) · `topdown4` (Humanoid 4-dir) · `side2` (2D Side-Scroller 2-dir R/L) · **`quad_iso8` (V3 Non-Human Quadruped 8-dir)**.
- **6 iconic body archetypes**: `chibi_32` · `cozy_48` · `studio_64` *(Flagship Human)* · `heroic_128` · `side_chibi_64` *(2D Side-Scroller)* · **`quad_pet_64` *(V3 Parametric Quadruped Pets)***.
- **15 bundled Style Starters** (`12 humanoid` + **`3 quadruped pets`**) + **2 bonus Xianxia `studio_64` starters** in [STARTER_CATALOG.json](./starters/STARTER_CATALOG.json).
- **14 universal everyday NPC action skeletons** (`studio_64`, `propScope: none | handheld`) in [ACTIONS_CATALOG.json](./mannequins/actions/ACTIONS_CATALOG.json).

---

## Biped locomotion / 二足歩行

Motion style is optional. Preserve all existing prompts without adding an onboarding question. Default to neutral regardless of gender, appearance or starter. Only an explicit motion direction selects masculine (男性的), neutral (中性的) or feminine (女性的). Strength is an integer 0–100, default 100. Zero and neutral use the unmodified references. For a non-neutral performance, generate fresh cards with `tools/biped_gait.py --motion-style <style> --strength <n>` in a separate project folder. Use those cards for every clip and pass the same two flags to `tools/assemble_sheet.py --gait <clip> --emit-meta`. Use the matching idle_aligned.png after a stop. Keep the same character design. See the [comparison GIF](./samples/biped-motion-styles.gif).

For biped walk, run, walk_to_run, run_to_walk, walk_to_idle or run_to_idle, read [biped-gait.md](./references/biped-gait.md) first. Use comPx to review balance, loadBW for weight transfer and secondaryPx for hair and hems. Treat these as animation cues. Keep heel, forefoot and flight phases intact. Drive ground motion with each frame’s advancePx and duration. Use the matching white model and timing, including both one-shot directions for a general transition request. Use the gait guide in place of the legacy fixed walk pose, bounce, QC and playback rules below. White-model-only tasks use tools/biped_gait.py directly without restyling. For dressed sprites, keep the existing art and pilot workflow, use separate clip directories, extract side2 with --gait and assemble the selected clips with --gait <clip> --emit-meta. For stopping, generate --clip stops (or one stop clip) and use idle_aligned.png for a consistent handoff. The legacy viewer only previews cycles.

## 0. Mandatory Agent Protocol (Read Before Generating Anything!)

1. **Interactive 4-Question Onboarding** — If the user gives a broad request (e.g., *"make a pixel game character"*), NEVER guess blindly or burn image credits immediately. Ask/confirm these 4 choices first:
   - **Perspective / Creature Mode**:
     - `iso8` (Humanoid Isometric 8-dir — **5 NB3 calls/cycle** via `2×4`),
     - `topdown4` (Humanoid Top-Down 4-dir — **3 NB3 calls/cycle** via `2×4`),
     - `side2` (Humanoid 2D Side-Scroller Chibi / MapleStory style — **ONLY 1 NB3 call/cycle** via `1×4`, Left auto-mirrored!), OR
     - **`quad_iso8` (V3 Non-Human 4-Legged Pet / Creature 8-dir — 5 NB3 calls/cycle via `200×150` `2×4`, with Agent-Adaptive Species Sliders!)**?
   - **Body Archetype / Species**: `chibi_32`, `cozy_48`, `studio_64`, `heroic_128`, `side_chibi_64`, OR **`quad_pet_64`** (`cat_chibi` / `dog_shiba` / `teacup_piggy` / `fox_spirit` / custom Agent-tuned sliders)?
   - **Starting Point**: Restyle one of our bundled **Style Starters** (or a locked `side2` style master!) OR use the user's own character photo / sprite (`ref1`)?
   - **Animation Scope**: Single-direction **Pilot Test** (**2 calls**!), individual biped **walk / run / walk_to_run / run_to_walk / walk_to_idle / run_to_idle**, **Walk + Run + Idle (+ Jump for `side2`)**, or **Universal Everyday NPC Actions** (`studio_64`, 1–2 calls each)?
2. **Strict Workspace Isolation** — **NEVER write user character files into the installed Skill directory!** Create a clean output folder inside the user's current project workspace (e.g., `./pixel_chars/<char_id>/{raw,strips,out}`) and only **read** `starters/`, `mannequins/`, and `tools/` from `<SKILL_DIR>`.
3. **Mandatory Pilot Gate (Anti-Waste Brake)** — Always verify **Step 1 (`ref1` character design)** AND **1 canonical direction (`SE` for `iso8`, `S` for `topdown4`, `R` for `side2`)** with the user BEFORE batch-generating remaining directions or cycles!
4. **Dual-Channel NB3 Execution (Works Everywhere!)**:
   - **Mode A (Automatic — Agent has image generation tool / API)**: Agent invokes Nano Banana 3 directly (**`4:3`, `2K`** for single-shot `2×4` cards; **`16:9`, `2K`** for `side2` `1×4`, `heroic_128` `h0/h1`, or 4-frame actions; **`1:1`, `1K`** for `ref1`), then runs extraction & assembly automatically.
   - **Mode B (Zero-API Web Relay — Claude Code / Cursor / Gemini / Flow web)**: Agent outputs exact local file paths for **Image 1** and **Image 2** (`mannequins/.../ref2_*.png`) plus the ready-to-copy prompt, tells the user where to save each downloaded image inside `./pixel_chars/<char_id>/raw/`, and once saved runs `extract_nb3_strip.py` + `assemble_sheet.py` automatically!

---

## 1. Choose Archetype, Perspective & Budget

Inspect [STARTER_CATALOG.json](./starters/STARTER_CATALOG.json) and [MANNEQUIN_CATALOG.json](./mannequins/MANNEQUIN_CATALOG.json).

### 5 Iconic Game Body Archetypes

| Archetype | Perspective(s) | Cell | Char Height | Proportions | Iconic Benchmarks | Recommended NB3 Card |
|---|---|---|---|---|---|---|
| **`chibi_32`** | `iso8`, `topdown4` | `32×32` | `22–26px` | `~1.8` heads | Pokémon GBA/DS, Zelda: Minish Cap | **`4:3 2×4`** (`104×78`, `22.2×`) ⭐ |
| **`cozy_48`** | `iso8`, `topdown4` | `48×48` | `33–39px` | `~2.2` heads | Stardew Valley, Eastward, Moonlighter | **`4:3 2×4`** (`140×105`, `16.5×`) ⭐ |
| **`studio_64`** *(Flagship)* | `iso8`, `topdown4` | `64×64` | `54–59px` | `~2.7` heads | Witchbrook, Sea of Stars, Chrono Trigger | **`4:3 2×4`** (`180×135`, `12.8×`) ⭐ |
| **`heroic_128`** | `iso8`, `topdown4` | `128×128` | `85–91px` | `~3.7` heads | Fire Emblem, Octopath HD, Castlevania | **`16:9 1×4`** `h0+h1` (`256×144`, `10.6×`) ⭐ |
| **`side_chibi_64`** | `side2` | `64×64` | `54–58px` | `~1.8` heads | MapleStory, 2D Side-Scroller MMO/Platformer | **`16:9 1×4`** (`192×108`, `13.3×`) ⭐ |
| **`quad_pet_64`** *(V3 NEW!)* | **`quad_iso8`** | `64×64` | `31–44px` | Parametric Species Morph | Cats, Dogs/Shibas, Teacup Piggies, Spirit Foxes, Custom 4-Leg Pets | **`4:3 2×4`** (`200×150`, `11.5×`) ⭐ |

### Generation Cost / NB3 Call Budget

| Deliverable | Canonical Dirs Generated | Auto-Mirrored Dirs | Total NB3 Calls (V3 ⭐) | Legacy `h0+h1` |
|---|---|---|---|---|
| **Full `side2` Walk / Run / Jump / Idle** (L + R × 4 frames) | `R` (1 dir, `1×4` card) | `L ← R` | **1 call** *(+1 `ref1`)* | — |
| **Pilot Validation** (`ref1` + 1 dir 8-frame `iso8`/`topdown4`/`quad_iso8` walk) | `1` dir (`2×4` card) | — | **2 calls** | 3 calls |
| **Full `topdown4` Walk / Run / Idle** (4 dirs × 8 frames) | `S, E, N` (3 dirs) | `W ← E` | **3 calls** | 6 calls |
| **Full `iso8` or `quad_iso8` Walk / Run / Idle** (8 dirs × 8 frames) | `S, SE, E, NE, N` (5 dirs) | `NW←NE`, `W←E`, `SW←SE` | **5 calls** | 10 calls |
| **1 Universal Everyday Action** (`studio_64`, 4 frames) | `SE` (2-dir) / `SE, NE` (4-dir) | `SW←SE`, `NW←NE` | **1–2 calls** | 1–2 calls |

---

## 2. The 5 Iron Laws of Nano Banana 3 Pixel Sprites

1. **Virtual-Pixel Block Law (`>= 10×` real px per virtual block at 2K)**: Always stamp onto our bundled `#FF00FF` `ref2` cards (`ref2_<cycle>_<DIR>_2x4.png` at `4:3 2K` for `iso8`/`topdown4`, `ref2_<cycle>_R_1x4.png` at `16:9 2K` for `side2`, or `_h0/_h1` for `heroic_128`). Never generate small sprites directly at 1×/2×.
2. **Resolution-Aware Pixel Face Budget**:
   - `chibi_32` & `cozy_48`: clean `1×2` dark vertical eyes (+ optional `1px` blush). **NO white sclera, NO eyebrows, NO mouth.**
   - `studio_64`: **56–59px lush studio craft** — expressive **jewel `2×3` colored anime eyes with a crisp `1px` white specular catchlight** framed by cheek side-locks, soft colored closed outlines, silky layered hair highlights. **ZERO cartoon mouth line, ZERO heavy eyebrows.**
   - `heroic_128`: full HD anime pixel eyes, delicate eyebrows, and subtle expression.
   - **`side_chibi_64` (`side2` MapleStory Style)**: bright porcelain skin with soft rosy cheek blush, big glossy anime eyes with white catchlights, **tiny cute `1–2px` neutral closed dot mouth (NO wide white-teeth grin!)**, glossy horizontal hair highlight band, and **crisp `1px` PURE SOLID BLACK (`#000000`) outer pixel outline all around hair, head, hands, body, and shoes**!
3. **`side2` Protruding Hands & Symmetric `1px` Bounce Law (V2)**:
   - Always keep `f0` & `f2` (passing frames) **`1px` HIGHER (UP)** and `f1` & `f3` (stride frames) **`1px` LOWER (DOWN)** — never `0px` stiff-frozen and never `3px` asymmetric limp!
   - Explicitly command **BOTH bright chubby hands clearly protruding outside hair/clothes on F1 & F3** (prevents long wavy hair or dark hoodies from burying the front hand and causing a single-frame flash on F4!).
   - For multi-character rosters in `side2`, pass your best verified `side2` sprite as **Image 1 (Art Style Master)** so all characters share identical pure-black hair outlines, porcelain skin, and zero hair shimmer!
4. **Natural Living Spine, Foot Planting & Long-Robe Readability (`iso8`/`topdown4`)**:
   - **NO "Chicken-Head" Freezing on `studio_64` / `heroic_128`**: Keep `--lock-head` OFF on `studio_64`/`heroic_128`. Reserve `--lock-head` for oversized hats on `chibi_32`/`cozy_48` OR optional rigid-head locking on `side_chibi_64` (where `--head-ratio 0.50` eliminates any 1px hair-highlight shimmer cleanly with `<1%` head boil!).
   - **Foot Planting (`Δy1 >= 0` on heel strikes)**: Keep `--sym-bob` OFF (default) and verify `floatingFootAlert == false`.
   - **Back-View Zero-Eyes (`iso8`/`topdown4`)**: For `N`, `NE`, `NW`, strictly command: `BACK VIEW ONLY — back of hair & clothing, ZERO eyes or face`.
5. **Native-Pitch Lossless Extraction & Honest Gait Physics QC**:
   - Extract every raw NB3 sheet with [extract_nb3_strip.py](./tools/extract_nb3_strip.py) (`--layout auto` automatically detects `4:3 2×4` vs `16:9 1×4`; `--archetype side_chibi_64` automatically invokes V2 `--auto-pitch` gradient autocorrelation, strict slot clamping, enclosed hole keying, and outer outline despill!).
   - Assemble & auto-mirror with [assemble_sheet.py](./tools/assemble_sheet.py) — supports `iso8`, `topdown4`, **`side2`**, `action2`, and `action4` with honest QC reporting.

---

## 3. End-to-End Workflows

### Path A — `iso8` / `topdown4` (4 Steps)
1. **Restyle a Style Starter (`ref1`)**: Pass `<SKILL_DIR>/starters/<arch>/<style>_nb3_card.png` as Image 1 (`1:1`, `1K`, **Template A1** in [prompt-templates.md](./references/prompt-templates.md)). Verify `ref1` with the user.
2. **Pilot Gate (1 Canonical Direction)**: Stamp `SE` (`iso8`) or `S` (`topdown4`) using `ref2_<cycle>_<DIR>_2x4.png` (`4:3`, `2K`, **Template B0**; use `_h0/_h1` for `heroic_128`). Extract:
```bash
uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/extract_nb3_strip.py \
  --input pixel_chars/<char>/raw/<char>_<DIR>_2x4.jpg \
  --archetype <arch> \
  --output pixel_chars/<char>/strips/<char>_<DIR>_2x4.png
```
3. **Batch Remaining Canonical Directions**: `S, E, NE, N` (`iso8`, 4 calls) or `E, N` (`topdown4`, 2 calls). Remember Back-View Zero-Eyes for `N`/`NE`!
4. **Assemble & Auto-Mirror**:
```bash
uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/assemble_sheet.py \
  --perspective <topdown4|iso8> \
  --archetype <arch> \
  --input-dir pixel_chars/<char>/strips \
  --prefix <char> \
  --output pixel_chars/<char>/out/<char>_walk.png \
  --emit-meta
```

### Path B — V2 `side2` 2D Side-Scroller Chibi (Only 2 NB3 Calls Total!)
1. **Create `ref1` (`1:1`, `1K`)**: Pass `<SKILL_DIR>/mannequins/side_chibi_64/side2/cards/ref_pose_idle_R.png` (+ optional Style Master or user photo) using **Template S1** in [prompt-templates.md](./references/prompt-templates.md). Lock `ref1` with the user.
2. **Generate Complete 4-Frame Walk / Run / Jump / Idle (`16:9`, `2K` · 1 Call!)**: Pass `Image 1 = ref1` and `Image 2 = <SKILL_DIR>/mannequins/side_chibi_64/side2/cards/ref2_<cycle>_R_1x4.png` using **Template S2**.
3. **Native-Pitch Extract & Auto-Mirror Left + Right (`256×128`)**:
```bash
uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/extract_nb3_strip.py \
  --input pixel_chars/<char>/raw/<char>_walk_R_1x4.jpg \
  --archetype side_chibi_64 \
  --output pixel_chars/<char>/strips/<char>_R.png

uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/assemble_sheet.py \
  --perspective side2 \
  --archetype side_chibi_64 \
  --input-dir pixel_chars/<char>/strips \
  --prefix <char> \
  --output pixel_chars/<char>/out/<char>_walk_side2.png \
  --emit-meta
# (Optional: add --lock-head if NB3 introduced subtle 1px hair-highlight shimmer; automatically uses head_ratio=0.50!)
```
- **Recommended `side2` walk playback**: **`180ms/frame` (`5.55 FPS`)** in-place or scrolling — check [engine-import-guide.md](./references/engine-import-guide.md) for Godot 4 / Unity / Phaser 3 import settings!

### Path C — V3 Non-Human Parametric Quadrupeds (`quad_iso8` / `quad_pet_64`)

> **MANDATORY V3 AGENT ANATOMY RULE**: NEVER force a round cat onto a dog rig or a teacup pet piggy onto a farm-pig rig! Before generating `ref1`, pick the closest bundled preset (`cat_chibi`, `dog_shiba`, `teacup_piggy`, `fox_spirit`) — OR if the user asks for a distinct breed/species (e.g., short-legged corgi, lop bunny, munchkin cat, baby deer), **compile a custom-morphed CC0 rig into `./pixel_chars/<char>/custom_rig/` FIRST** (takes ~1 second, verifies `clips=0`):
```bash
# Optional custom Agent-Adaptive morph (skip if a bundled preset already matches 1:1!)
uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/build_quad_mannequins.py \
  --preset dog_shiba --name corgi_custom \
  --head-scale 1.06 --body-length 1.12 --body-chub 1.10 --leg-length 0.65 --tail-scale 0.55 \
  --out-dir pixel_chars/<char>/custom_rig
```
1. **Create `ref1` (`1:1`, `1K`, Template Q1)**: Pass a Style Master (`starters/studio_64/jp_urban_nb3_card.png` or `starters/quad_pet_64/<species>_nb3_card.png`) as Image 1 and `<rig_dir>/ref1_pose_SE.png` as Image 2. Lock `ref1` with the user.
2. **Pilot Gate (`SE` & `E` `4:3 2K` `2×4`, Template Q2)**: Pass `Image 1 = ref1` and `Image 2 = <rig_dir>/cards/ref2_<cycle>_<DIR>_2x4.png`. Always include the **Greyscale Pose-Coding Ignore** rule (`Image 2's dark-slate far legs & mid-grey belly belt are ONLY pose coding — keep Image 1's true fur/skin markings & fluffy volume!`) and **Back-View Zero-Eyes** on `NE`/`N`.
3. **Batch Remaining Canonical Directions (`S, NE, N` — 5 calls total for full 8-dir!)**, then **Extract & Auto-Mirror**:
```bash
uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/extract_nb3_strip.py \
  --input pixel_chars/<char>/raw/<char>_<DIR>_2x4.jpg \
  --archetype quad_pet_64 \
  --output pixel_chars/<char>/strips/<char>_<DIR>.png

uv run --with pillow --with numpy python3 <SKILL_DIR>/tools/assemble_sheet.py \
  --perspective quad_iso8 \
  --archetype quad_pet_64 \
  --input-dir pixel_chars/<char>/strips \
  --prefix <char> \
  --output pixel_chars/<char>/out/<char>_iso8_walk.png \
  --emit-meta
```
- **Recommended `quad_iso8` walk playback**: **`115ms/frame` (`~8.7 FPS`)** (`0.00%` pink-safe chroma leak, `0` boundary clips, `0.00px` artificial slot jitter!).

---

## 4. Universal Everyday NPC Actions (`studio_64` · 14 Templates)

Use `<SKILL_DIR>/mannequins/actions/cards/ref2_uni_*.png` (4-frame loops, see [ACTIONS_CATALOG.json](./mannequins/actions/ACTIONS_CATALOG.json)) with **Template D**:
- **`propScope: none`**: **STRICTLY ZERO furniture/chairs/tables/props** so sprites blend seamlessly with your scene's Y-sorted furniture.
- **`propScope: handheld`**: draw **ONLY the tiny handheld cup/bowl/skewer**; strictly zero tables or stools.
- Assemble 2-dir (`SE → SE, SW`) or 4-dir (`SE, NE → SE, SW, NE, NW`) with `--perspective action2` or `--perspective action4`.

---

## 5. Interactive Local Viewer & Custom Mannequins

- Preview all 12 Style Starters, all CC0 `iso8` / `topdown4` / **`side2`** mannequins, and the playable WASD sandbox:
```bash
cd <SKILL_DIR> && python3 -m http.server 8899
# Open http://127.0.0.1:8899/viewer/
```
- Regenerate or customize mannequins procedurally via `<SKILL_DIR>/tools/build_mannequin_library.py` (`iso8`/`topdown4`), `<SKILL_DIR>/tools/build_side2_mannequins.py` (`side2`), and **`<SKILL_DIR>/tools/build_quad_mannequins.py` (`quad_iso8` + live Agent-Adaptive Anatomy Sliders)**.
