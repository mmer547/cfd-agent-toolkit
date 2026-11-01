# Windows版Claude Codeで使う手順

## 配布物を1回だけ配置する

`distribution/OpenCode-CFD-Agent/`の中身を、複数のCFDケースを置く計算作業フォルダの
直下へ1回だけコピーします。フォルダ名は既存のOpenCode利用者との互換性のため維持していますが、
中身はCodex・OpenCode・Claude Codeで共通に使う配布物です。

```text
C:\CFD-work├─ .agents│  └─ skills├─ .claude│  ├─ settings.json      ← Claude Code用の権限設定（同梱）
│  └─ skills\            ← Setup-ClaudeCode.cmdが作るジャンクション
├─ .cfd-agent.json
├─ AGENTS.md
├─ CLAUDE.md             ← AGENTS.mdを読み込む（同梱）
├─ Setup-ClaudeCode.cmd  ← 初回のみ実行（同梱）
└─ cases   ├─ case-a   │  ├─ 0\（または0.orig、0.org）
   │  ├─ constant   │  └─ system   └─ case-b      ├─ 0      ├─ constant      └─ system```

`.opencode/`、`opencode.json`、`Start-OpenCode.cmd`はOpenCode用です。Claude Codeはこれらを
使用しませんが、同じ作業フォルダに置いても支障はありません。

## Claude Code用の初回設定

Claude Codeは`.agents/skills`と`AGENTS.md`を自動では読み込みません。スキルは`.claude/skills/`、
プロジェクト指示は`CLAUDE.md`から読み込みます。`CLAUDE.md`と`.claude/settings.json`は配布物に
同梱していますが、`.claude/skills`はジャンクションのためgitやzipでは配布できません。
配置後に作業フォルダで1回だけ次を実行してください。

```powershell
Set-Location C:\CFD-work
.\Setup-ClaudeCode.cmd
```

### スキルを`.claude/skills`から見えるようにする

各スキルの手順は`.agents/skills/.../scripts/...`のパスでcontrollerを呼び出すため、
`.agents/skills`は移動・削除せずにそのまま残します。`Setup-ClaudeCode.cmd`は`.claude\skills`を
複製せず、ディレクトリジャンクションで同じ実体を参照させます（管理者権限は不要です）。
何度実行しても安全で、作業フォルダを移動してリンクが切れた場合は再実行すると作り直します。
手動で行う場合は次と同じです。

```powershell
cmd /c mklink /J .claude\skills .agents\skills
```

ジャンクションを作れない環境では`.agents\skills`の中身を`.claude\skills`へコピーしても動作しますが、
配布物を更新したときは両方を更新してください。`.claude/skills/`は配布物の`.gitignore`で除外しています。

### `CLAUDE.md`から`AGENTS.md`を読み込む

同梱の`CLAUDE.md`は次の1行だけです。規則の本体は`AGENTS.md`に一本化し、
Codex・OpenCodeと同じ内容を参照させます。

```markdown
@AGENTS.md
```

### 権限設定

`AGENTS.md`はWeb検索・外部送信とOpenFOAM utilityの直接実行を禁止しています。Claude Code本体の
権限設定でも同じ境界を強制するため、次の`.claude\settings.json`を同梱しています。

```json
{
  "permissions": {
    "deny": [
      "WebFetch",
      "WebSearch",
      "Bash(wsl:*)",
      "Bash(wsl.exe:*)",
      "PowerShell(wsl:*)",
      "PowerShell(wsl.exe:*)"
    ],
    "ask": [
      "Bash(python .agents/skills/* --execute*)",
      "PowerShell(python .agents/skills/* --execute*)"
    ]
  }
}
```

同梱スキルのスクリプトを`--execute`付きで呼ぶ実CFDの開始時は、必ず確認が表示されます。
個人用の追加設定は`.claude\settings.local.json`に書いてください（`.gitignore`で除外済み）。
組織の管理ポリシーがある場合はそちらが優先されます。配布物からClaude Code本体の
権限確認を無効化することはありません。

## WSLとOpenFOAMを設定する

WSLやOpenFOAMがない場合は、次のように環境構築を依頼できます。

```text
/openfoam-wsl-setup Foundation版14に必要な環境を診断して導入計画を表示してください。
その計画でWSLとOpenFOAMの環境を構築してください。
```

専用controllerが独立したUbuntu 24.04 / WSL2を作成し、検証成功後に共有providerを反映します。
既存WSLは削除しません。実行承認を維持し、管理者権限・再起動が必要な場合はそこで停止します。
ログと設定バックアップは`.cfd-setup/`へ保存します。Linuxユーザーのパスワードはロック状態で作成し、
必要な場合にユーザー自身の端末で設定します。詳細は
[セットアップスキル](distribution/OpenCode-CFD-Agent/.agents/skills/openfoam-wsl-setup/SKILL.md)を参照してください。

既存環境を使う場合は、次の設定を確認してください。

共有`.cfd-agent.json`の`providers`で、実PCのWSL distribution名とOpenFOAMのbashrcを
設定します。Claude Code自身はWindows側で動かし、WSLへのパス変換とCFD utilityの起動は
controllerへ任せます。Claude Codeから`wsl.exe`、`blockMesh`、`mpirun`などを直接実行しません。

```json
"foundation-v14": {
  "distribution": "Ubuntu",
  "bashrc": "/opt/openfoam14/etc/bashrc"
}
```

同梱profileと`case_rules`・`case_overrides`の詳細は[OPENCODE手順.md](OPENCODE手順.md)の
「WSLとOpenFOAM profileを設定する」を参照してください。ホストによらず共通です。

## Claude Codeを作業フォルダで開始する

Claude Codeデスクトップアプリでは、計算作業フォルダをプロジェクトフォルダとして開きます。
CLIの場合はPowerShellから次を実行します。WSL側でClaude Codeを二重起動しません。

```powershell
Set-Location C:\CFD-work
claude
```

起動後、`/skills`（CLI）またはスキル一覧で`cfd-case-agent`などが表示されることを確認します。
表示されない場合は`Setup-ClaudeCode.cmd`を再実行し、Claude Codeを再起動してください。

スキルは日本語の依頼内容から自動選択されます。明示的に使う場合は`/cfd-case-agent`のように
スキル名をスラッシュコマンドとして指定するか、「cfd-case-agentスキルを使い」と書きます。
同梱スキルは次のとおりです。

| スキル | 用途 |
| --- | --- |
| `cfd-case-agent` | ケース検出・確認、メッシュ／計算のdry-runと実行、メッシュ最適化 |
| `stl-geometry-analyzer` | STL寸法・隙間解析とメッシュ設定候補 |
| `stl-unit-normalizer` | mm単位STLのm単位変換 |
| `simplefoam-mrf-review` | simpleFoam＋MRFケースの事前レビュー・数値品質評価 |
| `simplefoam-mrf-report` | simpleFoam＋MRFケースの報告書作成 |
| `cfd-postprocess` | 流速断面、断面平均CSV、円筒展開、残差グラフ |
| `cfd-post-particles` | simpleFoam結果からの粒径別ポスト粒子計算 |
| `openfoam-wsl-setup` | 未導入WSL・OpenFOAMの診断、独立環境作成、provider設定反映 |

OpenCode用の`/cfd-mesh-run`などのカスタムコマンド（`.opencode/commands/`）はClaude Codeでは
使えません。同じ内容を日本語で依頼してください。

## 最初の確認とdry-run

```text
/cfd-case-agent cases以下のケースを検出して構成を確認してください。
cases/case-aのメッシュ作成計画をdry-runしてください。
cases/case-aのSTLを解析し、メッシュ設定候補を提示してください。セル数上限とメッシュ生成トライ最大回数は先に質問してください。
```

最初に`discover-cases`、`inspect`、`list-commands`、対象workflowの`plan`を実行します。
dry-runではCFD processを起動しません。ケース名や配置の深さに依存せず、辞書構成と
controlDictのvendor/versionからprofileとworkflowを選びます。

## 実行を依頼する

```text
cases/case-aのメッシュを実行してください。セル数上限とメッシュ生成トライ最大回数は先に質問してください。
cases/case-aの計算を実行してください。
cases/case-aとcases/case-bを指定順に1 JOBずつ計算してください。
```

実CFDの開始には明示的な依頼が必要です。Claude Codeが`--execute`付きでcontrollerを呼ぶ際は
権限確認が表示されるので、表示されたコマンドとケースを確認してから許可してください。
複数ケースは指示がなければ全件を事前確認し、指定順にケース単位で1 JOBずつ実行して、
失敗時は後続を開始しません。各ケース内の並列数は`decomposeParDict`から読み取ります。

長時間の計算中もClaude Codeのセッションを閉じないでください。詳細ログは各ケースの
`.cfd-runs/`へ出力されます。

## 権限とデータ境界

Claude Codeには計算作業フォルダをプロジェクトとして開かせてください。通常の読み書きとdry-runは
その中だけで行い、ケースデータをWeb検索、外部サービス、または作業フォルダ外へ送らないよう
`AGENTS.md`（`CLAUDE.md`経由）と各SKILL.mdで指定しています。同梱`settings.json`の権限設定で
Claude Code本体側でも拒否・確認を強制します。

Claude Codeの会話とモデル入力はAnthropicのAPIへ送信されます。ケース内容をPC外へ一切
送信できない要件がある場合は、Claude Codeではなくローカルモデルを設定したOpenCodeを使用してください。

## メッシュ生成時に指定する上限

セル数上限とメッシュ生成トライ最大回数の固定値はありません。メッシュ生成・最適化の前にエージェントが
未指定の値を質問します。セル数は正の整数または「上限なし」、トライ回数は正の整数で回答してください。
今回の依頼で既に指定した値はそのまま使い、共有・ケース設定や以前の実行値からは補完しません。

セル数を制限する場合は `--max-cells <cells>`、制限しない場合は `--no-max-cells`を使い、
`--max-iterations <iterations>`とともにcontrollerへ渡します。
通常のメッシュ生成は1回のworkflow実行です。メッシュ生成トライ最大回数は、
`optimize-mesh`が設定候補を変えてメッシュ生成を試す上限であり、solverの反復数や
snappyHexMesh内部の反復数ではありません。
セル数上限は生成結果の受入目標であり、生成途中のセル数を強制停止する設定ではありません。
上限なしでもcheckMeshによる品質判定は維持されます。
一括生成では全ケース共通の値か確認し、異なる場合は全件を事前確認した後、ケース別の指定値で逐次実行します。

最適化では両方の値を `state.json` に保存します。再開には同じ値を明示してください。
上限を変える場合や、両方の値が記録されていない旧履歴から続ける場合は新規実行にします。
状態確認と元の辞書への復旧には上限指定は不要です。

## mm単位のSTLをm単位へ変換する

`stl-unit-normalizer`を利用できます。mmと確認できたSTLは座標を0.001倍して、
元ファイルを残した別のSTLとして保存します。ASCII・バイナリ形式に対応し、
変換前後の寸法とハッシュを記録します。既存出力は上書きしません。

```text
/stl-unit-normalizer geometry/raw/part.stl（mm単位）を
cases/case-a/constant/triSurface/part.stlへm単位で変換してください。
```

単位不明のSTLは確認してから変換します。変換済みファイルと.units.jsonを一緒に保持し、
ケース設定側でさらに0.001倍しないよう確認します。変換後の解析には`--units m`を
指定します。STL変換だけではメッシュ生成・CFD計算は開始しません。

## 結果処理スキル

`cfd-postprocess`で流速断面（複数座標対応）、任意位置の断面、断面平均CSV、円筒展開、
残差グラフを生成できます。実行はWindows側で行います。

初回のみWindows x64 / Python 3.11で、作業フォルダから次を実行します。

```powershell
python .agents/skills/cfd-postprocess/scripts/setup-postprocess.py --workspace .
```

専用`.venv-postprocess`へ検証済みバージョンをインストールします。環境はPCごとに作成し、
既存環境を別PCへコピーしません。通常の結果処理はネット接続・追加インストールなしで動きます。
オフライン導入はスキル内の`references/setup.md`を参照してください。

依頼例：

```text
/cfd-postprocess cases/case-aの最新結果からZ=0.1、0.2、0.3の流速断面を作ってください。色範囲は0〜10で統一してください。
cases/case-aの結果をZ方向に0.05間隔で断面平均し、CSVとグラフを出してください。
```

出力は各ケースの`.cfd-runs/postprocess/<実行ID>/`に保存されます。失敗時はそこで停止し、
完了済みの生成物とログを保持します。指定時刻がなければ近い時刻で代用せず停止します。
比較用の色範囲を省略すると画像ごとの自動調整になります。SurfaceLICへの共通色範囲指定は未対応です。
分割状態の結果は先に再構成し、残差グラフにはfoamLogで生成した`logs/`を用意してください。

## simpleFoam結果からポスト粒子計算

`cfd-post-particles`は、完了したsimpleFoamケースの最終数値時刻から`U`を、
同じケースの`constant/polyMesh`とともに粒子計算用の`0`時刻へコピーします。
指定した粒径ごとに独立ケースを作り、指定境界から
`icoUncoupledKinematicParcelFoam`を逐次実行します。

利用前に、対象OpenFOAM版で検証済みの粒子ケーステンプレートを作業フォルダ内へ置き、
`constant/kinematicCloudProperties`の境界名と粒径に
`{{INJECTION_PATCH}}`、`{{PARTICLE_DIAMETER_M}}`を指定してください。
粒径はm単位の明示リストで渡します。プレビューではファイルコピーもCFD実行も行いません。
実行は、プレビュー結果を確認して明示的に依頼した場合だけ行います。
