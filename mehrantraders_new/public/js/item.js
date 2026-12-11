// Item weight_per_unit = Width * Length * Thickness * Density
// (mirrors mehrantraders_new.item.calculate_weight_per_unit)
frappe.ui.form.on("Item", {
	refresh: toggle_weight_calc_section,
	item_group: toggle_weight_calc_section,
	width: calculate_weight_per_unit,
	length: calculate_weight_per_unit,
	thickness: calculate_weight_per_unit,
	density: calculate_weight_per_unit,
});

// Weight Calculation section is only shown for item group "Sheets" or its children
function toggle_weight_calc_section(frm) {
	if (!frm.doc.item_group) {
		frm.toggle_display("weight_calc_section", false);
		return;
	}
	frappe
		.xcall("mehrantraders_new.item.is_sheet_item_group", { item_group: frm.doc.item_group })
		.then((is_sheet) => frm.toggle_display("weight_calc_section", !!is_sheet));
}

function calculate_weight_per_unit(frm) {
	const weight_per_unit =
		flt(frm.doc.width) * flt(frm.doc.length) * flt(frm.doc.thickness) * flt(frm.doc.density);
	if (weight_per_unit) {
		frm.set_value("weight_per_unit", flt(weight_per_unit, precision("weight_per_unit")));
	}
}
