---
description: 登録済みCFD utilityを1つ実行する
---

`cfd-case-agent` skillをロードしてください。対象ケース`$1`と登録済みcommand ID `$2`について、
最初に共有controllerの`--workspace . --case <case> run-command <command-id>`を
`--execute`なしでpreviewし、provider、直列・並列、実行commandを
示してください。その後、同じ`run-command`へ`--execute`を付けて1回だけ実行してください。

OpenFOAMのインストールや別のbashrcを探索しないでください。失敗時は追加のシェル調査をせず、
設定されたdistributionとbashrc、controllerのログパス、終了コード、ログ末尾のエラーを報告して
停止してください。utilityや`wsl.exe`を直接呼び出さないでください。

メッシュ生成を含む場合は、セル数上限と最大反復数を正の整数でユーザーに確認してください。
今回の依頼で指定済みの項目は再質問せず、未指定の項目だけを質問します。固定値や設定ファイルから
補完せず、両方の回答を得てから実行してください。確認済みの値を
`--max-cells <cells> --max-iterations <iterations>`でpreviewと実行に渡してください。
通常のmesh workflowは1回だけ実行し、最大反復数は最適化の試行回数に適用します。
