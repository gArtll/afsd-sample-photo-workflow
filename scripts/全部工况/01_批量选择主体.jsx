// 对 源图/ 下列出的每张图运行 Photoshop“选择主体”，导出黑白蒙版到 蒙版/<名>_选择主体.png。只读源图。
#target photoshop
app.displayDialogs = DialogModes.NO;
var D = decodeURI(File($.fileName).parent.fullName) + "/";
var names = ["200_俯视", "300_俯视", "400_俯视", "200_端视", "300_端视", "400_端视", "300_斜视", "400_斜视"];
var outDir = new Folder(D + "蒙版"); if (!outDir.exists) outDir.create();
var done = [];
for (var i = 0; i < names.length; i++) {
    var doc = app.open(new File(D + "源图/" + names[i] + ".png"));
    if (doc.activeLayer.isBackgroundLayer == false) doc.flatten();
    var d = new ActionDescriptor();
    d.putBoolean(stringIDToTypeID("sampleAllLayers"), false);
    executeAction(stringIDToTypeID("autoCutout"), d, DialogModes.NO);
    doc.artLayers.add();
    var w = new SolidColor(); w.rgb.hexValue = "FFFFFF";
    var b = new SolidColor(); b.rgb.hexValue = "000000";
    doc.selection.fill(w); doc.selection.invert(); doc.selection.fill(b); doc.selection.deselect();
    doc.flatten();
    doc.changeMode(ChangeMode.GRAYSCALE);
    doc.saveAs(new File(D + "蒙版/" + names[i] + "_选择主体.png"), new PNGSaveOptions(), true);
    doc.close(SaveOptions.DONOTSAVECHANGES);
    done.push(names[i]);
}
done.join(",");
