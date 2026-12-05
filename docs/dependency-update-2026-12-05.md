# 2026-12-05 依存更新

PyPIと各GitHub Actionsの公式リリースを確認し、直接依存の最低バージョンと`uv.lock`を更新しました。AWSへのデプロイは行っていません。

## 主な変更

| 対象 | 更新前 | 更新後 |
|---|---|---|
| Python / Lambda runtime | 3.14 | 開発・CI 3.15.2 / Lambda python3.15 |
| uv | 0.12.23 | 0.13.13 |
| SAM CLI | 1.169.0 | 1.174.1 |
| boto3 / botocore | 1.43.117 | 1.44.19 |
| Powertools | 3.37.0 | 3.41.0 |
| Pydantic / core | 2.14.1 / 2.50.1 | 2.14.4 / 2.50.5 |
| cryptography | 50.0.2 | 51.0.1 |
| pytest | 9.1.1 | 9.2.0 |
| Ruff / mypy | 0.17.1 / 2.4.0 | 0.17.6 / 2.4.1 |
| cfn-lint | 1.58.0 | 1.61.0 |

更新前のライブラリバージョンは以前のlockを基準にしています。その他の推移的依存は`uv.lock`の差分を参照してください。CIのcheckout、setup-python、setup-uv、upload-artifactも最新の安定リリースへ更新しました。DynamoDB Localの最新digestは既存の固定値と同じだったため、そのまま維持しています。

## 互換性の扱い

- Python 3.15はLambdaの正式対応を確認しました。プロジェクト、ビルド対象、IaC、型検査、CIのバージョン指定を揃えています。
- SAM CLIはアプリと別のPython 3.14環境で実行します。SAM 1.174.1の依存するpydantic-core 2.46.5にはPython 3.15用のwheelがなく、3.15の最小Linux環境でソースビルドが必要になったためです。`Makefile`、`deploy.sh`、CI、READMEの呼出しを`uv tool run --python 3.14`に揃えました。
- python-dateutilの最新majorは4ですが、botocore 1.44.19は`python-dateutil<3.0.0`を要求します。互換性を守るため2.9.0.post0を維持しています。
- Mac標準Bash 3.2では`set -u`の下で空配列を展開すると、引数検証より前に終了していました。`deploy.sh`で配列が空の場合の展開を避け、既存テストが期待する終了コード2を返すようにしました。

## 検証

- CPython 3.15.2で623テスト成功、skip 0。DynamoDB Localを使う38件を含みます。
- Ruff、format、mypyの65ソース、OpenAPI契約の差分検査が成功しました。
- Linux/x86_64・Python 3.15.2で、ハッシュ固定した22の本番依存をwheelからパッケージしました。成果物だけを使う全handlerのimport検証に成功しました。
- cfn-lint、SAM validate、SAM build、artifact manifest作成・照合が成功しました。
- lockから本番・開発依存をexportし、再解決せずpip-auditで監査しました。既知の脆弱性は0件でした。監査結果は確認時点のもので、将来のadvisory追加を含みません。

テストはローカルDynamoDB、モック、合成データで実行しています。実Cognito・IAM・S3の結合試験や本番への配布は行っていません。

## 参照

- [AWS Lambda Python 3.15対応](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-lambda-python-315/)
- [boto3の公式パッケージ情報](https://pypi.org/pypi/boto3/json)
- [botocoreの依存条件](https://pypi.org/pypi/botocore/1.44.19/json)
- [SAM CLI 1.174.1の依存条件](https://pypi.org/pypi/aws-sam-cli/1.174.1/json)
