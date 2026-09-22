---
description: 複数CFDケースのworkflowを一括dry-runする
---

`cfd-case-agent` skillをロードしてください。引数`$ARGUMENTS`の先頭をworkflow、残りを
ケースパスとして解釈してください。共有controllerの
`--workspace . batch-plan <workflow> <case...>`を1回呼び出し、ケース別のvendor/version、
provider、工程、並列数、ready/blocked/errorを説明してください。1件でもblockedなら、
全件未実行であることを明示してください。
指示がなければ`max_concurrent_jobs = 1`で指定順に1ケースずつ実行することと、各ケース内部の
MPI並列はdecomposeParDictに従うことを説明してください。

メッシュ生成を含む場合は、セル数上限と最大反復数を正の整数でユーザーに確認してください。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells> --max-iterations <iterations>`でpreviewと実行に渡してください。
通常のmesh workflowは1回だけ実行し、最大反復数は最適化の試行回数に適用します。

一括実行では両方の値が全ケース共通か確認し、ケースごとに異なる場合は全件を事前確認した後、指定値ごとに逐次実行してください。
