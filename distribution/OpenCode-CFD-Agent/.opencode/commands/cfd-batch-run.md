---
description: 複数CFDケースのworkflowを安全に順次実行する
---

`cfd-case-agent` skillをロードしてください。引数`$ARGUMENTS`の先頭をworkflow、残りを
ケースパスとして解釈してください。最初に`--workspace . batch-plan <workflow> <case...>`を
実行して全ケースを説明してください。全件readyの場合だけ、同じ並びで
`--workspace . batch-run <workflow> <case...> --execute`を1回呼び出してください。
ユーザーから別の実行方針が明示されていなければ、指定順にケース単位で1 JOBずつ逐次実行してください。
JOB Nが正常終了してからJOB N+1を開始し、失敗時は後続JOBを開始せず停止してください。同一ケース内の
MPI並列数はそのケースのdecomposeParDictに従います。ケースの並行起動やjob schedulingは行わないでください。

メッシュ生成を含む場合は、セル数上限を正の整数または「上限なし」で、メッシュ生成トライ最大回数を正の整数で確認してください。後者は設定候補を変えてメッシュ生成を試す上限で、solverの反復数ではありません。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells>`または`--no-max-cells`を、`--max-iterations <iterations>`とともにpreviewと実行へ渡してください。
通常のmesh workflowは1回だけ実行し、メッシュ生成トライ最大回数は`optimize-mesh`の候補試行回数にだけ適用します。

一括実行では両方の値が全ケース共通か確認し、ケースごとに異なる場合は全件を事前確認した後、指定値ごとに逐次実行してください。
