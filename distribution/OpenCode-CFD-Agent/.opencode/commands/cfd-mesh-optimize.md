---
description: snappyHexMesh設定を目標品質まで反復実行する
---

`cfd-case-agent` skillをロードしてください。対象ケースは`$1`です。このcommandはsnappyHexMeshケースの実メッシュ
最適化を明示的に依頼します。`system/snappyHexMeshDict`がなければ実行せず、blockMeshのみの
通常作成には`/cfd-mesh-run`を案内してください。対象がsnappyHexMeshケースなら、最初に
dry-run preview、ユーザー指定のセル数上限・最大反復数、checkMesh許容失敗数、
decomposeParDictの有無による直列・並列判定を確認して短く提示してください。その後、
OpenCodeのbash承認を受けて共有controllerの
`--workspace . --case <case> optimize-mesh --max-cells <cells> --max-iterations <iterations> --execute`を実行してください。
utilityを直接実行したり、meshQualityDictを緩和したりしないでください。完了時はaccepted/best
iteration、停止理由、run directory、最終metricsを報告してください。

メッシュ生成を含む場合は、セル数上限と最大反復数を正の整数でユーザーに確認してください。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells> --max-iterations <iterations>`でpreviewと実行に渡してください。
通常のmesh workflowは1回だけ実行し、最大反復数は最適化の試行回数に適用します。
