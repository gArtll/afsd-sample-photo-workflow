// 对每一道单独裁出后运行“选择主体”（画面里只有这一道，比整图选择可靠），导出 蒙版/逐道/<输出名>.png。
// 框列表由调用前 $.evalFile 的框文件提供（变量 BOXES）。只读源图。
#target photoshop
app.displayDialogs = DialogModes.NO;
app.preferences.rulerUnits = Units.PIXELS;
var D = decodeURI(File($.fileName).parent.fullName) + "/";
if (typeof BOXFILE == "undefined") BOXFILE = "俯视框.jsx";
if (typeof ONLY_BOXES == "undefined") { $.evalFile(new File(D + BOXFILE)); } else { BOXES = ONLY_BOXES; }
var outDir = new Folder(D + "蒙版/逐道"); if (!outDir.exists) outDir.create();
var done = [];
for (var i = 0; i < BOXES.length; i++) {
    var b = BOXES[i];
    var doc = app.open(new File(D + "源图/" + b[0] + ".png"));
    doc.crop([b[2], b[3], b[4], b[5]]);
    var d = new ActionDescriptor();
    d.putBoolean(stringIDToTypeID("sampleAllLayers"), false);
    executeAction(stringIDToTypeID("autoCutout"), d, DialogModes.NO);
    doc.artLayers.add();
    var w = new SolidColor(); w.rgb.hexValue = "FFFFFF";
    var k = new SolidColor(); k.rgb.hexValue = "000000";
    doc.selection.fill(w); doc.selection.invert(); doc.selection.fill(k); doc.selection.deselect();
    doc.flatten(); doc.changeMode(ChangeMode.GRAYSCALE);
    doc.saveAs(new File(D + "蒙版/逐道/" + b[1] + ".png"), new PNGSaveOptions(), true);
    doc.close(SaveOptions.DONOTSAVECHANGES);
    done.push(b[1]);
}
done.join(",");
