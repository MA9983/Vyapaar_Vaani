import pathlib, sys, tempfile, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True
import uvicorn
from playwright.sync_api import sync_playwright
from server import create_app
from tests.test_agent import Scripted, text, use

model = Scripted(
  [text("नमस्ते! मैं Marico से वाणी बोल रही हूँ। क्या यह Anand Stores है?")],
  [use("verify_identity", is_correct_retailer=True)], [text("पिछली बार का Parachute कितना बचा है?")],
  [use("set_item", sku_id="P001", quantity=15, unit="piece"), use("set_item", sku_id="P002", quantity=10, unit="piece"),
   use("set_item", sku_id="P001", quantity=2, unit="box")], [text("Box नहीं, pieces में बताइए।")],
  [use("get_order_summary")], [text("Parachute 500 ml के 15 और 200 ml के 10। Order कर दूँ?")],
  [use("confirm_order")], [use("end_call", outcome="ordered")], [text("धन्यवाद!")])
srv = uvicorn.Server(uvicorn.Config(create_app(pathlib.Path(tempfile.mkdtemp()), client=model), port=8765, log_level="error"))
threading.Thread(target=srv.run, daemon=True).start(); time.sleep(2)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome"); pg = b.new_page(viewport={"width":1400,"height":900})
    errors=[]; pg.on("pageerror", lambda e: errors.append(str(e))); pg.on("console", lambda m: m.type=="error" and errors.append(m.text))
    pg.goto("http://127.0.0.1:8765"); pg.wait_for_function("document.querySelector('#retailer').options.length==100")
    pg.click("#mute"); pg.uncheck("#hands"); pg.click("#start")
    pg.wait_for_selector(".msg.agent")
    for i,t in enumerate(["हाँ","15 और 10, और 2 box","बस","हाँ confirm"]):
        pg.wait_for_selector("#text:not([disabled])"); pg.fill("#text",t); pg.click("#send")
        pg.wait_for_function(f"document.querySelectorAll('.msg.agent').length=={i+2}")
    pg.screenshot(path="ui_call.png", full_page=True)
    pg.click("[data-tab=ops]"); pg.wait_for_selector("#o_orders th"); pg.screenshot(path="ui_ops.png")
    print("status:", pg.inner_text("#status"), "| errors:", errors); b.close()
srv.should_exit=True
