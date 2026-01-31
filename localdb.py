"""
LocalDB - MicroPython用の軽量SQLデータベースライブラリ

LocalDB.js (https://github.com/uosoft/LocalDB.js) のMicroPython移植版です。
シンプルなSQLクエリをサポートし、JSONファイルにデータを永続化します。
MicroPython環境（ESP32, ESP8266, Raspberry Pi Pico等）で動作します。

使用例:
    from localdb import LocalDB

    db = LocalDB('mydata')
    db.execute("CREATE TABLE users (id, name, age)")
    db.execute("INSERT INTO users VALUES (1, 'Alice', 30)")
    result = db.execute("SELECT * FROM users WHERE age > 25")
"""

try:
    import ujson as json
except ImportError:
    import json

try:
    import uos as os
except ImportError:
    import os

try:
    import ure as re
except ImportError:
    import re


class LocalDB:
    """
    MicroPython用SQLデータベースクラス

    Args:
        db_name: データベース名（ファイル名のプレフィックス）
        storage_path: データ保存先ディレクトリ（デフォルト: 'localdb'）
    """

    def __init__(self, db_name='localdb', storage_path='localdb'):
        self._db_name = db_name
        self._storage_path = storage_path
        self._tables = {}  # テーブルデータ
        self._schemas = {}  # テーブルスキーマ
        self._ensure_storage_path()
        self._load_all()

    def _ensure_storage_path(self):
        """保存先ディレクトリを作成（存在しない場合）"""
        if not self._storage_path:
            return
        try:
            os.stat(self._storage_path)
        except OSError:
            # ディレクトリが存在しない場合は作成
            try:
                os.mkdir(self._storage_path)
            except OSError:
                pass

    def _get_filepath(self, suffix):
        """ファイルパスを生成"""
        filename = '{}_{}.json'.format(self._db_name, suffix)
        if self._storage_path:
            return '{}/{}'.format(self._storage_path, filename)
        return filename

    def _load_all(self):
        """保存されたデータを読み込み"""
        # スキーマを読み込み
        try:
            with open(self._get_filepath('schema'), 'r') as f:
                self._schemas = json.load(f)
        except (OSError, ValueError):
            self._schemas = {}

        # 各テーブルのデータを読み込み
        for table_name in self._schemas:
            try:
                with open(self._get_filepath(table_name), 'r') as f:
                    self._tables[table_name] = json.load(f)
            except (OSError, ValueError):
                self._tables[table_name] = []

    def _save_schema(self):
        """スキーマを保存"""
        try:
            with open(self._get_filepath('schema'), 'w') as f:
                json.dump(self._schemas, f)
        except OSError as e:
            print('LocalDB save error:', e)

    def _save_table(self, table_name):
        """テーブルデータを保存"""
        try:
            with open(self._get_filepath(table_name), 'w') as f:
                json.dump(self._tables.get(table_name, []), f)
        except OSError as e:
            print('LocalDB save error:', e)

    def execute(self, query):
        """
        SQLクエリを実行

        Args:
            query: SQL文字列

        Returns:
            SELECT: 結果の行のリスト（各行はdict）
            INSERT/UPDATE/DELETE: {'affected_rows': 件数}
            CREATE/DROP: {'success': True}
        """
        query = query.strip()

        # クエリタイプを判定
        query_upper = query.upper()

        if query_upper.startswith('SELECT'):
            return self._execute_select(query)
        elif query_upper.startswith('INSERT'):
            return self._execute_insert(query)
        elif query_upper.startswith('UPDATE'):
            return self._execute_update(query)
        elif query_upper.startswith('DELETE'):
            return self._execute_delete(query)
        elif query_upper.startswith('CREATE'):
            return self._execute_create(query)
        elif query_upper.startswith('DROP'):
            return self._execute_drop(query)
        else:
            raise ValueError('Unsupported query type: ' + query[:20])

    def _execute_create(self, query):
        """CREATE TABLE文を実行"""
        # CREATE TABLE [IF NOT EXISTS] table_name (col1, col2, ...)
        query_upper = query.upper()

        if_not_exists = 'IF NOT EXISTS' in query_upper

        # テーブル名とカラムを抽出
        # パターン: CREATE TABLE [IF NOT EXISTS] name (columns)
        paren_start = query.find('(')
        paren_end = query.rfind(')')

        if paren_start == -1 or paren_end == -1:
            raise ValueError('Invalid CREATE TABLE syntax')

        # テーブル名を抽出
        before_paren = query[:paren_start].strip()
        parts = before_paren.split()

        # "CREATE TABLE [IF NOT EXISTS] name" からテーブル名を取得
        if if_not_exists:
            table_name = parts[-1]
        else:
            table_name = parts[-1]

        table_name = table_name.strip('`"\'')

        # テーブルが既に存在する場合
        if table_name in self._schemas:
            if if_not_exists:
                return {'success': True}
            raise ValueError('Table already exists: ' + table_name)

        # カラム定義を抽出
        columns_str = query[paren_start + 1:paren_end]
        columns = []

        for col_def in columns_str.split(','):
            col_def = col_def.strip()
            if col_def:
                # カラム名のみを抽出（型情報は無視）
                col_name = col_def.split()[0].strip('`"\'')
                columns.append(col_name)

        # テーブルを作成
        self._schemas[table_name] = columns
        self._tables[table_name] = []
        self._save_schema()
        self._save_table(table_name)

        return {'success': True}

    def _execute_drop(self, query):
        """DROP TABLE文を実行"""
        query_upper = query.upper()
        if_exists = 'IF EXISTS' in query_upper

        # テーブル名を抽出
        parts = query.split()
        table_name = parts[-1].strip('`"\'')

        if table_name not in self._schemas:
            if if_exists:
                return {'success': True}
            raise ValueError('Table not found: ' + table_name)

        # テーブルを削除
        del self._schemas[table_name]
        del self._tables[table_name]
        self._save_schema()

        # テーブルファイルを削除
        try:
            os.remove(self._get_filepath(table_name))
        except OSError:
            pass

        return {'success': True}

    def _execute_insert(self, query):
        """INSERT文を実行"""
        # INSERT INTO table [(columns)] VALUES (values)
        query_upper = query.upper()

        # テーブル名を抽出
        into_pos = query_upper.find('INTO')
        values_pos = query_upper.find('VALUES')

        if into_pos == -1 or values_pos == -1:
            raise ValueError('Invalid INSERT syntax')

        between = query[into_pos + 4:values_pos].strip()

        # カラムリストがあるかチェック
        paren_pos = between.find('(')
        if paren_pos != -1:
            table_name = between[:paren_pos].strip().strip('`"\'')
            paren_end = between.find(')')
            columns_str = between[paren_pos + 1:paren_end]
            columns = [c.strip().strip('`"\'') for c in columns_str.split(',')]
        else:
            table_name = between.strip().strip('`"\'')
            columns = None

        if table_name not in self._schemas:
            raise ValueError('Table not found: ' + table_name)

        # VALUES部分を解析
        values_part = query[values_pos + 6:].strip()
        rows = self._parse_values(values_part)

        schema = self._schemas[table_name]
        if columns is None:
            columns = schema

        # 行を挿入
        for values in rows:
            row = {}
            for i, col in enumerate(columns):
                if i < len(values):
                    row[col] = values[i]
                else:
                    row[col] = None

            # スキーマにあるがVALUESにないカラムはNULL
            for col in schema:
                if col not in row:
                    row[col] = None

            self._tables[table_name].append(row)

        self._save_table(table_name)
        return {'affected_rows': len(rows)}

    def _parse_values(self, values_str):
        """VALUES句を解析して値のリストを返す"""
        rows = []
        current_values = []
        current_value = ''
        in_string = False
        string_char = None
        paren_depth = 0
        i = 0

        while i < len(values_str):
            char = values_str[i]

            if in_string:
                if char == string_char:
                    # エスケープされた引用符をチェック
                    if i + 1 < len(values_str) and values_str[i + 1] == string_char:
                        current_value += char
                        i += 1
                    else:
                        in_string = False
                else:
                    current_value += char
            elif char in ('"', "'"):
                in_string = True
                string_char = char
            elif char == '(':
                paren_depth += 1
                if paren_depth == 1:
                    current_values = []
                    current_value = ''
                else:
                    current_value += char
            elif char == ')':
                paren_depth -= 1
                if paren_depth == 0:
                    if current_value.strip():
                        current_values.append(self._parse_value(current_value.strip()))
                    rows.append(current_values)
                    current_value = ''
                else:
                    current_value += char
            elif char == ',' and paren_depth == 1:
                current_values.append(self._parse_value(current_value.strip()))
                current_value = ''
            elif paren_depth > 0:
                current_value += char

            i += 1

        return rows

    def _parse_value(self, value_str):
        """単一の値を解析"""
        if not value_str:
            return None

        upper = value_str.upper()
        if upper == 'NULL':
            return None
        if upper == 'TRUE':
            return True
        if upper == 'FALSE':
            return False

        # 文字列（引用符を除去）
        if (value_str.startswith('"') and value_str.endswith('"')) or \
           (value_str.startswith("'") and value_str.endswith("'")):
            return value_str[1:-1]

        # 数値
        try:
            if '.' in value_str:
                return float(value_str)
            return int(value_str)
        except ValueError:
            return value_str

    def _execute_update(self, query):
        """UPDATE文を実行"""
        # UPDATE table SET col=val, ... [WHERE ...]
        query_upper = query.upper()

        set_pos = query_upper.find(' SET ')
        where_pos = query_upper.find(' WHERE ')

        if set_pos == -1:
            raise ValueError('Invalid UPDATE syntax: missing SET')

        # テーブル名
        table_name = query[6:set_pos].strip().strip('`"\'')

        if table_name not in self._schemas:
            raise ValueError('Table not found: ' + table_name)

        # SET句
        if where_pos != -1:
            set_clause = query[set_pos + 5:where_pos]
            where_clause = query[where_pos + 7:]
        else:
            set_clause = query[set_pos + 5:]
            where_clause = None

        # SET句を解析
        updates = self._parse_set_clause(set_clause)

        # WHERE条件を解析
        condition = None
        if where_clause:
            condition = self._parse_where(where_clause.strip())

        # 更新を実行
        affected = 0
        for row in self._tables[table_name]:
            if condition is None or self._evaluate_condition(row, condition):
                for col, value in updates.items():
                    row[col] = value
                affected += 1

        self._save_table(table_name)
        return {'affected_rows': affected}

    def _parse_set_clause(self, set_clause):
        """SET句を解析"""
        updates = {}
        parts = []
        current = ''
        in_string = False
        string_char = None

        for char in set_clause:
            if in_string:
                current += char
                if char == string_char:
                    in_string = False
            elif char in ('"', "'"):
                in_string = True
                string_char = char
                current += char
            elif char == ',':
                parts.append(current.strip())
                current = ''
            else:
                current += char

        if current.strip():
            parts.append(current.strip())

        for part in parts:
            eq_pos = part.find('=')
            if eq_pos != -1:
                col = part[:eq_pos].strip().strip('`"\'')
                value = self._parse_value(part[eq_pos + 1:].strip())
                updates[col] = value

        return updates

    def _execute_delete(self, query):
        """DELETE文を実行"""
        # DELETE FROM table [WHERE ...]
        query_upper = query.upper()

        from_pos = query_upper.find('FROM')
        where_pos = query_upper.find(' WHERE ')

        if from_pos == -1:
            raise ValueError('Invalid DELETE syntax: missing FROM')

        if where_pos != -1:
            table_name = query[from_pos + 4:where_pos].strip().strip('`"\'')
            where_clause = query[where_pos + 7:]
        else:
            table_name = query[from_pos + 4:].strip().strip('`"\'')
            where_clause = None

        if table_name not in self._schemas:
            raise ValueError('Table not found: ' + table_name)

        # WHERE条件を解析
        condition = None
        if where_clause:
            condition = self._parse_where(where_clause.strip())

        # 削除を実行
        original_count = len(self._tables[table_name])

        if condition is None:
            self._tables[table_name] = []
        else:
            self._tables[table_name] = [
                row for row in self._tables[table_name]
                if not self._evaluate_condition(row, condition)
            ]

        affected = original_count - len(self._tables[table_name])
        self._save_table(table_name)
        return {'affected_rows': affected}

    def _execute_select(self, query):
        """SELECT文を実行"""
        query_upper = query.upper()

        # DISTINCTをチェック
        distinct = False
        select_pos = 6
        if query_upper[6:].strip().startswith('DISTINCT'):
            distinct = True
            select_pos = query_upper.find('DISTINCT') + 8

        # FROM句の位置を見つける
        from_pos = self._find_keyword(query_upper, 'FROM', select_pos)
        if from_pos == -1:
            raise ValueError('Invalid SELECT syntax: missing FROM')

        # 各句の位置を見つける
        where_pos = self._find_keyword(query_upper, 'WHERE', from_pos)
        group_pos = self._find_keyword(query_upper, 'GROUP BY', from_pos)
        having_pos = self._find_keyword(query_upper, 'HAVING', from_pos)
        order_pos = self._find_keyword(query_upper, 'ORDER BY', from_pos)
        limit_pos = self._find_keyword(query_upper, 'LIMIT', from_pos)

        # SELECT句（カラムリスト）
        columns_str = query[select_pos:from_pos].strip()

        # FROM句（テーブル名、JOIN含む）
        from_end = where_pos if where_pos != -1 else \
                   group_pos if group_pos != -1 else \
                   order_pos if order_pos != -1 else \
                   limit_pos if limit_pos != -1 else len(query)
        from_clause = query[from_pos + 4:from_end].strip()

        # WHERE句
        where_clause = None
        if where_pos != -1:
            where_end = group_pos if group_pos != -1 else \
                        order_pos if order_pos != -1 else \
                        limit_pos if limit_pos != -1 else len(query)
            where_clause = query[where_pos + 5:where_end].strip()

        # GROUP BY句
        group_clause = None
        if group_pos != -1:
            group_end = having_pos if having_pos != -1 else \
                        order_pos if order_pos != -1 else \
                        limit_pos if limit_pos != -1 else len(query)
            group_clause = query[group_pos + 8:group_end].strip()

        # HAVING句
        having_clause = None
        if having_pos != -1:
            having_end = order_pos if order_pos != -1 else \
                         limit_pos if limit_pos != -1 else len(query)
            having_clause = query[having_pos + 6:having_end].strip()

        # ORDER BY句
        order_clause = None
        if order_pos != -1:
            order_end = limit_pos if limit_pos != -1 else len(query)
            order_clause = query[order_pos + 8:order_end].strip()

        # LIMIT句
        limit_val = None
        offset_val = 0
        if limit_pos != -1:
            limit_clause = query[limit_pos + 5:].strip()
            limit_val, offset_val = self._parse_limit(limit_clause)

        # テーブルからデータを取得（JOINを処理）
        rows = self._get_from_data(from_clause)

        # WHERE条件を適用
        if where_clause:
            condition = self._parse_where(where_clause)
            rows = [row for row in rows if self._evaluate_condition(row, condition)]

        # GROUP BY を処理
        if group_clause:
            rows = self._apply_group_by(rows, group_clause, columns_str, having_clause)
        else:
            # 集計関数を適用（GROUP BYなし）
            if self._has_aggregate(columns_str):
                rows = self._apply_aggregates(rows, columns_str)

        # ORDER BY を適用
        if order_clause:
            rows = self._apply_order_by(rows, order_clause)

        # カラムを選択
        rows = self._select_columns(rows, columns_str)

        # DISTINCT を適用
        if distinct:
            rows = self._apply_distinct(rows)

        # LIMIT/OFFSET を適用
        if offset_val:
            rows = rows[offset_val:]
        if limit_val is not None:
            rows = rows[:limit_val]

        return rows

    def _find_keyword(self, query_upper, keyword, start=0):
        """キーワードの位置を見つける（文字列内は除外）"""
        pos = start
        while True:
            pos = query_upper.find(keyword, pos)
            if pos == -1:
                return -1
            # キーワードの前後が区切り文字かチェック
            before_ok = pos == 0 or query_upper[pos - 1] in ' \t\n\r()'
            after_ok = pos + len(keyword) >= len(query_upper) or \
                       query_upper[pos + len(keyword)] in ' \t\n\r()'
            if before_ok and after_ok:
                return pos
            pos += 1

    def _get_from_data(self, from_clause):
        """FROM句からデータを取得（JOINを処理）"""
        from_upper = from_clause.upper()

        # JOINを検出
        join_types = ['LEFT JOIN', 'RIGHT JOIN', 'INNER JOIN', 'CROSS JOIN', 'JOIN']
        join_pos = -1
        join_type = None

        for jt in join_types:
            pos = from_upper.find(jt)
            if pos != -1 and (join_pos == -1 or pos < join_pos):
                join_pos = pos
                join_type = jt

        if join_pos == -1:
            # 単一テーブル
            table_name = from_clause.strip().split()[0].strip('`"\'')
            if table_name not in self._tables:
                raise ValueError('Table not found: ' + table_name)
            return list(self._tables[table_name])

        # JOIN処理
        left_table = from_clause[:join_pos].strip().split()[0].strip('`"\'')

        remaining = from_clause[join_pos + len(join_type):].strip()

        # ON句を見つける
        on_pos = remaining.upper().find(' ON ')
        if on_pos != -1:
            right_table = remaining[:on_pos].strip().split()[0].strip('`"\'')
            on_clause = remaining[on_pos + 4:].strip()
        else:
            right_table = remaining.strip().split()[0].strip('`"\'')
            on_clause = None

        if left_table not in self._tables:
            raise ValueError('Table not found: ' + left_table)
        if right_table not in self._tables:
            raise ValueError('Table not found: ' + right_table)

        return self._join_tables(
            self._tables[left_table],
            self._tables[right_table],
            join_type,
            on_clause,
            left_table,
            right_table
        )

    def _join_tables(self, left_rows, right_rows, join_type, on_clause, left_name, right_name):
        """2つのテーブルをJOIN"""
        result = []
        join_type = join_type.upper()

        # ON条件を解析
        on_condition = None
        if on_clause:
            on_condition = self._parse_where(on_clause)

        if 'CROSS' in join_type:
            # CROSS JOIN
            for left_row in left_rows:
                for right_row in right_rows:
                    merged = self._merge_rows(left_row, right_row, left_name, right_name)
                    result.append(merged)
        elif 'LEFT' in join_type:
            # LEFT JOIN
            for left_row in left_rows:
                matched = False
                for right_row in right_rows:
                    merged = self._merge_rows(left_row, right_row, left_name, right_name)
                    if on_condition is None or self._evaluate_condition(merged, on_condition):
                        result.append(merged)
                        matched = True
                if not matched:
                    # 右側をNULLで埋める
                    null_right = {k: None for k in right_rows[0]} if right_rows else {}
                    result.append(self._merge_rows(left_row, null_right, left_name, right_name))
        elif 'RIGHT' in join_type:
            # RIGHT JOIN
            for right_row in right_rows:
                matched = False
                for left_row in left_rows:
                    merged = self._merge_rows(left_row, right_row, left_name, right_name)
                    if on_condition is None or self._evaluate_condition(merged, on_condition):
                        result.append(merged)
                        matched = True
                if not matched:
                    # 左側をNULLで埋める
                    null_left = {k: None for k in left_rows[0]} if left_rows else {}
                    result.append(self._merge_rows(null_left, right_row, left_name, right_name))
        else:
            # INNER JOIN
            for left_row in left_rows:
                for right_row in right_rows:
                    merged = self._merge_rows(left_row, right_row, left_name, right_name)
                    if on_condition is None or self._evaluate_condition(merged, on_condition):
                        result.append(merged)

        return result

    def _merge_rows(self, left_row, right_row, left_name, right_name):
        """2つの行をマージ"""
        merged = {}
        for k, v in left_row.items():
            merged[k] = v
            merged['{}.{}'.format(left_name, k)] = v
        for k, v in right_row.items():
            if k not in merged:
                merged[k] = v
            merged['{}.{}'.format(right_name, k)] = v
        return merged

    def _parse_where(self, where_clause):
        """WHERE句を解析して条件オブジェクトを返す"""
        where_clause = where_clause.strip()

        # ANDとORで分割
        return self._parse_or(where_clause)

    def _parse_or(self, expr):
        """OR式を解析"""
        parts = self._split_logical(expr, ' OR ')
        if len(parts) == 1:
            return self._parse_and(parts[0])
        return {'$or': [self._parse_and(p) for p in parts]}

    def _parse_and(self, expr):
        """AND式を解析"""
        parts = self._split_logical_and(expr)
        if len(parts) == 1:
            return self._parse_condition(parts[0])
        return {'$and': [self._parse_condition(p) for p in parts]}

    def _split_logical_and(self, expr):
        """AND演算子で分割（BETWEENを考慮）"""
        parts = []
        current = ''
        paren_depth = 0
        in_string = False
        string_char = None
        in_between = False
        i = 0
        expr_upper = expr.upper()

        while i < len(expr):
            char = expr[i]

            if in_string:
                current += char
                if char == string_char:
                    in_string = False
            elif char in ('"', "'"):
                in_string = True
                string_char = char
                current += char
            elif char == '(':
                paren_depth += 1
                current += char
            elif char == ')':
                paren_depth -= 1
                current += char
            elif paren_depth == 0:
                # BETWEENの開始をチェック
                if expr_upper[i:i + 8] == ' BETWEEN':
                    in_between = True
                    current += char
                # BETWEEN内のANDをスキップ
                elif in_between and expr_upper[i:i + 5] == ' AND ':
                    in_between = False
                    current += expr[i:i + 5]
                    i += 4
                # 通常のAND
                elif expr_upper[i:i + 5] == ' AND ':
                    parts.append(current.strip())
                    current = ''
                    i += 4
                else:
                    current += char
            else:
                current += char

            i += 1

        if current.strip():
            parts.append(current.strip())

        return parts

    def _split_logical(self, expr, operator):
        """論理演算子で分割（括弧と文字列を考慮）"""
        parts = []
        current = ''
        paren_depth = 0
        in_string = False
        string_char = None
        i = 0
        op_upper = operator.upper()
        expr_upper = expr.upper()

        while i < len(expr):
            char = expr[i]

            if in_string:
                current += char
                if char == string_char:
                    in_string = False
            elif char in ('"', "'"):
                in_string = True
                string_char = char
                current += char
            elif char == '(':
                paren_depth += 1
                current += char
            elif char == ')':
                paren_depth -= 1
                current += char
            elif paren_depth == 0 and expr_upper[i:i + len(operator)] == op_upper:
                parts.append(current.strip())
                current = ''
                i += len(operator) - 1
            else:
                current += char

            i += 1

        if current.strip():
            parts.append(current.strip())

        return parts

    def _parse_condition(self, condition):
        """単一の条件を解析"""
        condition = condition.strip()

        # 括弧で囲まれている場合
        if condition.startswith('(') and condition.endswith(')'):
            return self._parse_where(condition[1:-1])

        # NOT
        if condition.upper().startswith('NOT '):
            return {'$not': self._parse_condition(condition[4:])}

        condition_upper = condition.upper()

        # IS NULL / IS NOT NULL
        if ' IS NOT NULL' in condition_upper:
            pos = condition_upper.find(' IS NOT NULL')
            field = condition[:pos].strip().strip('`"\'')
            return {field: {'$exists': True}}
        if ' IS NULL' in condition_upper:
            pos = condition_upper.find(' IS NULL')
            field = condition[:pos].strip().strip('`"\'')
            return {field: {'$exists': False}}

        # BETWEEN
        if ' BETWEEN ' in condition_upper and ' AND ' in condition_upper:
            between_pos = condition_upper.find(' BETWEEN ')
            and_pos = condition_upper.find(' AND ', between_pos)
            field = condition[:between_pos].strip().strip('`"\'')
            low = self._parse_value(condition[between_pos + 9:and_pos].strip())
            high = self._parse_value(condition[and_pos + 5:].strip())
            return {'$and': [{field: {'$gte': low}}, {field: {'$lte': high}}]}

        # IN
        if ' IN ' in condition_upper:
            in_pos = condition_upper.find(' IN ')
            field = condition[:in_pos].strip().strip('`"\'')
            values_part = condition[in_pos + 4:].strip()
            if values_part.startswith('(') and values_part.endswith(')'):
                values_str = values_part[1:-1]
                values = [self._parse_value(v.strip()) for v in values_str.split(',')]
                return {field: {'$in': values}}

        # NOT IN
        if ' NOT IN ' in condition_upper:
            in_pos = condition_upper.find(' NOT IN ')
            field = condition[:in_pos].strip().strip('`"\'')
            values_part = condition[in_pos + 8:].strip()
            if values_part.startswith('(') and values_part.endswith(')'):
                values_str = values_part[1:-1]
                values = [self._parse_value(v.strip()) for v in values_str.split(',')]
                return {field: {'$nin': values}}

        # LIKE
        if ' LIKE ' in condition_upper:
            like_pos = condition_upper.find(' LIKE ')
            field = condition[:like_pos].strip().strip('`"\'')
            pattern = condition[like_pos + 6:].strip()
            pattern = self._parse_value(pattern)
            return {field: {'$like': pattern}}

        # 比較演算子
        operators = [
            ('>=', '$gte'),
            ('<=', '$lte'),
            ('<>', '$ne'),
            ('!=', '$ne'),
            ('=', '$eq'),
            ('>', '$gt'),
            ('<', '$lt'),
        ]

        for op, op_name in operators:
            pos = condition.find(op)
            if pos != -1:
                field = condition[:pos].strip().strip('`"\'')
                right_str = condition[pos + len(op):].strip()

                # 右辺がフィールド参照かどうかをチェック
                if self._is_field_reference(right_str):
                    # フィールド対フィールドの比較
                    right_field = right_str.strip('`"\'')
                    return {field: {'$field': right_field, '$op': op_name}}
                else:
                    value = self._parse_value(right_str)
                    if op_name == '$eq':
                        return {field: value}
                    return {field: {op_name: value}}

        raise ValueError('Cannot parse condition: ' + condition)

    def _is_field_reference(self, value_str):
        """値がフィールド参照かどうかをチェック"""
        value_str = value_str.strip()

        # 空の場合
        if not value_str:
            return False

        # 引用符で囲まれている場合は値
        if (value_str.startswith('"') and value_str.endswith('"')) or \
           (value_str.startswith("'") and value_str.endswith("'")):
            return False

        # 括弧で始まる場合は値（サブクエリなど）
        if value_str.startswith('('):
            return False

        upper = value_str.upper()

        # NULL, TRUE, FALSE は値
        if upper in ('NULL', 'TRUE', 'FALSE'):
            return False

        # 数値の場合は値
        try:
            float(value_str)
            return False
        except ValueError:
            pass

        # テーブル.カラム形式またはカラム名（英字で始まる識別子）
        # 識別子は英字またはアンダースコアで始まり、英数字またはアンダースコア、ドットを含む
        letters = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
        digits = '0123456789'
        valid_first = letters + '_'
        valid_chars = letters + digits + '_.'

        if value_str[0] in valid_first:
            for c in value_str:
                if c not in valid_chars:
                    return False
            return True

        return False

    def _evaluate_condition(self, row, condition):
        """条件を評価"""
        if not condition:
            return True

        for key, value in condition.items():
            if key == '$and':
                if not all(self._evaluate_condition(row, c) for c in value):
                    return False
            elif key == '$or':
                if not any(self._evaluate_condition(row, c) for c in value):
                    return False
            elif key == '$not':
                if self._evaluate_condition(row, value):
                    return False
            else:
                # フィールド名
                row_value = self._get_field_value(row, key)

                if isinstance(value, dict):
                    # フィールド対フィールドの比較をチェック
                    if '$field' in value:
                        right_field = value['$field']
                        right_value = self._get_field_value(row, right_field)
                        op_name = value.get('$op', '$eq')

                        if op_name == '$eq':
                            if row_value != right_value:
                                return False
                        elif op_name == '$ne':
                            if row_value == right_value:
                                return False
                        elif op_name == '$gt':
                            if row_value is None or right_value is None or row_value <= right_value:
                                return False
                        elif op_name == '$gte':
                            if row_value is None or right_value is None or row_value < right_value:
                                return False
                        elif op_name == '$lt':
                            if row_value is None or right_value is None or row_value >= right_value:
                                return False
                        elif op_name == '$lte':
                            if row_value is None or right_value is None or row_value > right_value:
                                return False
                    else:
                        for op, op_value in value.items():
                            if op == '$eq':
                                if row_value != op_value:
                                    return False
                            elif op == '$ne':
                                if row_value == op_value:
                                    return False
                            elif op == '$gt':
                                if row_value is None or row_value <= op_value:
                                    return False
                            elif op == '$gte':
                                if row_value is None or row_value < op_value:
                                    return False
                            elif op == '$lt':
                                if row_value is None or row_value >= op_value:
                                    return False
                            elif op == '$lte':
                                if row_value is None or row_value > op_value:
                                    return False
                            elif op == '$in':
                                if row_value not in op_value:
                                    return False
                            elif op == '$nin':
                                if row_value in op_value:
                                    return False
                            elif op == '$exists':
                                exists = row_value is not None
                                if exists != op_value:
                                    return False
                            elif op == '$like':
                                if not self._match_like(row_value, op_value):
                                    return False
                else:
                    if row_value != value:
                        return False

        return True

    def _get_field_value(self, row, field):
        """行からフィールド値を取得"""
        # 直接のキー
        if field in row:
            return row[field]

        # テーブル.カラム形式
        if '.' in field:
            return row.get(field)

        return None

    def _match_like(self, value, pattern):
        """LIKE パターンマッチング"""
        if value is None:
            return False
        if not isinstance(value, str):
            value = str(value)

        # SQL LIKE パターンを正規表現に変換
        regex_pattern = ''
        for char in pattern:
            if char == '%':
                regex_pattern += '.*'
            elif char == '_':
                regex_pattern += '.'
            else:
                # 特殊文字をエスケープ
                if char in '.^$*+?{}[]\\|()':
                    regex_pattern += '\\'
                regex_pattern += char

        try:
            return bool(re.match('^' + regex_pattern + '$', value, re.IGNORECASE))
        except:
            # MicroPythonのureはフラグをサポートしない場合がある
            return bool(re.match('^' + regex_pattern + '$', value.lower()))

    def _has_aggregate(self, columns_str):
        """集計関数があるかチェック"""
        upper = columns_str.upper()
        return any(func in upper for func in ['COUNT(', 'SUM(', 'AVG(', 'MAX(', 'MIN('])

    def _apply_aggregates(self, rows, columns_str):
        """集計関数を適用（GROUP BYなし）"""
        result = {}
        columns = self._parse_select_columns(columns_str)

        for col_expr, alias in columns:
            upper = col_expr.upper()
            if 'COUNT(*)' in upper:
                result[alias or 'COUNT(*)'] = len(rows)
            elif 'COUNT(' in upper:
                field = self._extract_func_arg(col_expr, 'COUNT')
                count = sum(1 for row in rows if self._get_field_value(row, field) is not None)
                result[alias or col_expr] = count
            elif 'SUM(' in upper:
                field = self._extract_func_arg(col_expr, 'SUM')
                total = sum(self._get_field_value(row, field) or 0 for row in rows)
                result[alias or col_expr] = total
            elif 'AVG(' in upper:
                field = self._extract_func_arg(col_expr, 'AVG')
                values = [self._get_field_value(row, field) for row in rows if self._get_field_value(row, field) is not None]
                result[alias or col_expr] = sum(values) / len(values) if values else None
            elif 'MAX(' in upper:
                field = self._extract_func_arg(col_expr, 'MAX')
                values = [self._get_field_value(row, field) for row in rows if self._get_field_value(row, field) is not None]
                result[alias or col_expr] = max(values) if values else None
            elif 'MIN(' in upper:
                field = self._extract_func_arg(col_expr, 'MIN')
                values = [self._get_field_value(row, field) for row in rows if self._get_field_value(row, field) is not None]
                result[alias or col_expr] = min(values) if values else None

        return [result]

    def _extract_func_arg(self, expr, func_name):
        """関数の引数を抽出"""
        upper = expr.upper()
        start = upper.find(func_name + '(') + len(func_name) + 1
        end = expr.find(')', start)
        return expr[start:end].strip().strip('`"\'')

    def _parse_select_columns(self, columns_str):
        """SELECT句のカラムを解析"""
        if columns_str.strip() == '*':
            return [('*', None)]

        columns = []
        current = ''
        paren_depth = 0
        in_string = False
        string_char = None

        for char in columns_str:
            if in_string:
                current += char
                if char == string_char:
                    in_string = False
            elif char in ('"', "'"):
                in_string = True
                string_char = char
                current += char
            elif char == '(':
                paren_depth += 1
                current += char
            elif char == ')':
                paren_depth -= 1
                current += char
            elif char == ',' and paren_depth == 0:
                columns.append(self._parse_column_alias(current.strip()))
                current = ''
            else:
                current += char

        if current.strip():
            columns.append(self._parse_column_alias(current.strip()))

        return columns

    def _parse_column_alias(self, col_str):
        """カラムとエイリアスを解析"""
        upper = col_str.upper()
        as_pos = upper.find(' AS ')
        if as_pos != -1:
            expr = col_str[:as_pos].strip()
            alias = col_str[as_pos + 4:].strip().strip('`"\'')
            return (expr, alias)
        return (col_str, None)

    def _apply_group_by(self, rows, group_clause, columns_str, having_clause):
        """GROUP BY を適用"""
        group_fields = [f.strip().strip('`"\'') for f in group_clause.split(',')]

        # グループ化
        groups = {}
        for row in rows:
            key = tuple(self._get_field_value(row, f) for f in group_fields)
            if key not in groups:
                groups[key] = []
            groups[key].append(row)

        # 各グループに集計を適用
        result = []
        columns = self._parse_select_columns(columns_str)

        for key, group_rows in groups.items():
            row_result = {}

            # グループキーを追加
            for i, field in enumerate(group_fields):
                row_result[field] = key[i]

            # 集計関数を適用
            for col_expr, alias in columns:
                upper = col_expr.upper().strip()

                if col_expr.strip().strip('`"\'') in group_fields:
                    # グループキーの場合はスキップ（既に追加済み）
                    if alias:
                        row_result[alias] = row_result.get(col_expr.strip().strip('`"\''))
                elif 'COUNT(*)' in upper:
                    row_result[alias or 'COUNT(*)'] = len(group_rows)
                elif 'COUNT(' in upper:
                    field = self._extract_func_arg(col_expr, 'COUNT')
                    count = sum(1 for r in group_rows if self._get_field_value(r, field) is not None)
                    row_result[alias or col_expr] = count
                elif 'SUM(' in upper:
                    field = self._extract_func_arg(col_expr, 'SUM')
                    total = sum(self._get_field_value(r, field) or 0 for r in group_rows)
                    row_result[alias or col_expr] = total
                elif 'AVG(' in upper:
                    field = self._extract_func_arg(col_expr, 'AVG')
                    values = [self._get_field_value(r, field) for r in group_rows if self._get_field_value(r, field) is not None]
                    row_result[alias or col_expr] = sum(values) / len(values) if values else None
                elif 'MAX(' in upper:
                    field = self._extract_func_arg(col_expr, 'MAX')
                    values = [self._get_field_value(r, field) for r in group_rows if self._get_field_value(r, field) is not None]
                    row_result[alias or col_expr] = max(values) if values else None
                elif 'MIN(' in upper:
                    field = self._extract_func_arg(col_expr, 'MIN')
                    values = [self._get_field_value(r, field) for r in group_rows if self._get_field_value(r, field) is not None]
                    row_result[alias or col_expr] = min(values) if values else None

            result.append(row_result)

        # HAVING を適用
        if having_clause:
            having_condition = self._parse_where(having_clause)
            result = [row for row in result if self._evaluate_condition(row, having_condition)]

        return result

    def _apply_order_by(self, rows, order_clause):
        """ORDER BY を適用"""
        order_parts = []
        for part in order_clause.split(','):
            part = part.strip()
            upper = part.upper()
            if upper.endswith(' DESC'):
                field = part[:-5].strip().strip('`"\'')
                order_parts.append((field, -1))
            elif upper.endswith(' ASC'):
                field = part[:-4].strip().strip('`"\'')
                order_parts.append((field, 1))
            else:
                field = part.strip('`"\'')
                order_parts.append((field, 1))

        # 複数のソートキーをサポート（逆順に適用）
        for field, direction in reversed(order_parts):
            rows = sorted(rows,
                         key=lambda r: (self._get_field_value(r, field) is None,
                                       self._get_field_value(r, field) or ''),
                         reverse=(direction == -1))

        return rows

    def _select_columns(self, rows, columns_str):
        """指定されたカラムのみを選択"""
        columns = self._parse_select_columns(columns_str)

        # * の場合はすべてのカラム
        if len(columns) == 1 and columns[0][0] == '*':
            return rows

        result = []
        for row in rows:
            new_row = {}
            for col_expr, alias in columns:
                col_expr_stripped = col_expr.strip().strip('`"\'')
                key = alias or col_expr_stripped

                # 集計関数の結果
                if key in row:
                    new_row[key] = row[key]
                elif col_expr in row:
                    new_row[key] = row[col_expr]
                # 文字列関数
                elif 'UPPER(' in col_expr.upper():
                    field = self._extract_func_arg(col_expr, 'UPPER')
                    value = self._get_field_value(row, field)
                    new_row[key] = value.upper() if isinstance(value, str) else value
                elif 'LOWER(' in col_expr.upper():
                    field = self._extract_func_arg(col_expr, 'LOWER')
                    value = self._get_field_value(row, field)
                    new_row[key] = value.lower() if isinstance(value, str) else value
                elif 'LENGTH(' in col_expr.upper():
                    field = self._extract_func_arg(col_expr, 'LENGTH')
                    value = self._get_field_value(row, field)
                    new_row[key] = len(str(value)) if value is not None else None
                else:
                    # 通常のフィールド
                    new_row[key] = self._get_field_value(row, col_expr_stripped)

            result.append(new_row)

        return result

    def _apply_distinct(self, rows):
        """DISTINCT を適用"""
        seen = []
        result = []
        for row in rows:
            # 行を比較可能な形式に変換
            row_tuple = tuple(sorted(row.items()))
            if row_tuple not in seen:
                seen.append(row_tuple)
                result.append(row)
        return result

    def _parse_limit(self, limit_clause):
        """LIMIT句を解析"""
        upper = limit_clause.upper()
        offset = 0
        limit_val = None

        if 'OFFSET' in upper:
            offset_pos = upper.find('OFFSET')
            limit_val = int(limit_clause[:offset_pos].strip())
            offset = int(limit_clause[offset_pos + 6:].strip())
        elif ',' in limit_clause:
            # LIMIT offset, count 形式
            parts = limit_clause.split(',')
            offset = int(parts[0].strip())
            limit_val = int(parts[1].strip())
        else:
            limit_val = int(limit_clause.strip())

        return limit_val, offset

    def get_tables(self):
        """
        すべてのテーブル名を取得

        Returns:
            テーブル名のリスト
        """
        return list(self._schemas.keys())

    def get_schema(self, table_name):
        """
        テーブルのスキーマを取得

        Args:
            table_name: テーブル名

        Returns:
            カラム名のリスト
        """
        return self._schemas.get(table_name, [])

    def clear(self):
        """すべてのデータを削除"""
        for table_name in list(self._schemas.keys()):
            self.execute('DROP TABLE ' + table_name)
        self._tables = {}
        self._schemas = {}
        self._save_schema()

    def close(self):
        """データベースを保存して閉じる"""
        self._save_schema()
        for table_name in self._tables:
            self._save_table(table_name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
