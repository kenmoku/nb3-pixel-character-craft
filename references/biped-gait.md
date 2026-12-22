# 二足歩行の白モデル

歩行を walk、走行を run、加速を walk_to_run、減速を run_to_walk として個別に扱う。つなぎだけの依頼では指定方向の一方、方向不明なら両方を作る。白モデルだけなら外部の画像生成は不要。四足歩行、待機、ジャンプ、日常動作には従来の手順を使う。

## 動きのタイプと強さ

元の指示に「動きは男性的、強さ70」などの指定があれば、各クリップを同じタイプと強さで生成する。男性的は `masculine`、中性的は `neutral`、女性的は `feminine`。タイプ省略時は常に中性的とし、性別や衣装から推測しない。強さは0〜100の整数、指定時の既定値は100。範囲外は修正を促す。中性的、または強さ0なら既存の白モデルと時間を使い、追加の質問は不要。スタイルの変更は外見に反映しない。

```sh
python tools/biped_gait.py --archetype studio_64 --perspective topdown4 --clip all --motion-style masculine --strength 70 --out-dir ./pixel_chars/hero/m70/poses
python tools/assemble_sheet.py --archetype studio_64 --perspective topdown4 --gait walk --motion-style masculine --strength 70 --input-dir ./pixel_chars/hero/m70/strips/walk --output ./pixel_chars/hero/m70/walk.png --emit-meta
```

- 1行目で作成した `poses/studio_64/topdown4/cards/` のカードで着せ替え、通常の抽出後に2行目を実行する。抽出ツールにタイプや強さの指定は不要。生成、組み立て、再生で同じ設定を保つ。別の強さやタイプには新しい出力先を用意する。
- 歩行、走行、加速、減速、歩行停止、走行停止に対応。停止後の待機は同時に出力される `idle_aligned.png` を使用する。スタイル付きの待機だけを依頼されたら `--clip stops` で生成してこの画像を使う。動きの指定がない単独の待機には従来の手順を使う。
- 中性的と強さ0のJSONは既存形式を維持する。ほかの設定では `motionStyle` と `strength` を記録する。停止だけの検査には同じ設定の歩行と走行の生成先を渡す。
- [比較GIF](../samples/biped-motion-styles.gif) と [README の指示例](../README.md) を参照。変更後は `python tools/verify_biped_styles.py` で中間強度と既定値の互換性を確認できる。

## 歩行・走行から停止する

歩行停止は `walk_to_idle`、走行停止は `run_to_idle`。両方を依頼されたら `--clip stops`、片方ならその動作名を指定する。待機に入るまでを1回だけ再生する。停止を求められたときに run_to_walk を代用しない。

```sh
python tools/biped_gait.py --archetype studio_64 --perspective iso8 --clip stops --out-dir ./pixel_chars/actor/poses
python tools/biped_gait.py --archetype side_chibi_64 --perspective side2 --clip run_to_idle --out-dir ./pixel_chars/actor/poses
```

- 歩行停止は前足で支え、後ろ足を引き寄せて両足で落ち着く。走行停止は着地時に腰を下げ、反対の足で減速してから最初の足を置き直す。両方とも途中で再び跳ねない。
- 元の歩行または走行を最終コマまで再生し、次の0コマ目を停止動作の先頭で置き換える。動作途中の任意のタイミングで即座に割り込む方式には対応しない。足元の位置を保つには各コマの frameDurationsMs と advancePx を使う。停止してから両足を接地したまま上体と腕を落ち着かせる。
- 停止の最終コマは待機の0コマ目を兼ねる。次は idle の1コマ目（0始まり）から待機をループする。静止画ならそのまま最終コマを保持する。白モデルには `idle_aligned.png` を使う。これは移動と同じ反転規則で揃えた待機シート。既存の idle.png は一部の向きで手足の色分けが異なる。
- 着せ替えでは同一キャラクターの歩行または走行の先頭と待機の先頭をそれぞれ停止の両端に固定する。側面抽出と全視点の組み立てに --gait walk_to_idle または --gait run_to_idle を指定し、組み立てに --emit-meta を付ける。元動作 → 停止 → 待機の順に再生し、足滑りや衣装の飛びを確認する。
- 参照カードの指示には「Brake exactly once, keeping a foot planted. Match the supplied heel, knee and arm poses. Settle into the idle pose on the last frame. No loop, new stride or hop.」を加える。
- 停止だけを生成した場合の検査は `python tools/verify_biped.py --stops <停止の出力ルート> <スキルのmannequinsフォルダ>` を使う。


## 出力

同梱の mannequins/<arch>/<view>/<clip>.png と同名の .gait.json、cards/ref2_<clip>_<DIR>_*.png を使う。再生成先は作業プロジェクト内にする。Python 3.10 以上、NumPy、Pillow が必要。

```sh
python tools/biped_gait.py --archetype studio_64 --perspective iso8 --clip walk_to_run --out-dir ./pixel_chars/actor/poses
python tools/biped_gait.py --archetype side_chibi_64 --perspective side2 --clip all --out-dir ./pixel_chars/actor/poses
```

- iso8 と topdown4 は chibi_32、cozy_48、studio_64、heroic_128 に対応。1方向8コマ。heroic_128 は h0 と h1 に分割する。他は 2x4 を優先。
- side2 は side_chibi_64 のみ。右向き1列4コマを左右反転する。4コマでも支持と滞空を交互に見せるため走行の標本時刻を少し後ろにずらす。
- --clip all で停止を含む6動作、--no-cards で再描画用のカードを省略できる。全体の再生成は --archetype all --perspective all を使う。検査は python tools/verify_biped.py <出力ルート> で行う。全体検査には全カードと、元の mannequins 内の各 <arch>/<view>/idle.png が必要。元の待機画像がない場合は同梱の待機用シートを照合に使う。

## 動作の設計とゲームへの組み込み

歩行では左右の着地で両足支持を作る。走行では支持を短くし、膝の折り畳み・肘の曲げ・前傾を増やし、左右の蹴り出し後に滞空を残す。踵・前足部・趾先の最低点を基準に脚を置き、骨盤高を制限した後で膝を解く。肩と骨盤は逆に回す。つなぎでは上体を先行させ、2歩目の支持の近くで骨盤と脚の切り替えを進める。減速も足運びを順再生する。

1. 歩行と走行の相互切り替えではループの最終コマを表示後、次の0コマ目の代わりにつなぎを0から一度再生する。その後 nextClip の0コマ目に進む。任意のコマで即時に切り替える補間には対応しない。向きと足の位相を維持する。つなぎの両端は元動作の先頭、移行先の最終コマとそれぞれ一致する。余分な静止コマを挟まない。
2. フレーム長には frameDurationsMs を使う。つなぎに固定FPSを設定しない。advancePx は次のコマまでのモデル前方の移動量の目安。ゲーム側で向き、投影、縮尺を反映し、既存の移動処理と二重加算しない。
3. feet の R/L は反転前のモデル基準。mirror にある方向では解剖学上の左右を交換する。soleY は踵・前足部・趾先の床からの高さ。flight は両足の離地、doubleSupport は両足の接地。膝角度や接地は白モデルの設計値であり、着せ替え結果の実測値には使わない。

## 着せ替えと検査

同一キャラクターの ref1 を固定し、動作ごとに raw、strips、出力名を分ける。既存テンプレートの歩行固定ポーズ・上下動指定を次の指示で置き換える。

> Copy each pose from the matching card in row order. Retain heel roll, foot clearance, knee bend, opposing arms, torso lean and changing silhouette. Preserve the exact character, outfit, scale and slot anchors. Keep airborne frames off the ground. For a transition, follow the progressive change in pose exactly once. Do not close the strip into a loop. Treat gray tones as pose cues only.

通常の抽出に --ref2 で同じカードを渡す。side2 は必ず --gait に動作名を渡し、滞空を残す。組み立てでは全視点で --gait と --emit-meta を使う。例は side2 の加速。

```sh
python tools/extract_nb3_strip.py --archetype side_chibi_64 --gait walk_to_run --input raw/accel.png --ref2 mannequins/side_chibi_64/side2/cards/ref2_walk_to_run_R_1x4.png --output strips/accel_R.png
python tools/assemble_sheet.py --archetype side_chibi_64 --perspective side2 --gait walk_to_run --input-dir strips --prefix accel --output out/accel.png --emit-meta
```

頭や足を全コマ同じ位置に強制しない。qc.gaitDeviation で基準に対する足元と頭のずれ幅を調べる。輪郭からの推定なので、長衣、帽子、武器がある場合はコマ送りでも確認する。従来の歩行専用判定は qc.legacyLoopTest に残る。着せ替えで継ぎ目が変わった場合は同じ向き・同じキャラクターの元ループ先頭と移行先ループ最終コマをつなぎの両端に使い、再検査する。

## 接地と腰の調整

- 歩きは踵、足裏全体、前足部の順に支点を移す。足先を反らせるときは前足部を支えたまま踵を上げる。走り始めは着地点を身体に寄せ、支持時間を短くする。肩と骨盤は別々に動かし、腰から胸へ回転を配る。
- 8コマ版では片脚で支える区間に脚と骨盤を切り替える。進行方向の移動には各コマの advancePx を使う。靴の踵が浮いても接地している前足部の位置を動かさない。両足が離れる時期に地面へ引き戻さない。
- 着地の基準には feet の pivot（heel / flat / forefoot / air）と ankleZ を使う。kneeSideDeg は真横から見た膝の屈曲、kneeDeg は立体角度。pelvisX は左右移動、pelvisY は高さ。pelvisRollDeg と pelvisYawDeg は骨盤の傾きと水平回旋。trunkYawDeg は骨盤、腰、胸郭下部、胸の順の向き。すべて投影前の値。
- 姿勢を変えたら tools/verify_biped.py で確認する。記事の作例に合わせた30コマ毎秒での着地直後の膝角度は、生成曲線を調べるための目安とする。書き出す4コマまたは8コマの絵からは同じ時刻を直接測れない。極端に短い脚や厚い靴では輪郭と接地を優先する。

## 重心と左右の荷重

- 座標はモデルの左、上、前がそれぞれ +X、+Y、+Z。comPx は頭、体幹、左右の手足を20質点で近似した全身重心。pelvisY は左右の股関節の中点の高さ。両者を別に扱う。体型の legMeters と頭の質量比は演出用の仮定で、実在人物の体格を表さない。
- 歩行と走行の各周期を160等分して脚を解き、荷重から求めた高さを脚が届く範囲で骨盤へ反映する。定常走行の滞空中は全身重心を放物線へ合わせる。髪や衣装は質量計算に含めない。加減速と停止は有限区間として扱い、120 Hz 以上で荷重と揺れを計算する。停止の足運びには専用キーを使う。
- 各足の contact は幾何学的な接地。loadBW は体重を1とする鉛直荷重の目安で、接地直後は0の場合もある。forwardBW は前向きが正、制動が負。同時に接地する前後の足を別々に確認する。pressureXZ は足裏の接地点に基づく圧中心の近似で、荷重がないときは null。荷重は仮定した波形で、ゲームの物理エンジンの外力として加算しない。
- 着せ替え時は頭と腰を起点に、髪と裾の先に secondaryPx.hairZY と hemZY の前後・上下変位を加える。向きと縮尺を反映し、最後に整数化する。1ピクセル未満の差を見せたい場合は先端のみ強調する。足や全身に同じ移動を足さない。停止の最終姿勢では揺れを収める。
- dynamics.events はループ先頭からの接地・離地時刻。4コマ側面走行の先頭は接地直後にずらしてある。足音や接地エフェクトにはイベント時刻を使う。足滑りは同じ地点が連続で接地する区間で、advancePx を反映した世界座標で確認する。着せ替え後の輪郭も別途確認する。

## 参考

[なべ氏の第2弾](https://x.com/nabe_ai_dev_pt/status/2135025955135721672) の第4〜10章、第13〜16章、第19〜23章を参考に、ドット絵のために簡略化した。


[なべ氏のX記事](https://x.com/nabe_ai_dev_pt/article/2134499594671366246) の第3〜6章と第8〜11章、第14〜16章、 [Gait Motion](https://github.com/na-bey/gait-motion) の上下半身の時間差と接地、[Gait Motion Lab](https://github.com/na-bey/gait-motion-lab/blob/main/MECHANICS.md) の足部と体幹の分節を参考にしたピクセル向けの独自実装。BVHの読み込み、床反力の推定、医療用の歩行解析は行わない。