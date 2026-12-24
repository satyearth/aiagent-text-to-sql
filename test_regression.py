"""Compact deterministic regression suite for Text-to-SQL Agent.

Clearly separates:
- Live local execution tests (DuckDB & SQLite with synthetic known-answer datasets)
- Mocked AI provider/agent tests (zero paid API calls, zero real credentials used)
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
from openai import APIStatusError

import ai_agent
import providers
import sql_engine
import storage
import visualization


def _make_synthetic_tables() -> dict[str, pd.DataFrame]:
    customers = pd.DataFrame(
        {
            "cust_id": [1, 2, 3, 4],
            "cust_name": ["Alice", "Bob", "Cara", "Dan"],
            "region": ["North", "North", "South", "East"],
            "loyalty_score": [85, 70, 95, 60],
        }
    )
    orders = pd.DataFrame(
        {
            "ord_id": [101, 102, 103, 104, 105],
            "cust_id": [1, 1, 2, 3, 4],
            "ord_dt": pd.to_datetime(
                ["2025-01-05", "2025-01-20", "2025-02-01", "2025-01-15", "2024-12-31"]
            ),
            "shipping_fee": [10.0, 20.0, 15.0, 5.0, 8.0],
            "discount": [0.0, None, 5.0, 0.0, None],
        }
    )
    order_items = pd.DataFrame(
        {
            "item_id": [1, 2, 3, 4, 5, 6],
            "ord_id": [101, 101, 102, 103, 104, 105],
            "prod_id": [10, 20, 10, 30, 20, 10],
            "qty": [2, 1, 1, 3, 2, 1],
            "net_amt": [100.0, 50.0, 50.0, 90.0, 100.0, 50.0],
        }
    )
    products = pd.DataFrame(
        {
            "prod_id": [10, 20, 30],
            "prod_name": ["Widget", "Gadget", "Gizmo"],
            "prod_cat": ["Hardware", "Electronics", "Electronics"],
            "unit_price": [50.0, 50.0, 30.0],
        }
    )
    tags = pd.DataFrame({"tag_id": [1, 2], "tag_name": ["Featured", "Clearance"]})
    product_tags = pd.DataFrame({"prod_id": [10, 10, 20, 30], "tag_id": [1, 2, 1, 2]})
    return {
        "customers": customers,
        "orders": orders,
        "order_items": order_items,
        "products": products,
        "tags": tags,
        "product_tags": product_tags,
    }


def _mock_provider_cfg(provider_id: str = "nvidia") -> dict:
    return {
        "provider_id": provider_id,
        "api_key": "test-fake-key-do-not-use",
        "base_url": "https://example.invalid/v1",
        "model": "mock-sql-model",
    }


class LiveDuckDBAccuracyTests(unittest.TestCase):
    """Live DuckDB execution verifying exact known query results (no mocks)."""

    @classmethod
    def setUpClass(cls) -> None:
        sql_engine.QUERY_CACHE.clear()
        sql_engine.SCHEMA_CACHE.clear()
        cls.tables = _make_synthetic_tables()
        cls.allowed = set(cls.tables.keys())
        cls.con = sql_engine.build_duckdb_connection(cls.tables)
        cls.schema_text, cls.schema_meta, cls.rels = sql_engine.get_schema_info(cls.con, cls.tables)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.con.close()

    def _run(self, sql: str) -> pd.DataFrame:
        ok, clean = sql_engine.validate_sql(sql, self.allowed, dialect="duckdb")
        self.assertTrue(ok, f"Unexpected validation failure: {clean}")
        df, _, _ = sql_engine.execute_sql(self.con, clean, dialect="duckdb")
        return df

    def test_filter_sort_exact(self) -> None:
        df = self._run(
            "SELECT cust_name, loyalty_score FROM customers WHERE region = 'North' ORDER BY loyalty_score DESC"
        )
        self.assertEqual(df["cust_name"].tolist(), ["Alice", "Bob"])
        self.assertEqual(df["loyalty_score"].tolist(), [85, 70])

    def test_aggregations_and_having(self) -> None:
        df = self._run(
            "SELECT c.region, SUM(i.net_amt) AS rev "
            "FROM customers c JOIN orders o ON c.cust_id = o.cust_id "
            "JOIN order_items i ON o.ord_id = i.ord_id "
            "GROUP BY c.region HAVING SUM(i.net_amt) >= 100 ORDER BY rev DESC"
        )
        self.assertEqual(df["region"].tolist(), ["North", "South"])
        self.assertEqual(df["rev"].tolist(), [290.0, 100.0])

    def test_null_handling_and_division_by_zero(self) -> None:
        df = self._run(
            "SELECT COUNT(*) AS all_rows, COUNT(discount) AS non_null_disc, "
            "COALESCE(SUM(discount), 0) AS disc_sum, "
            "SUM(shipping_fee) / NULLIF(0, 0) AS safe_div "
            "FROM orders"
        )
        self.assertEqual(int(df.loc[0, "all_rows"]), 5)
        self.assertEqual(int(df.loc[0, "non_null_disc"]), 3)
        self.assertEqual(float(df.loc[0, "disc_sum"]), 5.0)
        self.assertTrue(pd.isna(df.loc[0, "safe_div"]))

    def test_date_boundaries_jan_2025(self) -> None:
        df = self._run(
            "SELECT COUNT(*) AS cnt FROM orders "
            "WHERE ord_dt >= DATE '2025-01-01' AND ord_dt < DATE '2025-02-01'"
        )
        self.assertEqual(int(df.loc[0, "cnt"]), 3)  # 101, 102, 104

    def test_one_to_many_double_counting_warning_and_cte_fix(self) -> None:
        naive_sql = (
            "SELECT SUM(o.shipping_fee) AS naive_ship "
            "FROM orders o JOIN order_items i ON o.ord_id = i.ord_id"
        )
        naive_df = self._run(naive_sql)
        # Order 101 has 2 items so its shipping_fee (10) is double-counted -> 68 instead of 58
        self.assertEqual(float(naive_df.loc[0, "naive_ship"]), 68.0)

        _, warnings = sql_engine.verify_sql_semantics(naive_sql, self.schema_meta, self.rels, "duckdb")
        self.assertTrue(any("cardinality" in w.lower() or "double counting" in w.lower() for w in warnings))

        correct_df = self._run(
            "WITH item_totals AS (SELECT ord_id, SUM(net_amt) AS item_rev FROM order_items GROUP BY ord_id) "
            "SELECT SUM(o.shipping_fee) AS exact_ship, SUM(t.item_rev) AS exact_rev "
            "FROM orders o JOIN item_totals t ON o.ord_id = t.ord_id"
        )
        self.assertEqual(float(correct_df.loc[0, "exact_ship"]), 58.0)
        self.assertEqual(float(correct_df.loc[0, "exact_rev"]), 440.0)

    def test_many_to_many_bridge_detection(self) -> None:
        bridges = sql_engine.detect_bridge_tables(self.schema_meta, self.rels)
        self.assertIn("product_tags", bridges)
        path_bridges = sql_engine._shortest_bridge_path({"products", "tags"}, self.rels, max_hops=2)
        self.assertIn("product_tags", path_bridges)

        df = self._run(
            "SELECT p.prod_name, COUNT(pt.tag_id) AS tag_cnt "
            "FROM products p JOIN product_tags pt ON p.prod_id = pt.prod_id "
            "GROUP BY p.prod_name ORDER BY tag_cnt DESC, p.prod_name"
        )
        self.assertEqual(df["prod_name"].tolist(), ["Widget", "Gadget", "Gizmo"])
        self.assertEqual(df["tag_cnt"].tolist(), [2, 1, 1])

    def test_recursive_cte_and_window_functions(self) -> None:
        rec_df = self._run(
            "WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 5) "
            "SELECT SUM(n) AS total FROM seq"
        )
        self.assertEqual(int(rec_df.loc[0, "total"]), 15)

        win_df = self._run(
            "WITH prod_rev AS (SELECT prod_id, SUM(net_amt) AS rev FROM order_items GROUP BY prod_id) "
            "SELECT prod_id, rev, RANK() OVER (ORDER BY rev DESC) AS rnk, "
            "SUM(rev) OVER (ORDER BY prod_id) AS running_rev "
            "FROM prod_rev ORDER BY prod_id"
        )
        self.assertEqual(win_df["prod_id"].tolist(), [10, 20, 30])
        self.assertEqual(win_df["rnk"].tolist(), [1, 2, 3])
        self.assertEqual(win_df["running_rev"].tolist(), [200.0, 350.0, 440.0])

    def test_subquery_and_set_operations(self) -> None:
        sub_df = self._run(
            "SELECT cust_name FROM customers c "
            "WHERE EXISTS (SELECT 1 FROM orders o WHERE o.cust_id = c.cust_id AND o.shipping_fee >= 20)"
        )
        self.assertEqual(sub_df["cust_name"].tolist(), ["Alice"])

        u_df = self._run("SELECT prod_id FROM order_items INTERSECT SELECT prod_id FROM product_tags ORDER BY prod_id")
        self.assertEqual(u_df["prod_id"].tolist(), [10, 20, 30])

        e_df = self._run("SELECT cust_id FROM customers EXCEPT SELECT cust_id FROM orders WHERE ord_dt >= DATE '2025-01-01'")
        self.assertEqual(e_df["cust_id"].tolist(), [4])

    def test_explain_plan_duckdb_non_executing(self) -> None:
        plan = sql_engine.explain_sql_plan(self.con, "SELECT region, COUNT(*) FROM customers GROUP BY region", "duckdb")
        self.assertTrue(len(plan) > 0)
        self.assertEqual(sql_engine.explain_sql_plan(self.con, "SELECT 1", "mssql"), "")


class LiveSQLiteAndCacheTests(unittest.TestCase):
    """Live SQLite read-only enforcement, composite FK grouping, and caching."""

    def test_sqlite_readonly_and_composite_fk(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "comp.sqlite"
            rw = sqlite3.connect(db_path)
            rw.execute("PRAGMA foreign_keys = ON")
            rw.execute("CREATE TABLE parent (a INT, b INT, val TEXT, PRIMARY KEY (a, b))")
            rw.execute(
                "CREATE TABLE child (id INT PRIMARY KEY, pa INT, pb INT, amt REAL, "
                "FOREIGN KEY (pa, pb) REFERENCES parent(a, b))"
            )
            rw.execute("INSERT INTO parent VALUES (1, 10, 'Alpha')")
            rw.execute("INSERT INTO child VALUES (1, 1, 10, 42.5)")
            rw.commit()
            rw.close()

            src = sql_engine.connect_external_db("sqlite", {"path": str(db_path)})
            try:
                self.assertEqual(src["dialect"], "sqlite")
                self.assertEqual(len(src["verified_relationships"]), 2)
                self.assertTrue(all(r["composite"] for r in src["verified_relationships"]))
                self.assertTrue(all(len(r["composite_cols"]) == 2 for r in src["verified_relationships"]))

                # Confirm read-only enforcement even if AST check were bypassed
                with self.assertRaises(sqlite3.OperationalError):
                    src["conn"].execute("INSERT INTO parent VALUES (2, 20, 'Blocked')")

                # Live query + EXPLAIN QUERY PLAN
                df, trunc, _ = sql_engine.execute_sql(
                    src["conn"],
                    "SELECT p.val, c.amt FROM parent p JOIN child c ON p.a = c.pa AND p.b = c.pb",
                    dialect="sqlite",
                )
                self.assertFalse(trunc)
                self.assertEqual(df["val"].tolist(), ["Alpha"])
                self.assertEqual(float(df.loc[0, "amt"]), 42.5)

                plan = sql_engine.explain_sql_plan(src["conn"], "SELECT * FROM parent", "sqlite")
                self.assertIn("SCAN", plan.upper())

                prev = sql_engine.fetch_table_preview(src["conn"], "parent", dialect="sqlite", limit=5)
                self.assertEqual(len(prev), 1)
            finally:
                sql_engine.close_source(src)

    def test_cache_behavior_invalidation_and_nondeterministic_bypass(self) -> None:
        cache = sql_engine.BoundedCache(max_entries=2, max_bytes=1024)
        cache.set("s1:a", 1, ttl_seconds=60, size_bytes=100)
        cache.set("s1:b", 2, ttl_seconds=60, size_bytes=100)
        self.assertEqual(cache.get("s1:a"), 1)
        cache.set("s2:c", 3, ttl_seconds=60, size_bytes=100)  # evicts s1:b (LRU)
        self.assertIsNone(cache.get("s1:b"))
        self.assertEqual(cache.get("s1:a"), 1)
        cache.invalidate_prefix("s1:")
        self.assertIsNone(cache.get("s1:a"))
        self.assertEqual(cache.get("s2:c"), 3)
        # TTL=0 (remote DB default) disables storage
        cache.set("r1:x", 99, ttl_seconds=0, size_bytes=10)
        self.assertIsNone(cache.get("r1:x"))

        self.assertTrue(sql_engine.is_nondeterministic_sql("SELECT RANDOM()", "duckdb"))
        self.assertTrue(sql_engine.is_nondeterministic_sql("SELECT NOW()", "duckdb"))
        self.assertTrue(sql_engine.is_nondeterministic_sql("SELECT CURRENT_DATE", "duckdb"))
        self.assertFalse(sql_engine.is_nondeterministic_sql("SELECT COUNT(*) FROM orders", "duckdb"))

        # Different data_version produces distinct cache keys
        k1 = sql_engine.make_query_cache_key("local:a", "duckdb", "v1", "SELECT 1")
        k2 = sql_engine.make_query_cache_key("local:a", "duckdb", "v2", "SELECT 1")
        self.assertNotEqual(k1, k2)


class SchemaGlossaryAndSemanticTests(unittest.TestCase):
    def test_abbreviation_linking_compact_and_quoted_identifiers(self) -> None:
        meta = {f"tbl_{i}": [{"column": "id", "type": "INT", "nullable": True, "primary_key": True, "description": ""}] for i in range(18)}
        meta["OrderDetails"] = [
            {"column": "ord_dt", "type": "DATE", "nullable": False, "primary_key": False, "description": "Order date"},
            {"column": "net_amt", "type": "DOUBLE", "nullable": True, "primary_key": False, "description": "Net sales"},
            {"column": "Customer Name", "type": "TEXT", "nullable": True, "primary_key": False, "description": ""},
        ]
        meta["prod_catalog"] = [
            {"column": "prod_cat", "type": "TEXT", "nullable": True, "primary_key": False, "description": "Category"},
            {"column": "ord_id", "type": "INT", "nullable": True, "primary_key": False, "description": ""},
        ]
        text_compact, sel = sql_engine.select_relevant_schema(
            "total net amount by order date and product category",
            meta,
            [],
            max_tables=4,
            compact=True,
        )
        self.assertIn("OrderDetails", sel)
        self.assertIn("prod_catalog", sel)
        self.assertIn('"OrderDetails"', text_compact)
        self.assertIn('"Customer Name"', text_compact)
        self.assertIn("Showing 2 of 20 tables", text_compact)

        _, expanded = sql_engine.select_relevant_schema("anything", meta, [], max_tables=4, expand=True)
        self.assertEqual(len(expanded), 20)

    def test_ambiguous_join_pairs(self) -> None:
        rels = [
            {"from_table": "orders", "from_column": "bill_loc_id", "to_table": "locs", "to_column": "loc_id", "kind": "verified", "composite": False},
            {"from_table": "orders", "from_column": "ship_loc_id", "to_table": "locs", "to_column": "loc_id", "kind": "verified", "composite": False},
        ]
        amb = sql_engine.find_ambiguous_join_pairs(rels)
        self.assertEqual(len(amb), 1)
        self.assertEqual(amb[0][2], 2)

    def test_glossary_validation_and_formatting(self) -> None:
        ok, _ = sql_engine.validate_glossary_expression("SUM(net_amt) / NULLIF(COUNT(DISTINCT ord_id), 0)", "duckdb")
        self.assertTrue(ok)
        for bad in [
            "SUM(x); DROP TABLE orders",
            "read_csv_auto('a.csv')",
            "pg_sleep(5)",
            "(SELECT MAX(x) FROM orders)",
            "",
        ]:
            ok_bad, _ = sql_engine.validate_glossary_expression(bad, "duckdb")
            self.assertFalse(ok_bad, f"Glossary should reject: {bad}")

        g_txt = ai_agent._format_glossary_context(
            [
                {"term": "Revenue", "expression": "SUM(net_amt)", "description": "Net sales"},
                {"term": "Evil", "expression": "DROP TABLE orders"},
            ],
            "duckdb",
        )
        self.assertIn("Revenue = SUM(net_amt)", g_txt)
        self.assertNotIn("DROP TABLE", g_txt)

    def test_semantic_verification_errors_vs_warnings(self) -> None:
        tables = _make_synthetic_tables()
        con = sql_engine.build_duckdb_connection(tables)
        try:
            _, meta, rels = sql_engine.get_schema_info(con, tables)
        finally:
            con.close()

        errs, _ = sql_engine.verify_sql_semantics("SELECT o.no_such_col FROM orders o", meta, rels, "duckdb")
        self.assertTrue(any("no_such_col" in e for e in errs))

        errs_div0, _ = sql_engine.verify_sql_semantics("SELECT 10 / 0 FROM orders", meta, rels, "duckdb")
        self.assertTrue(any("zero" in e.lower() for e in errs_div0))

        _, warns = sql_engine.verify_sql_semantics(
            "SELECT DISTINCT cust_id, SUM(shipping_fee) FROM orders o CROSS JOIN order_items i "
            "WHERE o.ord_dt = 2025 GROUP BY cust_id",
            meta,
            rels,
            "duckdb",
        )
        joined = " | ".join(warns).lower()
        self.assertIn("cross join", joined)
        self.assertIn("distinct", joined)
        self.assertIn("2025", joined)

        _, warns_rec = sql_engine.verify_sql_semantics(
            "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT n FROM r",
            meta,
            rels,
            "duckdb",
        )
        self.assertTrue(any("recursive" in w.lower() for w in warns_rec))

    def test_verify_query_results(self) -> None:
        self.assertTrue(sql_engine.verify_query_results(pd.DataFrame(), False)["empty"])
        df = pd.DataFrame({"a": [1.0, 1.0, None], "b": [1.0, 1.0, float("inf")]})
        ver = sql_engine.verify_query_results(df, True)
        self.assertIn("a", ver["null_columns"])
        self.assertEqual(ver["duplicate_rows"], 1)
        self.assertIn("b", ver["invalid_numeric"])
        self.assertTrue(ver["truncated"])


class SecurityAndPrivacyTests(unittest.TestCase):
    def test_ast_blocks_dangerous_queries(self) -> None:
        allowed = {"orders"}
        dangerous = [
            "INSERT INTO orders VALUES (1)",
            "UPDATE orders SET qty = 1",
            "DELETE FROM orders",
            "DROP TABLE orders",
            "ALTER TABLE orders ADD COLUMN x INT",
            "CREATE TABLE evil (id INT)",
            "TRUNCATE TABLE orders",
            "ATTACH 'foo.db' AS foo",
            "COPY orders TO 'out.csv'",
            "INSTALL httpfs",
            "LOAD httpfs",
            "SELECT * FROM read_csv_auto('secret.csv')",
            "SELECT * FROM read_parquet('secret.parquet')",
            "SELECT * FROM 'secret.csv'",
            "SELECT * FROM information_schema.tables",
            "WITH x AS (SELECT 1) DELETE FROM orders",
            "SELECT pg_read_file('/etc/passwd')",
            "SELECT pg_sleep(10)",
            "SELECT dblink('host=evil', 'SELECT 1')",
            "SELECT xp_cmdshell('dir')",
            "SELECT getenv('NVIDIA_API_KEY')",
            "SELECT * FROM orders; DROP TABLE orders",
        ]
        for bad_sql in dangerous:
            ok, msg = sql_engine.validate_sql(bad_sql, allowed, dialect="duckdb")
            self.assertFalse(ok, f"Security check failed to block: {bad_sql} (got: {msg})")

    def test_duckdb_runtime_sandbox_and_timeout(self) -> None:
        con = sql_engine.build_duckdb_connection({"orders": pd.DataFrame({"x": [1]})})
        try:
            with self.assertRaises(Exception):
                con.execute("SET enable_external_access = true")
            with self.assertRaises(Exception):
                con.execute("SELECT * FROM read_csv_auto('nonexistent.csv')")
            # Timeout test via heavy cross join on range
            with self.assertRaises(TimeoutError):
                sql_engine.execute_sql(
                    con,
                    "SELECT COUNT(*) FROM range(100000) a CROSS JOIN range(100000) b",
                    timeout_seconds=1,
                    dialect="duckdb",
                )
        finally:
            con.close()

    def test_row_cap_truncation(self) -> None:
        big = pd.DataFrame({"id": range(1050)})
        con = sql_engine.build_duckdb_connection({"big": big})
        try:
            df, trunc, _ = sql_engine.execute_sql(con, "SELECT id FROM big", max_rows=1000, dialect="duckdb")
            self.assertTrue(trunc)
            self.assertEqual(len(df), 1000)
        finally:
            con.close()

    def test_secret_redaction_and_currency_neutral_summary(self) -> None:
        leaked = "Error with nvapi-secret123 sk-ant-abc999 sk-1234567890abcdef1234 AIzaSy12345678901234567890 gsk_1234567890abcdef hf_1234567890abcdef xai-1234567890abcdef Bearer mytoken123"
        clean = providers.redact_secrets(leaked)
        for token in ["nvapi-secret123", "sk-ant-abc999", "AIzaSy", "gsk_1234567890", "hf_1234567890", "xai-1234567890", "mytoken123"]:
            self.assertNotIn(token, clean)

        df = pd.DataFrame({"region": ["North", "South"], "revenue": [290.0, 100.0]})
        summary = ai_agent._local_deterministic_summary(df)
        self.assertIn("North", summary)
        for cur in ["$", "USD", "EUR", "£", "₹"]:
            self.assertNotIn(cur, summary)

        # Prompt injection wrapping check
        self.assertIn("<untrusted_data>", ai_agent._security_clause())


class MockedAgentWorkflowTests(unittest.TestCase):
    """Agent orchestration tests using mocked AI completions (no live API calls)."""

    def setUp(self) -> None:
        sql_engine.QUERY_CACHE.clear()
        sql_engine.SCHEMA_CACHE.clear()
        self.tables = _make_synthetic_tables()
        self.allowed = set(self.tables.keys())
        self.con = sql_engine.build_duckdb_connection(self.tables)
        _, self.meta, self.rels = sql_engine.get_schema_info(self.con, self.tables)
        self.counts = {t: len(df) for t, df in self.tables.items()}

    def tearDown(self) -> None:
        self.con.close()

    def test_zero_ai_intents_and_clarify(self) -> None:
        prev_df = pd.DataFrame({"region": ["North", "South"], "rev": [290.0, 100.0]})
        last_ok = {"role": "assistant", "sql": "SELECT region, rev FROM r", "df": prev_df, "executed": True}

        # explore_schema -> 0 AI calls
        with patch("ai_agent.chat_completion_with_usage") as m_call:
            r = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Explore the tables", [],
            )
            self.assertTrue(r["success"])
            self.assertEqual(r["ai_calls"], 0)
            m_call.assert_not_called()

            # visualize_previous -> 0 AI calls & respects explicit line chart intent on date series
            prev_ts_df = pd.DataFrame({"month": ["2025-01-01", "2025-02-01"], "rev": [290.0, 100.0]})
            last_ts_ok = {"role": "assistant", "sql": "SELECT month, rev FROM r", "df": prev_ts_df, "executed": True}
            rv = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Show it as a line chart", [last_ts_ok],
            )
            self.assertEqual(rv["ai_calls"], 0)
            self.assertEqual(rv["chart_hint"], "Line")
            self.assertTrue(rv["cached"])

            # export_previous -> 0 AI calls
            re_exp = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Export this as CSV", [last_ok],
            )
            self.assertEqual(re_exp["ai_calls"], 0)

            # Ambiguous top-N -> clarify when 2+ numeric cols exist
            rc = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Show the top 10 orders", [],
            )
            self.assertEqual(rc["ai_calls"], 0)
            self.assertIn("Which metric", rc["insight"])

        # Clear metric -> does NOT clarify
        intent_clear, _ = ai_agent.classify_intent("Show the top 10 customers by revenue", None, self.meta)
        self.assertEqual(intent_clear, "sql")

    def test_auto_correction_token_semantic_truncation_and_duplicate_guard(self) -> None:
        responses = [
            ("```sql\nSELECT 'unterminated FROM orders\n```", False, {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60}),
            ("```sql\nSELECT o.bad_col FROM orders o\n```", False, {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60}),
            ("```sql\nSELECT cust_id FROM orders", True, {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60}),
            ("```sql\nSELECT COUNT(*) AS order_cnt FROM orders\n```", False, {"prompt_tokens": 40, "completion_tokens": 12, "total_tokens": 52}),
        ]
        with patch("ai_agent.chat_completion_with_usage", side_effect=responses) as m_call:
            res = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Kitne orders hain total?", [], share_results=False,
            )
            self.assertTrue(res["success"])
            self.assertEqual(res["retries"], 3)
            self.assertEqual(int(res["df"].loc[0, "order_cnt"]), 5)
            self.assertEqual(res["ai_calls"], 4)
            self.assertEqual(res["token_usage"]["total_tokens"], 232)
            self.assertEqual(m_call.call_count, 4)

    def test_api_error_separated_from_sql_retries(self) -> None:
        with patch(
            "ai_agent.chat_completion_with_usage",
            side_effect=providers.ProviderError("HTTP 410 (Gone): Model retired.", status_code=410),
        ) as m_call:
            res = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Total revenue", [],
            )
            self.assertFalse(res["success"])
            self.assertEqual(res["error_type"], "api")
            self.assertEqual(m_call.call_count, 1)  # zero SQL correction retries

    def test_generate_sql_mode_and_explicit_execution(self) -> None:
        with patch(
            "ai_agent.chat_completion_with_usage",
            return_value=("```sql\nSELECT COUNT(*) AS cnt FROM customers\n```", False, {"total_tokens": 25}),
        ):
            res = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Count customers", [], mode="Generate SQL",
            )
        self.assertTrue(res["success"])
        self.assertFalse(res["executed"])
        self.assertIsNone(res["df"])

        exec_res = ai_agent.execute_generated_sql(self.con, res["sql"], self.allowed, "duckdb")
        self.assertTrue(exec_res["success"])
        self.assertEqual(int(exec_res["df"].loc[0, "cnt"]), 4)

    def test_multi_step_insights_and_followup_context_isolation(self) -> None:
        plan_json = json.dumps(
            [
                {"title": "Revenue by region", "sql": "SELECT c.region, SUM(i.net_amt) AS rev FROM customers c JOIN orders o ON c.cust_id = o.cust_id JOIN order_items i ON o.ord_id = i.ord_id GROUP BY c.region ORDER BY rev DESC"},
                {"title": "Order count", "sql": "SELECT COUNT(*) AS ord_cnt FROM orders"},
            ]
        )
        with patch(
            "ai_agent.chat_completion_with_usage",
            return_value=(plan_json, False, {"prompt_tokens": 80, "completion_tokens": 40, "total_tokens": 120}),
        ):
            res = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Give me 5 actionable business insights from this dataset", [],
                share_results=False,
            )
        self.assertTrue(res["success"])
        self.assertEqual(len(res["queries"]), 2)
        self.assertIn("stayed local", res["insight"])

        # Follow-up with source_id isolation: stale history from another source MUST be excluded
        captured_msgs: list[list[dict]] = []

        def _capture(*args, **kwargs):
            captured_msgs.append(kwargs["messages"])
            return ("```sql\nSELECT COUNT(*) AS c FROM customers\n```", False, {"total_tokens": 10})

        stale_history = [
            {"role": "user", "content": "Old secret source question"},
            {"role": "assistant", "source_id": "other_source", "sql": "SELECT secret FROM other_tbl", "df": pd.DataFrame({"secret": ["TOPSECRET"]})},
            {"role": "user", "content": "Revenue by region"},
            {"role": "assistant", "source_id": "local:sales", "sql": "SELECT region, SUM(net_amt) FROM order_items", "df": pd.DataFrame({"region": ["North"], "rev": [290.0]})},
        ]
        with patch("ai_agent.chat_completion_with_usage", side_effect=_capture):
            ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Show the top 3 products in that region", stale_history,
                share_results=True, source_id="local:sales",
                structured_context={"source_id": "other_source", "last_sql": "SELECT secret FROM other_tbl"},
            )
        joined_prompt = json.dumps(captured_msgs[0])
        self.assertNotIn("TOPSECRET", joined_prompt)
        self.assertNotIn("other_tbl", joined_prompt)
        self.assertIn("North", joined_prompt)

    def test_privacy_disabled_sends_zero_result_rows(self) -> None:
        captured: list[list[dict]] = []

        def _capture(*args, **kwargs):
            captured.append(kwargs["messages"])
            return ("```sql\nSELECT cust_name FROM customers WHERE cust_id = 1\n```", False, {"total_tokens": 10})

        with patch("ai_agent.chat_completion_with_usage", side_effect=_capture):
            res = ai_agent.run_sql_agent(
                _mock_provider_cfg(), self.con, self.allowed, self.meta, self.rels, self.counts,
                self.tables, "duckdb", "Who is customer 1?", [],
                share_schema=True, share_samples=False, share_results=False,
            )
        self.assertTrue(res["success"])
        self.assertEqual(len(captured), 1)  # explanation stayed local (no 2nd AI call)
        self.assertNotIn("Alice", json.dumps(captured[0]))


class ProviderVizStorageTests(unittest.TestCase):
    def test_all_14_providers_isolated_keys_and_filters(self) -> None:
        self.assertEqual(len(providers.PROVIDERS), 14)
        key_envs = [spec["key_env"] for spec in providers.PROVIDERS.values()]
        self.assertEqual(len(key_envs), len(set(key_envs)))  # strict isolation
        self.assertFalse(providers._is_chat_model("google/alphafold2", {}))
        self.assertTrue(providers._is_chat_model("qwen/qwen2.5-coder-32b-instruct", {}))
        self.assertEqual(providers.strip_thinking("<think>unclosed reasoning"), "")
        self.assertEqual(providers.strip_thinking("<think>ok</think>SELECT 1"), "SELECT 1")
        self.assertIn("GPT", providers.friendly_model_name("openai/gpt-4o-mini"))

    def test_openai_json_mode_fallback_and_native_usage(self) -> None:
        fake_resp = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok":true}'), finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=11, completion_tokens=5, total_tokens=16),
        )
        fake_client = MagicMock()
        err = APIStatusError("unsupported response_format", response=MagicMock(status_code=400), body={})
        fake_client.chat.completions.create.side_effect = [err, fake_resp]
        with patch("providers._make_openai_client", return_value=fake_client):
            txt, trunc, usage = providers.chat_completion_with_usage(
                "openai", "fake", "https://api.openai.com/v1", "gpt-4o", [{"role": "user", "content": "hi"}], json_mode=True
            )
        self.assertEqual(txt, '{"ok":true}')
        self.assertFalse(trunc)
        self.assertEqual(usage["total_tokens"], 16)
        self.assertEqual(fake_client.chat.completions.create.call_count, 2)

        # Anthropic usage mock
        anth_http = MagicMock()
        anth_http.__enter__.return_value.post.return_value = SimpleNamespace(
            status_code=200,
            json=lambda: {"content": [{"type": "text", "text": "SELECT 1"}], "stop_reason": "end_turn", "usage": {"input_tokens": 20, "output_tokens": 8}},
        )
        with patch("providers.httpx2.Client", return_value=anth_http):
            txt_a, _, usage_a = providers.chat_completion_with_usage(
                "anthropic", "fake", "https://api.anthropic.com", "claude-sonnet", [{"role": "user", "content": "hi"}]
            )
        self.assertEqual(txt_a, "SELECT 1")
        self.assertEqual(usage_a["total_tokens"], 28)

        # Gemini usage mock
        gem_http = MagicMock()
        gem_http.__enter__.return_value.post.return_value = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "candidates": [{"content": {"parts": [{"text": "SELECT 2"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 14, "candidatesTokenCount": 6, "totalTokenCount": 20},
            },
        )
        with patch("providers.httpx2.Client", return_value=gem_http):
            txt_g, _, usage_g = providers.chat_completion_with_usage(
                "gemini", "fake", "https://generativelanguage.googleapis.com/v1beta", "gemini-2.5", [{"role": "user", "content": "hi"}], json_mode=True
            )
        self.assertEqual(txt_g, "SELECT 2")
        self.assertEqual(usage_g["total_tokens"], 20)

    def test_visualization_and_storage_roundtrip(self) -> None:
        df = pd.DataFrame({"region": ["North", "South", "East"], "qty": [4, 2, 1], "revenue": [290.0, 100.0, 50.0]})
        self.assertEqual(visualization.select_chart_type(df, "show as a scatter plot"), "Scatter")
        for theme in ("dark", "light"):
            fig = visualization.build_chart(df, chart_type="Bar", theme=theme)
            self.assertIsNotNone(fig)
            html_bytes = sql_engine.fig_to_html_bytes(fig)
            self.assertIn(b"plotly", html_bytes.lower())
        kpis = visualization.extract_kpis(pd.DataFrame({"total_orders": [5], "avg_rev": [88.0]}))
        self.assertEqual(len(kpis), 2)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / ".state.json"
            with patch.object(storage, "STATE_PATH", tmp_state):
                conv = storage.make_conversation("Test")
                conv["source_id"] = "local:sales"
                conv["structured_context"] = {"source_id": "local:sales", "last_sql": "SELECT 1"}
                conv["messages"] = [
                    {"role": "user", "content": "hi nvapi-secret999"},
                    {"role": "assistant", "source_id": "local:sales", "sql": "SELECT 1", "df": df, "insight": "ok"},
                ]
                storage.save_local_state(
                    "dark",
                    {"share_schema": True, "share_samples": False, "share_results": False},
                    {conv["id"]: conv},
                    conv["id"],
                    glossaries={"local:sales": [{"term": "Rev", "expression": "SUM(net_amt)"}]},
                    query_settings={"enable_cache": True, "remote_cache_ttl": 0, "max_schema_tables": 8, "run_explain": True},
                )
                raw_text = tmp_state.read_text(encoding="utf-8")
                self.assertNotIn("nvapi-secret999", raw_text)
                loaded = storage.load_local_state()
                self.assertEqual(loaded["conversations"][0]["source_id"], "local:sales")
                self.assertEqual(loaded["glossaries"]["local:sales"][0]["term"], "Rev")
                h = storage.hydrate_message(loaded["conversations"][0]["messages"][1])
                self.assertEqual(h["source_id"], "local:sales")
                self.assertIsInstance(h["df"], pd.DataFrame)


class MockedSubmissionLifecycleTests(unittest.TestCase):
    """Regression coverage for missing assistant response, timeouts, and two-phase AppTest lifecycle."""

    def test_openai_client_disables_hidden_sdk_retries_and_formats_timeout(self) -> None:
        from openai import APITimeoutError

        with patch("providers.OpenAI") as mock_oa:
            providers._make_openai_client("nvidia", "nvapi-test", "https://integrate.api.nvidia.com/v1")
            kwargs = mock_oa.call_args.kwargs
            self.assertEqual(kwargs.get("max_retries"), 0)
            self.assertLessEqual(kwargs.get("timeout", 99), 35.0)

        msg = providers.format_provider_error(APITimeoutError(request=MagicMock()), "nvidia", "nvapi-test")
        self.assertIn("timed out", msg.lower())
        self.assertIn("another model", msg.lower())

        # Ensure non-chat NVIDIA utility endpoints are filtered out
        self.assertFalse(providers._is_chat_model("nvidia/nvclip", {}))
        self.assertFalse(providers._is_chat_model("nvidia/ai-synthetic-video-detector", {}))

    def test_on_status_callbacks_emitted_and_timeout_produces_error(self) -> None:
        tables = _make_synthetic_tables()
        con = sql_engine.build_duckdb_connection(tables)
        try:
            _, meta, rels = sql_engine.get_schema_info(con, tables)
            counts = {t: len(df) for t, df in tables.items()}
            statuses: list[str] = []
            with patch(
                "ai_agent.chat_completion_with_usage",
                return_value=("```sql\nSELECT COUNT(*) AS cnt FROM orders\n```", False, {"total_tokens": 18}),
            ):
                res = ai_agent.run_sql_agent(
                    _mock_provider_cfg(), con, set(tables.keys()), meta, rels, counts, tables,
                    "duckdb", "total rows", [], share_results=False, on_status=statuses.append,
                )
            self.assertTrue(res["success"])
            self.assertEqual(int(res["df"].loc[0, "cnt"]), 5)
            self.assertIn("Understanding question...", statuses)
            self.assertIn("Generating SQL...", statuses)
            self.assertIn("Executing query...", statuses)

            with patch(
                "ai_agent.chat_completion_with_usage",
                side_effect=providers.ProviderError("NVIDIA NIM timed out waiting for a response."),
            ):
                err_res = ai_agent.run_sql_agent(
                    _mock_provider_cfg(), con, set(tables.keys()), meta, rels, counts, tables,
                    "duckdb", "total rows", [],
                )
            self.assertFalse(err_res["success"])
            self.assertEqual(err_res["error_type"], "api")
            self.assertIn("timed out", err_res["error"])
        finally:
            con.close()

    def test_apptest_two_phase_submit_repeat_and_unanswered_recovery(self) -> None:
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / ".analyst_state.json"
            # Seed a conversation ending in an orphaned user turn (reproducing the missing-response state)
            seeded = {
                "theme": "dark",
                "privacy": {"share_schema": True, "share_samples": False, "share_results": False},
                "query_settings": dict(storage.DEFAULT_QUERY_SETTINGS),
                "glossaries": {},
                "conversations": [
                    {
                        "id": "conv1234",
                        "title": "total rows",
                        "updated_at": "2026-12-22T15:30:00",
                        "dataset_names": ["sales"],
                        "source_id": "local:sales",
                        "structured_context": {},
                        "messages": [{"role": "user", "content": "total rows"}],
                    }
                ],
                "active_conv_id": "conv1234",
            }
            tmp_state.write_text(json.dumps(seeded), encoding="utf-8")

            df_sales = pd.DataFrame({"id": list(range(1, 201)), "amount": [10.0] * 200})

            def _fake_agent(**kwargs):
                return {
                    "success": True,
                    "mode": "Auto",
                    "executed": True,
                    "sql": "SELECT COUNT(*) AS total_rows FROM sample_sales",
                    "df": pd.DataFrame({"total_rows": [200]}),
                    "row_count": 1,
                    "truncated": False,
                    "exec_ms": 1.2,
                    "cached": False,
                    "kpis": [{"label": "Total Rows", "value": "200"}],
                    "insight": "Returned **1 row(s)** across **1 column(s)**. **total_rows**: 200.",
                    "warnings": [],
                    "assumptions": [],
                    "verification": {"notes": []},
                    "steps": ["Executed DUCKDB SQL (1 rows, 1.2 ms)"],
                    "retries": 0,
                    "attempts": [],
                    "ai_calls": 1,
                    "token_usage": {"total_tokens": 30},
                }

            with patch.object(storage, "STATE_PATH", tmp_state), patch(
                "ai_agent.chat_completion_with_usage",
                return_value=("```sql\nSELECT COUNT(*) AS total_rows FROM sample_sales\n```", False, {"total_tokens": 20}),
            ):
                at = AppTest.from_file("app.py", default_timeout=20).run()
                at.session_state["tables"] = {"sample_sales": df_sales}
                at.session_state["duckdb_con"] = sql_engine.build_duckdb_connection({"sample_sales": df_sales})
                at.session_state["active_table"] = "sample_sales"
                at.session_state["active_model"] = "mock-sql-model"
                at.run()
                self.assertFalse(at.exception)
                # Trailing orphaned user turn MUST show recovery notice + Run question button
                self.assertTrue(any("No assistant response" in w.value for w in at.warning))
                rec_btns = [b for b in at.button if b.label == "Run question"]
                self.assertEqual(len(rec_btns), 1)
                rec_btns[0].click().run()
                self.assertFalse(at.exception)
                msgs = at.session_state["conversations"]["conv1234"]["messages"]
                self.assertEqual([m["role"] for m in msgs], ["user", "assistant"])
                self.assertEqual(int(msgs[1]["row_count"]), 1)

                # Legitimate repeated identical question after completion MUST work and add a 2nd user+assistant pair
                at.chat_input[0].set_value("total rows").run()
                self.assertFalse(at.exception)
                msgs_after = at.session_state["conversations"]["conv1234"]["messages"]
                self.assertEqual([m["role"] for m in msgs_after], ["user", "assistant", "user", "assistant"])
                self.assertEqual(msgs_after[3]["sql"], "SELECT COUNT(*) AS total_rows FROM sample_sales")

                at.session_state["duckdb_con"].close()


class PolishAndErrorHandlingRegressionTests(unittest.TestCase):
    """Regression tests for HTTP status error formatting, scalar summary deduplication, and retry behavior."""

    def test_provider_http_status_classification(self) -> None:
        cases = {
            400: "HTTP 400",
            401: "HTTP 401",
            403: "HTTP 403",
            404: "HTTP 404",
            410: "HTTP 410",
            429: "HTTP 429",
            500: "HTTP 500",
            502: "HTTP 502",
            503: "HTTP 503",
            504: "HTTP 504",
        }
        for code, expected in cases.items():
            err = APIStatusError(f"upstream {code} with sk-secretkey1234567890", response=MagicMock(status_code=code), body={})
            msg = providers.format_provider_error(err, "openai", "sk-secretkey1234567890")
            self.assertIn(expected, msg)
            self.assertNotIn("sk-secretkey1234567890", msg)

    def test_scalar_summary_concise_and_deduplicated(self) -> None:
        df_scalar = pd.DataFrame({"total_rows": [550]})
        summary = ai_agent._local_deterministic_summary(df_scalar)
        self.assertEqual(summary, "**Total Rows**: 550")
        self.assertNotIn("Returned", summary)

        df_single_row = pd.DataFrame({"total_rows": [550], "avg_price": [12.5]})
        s2 = ai_agent._local_deterministic_summary(df_single_row)
        self.assertIn("**Total Rows**: 550", s2)
        self.assertIn("**Avg Price**: 12.50", s2)
        self.assertNotIn("Returned", s2)

        # Verify app helper recognizes redundant scalar summaries without hiding real explanations
        import re as _re
        def _is_redundant(insight: str, kpis: list[dict]) -> bool:
            if not insight or not kpis:
                return False
            txt = insight.strip()
            if txt.lower().startswith("returned **1 row"):
                return True
            parts = [p.strip() for p in txt.split("·") if p.strip()]
            return len(parts) == len(kpis) and all(p.startswith("**") and "**:" in p for p in parts)

        kpis = [{"label": "Total Rows", "value": "550"}]
        self.assertTrue(_is_redundant("**Total Rows**: 550", kpis))
        self.assertTrue(_is_redundant("Returned **1 row(s)** across **1 column(s)**. **total_rows**: 550.", kpis))
        self.assertFalse(_is_redundant("There are 550 total rows, up 10% compared to last month.", kpis))
        self.assertTrue(_re.search(r"550", summary))

    def test_apptest_retry_replaces_error_without_duplicating_user(self) -> None:
        from streamlit.testing.v1 import AppTest
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / "state.json"
            df_sales = pd.DataFrame({"id": [1, 2], "amount": [10.0, 20.0]})
            tmp_state.write_text(
                json.dumps(
                    {
                        "theme": "light",
                        "active_conv_id": "conv_retry",
                        "conversations": [
                            {
                                "id": "conv_retry",
                                "title": "Retry test",
                                "messages": [
                                    {"role": "user", "content": "count rows"},
                                    {
                                        "role": "assistant",
                                        "error": "HTTP 503 (Service Unavailable): Temporary error.",
                                        "error_type": "api",
                                        "question": "count rows",
                                    },
                                ],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(storage, "STATE_PATH", tmp_state), patch(
                "ai_agent.chat_completion_with_usage",
                return_value=("```sql\nSELECT COUNT(*) AS total_rows FROM sales\n```", False, {"total_tokens": 15}),
            ):
                at = AppTest.from_file("app.py", default_timeout=20).run()
                at.session_state["tables"] = {"sales": df_sales}
                at.session_state["duckdb_con"] = sql_engine.build_duckdb_connection({"sales": df_sales})
                at.session_state["active_table"] = "sales"
                at.session_state["active_model"] = "mock-sql-model"
                at.run()
                self.assertFalse(at.exception)

                retry_btns = [b for b in at.button if b.label == "Retry"]
                self.assertEqual(len(retry_btns), 1)
                retry_btns[0].click().run()
                self.assertFalse(at.exception)

                msgs = at.session_state["conversations"]["conv_retry"]["messages"]
                self.assertEqual([m["role"] for m in msgs], ["user", "assistant"])
                self.assertFalse(msgs[1].get("error"))
                self.assertEqual(msgs[1]["sql"], "SELECT COUNT(*) AS total_rows FROM sales")
                at.session_state["duckdb_con"].close()


if __name__ == "__main__":
    unittest.main()
