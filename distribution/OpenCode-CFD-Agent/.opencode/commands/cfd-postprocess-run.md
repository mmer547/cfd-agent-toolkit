---
description: OpenFOAM結果の画像・CSV処理を実行する
---

`cfd-postprocess` skillをロードしてください。`$ARGUMENTS`を結果処理の依頼または
作業フォルダ内のリクエストJSONパスとして解釈し、対象ケース、時刻、座標リストなどを整理します。
未指定の必須条件だけを質問し、比較画像の色範囲を説明してください。
`postprocess.py --workspace . plan --request <file>`で全件を事前確認してください。
結果生成の依頼として、環境確認後に同じリクエストを
`postprocess.py --workspace . run --request <file> --execute`で実行してください。
出力画像・CSVを確認し、生成物とmanifestへのリンクを提示してください。

スクリプトの場所は`.agents/skills/cfd-postprocess/scripts/`です。
セットアップは結果処理と分け、通常処理で依存ライブラリを自動導入しません。
メッシュ・ソルバー・WSLを直接起動しないでください。
