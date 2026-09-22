---
description: 指定ケースのメッシュworkflowをdry-runする
---

`cfd-case-agent` skillをロードしてください。対象ケース`$1`に対して共有controllerの
`--workspace . --case <case> plan mesh`を実行してください。provider/version、メッシュ工程、
並列数、代替decomposePar辞書、skipped_steps、blocking_issues、セル上限を説明してください。
`internal.stageResources`が含まれる場合は、参照したAllrun、固定コピー元、ケース内コピー先、
不足時だけコピーすることも説明してください。Allrun自体は実行しないでください。
`--execute`を付けず、ケース辞書を変更しないでください。

メッシュ生成を含む場合は、セル数上限と最大反復数を正の整数でユーザーに確認してください。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells> --max-iterations <iterations>`でpreviewと実行に渡してください。
通常のmesh workflowは1回だけ実行し、最大反復数は最適化の試行回数に適用します。
