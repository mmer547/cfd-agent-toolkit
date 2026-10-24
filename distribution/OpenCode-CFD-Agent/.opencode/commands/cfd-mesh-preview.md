---
description: 指定ケースのメッシュworkflowをdry-runする
---

`cfd-case-agent` skillをロードしてください。対象ケース`$1`に対して共有controllerの
`--workspace . --case <case> plan mesh`を実行してください。provider/version、メッシュ工程、
並列数、代替decomposePar辞書、skipped_steps、blocking_issuesを説明してください。このcommandは
workflow構成のpreviewであり、メッシュ調整のセル上限を推測しないでください。
`internal.stageResources`が含まれる場合は、参照したAllrun、固定コピー元、ケース内コピー先、
不足時だけコピーすることも説明してください。Allrun自体は実行しないでください。
`--execute`を付けず、ケース辞書を変更しないでください。

メッシュ生成を含む場合は、セル数上限を正の整数または「上限なし」で、メッシュ生成トライ最大回数を正の整数で確認してください。後者は設定候補を変えてメッシュ生成を試す上限で、solverの反復数ではありません。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells>`または`--no-max-cells`を、`--max-iterations <iterations>`とともにpreviewと実行へ渡してください。
通常のmesh workflowは1回だけ実行し、メッシュ生成トライ最大回数は`optimize-mesh`の候補試行回数にだけ適用します。
