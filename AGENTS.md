# AGENTS.md

公開面の文章: README・docs・CHANGELOG・Release 本文・パッケージの説明・コミットメッセージ・コードのコメント・テストの説明文は、利用者と開発者に向けた事実の短い文で書く。作業の経緯・内部の呼び名・日付つきの決定・開発環境の情報・絶対パス・テストの番号（README・docs・CHANGELOG）を書かない。CHANGELOG の版の節は、3〜5 項目の短文にする。`tools/check_public_text.py` が通ること。

## Build and test

- Python >= 3.10。実行時の依存はなし（標準ライブラリのみ。
  実行には `git` が必要）。テストだけが pytest（`pip install ".[test]"`
  で入る）。
- Test suite: `python -m pytest -v`。
- Package build: `python -m build`。
- Public-text watch: `python tools/check_public_text.py`
  (runs in CI; one file: `--text FILE`)。

## Working rules

1. **test-first**: 修正の前に、そのふるまいを固定するテストを書き、
   実装の前の赤と実装後の緑を確認する。既存のテストは、その版の変更で
   意味が変わらない限り修正しない。
2. **タスクの規律**: タスクのキー（`schema`・`goal`・`allowed_paths`・
   `forbidden_paths`・`verify`・`base`・`stop_on_fail`・`text_paths`・
   `limits`）と `verify` の要素のキー、そして `limits` のキーは
   閉じた集合。未知のキー・型の誤りは終了コード 2 で、
   文にキーの名前を 1 つだけ載せる。形式の説明は
   `docs/task-format.md` と一致させる。
3. **決定性**: 受領書に時刻・所要時間・絶対パス・ホスト名・利用者名を
   載せない。出力はリポジトリの根からの相対パスで組み、
   同じ入力なら同じバイトを出す。照合は自作の歩みで行い、
   `fnmatch` の OS 依存を使わない。
4. **Git の作法**: 道具が使う Git の命令は読み取りだけ
   （`rev-parse`・`diff --name-status`・`diff --numstat`・
   `ls-files --others`）。commit・checkout・reset など、書き込みの
   操作は一切しない。検証のコマンドも、タスクが名指したものだけを
   実行する。
5. **版の作法**: 版は `sieve_work/__init__.py` の `__version__` が
   唯一の静的な源。pyproject は dynamic attr で参照し、README ×2 の
   題字と CHANGELOG の最新の節はそれと一致させる。版を固定する
   テストは `__version__` との比較の形にする。
6. **CI**: 3 OS（ubuntu / windows / macos × 3.12、ubuntu 3.10 の下限）。
   環境に依存する失敗はテスト側を直し、製品の不具合は次の版で直す。
   試験は一時ディレクトリの Git リポジトリで動かし、
   `GIT_CONFIG_GLOBAL` と識別情報の `-c` で環境から切り離す。
   タイミングに依存する試験は作らない。
7. **公開の順序**: PR の merge → `release.yml` の手動試走（build と wheel
   の self-check・成果物の名前と版の一致の確認・CHANGELOG の本文の抽出と
   点検・`SHA256SUMS.txt` の作成を成果物として残し、Release は作らない）→
   PyPI への公開（手動）→ tag → GitHub Release（tag のときだけ来歴証明と
   本文・`SHA256SUMS.txt` の添付を行う）。同一版のタグ・資産の差し替えは
   しない。
8. **機械の見張り**: 公開面の点検は手作業に頼らず
   `tools/check_public_text.py` と baseline で守る。触った行の
   コメント/docstring は規則に合わせ、baseline は下げる方向で更新する。
