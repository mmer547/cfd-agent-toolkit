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

結果処理には同梱の`cfd-postprocess`スキルを使用します。Windows x64 / Python 3.11の
専用環境を初回に構築し、流速断面・円筒展開・断面平均CSV・残差グラフを生成します。
複数断面はリクエストJSONの座標リストで指定できます。セットアップは各ホストの手順書を参照してください。

simpleFoamの収束結果から粒径別の一方向粒子計算を行う場合は
`cfd-post-particles`を使用します。最終数値時刻の`U`とメッシュを粒子計算用の
独立ケースへコピーし、検証済みテンプレートの投入境界・粒径トークンを置換して、
`icoUncoupledKinematicParcelFoam`を粒径順に逐次実行します。
