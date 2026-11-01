---
description: WSL・OpenFOAM環境を診断し導入計画を表示する
---

`openfoam-wsl-setup` skillをロードしてください。`$ARGUMENTS`を配布元・版・対象ケースの
指定として解釈します。`setup_openfoam.py --workspace . inspect`で状態を確認し、
配布元・版の不足分だけを確認して`plan --edition <edition> --version <version>`を実行します。
WSL名、導入パッケージ、provider変更、管理者権限・再起動の必要性を説明します。
導入・更新・設定変更は行いません。スクリプトは
`.agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py`です。
