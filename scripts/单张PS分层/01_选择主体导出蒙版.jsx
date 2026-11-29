// 第 1 步：在手机原图上运行 Photoshop“选择主体”，把选区导出为黑白蒙版 PNG（白=主体）。
// 只读原图，不保存对原图的任何改动。
#target photoshop
app.displayDialogs = DialogModes.NO;
var dir = decodeURI(File($.fileName).parent.parent.fullName) + "/";   // 照片放在本文件夹的上一级
var doc = app.open(new File(dir + "6003四道沉积_手机原图_3072x4096.jpg"));
var d = new ActionDescriptor();
d.putBoolean(stringIDToTypeID("sampleAllLayers"), false);
executeAction(stringIDToTypeID("autoCutout"), d, DialogModes.NO);
doc.artLayers.add();
var white = new SolidColor(); white.rgb.hexValue = "FFFFFF";
var black = new SolidColor(); black.rgb.hexValue = "000000";
doc.selection.fill(white);
doc.selection.invert();
doc.selection.fill(black);
doc.selection.deselect();
doc.saveAs(new File(decodeURI(File($.fileName).parent.fullName) + "/ps_选择主体蒙版.png"), new PNGSaveOptions(), true);
doc.close(SaveOptions.DONOTSAVECHANGES);
"ok";
