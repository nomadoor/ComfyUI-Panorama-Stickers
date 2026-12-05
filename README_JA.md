# ComfyUI Panorama Stickers

[![English](https://img.shields.io/badge/README-English-3b82f6.svg)](./README.md)
[![日本語](https://img.shields.io/badge/README-日本語-e11d48.svg)](./README_JA.md)
[![中文](https://img.shields.io/badge/README-中文-16a34a.svg)](./README_ZH.md)

360度パノラマに、画像・動画・3D を置いて、好きな視点から撮る ComfyUI のノードセットです。

撮った絵を画像生成モデルで直し、元の位置へ戻す。この往復を ComfyUI のワークフローの中で行えます。

[![Panorama Stickers](https://img.youtube.com/vi/QnMhNTncaYI/maxresdefault.jpg)](https://youtu.be/QnMhNTncaYI)

## 使い方の動画

Panorama Studio の使い方を、動画で紹介しています。

- [01 基本の操作](https://youtu.be/7MdfPZKyyT8)
- [02 好きな画像からパノラマを作る](https://youtu.be/hstaTdzv50k)
- [03 撮った絵を直して元に戻す](https://youtu.be/Ki-24Y_0zG4)
- [04 3D モデルを置いて撮る](https://youtu.be/-hIixhTV_gI)
- [05 別の角度から撮り直す](https://youtu.be/ecOmCf-0htc)
- [Ex 動きを整える](https://youtu.be/aazpBsHZSQI)

## Panorama Studio

このノードセットの中心です。

パノラマを遠くの景色（Sky）として、3D を奥行きのある空間（World）として、一緒に扱います。Sky に貼った物は、Camera がどこへ動いても同じ方向に見えます。World に置いた物は、Camera の位置によって見え方が変わります。

ノードの入力は次の四つです。

- `background`：背景のパノラマ（画像・動画）
- `world`：土台になる 3D（メッシュ、Gaussian splat、MoGe などで推定した形）
- `sticker`：場面に置く画像・動画・3D。エディタにドロップして足すこともできます
- `scene`：別の Panorama Studio の場面を引き継ぐ

エディタでは、ステッカーと Camera をタイムラインの Keyframe で動かし、ペイントやマスクを描き、Camera で撮ります。撮り方は、パノラマ（360°／180°）か、普通のカメラの絵（Frame）です。

## 主な使い方

### 画像を貼ってパノラマを作る

1. Panorama Studio のエディタに画像をドロップし、パノラマの好きな場所に貼ります。何枚でも貼れます。
2. Camera をパノラマにして撮ると、貼った画像の周りが背景色のパノラマができます。
3. それをパノラマ用の LoRA を使った生成モデルに渡し、周りを描き足します。

### パノラマの一部を直す

1. Camera を Frame にして、直したい所を撮ります。
2. 撮った絵を生成モデルで直します。
3. 直した絵を `sticker_state` と一緒に次の Panorama Studio の `sticker` へつなぐと、撮った位置にそのまま戻ります。

### 画像・動画を別の角度から撮り直す

1. MoGe などで画像・動画を 3D にし、`world` につなぎます。
2. エディタで Camera を動かし、別の角度から撮ります。
3. 撮った絵の欠けた所を、生成モデルで仕上げます。

### 動画にする

背景に動画をつなぐか、ステッカーや Camera を Keyframe で動かすと、`video` 出力に全フレームが入ります。

## そのほかのノード

- **Panorama Preview**：パノラマの画像・動画や、Studio の `scene` を別のウィンドウで見回します。
- **Panorama Seam Prep**：パノラマの左右の継ぎ目を中央へ移し、継ぎ目を直すためのマスクを作ります。
- **Panorama Circular RoPE** と **Panorama Circular VAE**：Qwen Image 2.1 で、左右の端がつながった継ぎ目のないパノラマを描かせます。モデルと VAE に 1 つずつ挟み、必ず 2 つ一緒に使います（VAE は参照画像の encode と decode の両方に使います）。Panorama Circular VAE には ComfyUI 0.44.0 以降が必要です。
- 以前のノード（Panorama Stickers・Panorama Cutout・Panorama Preview (legacy)）も、そのまま使えます。

## インストール

- ComfyUI Manager から「Panorama Stickers」を検索してインストールしてください。
- ComfyUI 0.35.0 以降が必要です。

## ワークフロー

| ワークフロー | 内容 |
|---|---|
| [qwen-image-2.1-360-erp-outpaint.json](./example_workflows/qwen-image-2.1-360-erp-outpaint.json) | 画像を貼ってパノラマを作る（Qwen-Image 2.1） |
| [qwen-image-2.1-panorama-cutout.json](./example_workflows/qwen-image-2.1-panorama-cutout.json) | パノラマの一部を Camera で撮り、Qwen-Image 2.1 で描き直して、撮った所へ戻す |
| [qwen-image-2.1-panorama-with-3d.json](./example_workflows/qwen-image-2.1-panorama-with-3d.json) | パノラマに 3D モデル（PLY）を置いて撮り、Qwen-Image 2.1 で背景になじませる |
| [qwen-image-2.1-moge3-anyangle.json](./example_workflows/qwen-image-2.1-moge3-anyangle.json) | 画像を MoGe 3 で 3D にし、別の角度から撮って Qwen-Image 2.1 で仕上げる |
| [pika-h3-flex-moge3-crossview.json](./example_workflows/pika-h3-flex-moge3-crossview.json) | 動画を MoGe 3 で 3D にし、新しいカメラで撮り、元のカメラに映っていなかった所を MiniMax H3（Pika H3 Flex と、Cseti 氏の [CrossView-Warp](https://huggingface.co/Cseti/MiniMax-H3_Ref2VA-LoRA-CrossView-Warp_v1) LoRA）で埋める |

## 困ったとき

エディタだけが極端に重いときは、ブラウザで `chrome://gpu`（Edge は `edge://gpu`）を開き、WebGL が「Hardware accelerated」になっているか確かめてください。「Software only」なら、ブラウザを完全に終了して開き直してください。

## 更新履歴

- **2.2.4**：ComfyUI のフォルダの外を指すファイル名と glTF の参照（`..` や Windows のネットワークのパスを含む）は、ファイルを開く前に断るようにしました。エラーや警告にサーバーのファイルのパスを出さないようにしました。
- **2.2.3**：Qwen Image 2.1 で、左右の端がつながった 360° パノラマを描く Panorama Circular RoPE と Panorama Circular VAE を追加しました。画角を mm でも表示できるようになりました（ComfyUI の設定の Panorama Stickers > Editor > H FOV unit）。そのほか不具合の修正。
- **2.2.2**：Move のギズモの平面の取っ手が大きくなり、いつも手前側に出るようになりました。取っ手にポインタを乗せると、動く軸が分かります。選んだ 3D の物の箱は、裏に回った辺を描かなくなりました。
- **2.2.1**：ショートカットの一覧（?）で、すべての操作を一画面で見られるようになりました。タイムラインをクリックした後に Ctrl + A で Keyframe を全部選べます。そのほか不具合の修正。
- **2.2.0**：動きの軌道を表示し、ベジエ曲線で調整できるようになりました。ループ、Look at、Simplify、Constant speed を追加しました。ロックした物がひと目で分かるようになりました。そのほか不具合の修正。
- **2.1.0**：Alt + ホイールやトラックパッドのピンチで、視点の画角を変えられるようになりました。Panorama Studio はいつも新しいエディタで開きます。タイムラインを使いやすくしました。そのほか不具合の修正。
- **2.0.3**：上流の Studio から受け取った物を、下流のエディタで選んで編集できるようにしました（上書きとして保存します）。撮った絵を `sticker_state` で戻す往復は、Camera の位置によらず Sky に戻ります。ペイントを回せます。Camera タブでもダブルクリックで回る中心を決められます。マウスの右ドラッグはパン、中ボタンのドラッグは見回しになりました。オービットの中心の印と、Sky の経緯線のグリッドを出します。ほか不具合の修正。
- **2.0.2**：レンズの付いた Camera でも Camera タブで物を動かせるようにしました。Output の小窓はバー全体で開閉できます。深度の格子の動画（MoGe・DA3）は、遅い回線でも形と色がずれず、止まっている間に先読みします。ほか不具合の修正。
- **2.0.1**：Studio のエディタで出力の大きさをいつも表示し、タブを切り替えてもインスペクタが変わらないようにしました。Camera タブでも物を動かせます。ノード上で深度の格子（MoGe・DA3）と上流の Scene を表示し、再生できるようにしました。ペイントをつかんで動かせます。ほか不具合の修正。
- **2.0.0**：Panorama Studio と、新しい Panorama Preview を追加しました。
- **1.5.0**：Stickers・Cutout・Preview に、ノード上の軽い UI を足しました。
- **1.4.0**：Cutout のフレームの編集を、切り抜きの形のカメラエディタに作り直しました。
- **1.3.0**：動画と 180° パノラマに対応しました。
- **1.2.0**：ペイントとマスクを追加しました。
- **1.1.0**：描画を WebGL にし、Cutout で作った絵を Stickers で戻せるようにしました。

## 謝辞

このプロジェクトは、[ProGamerGov](https://github.com/ProGamerGov) さんの次の成果から影響を受けています。

- [ComfyUI_pytorch360convert](https://github.com/ProGamerGov/ComfyUI_pytorch360convert)
- [html-360-viewer](https://github.com/ProGamerGov/html-360-viewer)（ERP 画像をブラウザですぐ見たいときにも便利です：[デモ](https://progamergov.github.io/html-360-viewer/)）

PlayCanvas の [SuperSplat](https://github.com/playcanvas/supersplat) からも刺激を受けました。

Panorama Circular RoPE と Panorama Circular VAE は、次の論文の考え方にもとづいています。

- Kang ほかの [SHERPA](https://arxiv.org/abs/2606.12213)。横の RoPE のうち高い周波数の帯だけを、パノラマ一周でちょうど整数回まわるようにしています。
- Wu ほかの [360Anything](https://360anything.github.io/)（[arXiv:2601.16192](https://arxiv.org/abs/2601.16192)）。ERP のつなぎ目の原因を、VAE の encoder の zero padding だと突き止めています。

## ライセンス

MIT
