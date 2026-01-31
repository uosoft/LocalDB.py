"""
LocalDB for MicroPython - 使用例

このファイルはLocalDBライブラリの基本的な使い方を示します。
MicroPython環境（ESP32, ESP8266, Raspberry Pi Pico等）で動作します。
"""

from localdb import LocalDB


def main():
    # データベースを作成（mydb_*.json ファイルに保存される）
    db = LocalDB('mydb')

    print("=== LocalDB for MicroPython Demo ===\n")

    # ----------------------------------------
    # テーブルの作成
    # ----------------------------------------
    print("1. テーブルの作成")
    db.execute("CREATE TABLE IF NOT EXISTS users (id, name, age, city)")
    db.execute("CREATE TABLE IF NOT EXISTS orders (id, user_id, product, price)")
    print("   テーブル作成完了:", db.get_tables())
    print()

    # ----------------------------------------
    # データの挿入
    # ----------------------------------------
    print("2. データの挿入")

    # 単一行の挿入
    db.execute("INSERT INTO users VALUES (1, 'Alice', 30, 'Tokyo')")
    db.execute("INSERT INTO users VALUES (2, 'Bob', 25, 'Osaka')")
    db.execute("INSERT INTO users VALUES (3, 'Charlie', 35, 'Tokyo')")
    db.execute("INSERT INTO users VALUES (4, 'Diana', 28, 'Nagoya')")

    # カラムを指定して挿入
    db.execute("INSERT INTO orders (id, user_id, product, price) VALUES (1, 1, 'Laptop', 1200)")
    db.execute("INSERT INTO orders (id, user_id, product, price) VALUES (2, 1, 'Mouse', 50)")
    db.execute("INSERT INTO orders (id, user_id, product, price) VALUES (3, 2, 'Keyboard', 100)")
    db.execute("INSERT INTO orders (id, user_id, product, price) VALUES (4, 3, 'Monitor', 400)")

    print("   データ挿入完了")
    print()

    # ----------------------------------------
    # 基本的なSELECT
    # ----------------------------------------
    print("3. 基本的なSELECT")

    # すべてのデータを取得
    result = db.execute("SELECT * FROM users")
    print("   全ユーザー:")
    for row in result:
        print("     ", row)
    print()

    # 特定のカラムを選択
    result = db.execute("SELECT name, age FROM users")
    print("   名前と年齢のみ:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # WHERE句
    # ----------------------------------------
    print("4. WHERE句によるフィルタリング")

    # 等価条件
    result = db.execute("SELECT * FROM users WHERE city = 'Tokyo'")
    print("   東京在住のユーザー:")
    for row in result:
        print("     ", row)
    print()

    # 比較演算子
    result = db.execute("SELECT * FROM users WHERE age >= 30")
    print("   30歳以上のユーザー:")
    for row in result:
        print("     ", row)
    print()

    # BETWEEN
    result = db.execute("SELECT * FROM users WHERE age BETWEEN 25 AND 30")
    print("   25～30歳のユーザー:")
    for row in result:
        print("     ", row)
    print()

    # IN
    result = db.execute("SELECT * FROM users WHERE city IN ('Tokyo', 'Osaka')")
    print("   東京または大阪のユーザー:")
    for row in result:
        print("     ", row)
    print()

    # LIKE
    result = db.execute("SELECT * FROM users WHERE name LIKE 'A%'")
    print("   名前がAで始まるユーザー:")
    for row in result:
        print("     ", row)
    print()

    # AND/OR
    result = db.execute("SELECT * FROM users WHERE city = 'Tokyo' AND age > 30")
    print("   東京在住かつ30歳より上のユーザー:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # ORDER BY
    # ----------------------------------------
    print("5. ORDER BY")

    result = db.execute("SELECT * FROM users ORDER BY age DESC")
    print("   年齢の降順:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # LIMIT / OFFSET
    # ----------------------------------------
    print("6. LIMIT / OFFSET")

    result = db.execute("SELECT * FROM users ORDER BY age LIMIT 2")
    print("   上位2件:")
    for row in result:
        print("     ", row)
    print()

    result = db.execute("SELECT * FROM users ORDER BY age LIMIT 2 OFFSET 1")
    print("   1件スキップして2件:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # 集計関数
    # ----------------------------------------
    print("7. 集計関数")

    result = db.execute("SELECT COUNT(*) AS total FROM users")
    print("   ユーザー総数:", result)

    result = db.execute("SELECT AVG(age) AS avg_age FROM users")
    print("   平均年齢:", result)

    result = db.execute("SELECT MAX(age) AS max_age, MIN(age) AS min_age FROM users")
    print("   最大/最小年齢:", result)

    result = db.execute("SELECT SUM(price) AS total_sales FROM orders")
    print("   売上合計:", result)
    print()

    # ----------------------------------------
    # GROUP BY
    # ----------------------------------------
    print("8. GROUP BY")

    result = db.execute("SELECT city, COUNT(*) AS count FROM users GROUP BY city")
    print("   都市別ユーザー数:")
    for row in result:
        print("     ", row)
    print()

    # GROUP BY + HAVING
    result = db.execute("SELECT city, COUNT(*) AS count FROM users GROUP BY city HAVING count > 1")
    print("   2人以上いる都市:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # JOIN
    # ----------------------------------------
    print("9. JOIN")

    result = db.execute("""
        SELECT users.name, orders.product, orders.price
        FROM users
        INNER JOIN orders ON users.id = orders.user_id
    """)
    print("   ユーザーと注文のJOIN:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # DISTINCT
    # ----------------------------------------
    print("10. DISTINCT")

    result = db.execute("SELECT DISTINCT city FROM users")
    print("   ユニークな都市:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # 文字列関数
    # ----------------------------------------
    print("11. 文字列関数")

    result = db.execute("SELECT name, UPPER(name) AS upper_name FROM users")
    print("   UPPER関数:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # UPDATE
    # ----------------------------------------
    print("12. UPDATE")

    db.execute("UPDATE users SET age = 31 WHERE name = 'Alice'")
    result = db.execute("SELECT * FROM users WHERE name = 'Alice'")
    print("   Aliceの年齢を更新:", result)
    print()

    # ----------------------------------------
    # DELETE
    # ----------------------------------------
    print("13. DELETE")

    db.execute("DELETE FROM users WHERE name = 'Diana'")
    result = db.execute("SELECT * FROM users")
    print("   Dianaを削除後:")
    for row in result:
        print("     ", row)
    print()

    # ----------------------------------------
    # クリーンアップ
    # ----------------------------------------
    print("14. クリーンアップ")

    db.execute("DROP TABLE IF EXISTS users")
    db.execute("DROP TABLE IF EXISTS orders")
    print("   テーブル削除完了:", db.get_tables())

    db.close()
    print("\nデモ完了!")


if __name__ == '__main__':
    main()
