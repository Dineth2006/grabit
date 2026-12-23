"""Render the packaged extension with sample data. No browser profile required."""
import json
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QUrl, QEventLoop, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView

from tools.release import OUT, version

SAMPLE = """
const theme = 'THEME', version = 'VERSION';
const info = {ok:true, browser:"edge", version, desktop:version, prompts:true,
  theme, threads:16, downloads:[
  {filename:"Field recordings.zip",state:"running",speed:12700000,progress:0.62},
  {filename:"Project notes.pdf",state:"finished",total_size:2516582,progress:1}]};
window.chrome = {
  runtime:{getManifest:()=>({version}),sendMessage:async()=>info},
  storage:{local:{get:async()=>({theme}),set:async()=>{}}},
  tabs:{query:async()=>[{url:"https://example.org/photos.zip"}]},
  downloads:{search:async()=>[{paused:true,state:"in_progress",url:"https://example.org/photos.zip",totalBytes:18254644}]}
};
"""


def capture(name, width, theme):
    view = QWebEngineView()
    script = QWebEngineScript()
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setSourceCode(SAMPLE.replace("THEME", theme).replace("VERSION", version))
    view.page().scripts().insert(script)
    view.resize(width, 600)
    view.show()
    loop = QEventLoop()
    view.loadFinished.connect(lambda ok: QTimer.singleShot(600, loop.quit))
    view.load(QUrl.fromLocalFile(str(Path("extension", name + ".html").resolve())))
    QTimer.singleShot(8000, loop.quit)
    loop.exec()
    result = []
    view.page().runJavaScript("JSON.stringify([document.body.offsetHeight,document.body.innerText])", lambda x: (result.extend(json.loads(x)), loop.quit()))
    loop.exec()
    height, content = result
    assert "photos.zip" in content if name == "confirm" else "Connected" in content
    print(name, height)
    image = view.grab().toImage().copy(0, 0, width, min(600, height))
    view.close()
    assert any(image.pixelColor(x, y) != image.pixelColor(0, 0)
               for x in range(5, width, 8) for y in range(5, image.height(), 8)), "Empty capture"
    return image


def screenshot(theme):
    popup = capture("popup", 378, theme)
    prompt = capture("confirm", 490, theme)
    image = QImage(1280, 800, QImage.Format.Format_RGB32)
    dark = theme == "dark"
    image.fill(QColor("#242943" if dark else "#e8ecff"))
    paint = QPainter(image)
    paint.setPen(QColor("#eff0f4" if dark else "#20232a"))
    font = QFont("Inter")
    font.setPixelSize(34)
    font.setWeight(QFont.Weight.DemiBold)
    paint.setFont(font)
    paint.drawText(0, 38, 1280, 65, Qt.AlignmentFlag.AlignCenter, "Choose where each download goes")
    for panel, center in [(popup, 350), (prompt, 880)]:
        paint.drawImage(center - panel.width() // 2, 438 - panel.height() // 2, panel)
    paint.end()
    file = OUT / f"GrabIt-{theme}.png"
    assert image.save(str(file))
    return file


def promo(width, height):
    canvas = QImage(width, height, QImage.Format.Format_RGB32)
    canvas.fill(QColor("#171b2c"))
    paint = QPainter(canvas)
    paint.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    paint.scale(height / 280, height / 280)
    paint.translate((width * 280 / height - 440) / 2, 0)
    paint.setPen(Qt.PenStyle.NoPen)
    for y, pct, color in [(48, .8, "#8391ff"), (132, 1, "#6bcfaf"), (216, .54, "#8391ff")]:
        paint.setBrush(QColor("#2b3151"))
        paint.drawRoundedRect(306, y - 20, 252, 58, 10, 10)
        paint.setBrush(QColor("#606788"))
        paint.drawRoundedRect(322, y - 4, 74, 7, 3, 3)
        paint.setBrush(QColor("#464e6f"))
        paint.drawRoundedRect(322, y + 14, 114, 5, 2, 2)
        paint.setBrush(QColor(color))
        paint.drawRoundedRect(322, y + 14, 114 * pct, 5, 2, 2)
    paint.drawImage(36, 49, QImage("extension/icon.png").scaledToWidth(54, Qt.TransformationMode.SmoothTransformation))
    font = QFont("Inter")
    font.setPixelSize(39)
    font.setWeight(QFont.Weight.DemiBold)
    paint.setFont(font)
    paint.setPen(QColor("#f5f6ff"))
    paint.drawText(102, 90, "GrabIt")
    font.setPixelSize(24)
    font.setWeight(QFont.Weight.Medium)
    paint.setFont(font)
    paint.setPen(QColor("#d8deff"))
    paint.drawText(36, 165, "Your downloads.")
    paint.drawText(36, 198, "Your call.")
    paint.end()
    file = OUT / f"GrabIt-{width}x{height}.png"
    assert canvas.save(str(file))
    return file


if __name__ == "__main__":
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont("extension/InterVariable.ttf")
    files = [screenshot(theme) for theme in ("light", "dark")]
    files.extend([promo(440, 280), promo(1400, 560)])
    files.extend([Path("docs/store-submission.md"), Path("docs/privacy.md"),
                  Path("extension/icon.png"), OUT / f"GrabIt-Extension-{version}.zip"])
    with ZipFile(OUT / f"GrabIt-Store-Kit-{version}.zip", "w", ZIP_DEFLATED) as kit:
        for file in files:
            kit.write(file, file.name)
