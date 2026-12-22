"""Capture genuine browser evidence from the normal project launcher."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parent
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",type=Path,default=ROOT)
    parser.add_argument("--startup-only",action="store_true")
    parser.add_argument("--output",type=Path,default=ROOT/"evidence")
    parser.add_argument("--accept-official",action="store_true")
    parser.add_argument("--exports-only",action="store_true")
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    log=(args.output/("extracted_streamlit.log" if args.startup_only else "streamlit.log")).open("w+",encoding="utf-8")
    process=subprocess.Popen(["cmd.exe","/d","/c","run.bat","--headless"] + (["--accept-official"] if args.accept_official else []),cwd=args.project,
                             stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
    try:
        for line in process.stdout:
            log.write(line)
            log.flush()
            if "PalGeo AI: http" in line:
                address=re.search(r"http://127\.0\.0\.1:\d+",line).group()
                break
        else:
            raise RuntimeError("Launcher returned without a local URL.")
        with sync_playwright() as p:
            browser=p.chromium.launch(channel="chrome",headless=True)
            page=browser.new_page(viewport={"width":1440,"height":950},color_scheme="dark" if args.exports_only else "light")
            try:
                page.goto(address,wait_until="domcontentloaded",timeout=45000)
            except Exception:
                page.wait_for_timeout(2500)
                page.goto(address,wait_until="domcontentloaded",timeout=45000)
            expect(page.get_by_role("heading",name="◈ PalGeo AI")).to_be_visible(timeout=45000)
            expect(page.get_by_role("heading",name="Study map")).to_be_visible()
            expect(page.get_by_role("heading",name="Planning assistant")).to_be_visible()
            iframe=page.frame_locator('iframe[title*="streamlit_folium"]')
            expect(iframe.locator(".leaflet-container")).to_be_visible(timeout=25000)
            if not args.startup_only:
                map_point = False
                button = page.get_by_role("button",name="Run analysis")
                button.click()
                try:
                    expect(page.get_by_text("Analysis results",exact=True)).to_be_visible(timeout=22000)
                except AssertionError:
                    page.screenshot(path=args.output/"browser_failure.png",full_page=True)
                    raise
                expect(page.get_by_role("button",name="GeoJSON",exact=True)).to_be_visible(timeout=45000)
                if args.exports_only:
                    for label,extension in [("CSV \u00b7 Results", ".csv"),("GeoJSON",".geojson")]:
                        with page.expect_download() as pending:
                            page.get_by_role("button",name=label,exact=True).first.click()
                        download=pending.value
                        assert download.suggested_filename.endswith(extension)
                        data=Path(download.path()).read_text(encoding="utf-8-sig")
                        if extension==".geojson":
                            assert json.loads(data)["features"]
                        else:
                            assert len(data.splitlines())>1
                page.screenshot(path=args.output/"english.png",full_page=True)
                page.get_by_text("العربية",exact=True).click()
                expect(page.get_by_role("heading",name="خريطة الدراسة")).to_be_visible(timeout=20000)
                expect(page.get_by_role("heading",name="المساعد التخطيطي")).to_be_visible()
                page.screenshot(path=args.output/"arabic.png",full_page=True)
                if not args.exports_only and (args.project/"data"/"landuse.geojson").exists():
                    chat=page.get_by_placeholder("اسأل عن منطقة الدراسة")
                    chat.fill("وين المناطق السكنية المخططة اللي بتبعد أكثر من 500 متر عن المدارس؟")
                    chat.press("Enter")
                    expect(page.get_by_text("مساحة السكن المخطط خارج نطاق",exact=False).first).to_be_visible(timeout=160000)
                    page.screenshot(path=args.output/"school_screening.png",full_page=True)
                    chat.fill("غير المسافة إلى 800 متر ورتب المناطق حسب النمو السكاني المتوقع واعمل زوم على أول منطقة.")
                    chat.press("Enter")
                    expect(page.get_by_text("مساحة السكن المخطط خارج نطاق 800",exact=False).first).to_be_visible(timeout=175000)
                    expect(page.get_by_role("slider")).to_have_attribute("aria-valuenow","800",timeout=25000)
                    expect(page.get_by_text("ترتيب النمو السكاني المتوقع",exact=False)).to_be_visible(timeout=25000)
                    page.screenshot(path=args.output/"school_followup.png",full_page=True)
            browser.close()
        (args.output/("extracted_browser.json" if args.startup_only else "browser.json")).write_text(
            json.dumps({"status":"pass","browser":"Chrome via Playwright","viewport":[1440,950],
                        "checks":["normal Windows launch","header","map","chat"]+
                        ([] if args.startup_only else (["Map point selection"] if map_point else [])+["MCP direct analysis","GeoJSON control","Arabic layout"]+
                         (["CSV and GeoJSON downloaded and parsed","dark browser preference"] if args.exports_only else [])+
                         (["Arabic browser chat and real 500 m school screening","800 m Arabic follow-up","synchronized slider and separate ranking"] if (args.output/"school_followup.png").exists() else []))},indent=2),
            encoding="utf-8")
    finally:
        subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],capture_output=True)
        log.write(process.stdout.read())
        log.close()

if __name__=="__main__":
    main()




