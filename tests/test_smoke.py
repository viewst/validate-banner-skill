"""End-to-end smoke tests proving the published skill runs on stdlib alone."""
import json

from bannerlib.cli import run_cli
from bannerlib.inputs import bundle_from_zip_bytes
from bannerlib.rules import get_network
from bannerlib.validators import validate


def test_list_networks():
    code, out = run_cli(["--list-networks"])
    assert code == 0
    assert "amazon_2dsp" in out
    assert "google_ads" in out


def test_amazon_auto_detect(zip_sample):
    code, out = run_cli([zip_sample("amazon_external_font")])
    assert code == 1
    assert "amazon_2dsp" in out
    assert "fonts.googleapis.com" in out


def test_google_falls_back_to_matrix(zip_sample):
    code, out = run_cli([zip_sample("google_300x250")])
    assert code == 0
    assert "Fits (no errors):" in out


def test_json_payload(zip_sample):
    _, out = run_cli([zip_sample("amazon_external_font"), "--json"])
    payload = json.loads(out)
    assert payload["detected"] == "amazon_2dsp"
    assert payload["reports"][0]["verdict"] == "error"


def test_fix_strips_urls(zip_sample, tmp_path):
    out_path = str(tmp_path / "fixed.zip")
    _, out = run_cli(["--fix", "--network", "amazon_2dsp", zip_sample("amazon_external_font"), "-o", out_path])
    assert "Stripped" in out
    with open(out_path, "rb") as fh:
        data = fh.read()
    fixed = bundle_from_zip_bytes(data, len(data))
    ext = next(c for c in validate(fixed, get_network("amazon_2dsp")).checks if c.id == "external-urls")
    assert ext.severity != "error"


def test_google_ads_zip_assets(tmp_path):
    from zipfile import ZipFile

    path = tmp_path / "banner.zip"
    for body, asset, expected in [
        ('<img src="a.gif">', "a.gif", []),
        ('<img src="pic!.gif">', "pic!.gif", ["package-files:name"]),
        ('<img src="/a.gif">', "a.gif", ["package-files:reference"]),
        ('<img src="missing.gif">', "a.gif", ["package-files:reference"]),
        ('<img srcset="a.gif 1x, https://cdn.example.org/b.gif 2x">', "a.gif", ["external-urls"]),
    ]:
        html = ('<!doctype html><html><head><meta name="ad.size" content="width=300,height=250">'
                f'</head><body>{body}</body></html>')
        with ZipFile(path, "w") as archive:
            archive.writestr("index.html", html.ljust(200 * 1024))
            archive.writestr(asset, b"GIF89a")
        code, out = run_cli([str(path), "--network", "google_ads", "--json"])
        report = json.loads(out)["reports"][0]
        assert code == (1 if expected else 0)
        assert [c["id"] for c in report["checks"] if c["severity"] == "error"] == expected
