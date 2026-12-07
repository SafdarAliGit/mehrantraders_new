// Item base = Width * Length * Thickness * Density (mirrors mehrantraders_new.item.calculate_base)
frappe.ui.form.on("Item", {
	width: calculate_base,
	length: calculate_base,
	thickness: calculate_base,
	density: calculate_base,
});

function calculate_base(frm) {
	const base = flt(frm.doc.width) * flt(frm.doc.length) * flt(frm.doc.thickness) * flt(frm.doc.density);
	frm.set_value("base", flt(base, precision("base")));
}
