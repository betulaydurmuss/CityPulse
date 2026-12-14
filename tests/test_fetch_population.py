from pipeline.fetch_population import parse_table

FRAGMENT = """
<table><thead><tr role="row"><th>Yıl</th><th>Düzey</th><th>Toplam Nüfus</th>
<th>Erkek Nüfus</th><th>Kadın Nüfus</th></tr></thead>
<tbody>
  <tr>
    <td>2025</td>
    <td>ESK&#x130;&#x15E;EH&#x130;R</td>
    <td>927.956</td>
    <td>461.180</td>
    <td>466.776</td>
  </tr>
  <tr>
    <td>2024</td>
    <td>ESK&#x130;&#x15E;EH&#x130;R</td>
    <td>921.630</td>
    <td>457.512</td>
    <td>464.118</td>
  </tr>
</tbody></table>
"""


def test_parses_years_and_thousand_separators() -> None:
    rows = parse_table(FRAGMENT)
    assert [row["year"] for row in rows] == [2025, 2024]
    assert rows[0]["population"] == 927_956
    assert rows[0]["name"] == "ESKİŞEHİR"


def test_skips_header_rows() -> None:
    assert all(isinstance(row["year"], int) for row in parse_table(FRAGMENT))
