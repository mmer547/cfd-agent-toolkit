# CFD agent package project

このリポジトリでは、CodexまたはOpenCodeからWindows Pythonのcontrollerを経由して、WSL上の
OpenFOAMまたは互換CFD utilityを実行する配布物を管理します。

## フォルダ構成

```text
distribution/OpenCode-CFD-Agent/  利用者が計算作業フォルダへ1回コピーする共通配布物
tests/                            開発時だけ使用する自動テスト
```

Codexでは[CODEX手順.md](CODEX手順.md)、OpenCodeでは[OPENCODE手順.md](OPENCODE手順.md)、
Claude Codeでは[CLAUDE_CODE手順.md](CLAUDE_CODE手順.md)を参照してください。利用者へ渡すのは
`distribution/OpenCode-CFD-Agent`の中身だけです。各ケースへの個別コピーは不要です。

WSLやOpenFOAMが未導入の場合は、同梱の`openfoam-wsl-setup`スキルで診断・プレビュー後に
環境を構築できます。[OpenFOAM_bat_installer](https://github.com/mmer547/OpenFOAM_bat_installer)を
取り込み、独立したUbuntu 24.04 / WSL2の作成、指定版OpenFOAMの導入・検証、共有provider設定の
更新に対応しています。既存WSLを削除せず、管理者権限や再起動が必要な場合はそこで停止します。

STL からのメッシュ生成には `cfd-case-agent` の `cutmesh` ワークフローを使用できます。
例えば「`cases/tank` の `meshDict.json` で cutmesh の実行内容をプレビューして」と依頼します。
実行時は Windows 側でメッシュを生成し、WSL の OpenFOAM で品質を検査します。
配布物には検証済みの版と SHA-256 を記録し、セットアップ時にその版の公式 wheel を取得します。[導入・実行・バージョン更新の手順](distribution/OpenCode-CFD-Agent/.agents/skills/cfd-case-agent/references/cutmesh.md)

結果処理には同梱の`cfd-postprocess`スキルを使用します。Windows x64 / Python 3.11の
専用環境を初回に構築し、流速断面・円筒展開・断面平均CSV・残差グラフを生成します。
複数断面はリクエストJSONの座標リストで指定できます。セットアップは各ホストの手順書を参照してください。

simpleFoamの収束結果から粒径別の一方向粒子計算を行う場合は
`cfd-post-particles`を使用します。最終数値時刻の`U`とメッシュを粒子計算用の
独立ケースへコピーし、検証済みテンプレートの投入境界・粒径トークンを置換して、
`icoUncoupledKinematicParcelFoam`を粒径順に逐次実行します。
