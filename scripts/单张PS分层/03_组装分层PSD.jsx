// 第 3 步：在 Photoshop 里组装可编辑的分层 PSD，并导出 PNG。原图像素不改动（最底层，隐藏）。
// 运行：PowerShell  (New-Object -ComObject Photoshop.Application).DoJavaScriptFile('<本文件>')
// 图层（自上而下）：
//   [组] 沉积体（蒙版=蒙版_沉积体.png）
//        曲线 沉积体 提亮 / 色相饱和度 沉积体 降饱和 / 曲线 第1–4道 补光（各自蒙版）
//        智能对象 沉积体（原图+去油膜+去油污点；智能滤镜 阴影/高光）
//   [组] 基板与钢尺（蒙版=蒙版_基板.png）
//        曲线 基板 / 色相饱和度 基板 降饱和 / 基板 去手写字（内容识别填充，蒙版=手写字处）/ 基板 原图
//   背景 245
//   原图（未改动，隐藏）
#target photoshop
app.displayDialogs = DialogModes.NO;
app.preferences.rulerUnits = Units.PIXELS;
var DIR = decodeURI(File($.fileName).parent.parent.fullName) + "/";   // 照片放在本文件夹的上一级
var PD = decodeURI(File($.fileName).parent.fullName) + "/";
$.evalFile(new File(PD + "参数.jsx"));
var LOG = [];
function log(s) { LOG.push(s); }
function cTID(s) { return charIDToTypeID(s); }
function sTID(s) { return stringIDToTypeID(s); }

function loadSelection(doc, path) {
    var m = app.open(new File(path));
    if (m.mode != DocumentMode.GRAYSCALE) m.changeMode(ChangeMode.GRAYSCALE);
    var ch = m.channels[0].duplicate(doc);
    m.close(SaveOptions.DONOTSAVECHANGES);
    app.activeDocument = doc;
    doc.selection.load(ch, SelectionType.REPLACE);
    ch.remove();
}
function addMaskFromSelection() {
    var d = new ActionDescriptor();
    d.putClass(cTID('Nw  '), cTID('Chnl'));
    var r = new ActionReference(); r.putEnumerated(cTID('Chnl'), cTID('Chnl'), cTID('Msk '));
    d.putReference(cTID('At  '), r);
    d.putEnumerated(cTID('Usng'), cTID('UsrM'), cTID('RvlS'));
    executeAction(cTID('Mk  '), d, DialogModes.NO);
}
function maskFromFile(doc, layer, path) {
    loadSelection(doc, path);
    doc.activeLayer = layer;
    addMaskFromSelection();
    doc.selection.deselect();
}
function contentAwareFill() {
    var d = new ActionDescriptor();
    d.putEnumerated(cTID('Usng'), cTID('FlCn'), sTID('contentAware'));
    d.putBoolean(sTID('contentAwareColorAdaptationFill'), true);
    d.putUnitDouble(cTID('Opct'), cTID('#Prc'), 100);
    d.putEnumerated(cTID('Md  '), cTID('BlnM'), cTID('Nrml'));
    executeAction(cTID('Fl  '), d, DialogModes.NO);
}
function newAdjustment(name, typeClass) {
    var d = new ActionDescriptor();
    var r = new ActionReference(); r.putClass(cTID('AdjL')); d.putReference(cTID('null'), r);
    var d2 = new ActionDescriptor(); d2.putString(cTID('Nm  '), name);
    var d3 = new ActionDescriptor();
    if (typeClass == 'Crvs') d3.putEnumerated(sTID('presetKind'), sTID('presetKindType'), sTID('presetKindDefault'));
    d2.putObject(cTID('Type'), cTID(typeClass), d3);
    d.putObject(cTID('Usng'), cTID('AdjL'), d2);
    executeAction(cTID('Mk  '), d, DialogModes.NO);
    return app.activeDocument.activeLayer;
}
function setCurve(points) {
    var s = new ActionDescriptor();
    var r = new ActionReference(); r.putEnumerated(cTID('AdjL'), cTID('Ordn'), cTID('Trgt'));
    s.putReference(cTID('null'), r);
    var a = new ActionDescriptor(); var lst = new ActionList(); var c = new ActionDescriptor();
    var cr = new ActionReference(); cr.putEnumerated(cTID('Chnl'), cTID('Chnl'), cTID('Cmps'));
    c.putReference(cTID('Chnl'), cr);
    var pts = new ActionList();
    for (var i = 0; i < points.length; i++) {
        var pd = new ActionDescriptor();
        pd.putDouble(cTID('Hrzn'), points[i][0]); pd.putDouble(cTID('Vrtc'), points[i][1]);
        pts.putObject(cTID('Pnt '), pd);
    }
    c.putList(cTID('Crv '), pts);
    lst.putObject(cTID('CrvA'), c);
    a.putList(cTID('Adjs'), lst);
    s.putObject(cTID('T   '), cTID('Crvs'), a);
    executeAction(cTID('setd'), s, DialogModes.NO);
}
function setSaturation(sat) {
    var s = new ActionDescriptor();
    var r = new ActionReference(); r.putEnumerated(cTID('AdjL'), cTID('Ordn'), cTID('Trgt'));
    s.putReference(cTID('null'), r);
    var a = new ActionDescriptor(); a.putBoolean(cTID('Clrz'), false);
    var lst = new ActionList(); var h = new ActionDescriptor();
    h.putInteger(cTID('H   '), 0); h.putInteger(cTID('Strt'), sat); h.putInteger(cTID('Lght'), 0);
    lst.putObject(cTID('Hst2'), h);
    a.putList(cTID('Adjs'), lst);
    s.putObject(cTID('T   '), cTID('HStr'), a);
    executeAction(cTID('setd'), s, DialogModes.NO);
}
function selectLayersByName(names) {
    for (var i = 0; i < names.length; i++) {
        var r = new ActionReference(); r.putName(cTID('Lyr '), names[i]);
        var d = new ActionDescriptor(); d.putReference(cTID('null'), r);
        if (i > 0) d.putEnumerated(sTID('selectionModifier'), sTID('selectionModifierType'), sTID('addToSelection'));
        d.putBoolean(cTID('MkVs'), false);
        executeAction(cTID('slct'), d, DialogModes.NO);
    }
}
function shadowsHighlights() {
    var d = new ActionDescriptor();
    var s = new ActionDescriptor();
    s.putUnitDouble(cTID('Amnt'), cTID('#Prc'), P.shadowAmount);
    s.putUnitDouble(cTID('Wdth'), cTID('#Prc'), P.shadowTone);
    s.putInteger(cTID('Rds '), P.shadowRadius);
    d.putObject(sTID('shadowMode'), sTID('adaptCorrectTones'), s);
    var h = new ActionDescriptor();
    h.putUnitDouble(cTID('Amnt'), cTID('#Prc'), P.highlightAmount);
    h.putUnitDouble(cTID('Wdth'), cTID('#Prc'), 50);
    h.putInteger(cTID('Rds '), 30);
    d.putObject(sTID('highlightMode'), sTID('adaptCorrectTones'), h);
    d.putDouble(sTID('blackClip'), 0.01);
    d.putDouble(sTID('whiteClip'), 0.01);
    d.putInteger(cTID('Cntr'), 0);
    d.putInteger(sTID('colorCorrection'), 20);
    executeAction(sTID('adaptCorrect'), d, DialogModes.NO);
}
function placeImageAsLayer(doc, path, name, target, where) {
    var f = app.open(new File(path));
    var l = f.activeLayer.duplicate(target, where);
    f.close(SaveOptions.DONOTSAVECHANGES);
    app.activeDocument = doc;
    l.name = name;
    return l;
}

// 重跑前只关闭本脚本上次生成的 PSD（不动其他打开的文档）
for (var i = app.documents.length - 1; i >= 0; i--) {
    try { if (app.documents[i].fullName.fsName == new File(PD + "6003四道沉积_分层.psd").fsName) app.documents[i].close(SaveOptions.DONOTSAVECHANGES); } catch (e) { }
}
var doc = app.open(new File(DIR + "6003四道沉积_手机原图_3072x4096.jpg"));
var orig = doc.activeLayer;
orig.isBackgroundLayer = false;
orig.name = "原图（未改动，隐藏）";

// 背景
var bg = doc.artLayers.add(); bg.name = "背景 " + P.bg;
var c = new SolidColor(); c.rgb.red = P.bg; c.rgb.green = P.bg; c.rgb.blue = P.bg;
doc.selection.selectAll(); doc.selection.fill(c); doc.selection.deselect();
bg.move(orig, ElementPlacement.PLACEBEFORE);   // 背景在原图之上
log("背景 ok");

// ---- 基板组 ----
var gP = doc.layerSets.add(); gP.name = "基板与钢尺（保持原色，仅去手写字）";
gP.move(bg, ElementPlacement.PLACEBEFORE);
gP.blendMode = BlendMode.NORMAL;
var lp = orig.duplicate(gP, ElementPlacement.INSIDE); lp.name = "基板 原图"; lp.visible = true;
var lh = lp.duplicate(lp, ElementPlacement.PLACEBEFORE); lh.name = "基板 去手写字（内容识别填充）";
doc.activeLayer = lh;
loadSelection(doc, PD + "选区_手写字.png");
doc.activeLayer = lh;
try { contentAwareFill(); log("手写字 内容识别填充 ok"); } catch (e) { log("手写字填充失败: " + e); }
addMaskFromSelection(); doc.selection.deselect();
doc.activeLayer = lh;
newAdjustment("基板 降饱和", 'HStr'); setSaturation(P.plateSat);
newAdjustment("基板 曲线", 'Crvs'); setCurve(P.plateCurve);
maskFromFile(doc, gP, PD + "蒙版_基板.png");
log("基板组 ok");

// ---- 沉积体组 ----
var gD = doc.layerSets.add(); gD.name = "沉积体（提亮、四道亮度拉齐）";
gD.move(gP, ElementPlacement.PLACEBEFORE);
gD.blendMode = BlendMode.NORMAL;
var ld = orig.duplicate(gD, ElementPlacement.INSIDE); ld.name = "沉积体 原图"; ld.visible = true;
var lf = placeImageAsLayer(doc, PD + "层_去油膜.png", "去大片油膜（脚本低频提亮）", ld, ElementPlacement.PLACEBEFORE);
var ls = lf.duplicate(lf, ElementPlacement.PLACEBEFORE); ls.name = "去油污点（内容识别填充）";
doc.activeLayer = ls;
loadSelection(doc, PD + "选区_油污点.png");
doc.activeLayer = ls;
try { contentAwareFill(); log("油污点 内容识别填充 ok"); } catch (e) { log("油污点填充失败: " + e); }
addMaskFromSelection(); doc.selection.deselect();
maskFromFile(doc, lf, PD + "蒙版_去油膜.png");
selectLayersByName(["沉积体 原图", "去大片油膜（脚本低频提亮）", "去油污点（内容识别填充）"]);
executeAction(sTID('newPlacedLayer'), undefined, DialogModes.NO);
var so = doc.activeLayer; so.name = "沉积体（原图+修补，双击可编辑）";
try { shadowsHighlights(); log("阴影/高光 ok"); } catch (e) { log("阴影/高光失败: " + e); }
for (var k = 0; k < 4; k++) {
    doc.activeLayer = (k == 0) ? so : doc.activeLayer;
    var t = P.track[k];
    newAdjustment("第" + (k + 1) + "道 补光", 'Crvs');
    setCurve([[0, 0], [t[0], t[1]], [255, 255]]);
    var adj = doc.activeLayer;
    // 曲线调整图层自带白色蒙版：先删掉再按该道蒙版重建
    try {
        var d = new ActionDescriptor(); var r = new ActionReference();
        r.putEnumerated(cTID('Chnl'), cTID('Chnl'), cTID('Msk ')); d.putReference(cTID('null'), r);
        executeAction(cTID('Dlt '), d, DialogModes.NO);
    } catch (e) { }
    maskFromFile(doc, adj, PD + "蒙版_第" + (k + 1) + "道.png");
}
newAdjustment("沉积体 降饱和", 'HStr'); setSaturation(P.depositSat);
newAdjustment("沉积体 提亮", 'Crvs'); setCurve(P.depositCurve);
maskFromFile(doc, gD, PD + "蒙版_沉积体.png");
log("沉积体组 ok");

orig.move(bg, ElementPlacement.PLACEAFTER);
orig.visible = false;

var psd = new PhotoshopSaveOptions(); psd.layers = true; psd.maximizeCompatibility = true;
doc.saveAs(new File(PD + "6003四道沉积_分层.psd"), psd, false);
doc.saveAs(new File(PD + "6003四道沉积_PS导出_整板.png"), new PNGSaveOptions(), true);
log("已保存 PSD 与 PNG");
var lf2 = new File(PD + "运行日志.txt"); lf2.encoding = "UTF-8"; lf2.open("w"); lf2.write(LOG.join("\n")); lf2.close();
LOG.join(" | ");
