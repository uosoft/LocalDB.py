# LocalDB for MicroPython

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![MicroPython](https://img.shields.io/badge/MicroPython-Compatible-green.svg)](https://micropython.org/)
[![Python](https://img.shields.io/badge/Python-3.x-blue.svg)](https://www.python.org/)

MicroPython用の軽量SQLデータベースライブラリです。[LocalDB.js](https://github.com/uosoft/LocalDB.js) のMicroPython移植版です。

シンプルなSQLクエリをサポートし、JSONファイルにデータを永続化します。ESP32、ESP8266、Raspberry Pi Pico等のMicroPython環境、および標準Pythonで動作します。

**[English README is here](README.md)**

## 特徴

- **SQL対応** - 標準的なSQL構文でデータ操作
- **豊富な演算子** - WHERE句で様々な演算子をサポート（=, !=, >, <, BETWEEN, IN, LIKE 等）
- **集計関数** - COUNT(), SUM(), AVG(), MAX(), MIN()
- **文字列関数** - UPPER(), LOWER(), LENGTH()
- **JOIN対応** - INNER JOIN, LEFT JOIN, RIGHT JOIN, CROSS JOIN
- **グループ化** - GROUP BY、HAVING句
- **ソート・ページング** - ORDER BY, LIMIT, OFFSET
- **データ永続化** - JSONファイルへの自動保存

## インストール

`localdb.py` をMicroPythonデバイスにコピーするだけです：

```bash
# mpremoteを使用する場合
mpremote cp localdb.py :

# ampyを使用する場合
ampy --port /dev/ttyUSB0 put localdb.py
```

標準Pythonの場合は、`localdb.py` をプロジェクトディレクトリに配置してください。

## クイックスタート

```python
from localdb import LocalDB

# データベースを作成（mydb_*.json ファイルに保存される）
db = LocalDB('mydb')

# テーブルを作成
db.execute("CREATE TABLE users (id, name, age, city)")

# データを挿入
db.execute("INSERT INTO users VALUES (1, 'Alice', 30, 'Tokyo')")
db.execute("INSERT INTO users VALUES (2, 'Bob', 25, 'Osaka')")

# データを検索
result = db.execute("SELECT * FROM users WHERE age > 25")
print(result)
# [{'id': 1, 'name': 'Alice', 'age': 30, 'city': 'Tokyo'}]

# データを更新
db.execute("UPDATE users SET age = 31 WHERE name = 'Alice'")

# データを削除
db.execute("DELETE FROM users WHERE name = 'Bob'")

# データベースを閉じる
db.close()
```

## 詳細な使用例

### WHERE条件

```python
# 比較演算子
db.execute("SELECT * FROM users WHERE age >= 30")
db.execute("SELECT * FROM users WHERE age != 25")

# BETWEEN
db.execute("SELECT * FROM users WHERE age BETWEEN 25 AND 35")

# IN / NOT IN
db.execute("SELECT * FROM users WHERE city IN ('Tokyo', 'Osaka')")

# LIKE（% = 任意の文字列、_ = 任意の1文字）
db.execute("SELECT * FROM users WHERE name LIKE 'A%'")

# IS NULL / IS NOT NULL
db.execute("SELECT * FROM users WHERE city IS NOT NULL")

# AND / OR
db.execute("SELECT * FROM users WHERE city = 'Tokyo' AND age > 25")
db.execute("SELECT * FROM users WHERE city = 'Tokyo' OR city = 'Osaka'")
```

### 集計関数

```python
# COUNT
db.execute("SELECT COUNT(*) AS total FROM users")

# SUM, AVG, MAX, MIN
db.execute("SELECT SUM(age) AS total_age FROM users")
db.execute("SELECT AVG(age) AS avg_age FROM users")
db.execute("SELECT MAX(age) AS max_age, MIN(age) AS min_age FROM users")
```

### GROUP BY

```python
# 都市別にグループ化
db.execute("SELECT city, COUNT(*) AS count FROM users GROUP BY city")

# HAVING句を使用
db.execute("""
    SELECT city, COUNT(*) AS count
    FROM users
    GROUP BY city
    HAVING count > 1
""")
```

### JOIN

```python
# 関連テーブルを作成
db.execute("CREATE TABLE orders (id, user_id, product, price)")
db.execute("INSERT INTO orders VALUES (1, 1, 'Laptop', 1200)")

# INNER JOIN
db.execute("""
    SELECT users.name, orders.product, orders.price
    FROM users
    INNER JOIN orders ON users.id = orders.user_id
""")

# LEFT JOIN
db.execute("""
    SELECT users.name, orders.product
    FROM users
    LEFT JOIN orders ON users.id = orders.user_id
""")
```

### ORDER BY, LIMIT, OFFSET

```python
# 降順でソート
db.execute("SELECT * FROM users ORDER BY age DESC")

# 件数を制限
db.execute("SELECT * FROM users LIMIT 10")

# ページネーション
db.execute("SELECT * FROM users LIMIT 10 OFFSET 20")
```

### 文字列関数

```python
db.execute("SELECT name, UPPER(name) AS upper_name FROM users")
db.execute("SELECT name, LOWER(name) AS lower_name FROM users")
db.execute("SELECT name, LENGTH(name) AS name_length FROM users")
```

### DISTINCT

```python
db.execute("SELECT DISTINCT city FROM users")
```

## APIリファレンス

### コンストラクタ

```python
LocalDB(db_name='localdb', storage_path='')
```

| パラメータ | 型 | 説明 |
|-----------|------|-------------|
| db_name | str | データベース名（ファイル名のプレフィックス） |
| storage_path | str | データファイルの保存先ディレクトリ |

### メソッド

| メソッド | 説明 | 戻り値 |
|--------|-------------|---------|
| `execute(query)` | SQLクエリを実行 | リスト（SELECT）または辞書（その他） |
| `get_tables()` | 全テーブル名を取得 | テーブル名のリスト |
| `get_schema(table_name)` | テーブルスキーマを取得 | カラム名のリスト |
| `clear()` | 全データを削除 | None |
| `close()` | データベースを保存して閉じる | None |

### サポートしているSQL構文

#### DDL
- `CREATE TABLE [IF NOT EXISTS] table_name (col1, col2, ...)`
- `DROP TABLE [IF EXISTS] table_name`

#### DML
- `INSERT INTO table_name [(columns)] VALUES (values)`
- `UPDATE table_name SET col = value [WHERE ...]`
- `DELETE FROM table_name [WHERE ...]`

#### クエリ
- `SELECT [DISTINCT] columns FROM table [JOIN ...] [WHERE ...] [GROUP BY ...] [HAVING ...] [ORDER BY ...] [LIMIT n [OFFSET m]]`

## データ保存

データは `localdb/` ディレクトリに自動保存されます（存在しない場合は自動作成）：
- `localdb/{db_name}_schema.json` - テーブルスキーマ
- `localdb/{db_name}_{table_name}.json` - テーブルデータ

カスタムディレクトリを指定することもできます：
```python
db = LocalDB('mydb', storage_path='data')  # data/ フォルダに保存
db = LocalDB('mydb', storage_path='')      # カレントディレクトリに保存
```

## 制限事項

- トランザクション非対応
- インデックス非対応（全件スキャン）
- ネストされたサブクエリ非対応
- 単一データベース接続のみ
- 利用可能なメモリ/ストレージに依存

## プラットフォーム対応

| プラットフォーム | 状態 |
|----------|--------|
| ESP32 | ✅ 動作確認済み |
| ESP8266 | ✅ 対応 |
| Raspberry Pi Pico | ✅ 対応 |
| 標準 Python 3.x | ✅ 動作確認済み |

## パフォーマンスのヒント

1. **結果セットを制限する** - LIMITを使用してメモリ使用量を削減
2. **必要なカラムのみ選択** - 可能な限りSELECT *を避ける
3. **データベースを閉じる** - `close()` を呼び出してデータ保存を確実に
4. **一括挿入** - 複数のINSERTをまとめて実行

## コントリビューション

貢献を歓迎します！お気軽にPull Requestを送信してください。

## ライセンス

このプロジェクトはMITライセンスの下で公開されています。詳細は [LICENSE](LICENSE) ファイルをご覧ください。

## 作者

UO Soft (uosoft@uosoft.net)

## 関連プロジェクト

- [LocalDB.js](https://github.com/uosoft/LocalDB.js) - ブラウザ向けJavaScript版
