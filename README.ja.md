[English](README.md) | **日本語**

# Sieve-Work v0.2.0 (sieve-work)

**書かれたタスクに対し、作業が範囲に収まったか・検証が通ったかを確かめ、受領書を残す**

Sieve-Work は、書かれたタスクのための小さなコマンドラインの道具です。タスクは目的・触ってよいパス・検証のコマンド・基準のコミットを名指し、道具は実際の作業をそのタスクと比べます。人の作業にも自動化の作業にも使え、作業ツリーを観測し、最初の違いで止まって報告します。タスクが名指したコマンド以外は実行せず、標準ライブラリだけで動き、Git は読み取りだけに使います。残す受領書は決定的な JSON で、同じタスクに同じ木なら同じバイトが出ます。

```
pip install sieve-work
```

Python は 3.10 以降。実行時の依存はありません。

## 5 行の例

```
sieve-work init -o task.json --goal "confirm the sample work" --allowed "src/**"
sieve-work run task.json -o receipt-before.json
sieve-work run task.json -o receipt.json
sieve-work diff receipt-before.json receipt.json
sieve-work check receipt.json --files
```

`init` はコマンドラインの言葉から最初のタスクを書き、`run` は 1 回の実行ごとに受領書を残し、`diff` は 2 つの受領書の違いを示します。日常の使い方は `docs/recipes.md` に写して使える形で載っています。

## 3 行の例

```
sieve-work plan task.json
sieve-work run task.json -o receipt.json --md receipt.md
sieve-work check receipt.json --files
```

`plan` はタスクの内容と、範囲の指定が現在のリポジトリでどのファイルに当たるかを実行せずに表示します。`run` は変更されたファイルを集め、検証のコマンドを順に実行し、受領書を書きます（出力先が既存なら終了コード 2 で何も書きません）。`check` は受領書を読み返し、受領書自身のハッシュ・タスクのハッシュ・ファイルのハッシュを確かめます。`run` と `check` の終了コードは 0（すべて一致）／1（食い違い）／2（入力の誤り）。日英の文言・パターンの表・タスクの規則をまとめて確かめる自己点検は:

```
sieve-work --self-check
```

## タスクのファイル

```json
{
  "schema": 1,
  "goal": "サンプルの作業を確かめる",
  "allowed_paths": ["src/**", "tests/**"],
  "forbidden_paths": ["src/secrets/**"],
  "verify": [
    {"name": "unit", "argv": ["python", "-m", "pytest", "-q"],
     "expect_rc": 0, "timeout_seconds": 600}
  ],
  "base": "HEAD",
  "stop_on_fail": true,
  "text_paths": ["README.md", "docs/**", "src/**"]
}
```

必須は `schema`（必ず 1）・`goal`・`allowed_paths` の 3 つだけです。パターンは相対パスで、`*` は 1 つの区切りの中、`**` は区切りを越え、`?` は 1 文字に当たります。文字検査は、`text_paths` に当たる変更されたファイルを読み（UTF-8 として読めること・改行は LF のみ・`--wordlist` で渡す語の一覧に一致する行の数）、パスと件数だけを記録します。語と行の本文は出ません。

## タスクの形式

`docs/task-format.md` に、タスクのキー・パターン・受領書のハッシュの正準形を書いてあります。

## 開発

- 試験: `python -m pytest -v`（`pip install ".[test]"`）。
- 公開面の点検: `python tools/check_public_text.py`。
- 文書: `docs/task-format.md`（タスクのキーとハッシュ）。

---

## 📄 ライセンス

MIT License。詳細は [LICENSE](LICENSE)。

---

## 👤 作者

* **Kai IWASAKI**

Copyright (c) 2026 Kai IWASAKI
