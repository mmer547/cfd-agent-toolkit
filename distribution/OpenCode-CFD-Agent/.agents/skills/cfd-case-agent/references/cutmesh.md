# cutmesh で STL から OpenFOAM メッシュを生成する

## 初回導入と配布物の更新

対象は Windows x64 の CPython 3.11 です。配布物をコピーした計算作業フォルダで、
初回に専用環境を作成します。

```powershell
py -3.11 -m venv .venv-cutmesh
```

初回導入時と配布物の更新後に、次のコマンドを実行します。pip は固定した
cutmesh wheel を GitHub Releases から取得し、NumPy・SciPy を含む各 wheel の
SHA-256 を照合します。検証済みの版とハッシュは
[依存ファイル](../requirements-cutmesh-win-py311.txt)で管理します。

```powershell
.\.venv-cutmesh\Scripts\python.exe -m pip install --use-feature=truststore -r .agents/skills/cfd-case-agent/requirements-cutmesh-win-py311.txt
.\.venv-cutmesh\Scripts\python.exe -m pip check
.\.venv-cutmesh\Scripts\python.exe -I -m cutmesh --version
```

## ケースで使う

既存の OpenFOAM ケース（例 `cases/tank`）に、水密な STL を
`constant/triSurface/tank.stl` として置きます。下記は形状の座標がメートルで、
基準セル幅を 5 mm とする場合の `cases/tank/meshDict.json` です。

```json
{
  "domain": "constant/triSurface/tank.stl",
  "baseCellSize": 0.005,
  "surfaceRefinement": {"default": 1}
}
```

辞書内の STL パスはケース直下を基準に指定します。出力先は controller が
`-case .` で選択したケースに固定します。既存の `constant/polyMesh` は
生成先です。回転領域などの設定によっては `constant/MRFProperties` や
`constant/dynamicMeshDict` も更新されます。必要なパッチ名・型、回転領域、
境界層は対象形状に合わせて辞書に設定してください。[cutmesh マニュアル](https://mmer547.github.io/cutmesh/)

計算作業フォルダでプレビューします。既存のケース別 `.cfd-agent.json` を
使う場合は、配布設定の `cutmesh-dictionary` ルールをその `case_rules` に加えてください。

```powershell
python .agents/skills/cfd-case-agent/scripts/cfdctl.py --workspace . --case cases/tank plan cutmesh
```

実行例では、依頼されたセル数上限を 100000、試行回数を 1 回としています。
実際の依頼に合わせて指定してください。

```powershell
python .agents/skills/cfd-case-agent/scripts/cfdctl.py --workspace . --case cases/tank run-workflow cutmesh --max-cells 100000 --max-iterations 1 --execute
```

cutmesh 自身の品質検査に続いて、ケースに対応する OpenFOAM の `checkMesh` が実行されます。
ログはケース内の `.cfd-runs/workflows/<実行時刻>/` にあります。
`system/meshQualityDict` がある場合はその基準も適用します。セル数と合否は
`analyze-mesh --log <checkMeshのログパス> --max-cells 100000` で確認できます。

## メンテナーが cutmesh の新リリースを採用するとき

1. [公式 Releases](https://github.com/mmer547/cutmesh/releases) で採用するタグを選び、
   依存ファイルの cutmesh 行を、そのタグの Windows x64 wheel の URL と公開 SHA-256 に更新します。
   新版で実行依存が変わった場合は、その依存についても CPython 3.11 / Windows x64 の版とハッシュを更新します。
2. 新しい計算作業フォルダで上の導入コマンドを実行し、`--version` が採用するタグと一致することを確認します。
3. 検証用ケースで `run-workflow cutmesh` を実行し、前の版とセル数・境界パッチ・`checkMesh` の結果を比較します。
   検証した依存ファイルをコミットすると、そのコミットを利用する人が同じ wheel を取得できます。
