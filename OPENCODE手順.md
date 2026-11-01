# Windows版OpenCodeで使う手順

## 配布物を1回だけ配置する

利用者へ渡すのは`distribution/OpenCode-CFD-Agent/`の中身だけです。これをCFDケースごとではなく、
複数ケースを置く計算作業フォルダの直下へ1回だけコピーします。

```text
C:\CFD-work\
├─ .agents\
├─ .opencode\
├─ .cfd-agent.json
├─ AGENTS.md
├─ opencode.json
├─ Start-OpenCode.cmd
└─ cases\
   ├─ case-a\
   │  ├─ 0\（または0.orig、0.org）
   │  ├─ constant\
   │  └─ system\
   └─ case-b\
      ├─ 0\
      ├─ constant\
      └─ system\
```

ケースは作業フォルダ内なら任意の深さに置けます。OpenFOAMケース、STL、計算結果、ログは配布物に含まれません。

## WSLとOpenFOAM profileを設定する

WSLやOpenFOAMがない場合は、`openfoam-wsl-setup`スキルを使って環境を作成できます。
`/cfd-setup-preview Foundation版14`で診断・計画を表示し、
`/cfd-setup-run Foundation版14の環境を構築してください`で導入を依頼します。
自然文でも「openfoam-wsl-setupを使い、Foundation版14の環境を構築してください」と依頼できます。
専用controllerが独立したUbuntu 24.04 / WSL2を作成し、検証成功後に共有providerを反映します。
既存WSLを削除せず、ログと設定バックアップは`.cfd-setup/`に保存します。
導入・更新には通常の実行承認が必要です。管理者権限・Windows再起動が必要な場合はそこで停止します。
Linuxユーザーはパスワードをロックした状態で作成し、必要ならユーザー自身の端末で設定します。
詳細は[セットアップスキル](distribution/OpenCode-CFD-Agent/.agents/skills/openfoam-wsl-setup/SKILL.md)を参照してください。

既存環境を使う場合は、次の設定を確認してください。

共有`.cfd-agent.json`の`providers`で、各版を起動するWSL名と環境初期化スクリプトを指定します。
同梱値はWSL名`Ubuntu`と標準的なインストール先の例です。実PCの構成が違う場合はここだけ直してください。

```json
"foundation-v14": {
  "distribution": "Ubuntu",
  "bashrc": "/opt/openfoam14/etc/bashrc"
},
"openfoam-com-v2512": {
  "distribution": "Ubuntu",
  "bashrc": "/usr/lib/openfoam/openfoam2512/etc/bashrc"
}
```

同梱profileはFoundation 10～14、およびOpenCFD v2206、v2212、v2306、v2312、v2406、
v2412、v2506、v2512、v2606です。`system/controlDict`のvendor/versionを完全一致で判定します。
未登録版を別版の環境で推測実行せず停止します。ケース固有工程はフォルダ名ではなく、`case_rules`が
solverや辞書構成を照合して選択します。そのため、ケースを`sample`から`temp`や`scratch`へ移動したり、
ケース名を変更したりしても同じ構成なら同じworkflowになります。

同梱ルールは、snappyHexMesh＋topoSet＋代替decompose辞書のケースと、Lagrangian初期状態・
`mapFieldsDict`を持つ後続ケースを認識します。後続ケースでは、同じ親フォルダにある
`constant/kinematicCloudPositions`を持つケースを一意に探して依存元にします。0件または複数件なら
推測せず停止します。

構造だけでは区別できない例外に限り、`case_overrides`へ作業フォルダからの相対パスを書けます。

```json
"case_overrides": {
  "temp/my-special-case": {
    "profile": "openfoam-com-v2512",
    "decompose_par_dict": "system/decomposeParDict.6"
  }
}
```

## Windows側でOpenCodeを起動する

PowerShellで計算作業フォルダへ移動し、ランチャーを実行します。OpenCodeをWSL側で二重起動しません。

```powershell
Set-Location C:\CFD-work
.\Start-OpenCode.cmd
```

初回はOpenCodeの`/connect`と`/models`でLLM providerとmodelを設定します。

## ケースを検出・確認する

```text
/cfd-cases cases
/cfd-inspect cases/case-a
/cfd-mesh-preview cases/case-a
/cfd-solve-preview cases/case-a
```

controllerはケースごとに版、solver、利用可能な辞書を検出します。`snappyHexMeshDict`がなければ
snappy工程を省略し、`decomposeParDict`がないか`numberOfSubdomains 1`なら直列にします。
並列数をCPU数から推測しません。代替辞書を指定した場合は、その辞書から並列数を読み、対応utilityへ
辞書オプションを渡します。previewはCFD processを起動しません。

チュートリアルで必要な形状などを`Allrun`が`$FOAM_TUTORIALS`からコピーしている場合は、
登録済みの固定コピーだけをmesh workflowの先頭で実行できます。previewには参照したAllrun、
コピー元、コピー先が表示され、コピー先が不足するときだけ実行されます。Allrun自体を実行・sourceしたり、
未登録のshell処理を解釈したりはしません。固定コピーとして表現できない場合はblockedのまま停止します。
`FOAM_TUTORIALS`がbashrcで未定義の環境では、登録で許可された場合に限り
`$WM_PROJECT_DIR/tutorials`とproviderのOpenFOAMルート直下の`tutorials`も確認します。

## 1ケースを実行する

```text
/cfd-mesh-run cases/case-a
/cfd-solve-run cases/case-a
/cfd-rerun cases/case-a
```

各commandは最初にplanを表示し、問題がなければ承認後にcontrollerだけを通して実行します。
`blockMesh`、`mpirun`、`wsl.exe`などをOpenCodeが直接呼ぼうとした場合は拒否してください。
snappyHexMesh設定の反復最適化は`/cfd-mesh-optimize cases/case-a`を使用します。セル数上限と
メッシュ生成トライ最大回数の不足分をOpenCodeが質問し、回答後に`--max-cells`または
`--no-max-cells`と`--max-iterations`で渡します。配布設定には両方の既定値を持たせていません。

再計算では既存メッシュを保持します。`0.orig`または`0.org`ディレクトリがあれば`0`を復元します。
`0/alpha.water.orig`のようなフィールドテンプレートは保持し、生成済みの`0/alpha.water`だけを除去して
`setFields`等の登録済み初期化utilityを実行します。以前の時刻、processor、postProcessing、rootログは
previewに列挙されたものだけを削除します。

## 複数ケースを一括操作する

```text
/cfd-batch-preview mesh cases/case-a cases/case-b
/cfd-batch-run solve cases/case-a cases/case-b
```

全ケースを先にdry-runし、1件でもblocked/errorなら1件も実行しません。実行方針の指定がなければ、
指定順にケース単位で1 JOBずつ実行し、前JOBの正常終了後に次JOBを開始します。失敗時は後続を開始しません。
各ケースの中では、そのケースの`decomposeParDict`に従ってMPI並列計算できます。
並行計算、優先順位、キュー管理は外部のGUI/JOB schedulerへ任せます。

## utility単位で操作する

```text
/cfd-command-preview cases/case-a openfoam.checkMesh
/cfd-command-run cases/case-a openfoam.checkMesh
/cfd-export-allrun cases/case-a
/cfd-geometry-analyze cases/case-a
```

実行可能なutilityは`registry/commands.json`の固定allowlistだけです。solver-only Allrunは対象ケース内へ生成され、
メッシュ作成工程を含みません。

## 許可とデータ境界

作業フォルダ内のread、edit、glob、grep、listとcontrollerのdry-runは確認なしです。実CFD、メッシュ最適化、
復旧、複数ケース実行は承認を残します。作業フォルダ外、web検索、外部directory、未登録shell commandは
拒否または確認対象です。クラウドLLMを選ぶと会話とモデル入力はその提供者へ送られるため、PC外へ一切
送信できない要件ではOpenCodeにローカルモデルを設定してください。

controllerは設定済みbashrcだけを使い、インストール先を探索しません。初期化に失敗した場合は、表示された
profile、WSL distribution、bashrcを修正してから再実行してください。

## メッシュ生成時に指定する上限

セル数上限とメッシュ生成トライ最大回数の固定値はありません。メッシュ生成・最適化の前にエージェントが
未指定の値を質問します。セル数は正の整数または「上限なし」、トライ回数は正の整数で回答してください。今回の依頼で既に指定した値は
そのまま使い、共有・ケース設定や以前の実行値からは補完しません。

セル数を制限する場合は `--max-cells <cells>`、制限しない場合は `--no-max-cells`を使い、
`--max-iterations <iterations>`とともにcontrollerへ渡します。
通常のメッシュ生成は1回のworkflow実行です。メッシュ生成トライ最大回数は、
`optimize-mesh`が設定候補を変えてメッシュ生成を試す上限であり、solverの反復数や
snappyHexMesh内部の反復数ではありません。
ソルバーの反復回数やsnappyHexMesh内部の反復設定を変更するものではありません。
セル数上限は生成結果の受入目標であり、生成途中のセル数を強制停止する設定ではありません。
上限なしでもcheckMeshによる品質判定は維持されます。
一括生成では全ケース共通の値か確認し、異なる場合は全件を事前確認した後、ケース別の指定値で逐次実行します。

最適化では両方の値を `state.json` に保存します。再開には同じ値を明示してください。
上限を変える場合や、両方の値が記録されていない旧履歴から続ける場合は新規実行にします。
状態確認と元の辞書への復旧には上限指定は不要です。

## mm単位のSTLをm単位へ変換する

`$stl-unit-normalizer`を利用できます。mmと確認できたSTLは座標を0.001倍して、
元ファイルを残した別のSTLとして保存します。ASCII・バイナリ形式に対応し、
変換前後の寸法とハッシュを記録します。既存出力は上書きしません。

```text
$stl-unit-normalizer を使い、geometry/raw/part.stl（mm単位）を
cases/case-a/constant/triSurface/part.stlへm単位で変換してください。
```

単位不明のSTLは確認してから変換します。変換済みファイルと.units.jsonを一緒に保持し、
ケース設定側でさらに0.001倍しないよう確認します。変換後の解析には`--units m`を
指定します。STL変換だけではメッシュ生成・CFD計算は開始しません。

## 結果処理スキル

`cfd-postprocess`を追加しています。流速断面（複数座標対応）、任意位置の断面、
断面平均CSV、円筒展開、残差グラフを生成できます。実行はWindows側で行います。

初回のみWindows x64 / Python 3.11で、作業フォルダから次を実行します。

```powershell
python .agents/skills/cfd-postprocess/scripts/setup-postprocess.py --workspace .
```

専用`.venv-postprocess`へ検証済みバージョンをインストールします。環境はPCごとに作成し、
既存環境を別PCへコピーしません。通常の結果処理はネット接続・追加インストールなしで動きます。
オフライン導入はスキル内の`references/setup.md`を参照してください。

依頼例：

```text
$cfd-postprocess を使い、cases/case-aの最新結果からZ=0.1、0.2、0.3の流速断面を作ってください。色範囲は0〜10で統一してください。
cases/case-aの結果をZ方向に0.05間隔で断面平均し、CSVとグラフを出してください。
```

OpenCodeでは`/cfd-postprocess-preview`と`/cfd-postprocess-run`も使用できます。
出力は各ケースの`.cfd-runs/postprocess/<実行ID>/`に保存されます。失敗時はそこで停止し、
完了済みの生成物とログを保持します。指定時刻がなければ近い時刻で代用せず停止します。
比較用の色範囲を省略すると画像ごとの自動調整になります。SurfaceLICへの共通色範囲指定は未対応です。
分割状態の結果は先に再構成し、残差グラフにはfoamLogで生成した`logs/`を用意してください。

## simpleFoam結果からポスト粒子計算

`cfd-post-particles`は、完了したsimpleFoamケースの最終数値時刻から`U`を、
同じケースの`constant/polyMesh`とともに粒子計算用の`0`時刻へコピーします。
指定した粒径ごとに独立ケースを作り、指定境界から
`icoUncoupledKinematicParcelFoam`を逐次実行します。

対象OpenFOAM版で検証済みのテンプレートとm単位の粒径リストを用意し、
`/cfd-post-particles-preview`で確認後、明示承認した場合だけ
`/cfd-post-particles-run`を使用してください。
