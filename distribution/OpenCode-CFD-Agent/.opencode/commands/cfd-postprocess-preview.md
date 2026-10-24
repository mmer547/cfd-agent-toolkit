---
description: OpenFOAM結果の画像・CSV処理をプレビューする
---

`cfd-postprocess` skillをロードしてください。`$ARGUMENTS`を結果処理の依頼または
作業フォルダ内のリクエストJSONパスとして解釈し、対象ケース、時刻、座標リストなどを整理します。
未指定の必須条件だけを質問し、比較画像の色範囲を説明してください。
`postprocess.py --workspace . plan --request <file>`で全件を事前確認してください。
実行せず、対象・条件・出力先と必要な環境を説明してください。

スクリプトの場所は`.agents/skills/cfd-postprocess/scripts/`です。
セットアップは結果処理と分け、通常処理で依存ライブラリを自動導入しません。
メッシュ・ソルバー・WSLを直接起動しないでください。
