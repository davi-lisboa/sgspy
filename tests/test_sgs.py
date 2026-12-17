from datetime import date, timedelta
from itertools import product
from urllib.parse import parse_qs, urlsplit
from unittest import TestCase
from unittest.mock import Mock, patch

import sgspy as sgs


class GetTests(TestCase):
    records = [
        {"CodigoSerie": 433, "Data": "2026-01-01", "DataFim": None, "Valor": "4.5"},
        {"CodigoSerie": 1, "Data": "2026-01-01", "DataFim": None, "Valor": "10"},
        {"CodigoSerie": 433, "Data": "2026-02-01", "DataFim": None, "Valor": "4.8"},
        {"CodigoSerie": 1, "Data": "2026-02-01", "DataFim": None, "Valor": "11"},
    ]

    def test_package_exports_only_get(self) -> None:
        self.assertEqual(sgs.__all__, ["get"])
        self.assertTrue(callable(sgs.get))
        self.assertFalse(hasattr(sgs, "get_v2"))

    def test_supported_series_inputs_and_options(self) -> None:
        series_options = [
            (433, [433], None),
            ([433, 1], [433, 1], None),
            ({"ipca": 433, "selic": 1}, [433, 1], {433: "ipca", 1: "selic"}),
        ]
        date_options = [
            (None, None),
            ("2026-01-01", None),
            (None, "2026-02-01"),
            ("2026-01-01", "2026-02-01"),
        ]

        for (series, codes, names), (start, end), tidy in product(
            series_options,
            date_options,
            (False, True),
        ):
            with self.subTest(
                series=series,
                start=start,
                end=end,
                tidy=tidy,
            ):
                response = Mock()
                response.json.return_value = {
                    "value": [
                        record for record in self.records
                        if record["CodigoSerie"] in codes
                    ]
                }

                with patch("sgspy.sgs.requests.Session") as session_factory:
                    session = session_factory.return_value.__enter__.return_value
                    session.get.return_value = response
                    result = sgs.get(
                        series,
                        start=start,
                        end=end,
                        tidy=tidy,
                    )

                expected_filter = f"CodigoSerie in ({','.join(map(str, codes))})"
                if start is not None:
                    expected_filter += f" and Data ge {start}"
                if end is not None:
                    expected_filter += f" and Data le {end}"
                request_url = session.get.call_args.args[0]
                self.assertEqual(
                    parse_qs(urlsplit(request_url).query)["$filter"][0],
                    expected_filter,
                )
                session_factory.assert_called_once_with()
                session.get.assert_called_once()
                session_factory.return_value.__exit__.assert_called_once()
                response.raise_for_status.assert_called_once()

                if tidy:
                    tidy_codes = sorted(codes)
                    expected_records = sorted(
                        (
                            record for record in self.records
                            if record["CodigoSerie"] in codes
                        ),
                        key=lambda record: (
                            record["CodigoSerie"],
                            record["Data"],
                        ),
                    )
                    expected_columns = ["Date"]
                    if names is not None:
                        expected_columns.append("series_name")
                    expected_columns.extend(["series_code", "value"])
                    self.assertEqual(list(result.columns), expected_columns)
                    self.assertEqual(str(result["Date"].dtype), "datetime64[ns]")
                    self.assertEqual(
                        result["Date"].dt.strftime("%Y-%m-%d").tolist(),
                        [record["Data"] for record in expected_records],
                    )
                    self.assertEqual(
                        result["series_code"].tolist(),
                        [code for code in tidy_codes for _ in range(2)],
                    )
                    self.assertEqual(
                        result["value"].tolist(),
                        [record["Valor"] for record in expected_records],
                    )
                    if names is not None:
                        self.assertEqual(
                            result["series_name"].tolist(),
                            [
                                names[code]
                                for code in tidy_codes
                                for _ in range(2)
                            ],
                        )
                else:
                    expected_columns = [
                        names[code] if names is not None else code
                        for code in codes
                    ]
                    self.assertEqual(list(result.columns), expected_columns)
                    self.assertEqual(result.index.name, "Date")
                    self.assertEqual(str(result.index.dtype), "datetime64[ns]")
                    expected_values = [
                        "4.5" if code == 433 else "10"
                        for code in codes
                    ]
                    self.assertEqual(
                        result.loc["2026-01-01"].tolist(),
                        expected_values,
                    )

    def test_get_uses_params_and_returns_datetime_index(self) -> None:
        response = Mock()
        response.json.return_value = {
            "value": [
                record for record in self.records
                if record["CodigoSerie"] == 433
            ]
        }

        with patch("sgspy.sgs.requests.Session") as session_factory:
            session = session_factory.return_value.__enter__.return_value
            session.get.return_value = response
            result = sgs.get({"ipca": 433}, start="2026-01-01")

        session_factory.assert_called_once_with()
        session.get.assert_called_once()
        session_factory.return_value.__exit__.assert_called_once()
        request_url = session.get.call_args.args[0]
        self.assertEqual(
            parse_qs(urlsplit(request_url).query)["$filter"][0],
            "CodigoSerie in (433) and Data ge 2026-01-01",
        )
        self.assertIn("%24filter=", request_url)
        self.assertIn("%20in%20", request_url)
        self.assertNotIn("+", request_url)
        self.assertEqual(list(result.columns), ["ipca"])
        self.assertEqual(result.index.name, "Date")
        self.assertEqual(str(result.index.dtype), "datetime64[ns]")

    def test_get_tidy_schema_depends_on_available_names(self) -> None:
        response = Mock()
        response.json.return_value = {"value": self.records}

        with patch("sgspy.sgs.requests.Session") as session_factory:
            session = session_factory.return_value.__enter__.return_value
            session.get.return_value = response
            named = sgs.get({"ipca": 433, "selic": 1}, tidy=True)
            unnamed = sgs.get([433, 1], tidy=True)

        self.assertEqual(
            list(named.columns),
            ["Date", "series_name", "series_code", "value"],
        )
        self.assertEqual(
            named["series_name"].tolist(),
            ["selic", "selic", "ipca", "ipca"],
        )
        self.assertEqual(
            list(unnamed.columns),
            ["Date", "series_code", "value"],
        )
        self.assertEqual(str(named["Date"].dtype), "datetime64[ns]")
        self.assertEqual(str(unnamed["Date"].dtype), "datetime64[ns]")

    def test_pagination_reuses_session(self) -> None:
        full_page = [
            {
                "CodigoSerie": 433,
                "Data": (date(2000, 1, 1) + timedelta(days=offset)).isoformat(),
                "DataFim": None,
                "Valor": str(offset),
            }
            for offset in range(500)
        ]
        final_record = {
            "CodigoSerie": 433,
            "Data": "2001-05-15",
            "DataFim": None,
            "Valor": "500",
        }

        first_response = Mock()
        first_response.json.return_value = {"value": full_page}
        final_response = Mock()
        final_response.json.return_value = {"value": [final_record]}

        with patch("sgspy.sgs.requests.Session") as session_factory:
            session = session_factory.return_value.__enter__.return_value
            session.get.side_effect = [first_response, final_response]
            result = sgs.get(433, tidy=True)

        self.assertEqual(session_factory.call_count, 1)
        self.assertEqual(session.get.call_count, 2)
        self.assertEqual(
            [call.kwargs["timeout"] for call in session.get.call_args_list],
            [30, 30],
        )
        session_factory.return_value.__exit__.assert_called_once()
        self.assertEqual(len(result), 501)


if __name__ == "__main__":
    import unittest

    unittest.main()
