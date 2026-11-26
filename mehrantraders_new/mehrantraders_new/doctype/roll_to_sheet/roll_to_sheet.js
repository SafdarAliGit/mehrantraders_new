// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt

frappe.ui.form.on("Roll To Sheet", {
	setup(frm) {
		frm.set_query("item_code", "source_rolls", () => ({
			filters: { item_group: "Coil" },
		}));

		frm.set_query("batch_no", "source_rolls", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			if (!row.item_code) {
				frappe.throw(__("Please select Item Code first"));
			}
			return { filters: { item: row.item_code, disabled: 0 } };
		});
	},

	refresh(frm) {
		calculate_totals(frm);
	},
});

frappe.ui.form.on("Source Roll", {
	item_code(frm, cdt, cdn) {
		// Changing the item invalidates the selected batch
		frappe.model.set_value(cdt, cdn, "batch_no", "");
		frappe.model.set_value(cdt, cdn, "qty", 0);
	},

	batch_no(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.batch_no) {
			frappe.model.set_value(cdt, cdn, "qty", 0);
			return;
		}
		frappe.db.get_value("Batch", row.batch_no, "batch_qty").then((r) => {
			frappe.model.set_value(cdt, cdn, "qty", flt(r.message?.batch_qty, 2));
		});
	},

	qty(frm) {
		calculate_totals(frm);
	},

	source_rolls_remove(frm) {
		calculate_totals(frm);
	},
});

frappe.ui.form.on("Sheet", {
	width: calculate_sheet_weight,
	length: calculate_sheet_weight,
	density: calculate_sheet_weight,
	qty_pcs: calculate_sheet_weight,

	weight(frm) {
		calculate_totals(frm);
	},

	sheets_remove(frm) {
		calculate_totals(frm);
	},
});

function calculate_sheet_weight(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const weight = flt(row.width) * flt(row.length) * flt(row.density) * cint(row.qty_pcs);
	frappe.model.set_value(cdt, cdn, "weight", flt(weight, 2));
}

function calculate_totals(frm) {
	if (frm.doc.docstatus !== 0) return;

	const total_roll_qty = flt(
		(frm.doc.source_rolls || []).reduce((sum, r) => sum + flt(r.qty), 0),
		2
	);
	const total_sheet_weight = flt(
		(frm.doc.sheets || []).reduce((sum, r) => sum + flt(r.weight), 0),
		2
	);
	const balance_weight = flt(total_roll_qty - total_sheet_weight, 2);

	if (frm.doc.total_roll_qty !== total_roll_qty) frm.set_value("total_roll_qty", total_roll_qty);
	if (frm.doc.total_sheet_weight !== total_sheet_weight)
		frm.set_value("total_sheet_weight", total_sheet_weight);
	if (frm.doc.balance_weight !== balance_weight) frm.set_value("balance_weight", balance_weight);
}
