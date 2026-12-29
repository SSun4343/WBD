import json
import tempfile
import unittest
from pathlib import Path
from convert import LEGACY_STATS, convert, parse_players


class SnapshotTests(unittest.TestCase):
    def test_excludes_rows_with_only_name_or_league(self):
        result = parse_players(
            "Name,L,Index,Team,Title,Skin,AB\n"
            "Name only,,,,,,\n"
            "League only,J, , , , , \n"
            "Profile zero,O,0,,,,\n"
            "Team zero,,,0,,,\n"
            "Title only,,,,수상 타이틀,,\n"
            "Skin only,,,,,B1,\n"
            "Stat zero,,,,,,0\n"
        )
        self.assertEqual(
            [row["Name"] for row in result],
            ["Profile zero", "Team zero", "Title only", "Skin only", "Stat zero"],
        )
        self.assertEqual((result[0]["L"], result[0]["Index"]), ("O", "0"))

    def test_preserves_fields_strings_and_legacy_team_values(self):
        result = parse_players("Name,L,Index,Team,Title\n선수,O,42,6,사용자 메모\nOther,J,43,0,\nLegacy,,44,,\n")
        self.assertEqual([row.get("Team") for row in result], ["6", "0", None])
        self.assertEqual(result[0]["Title"], "사용자 메모")

    def test_sparse_cells_preserve_zero_strings_and_no_image(self):
        rows = parse_players(
            "Name,L,Index,Team,Title,HR,AVG,Skin,PFP,Bat Song,Pitch Song,HR Light,Pitch Light\n"
            "A,J,1,0,  Best  ,0,0.000, , ,Y, , ,\n"
            "B,,2,,,,,,Y,,Y,,L4sJh$]d!+\n"
            "C,,,,0,,,,,,,,\n"
            "D,,4,,, ,,,N,,,F#)Vg0{~zE,\n"
            "Name only,J,,,,,,,,,,,\n"
        )
        self.assertEqual(rows, [
            {"Name": "A", "L": "J", "Index": "1", "Team": "0", "Title": "  Best  ",
             "HR": "0", "AVG": "0.000", "PFP": "N", "Bat Song": "Y"},
            {"Name": "B", "Index": "2", "PFP": "Y", "Pitch Song": "Y",
             "Pitch Light": "L4sJh$]d!+"},
            {"Name": "C", "Title": "0", "PFP": "N"},
            {"Name": "D", "Index": "4", "PFP": "N", "HR Light": "F#)Vg0{~zE"},
        ])
        self.assertFalse(any(not value.strip() for row in rows for value in row.values()))
        old = parse_players("Name,Index,Team,HR\nLegacy,1,,0\n")
        self.assertEqual(old, [{"Name": "Legacy", "Index": "1", "HR": "0"}])
        with self.assertRaises(ValueError):
            parse_players("Name,Index,Team,Team\nTest,1,1,2\n")

    def test_direct_stat_reads_for_legacy_worlds(self):
        header = ["Name", "Index", "Team", *LEGACY_STATS, "PFP", "HR Light", "Pitch Light"]
        source = ",".join(header) + "\nLegacy,42," + "," * (len(header) - 3) + "\n"
        row = parse_players(source)[0]
        self.assertEqual(row["PFP"], "N")
        for key in (*LEGACY_STATS, "Rank"):
            self.assertEqual(row[key], "")
        for key in ("Team", "HR Light", "Pitch Light"):
            self.assertNotIn(key, row)

    def test_publisher_rejects_truncated_columns_before_replacing_snapshot(self):
        header = ["Name", "Index", "Team", *LEGACY_STATS, "PFP", "Bat Song", "Pitch Song"]
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "data.csv", Path(folder) / "data.json"
            target.write_text("previous", encoding="utf-8")
            for missing in (*LEGACY_STATS, "PFP", "Bat Song", "Pitch Song", None):
                fields = [key for key in header if key != missing]
                source.write_text(",".join(fields) + "\nGuest,1" + "," * (len(fields) - 2) + "\n", encoding="utf-8")
                if missing:
                    with self.assertRaises(ValueError):
                        convert(source, target, require_world=True)
                    self.assertEqual(target.read_text(encoding="utf-8"), "previous")
                else:
                    convert(source, target, require_world=True)
                    self.assertEqual(json.loads(target.read_text(encoding="utf-8"))[0]["PFP"], "N")

    def test_rejects_html_empty_and_malformed_numbers(self):
        for value in ("<html>Error</html>", "Name,Index,Team\n", "Name,Index,Team\nA,1,-1\n", "Name,Index,Team\nA,1,2.3\n", "Name,Index,Team\nA,1,2147483648\n"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_players(value)

    def test_bad_input_never_replaces_the_previous_json(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            source, target = Path(folder) / "data.csv", Path(folder) / "data.json"
            target.write_text("previous", encoding="utf-8")
            for invalid_csv in ("<html>Error</html>", "Name,L,Index,Team\nA,J,,\n"):
                with self.subTest(invalid_csv=invalid_csv):
                    source.write_text(invalid_csv, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        convert(source, target)
                    self.assertEqual(target.read_text(encoding="utf-8"), "previous")
            source.write_text("Name,Index,Team\nA,1,10\n", encoding="utf-8")
            convert(source, target)
            expected = [{"Name": "A", "Index": "1", "Team": "10"}]
            raw = target.read_text(encoding="utf-8")
            self.assertEqual(json.loads(raw), expected)
            self.assertEqual(raw, '[{"Name":"A","Index":"1","Team":"10"}]')


if __name__ == "__main__":
    unittest.main()
