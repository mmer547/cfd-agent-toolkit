---
description: 指定ケースの登録済みメッシュworkflowを実行する
---

`cfd-case-agent` skillをロードしてください。対象ケースは`$1`です。最初に共有controllerの
`--workspace . --case <case> plan mesh`をdry-runし、provider/version、全工程、並列数、
削除・保持対象、blocking_issuesを説明してください。blocking issueがあれば実行せず停止してください。
登録済みtutorial resourceのコピーがある場合は、Allrunが参照のみであること、固定コピー元と
ケース内コピー先、既存ファイルは上書きしないことを承認前に説明してください。

readyなら同じcontrollerの`run-workflow mesh --max-cells <cells> --max-iterations <iterations> --execute`、またはセル数無制限の`run-workflow mesh --no-max-cells --max-iterations <iterations> --execute`を1回だけ呼び出してください。
utilityや`wsl.exe`を直接呼ばず、完了時はログとcheckMesh結果を報告してください。

メッシュ生成を含む場合は、セル数上限を正の整数または「上限なし」で、メッシュ生成トライ最大回数を正の整数で確認してください。後者は設定候補を変えてメッシュ生成を試す上限で、solverの反復数ではありません。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells>`または`--no-max-cells`を、`--max-iterations <iterations>`とともにpreviewと実行へ渡してください。
通常のmesh workflowは1回だけ実行し、メッシュ生成トライ最大回数は`optimize-mesh`の候補試行回数にだけ適用します。
