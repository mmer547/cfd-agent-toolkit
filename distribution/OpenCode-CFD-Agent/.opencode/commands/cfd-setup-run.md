---
description: 明示依頼に基づいて独立したWSL・OpenFOAM環境を構築する
---

`openfoam-wsl-setup` skillをロードしてください。`$ARGUMENTS`の配布元・版を確認し、
`inspect`と`plan`を実行して、作成予定のWSL名と設定変更を説明します。
環境構築の依頼がある場合に限り、専用controllerの`--execute`を使います。
WSL有効化は`enable-wsl --execute`、更新は`update-wsl --execute`、OpenFOAM導入は
`install --edition <edition> --version <version> --execute`です。
管理者権限はホストの承認規則に従い、再起動が必要なら停止してユーザーへ伝えます。
既存・途中作成のWSLは削除せず、パスワードをチャットで求めたりログへ残したりしません。
導入後はprovider反映と検証結果を報告し、CFD実行は別途依頼されたときだけ進めます。
スクリプトは`.agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py`です。
